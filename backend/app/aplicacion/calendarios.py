"""Qué ha entregado y qué debe cada institución. Lo usan las subidas, los avisos y la pantalla de inicio."""
import datetime as dt

from ..dominio.modelos import Estado, Institucion
from ..dominio.plazos import Calendario
from .puertos import Transaccion


def calendarios(t: Transaccion, tipos: list[str], instituciones: list[Institucion], hoy: dt.date,
                meses: int) -> dict[tuple[int, str], Calendario]:
    entregados: dict[tuple[int, str], set] = {}
    for s in t.subidas.con_estado([Estado.LISTO], instituciones[0].id if len(instituciones) == 1 else None):
        entregados.setdefault((s.entrega.institucion, s.entrega.tipo), set()).add(s.entrega.mes)
    activados = t.ajustes.tipos_activados()
    return {(i.id, tipo): Calendario.crear(hoy, meses, i, activados.get(tipo), entregados.get((i.id, tipo), set()))
            for i in instituciones for tipo in tipos}
