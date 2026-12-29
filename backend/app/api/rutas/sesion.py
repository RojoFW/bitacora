from fastapi import APIRouter, Request, Response

from ...aplicacion.acceso import DURACION_SESION
from .. import esquemas
from ..dependencias import COOKIE, ConSesion, PortalDep, Token

rutas = APIRouter()


@rutas.post("/sesion")
def entrar(datos: esquemas.Credenciales, portal: PortalDep, token: Token, request: Request, response: Response):
    # Caddy sustituye X-Real-IP: el navegador no puede falsearla
    origen = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
    sesion = portal.acceso.entrar(datos.usuario, datos.clave, origen, token)
    response.set_cookie(COOKIE, sesion.token, max_age=DURACION_SESION, httponly=True, samesite="strict",
                        secure=portal.config.cookie_segura, path="/")
    return esquemas.perfil(sesion.usuario)


@rutas.get("/sesion")
def ver(usuario: ConSesion):
    return esquemas.perfil(usuario)


@rutas.delete("/sesion", status_code=204)
def salir(portal: PortalDep, token: Token, response: Response):
    portal.acceso.salir(token)
    response.delete_cookie(COOKIE, path="/")


@rutas.put("/clave", status_code=204)
def cambiar_clave(datos: esquemas.CambioDeClave, portal: PortalDep, usuario: ConSesion, token: Token):
    portal.acceso.cambiar_clave(usuario, datos.actual, datos.nueva, token)
