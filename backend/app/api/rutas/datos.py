from dataclasses import asdict

from fastapi import APIRouter, Request

from .. import esquemas
from ..dependencias import Activo, FiltrosDep, PeriodoDep, PortalDep

rutas = APIRouter()


@rutas.get("/dashboard/{tipo}")
def dashboard(tipo: str, portal: PortalDep, usuario: Activo, periodo: PeriodoDep, filtros: FiltrosDep, institucion: int | None = None):
    return asdict(portal.tableros.ver(usuario, tipo, institucion, periodo, filtros))


@rutas.get("/informe")
def informe(portal: PortalDep, usuario: Activo, periodo: PeriodoDep, institucion: int | None = None):
    return esquemas.pdf(portal.informes.exportar(usuario, institucion, periodo))


@rutas.post("/subidas", status_code=202)
async def subir(request: Request, portal: PortalDep, usuario: Activo, tipo: str, institucion: int | None = None):
    """El cuerpo es el archivo tal cual: se escribe a disco según llega, sin cargarlo en memoria.
    El mes no se pide: sale de las fechas del log."""
    subida = portal.subidas.preparar(usuario, tipo, institucion)
    anunciado = request.headers.get("content-length", "")
    await portal.subidas.recibir(usuario, subida, request.stream(), int(anunciado) if anunciado.isdecimal() else 0)
    return {"id": subida.id}


@rutas.get("/subidas/{id}")
def ver_subida(id: str, portal: PortalDep, usuario: Activo):
    return esquemas.subida(*portal.subidas.ver(usuario, id))


@rutas.post("/subidas/{id}/confirmar", status_code=202)
def confirmar_subida(id: str, datos: esquemas.Confirmacion, portal: PortalDep, usuario: Activo):
    portal.subidas.confirmar(usuario, id, datos.accion)
    return {"id": id}


@rutas.delete("/subidas/{id}", status_code=204)
def cancelar_subida(id: str, portal: PortalDep, usuario: Activo):
    portal.subidas.cancelar(usuario, id)
