from typing import Annotated

from fastapi import Depends, Query, Request

from ..composicion import Portal
from ..dominio.modelos import Usuario
from ..dominio.periodo import Mes, Periodo

COOKIE = "portal_sesion"


def _portal(request: Request) -> Portal:
    return request.app.state.portal


PortalDep = Annotated[Portal, Depends(_portal)]


def _token(request: Request) -> str:
    return request.cookies.get(COOKIE, "")


Token = Annotated[str, Depends(_token)]


def _con_sesion(portal: PortalDep, token: Token) -> Usuario:
    return portal.acceso.identificar(token)


def _activo(portal: PortalDep, token: Token) -> Usuario:
    return portal.acceso.identificar_activo(token)


ConSesion = Annotated[Usuario, Depends(_con_sesion)]  # puede tener pendiente cambiar la contraseña temporal
Activo = Annotated[Usuario, Depends(_activo)]


def _periodo(mes: str, desde: Annotated[int, Query(ge=1, le=31)] = 1, hasta: Annotated[int, Query(ge=1, le=31)] = 31) -> Periodo:
    return Periodo.crear(Mes.leer(mes), desde, hasta)


def _filtros(filtro: Annotated[list[str], Query(max_length=5)] = []) -> dict[str, str]:
    """Cada uno como «campo:valor». El valor puede llevar dos puntos, como una dirección IPv6."""
    return {campo: valor for campo, _, valor in (f.partition(":") for f in filtro)}


FiltrosDep = Annotated[dict[str, str], Depends(_filtros)]
PeriodoDep = Annotated[Periodo, Depends(_periodo)]
