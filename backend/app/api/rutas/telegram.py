"""La cuenta de Telegram del propio administrador."""
from fastapi import APIRouter

from .. import esquemas
from ..dependencias import Activo, PortalDep

rutas = APIRouter(prefix="/telegram")


@rutas.get("")
def ver(portal: PortalDep, usuario: Activo):
    return esquemas.vinculo(portal.vinculos.ver(usuario))


@rutas.put("", status_code=204)
def cambiar(datos: esquemas.CuentaDeTelegram, portal: PortalDep, usuario: Activo):
    portal.vinculos.asociar(usuario, usuario.id, datos.telegram)
