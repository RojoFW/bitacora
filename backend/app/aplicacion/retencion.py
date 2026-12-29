import logging

from ..dominio.periodo import Mes
from .puertos import AbrirTransaccion, AlmacenDeEventos, Reloj

log = logging.getLogger("portal.retencion")


class ServicioDeRetencion:
    def __init__(self, transaccion: AbrirTransaccion, eventos: AlmacenDeEventos, reloj: Reloj, meses: int):
        self._transaccion, self._eventos = transaccion, eventos
        self._reloj, self._meses = reloj, meses

    def retirar_antiguos(self) -> None:
        corte = Mes.de(self._reloj()).mover(-self._meses)
        with self._transaccion() as t:
            t.avisos.retirar_anteriores_a(corte)
            antiguas = t.subidas.anteriores_a(corte)
        for entrega in antiguas:  # el registro se borra al final: si algo falla, se reintenta
            self._eventos.borrar_entrega(entrega)
            with self._transaccion() as t:
                t.subidas.borrar(entrega)
            log.info("retirado %s de la institución %d, %s", entrega.tipo, entrega.institucion, entrega.mes)
