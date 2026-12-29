"""Lo que puede pedir el bot de Telegram. Se identifica con su secreto y dice qué cuenta le escribe; quién es
esa persona y qué puede hacer lo decide el portal con las reglas de siempre."""
from typing import Annotated

from fastapi import APIRouter, Depends, Header

from ...dominio.modelos import Usuario
from .. import esquemas
from ..dependencias import PeriodoDep, PortalDep


def _bot(portal: PortalDep, authorization: Annotated[str, Header()] = "") -> None:
    portal.vinculos.exigir_bot(authorization.removeprefix("Bearer "))


def _del_chat(portal: PortalDep, _: Annotated[None, Depends(_bot)], x_cuenta: Annotated[int, Header()],
              x_alias: Annotated[str, Header()] = "") -> Usuario:
    return portal.vinculos.identificar(x_cuenta, x_alias)


def _para_informes(portal: PortalDep, usuario: Annotated[Usuario, Depends(_del_chat)]) -> Usuario:
    portal.vinculos.exigir_informes()
    return usuario


DelChat = Annotated[Usuario, Depends(_del_chat)]
ParaInformes = Annotated[Usuario, Depends(_para_informes)]  # se cierra con TELEGRAM_INFORMES=no
rutas = APIRouter(prefix="/bot", dependencies=[Depends(_bot)])


@rutas.get("/estado")
def estado(portal: PortalDep, usuario: DelChat):
    return esquemas.entregas_del_chat(usuario, portal.inicio.resumen(usuario), portal.vinculos.informes)


@rutas.get("/informe")
def informe(portal: PortalDep, usuario: ParaInformes, periodo: PeriodoDep, institucion: int | None = None):
    return esquemas.pdf(portal.informes.exportar(usuario, institucion, periodo))
