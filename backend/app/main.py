"""Servidor: uvicorn --factory app.main:crear_app"""
import asyncio
import contextlib
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .api import errores
from .api.rutas import bot, datos, portal as rutas_portal, programados, sesion, telegram
from .composicion import Portal, componer
from .config import cargar

log = logging.getLogger("portal")
_CADA_HORA = 3600
_ENTRE_ENVIOS, _MAX_ESPERA = 15, 300
_ENTRE_INFORMES = 300


async def _vigilar(portal: Portal) -> None:
    while True:
        for tarea in (portal.plazos.revisar, portal.retencion.retirar_antiguos, portal.copias.revisar):
            try:
                await asyncio.to_thread(tarea)
            except Exception:
                log.exception("falló %s", tarea.__qualname__)
        await asyncio.sleep(_CADA_HORA)


async def _avisar_por_telegram(portal: Portal) -> None:
    """Aparte de lo demás: un bot lento o caído no retrasa ninguna otra tarea."""
    espera = _ENTRE_ENVIOS
    while True:
        try:
            bien = await asyncio.to_thread(portal.envios.enviar_pendientes)
        except Exception:
            log.exception("falló el envío de avisos")
            bien = False
        espera = _ENTRE_ENVIOS if bien else min(espera * 2, _MAX_ESPERA)
        await asyncio.sleep(espera)


async def _enviar_informes(portal: Portal) -> None:
    while True:
        try:
            await asyncio.to_thread(portal.programados.enviar_pendientes)
        except Exception:
            log.exception("falló el envío de informes")
        await asyncio.sleep(_ENTRE_INFORMES)


async def _proteger(request: Request, siguiente):
    # Otra web no puede añadir esta cabecera sin permiso; junto a SameSite evita peticiones falsificadas
    if request.method not in ("GET", "HEAD") and request.headers.get("x-portal") != "1":
        return JSONResponse({"detail": "Petición no permitida."}, 403)
    respuesta = await siguiente(request)
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


def crear_app(portal: Portal | None = None) -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    portal = portal or componer(cargar())

    @contextlib.asynccontextmanager
    async def vida(app: FastAPI):
        portal = app.state.portal
        portal.plazos.registrar_tipos()
        portal.subidas.reanudar()
        tareas = [_vigilar(portal), *([_avisar_por_telegram(portal)] if portal.vinculos.activo else []),
                  *([_enviar_informes(portal)] if portal.programados.activo else [])]
        en_marcha = [asyncio.create_task(x) for x in tareas]
        yield
        for x in en_marcha:
            x.cancel()

    app = FastAPI(title="Portal de logs", docs_url=None, redoc_url=None, openapi_url=None, lifespan=vida)
    app.state.portal = portal
    app.middleware("http")(_proteger)
    errores.registrar(app)
    for modulo in (sesion, rutas_portal, datos, telegram, programados, bot):
        app.include_router(modulo.rutas, prefix="/api")

    @app.get("/salud")
    def salud():
        return {"estado": "ok"}

    return app
