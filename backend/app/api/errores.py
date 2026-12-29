import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ..dominio import errores as e

log = logging.getLogger("portal.api")

_ESTADOS: dict[type[e.ErrorPortal], int] = {
    e.DatosNoValidos: 400, e.SinSesion: 401, e.AccesoDenegado: 403, e.NoEncontrado: 404, e.Conflicto: 409,
    e.ArchivoDemasiadoGrande: 413, e.Ocupado: 429, e.DatosNoDisponibles: 503, e.BotNoDisponible: 503, e.SinEspacio: 507,
}


def registrar(app: FastAPI) -> None:
    @app.exception_handler(e.ErrorPortal)
    async def responder(_: Request, error: e.ErrorPortal):
        if isinstance(error, e.DatosNoDisponibles):
            log.error("%s", error.detalle)
        return JSONResponse({"detail": str(error)}, _ESTADOS.get(type(error), 400))

    @app.exception_handler(RequestValidationError)
    async def datos_mal_formados(_: Request, __: RequestValidationError):
        # La respuesta de FastAPI repite lo recibido, que puede ser una contraseña
        return JSONResponse({"detail": "Revisa los datos: alguno no es válido."}, 422)
