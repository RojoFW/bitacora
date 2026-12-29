"""Lleva a Telegram los avisos que cada usuario asociado ve en su campana.
Un lote queda guardado hasta que el bot lo acepta, así que ni un corte ni un reinicio lo pierden o lo repiten."""
import logging
import threading
import uuid

from ..dominio.errores import BotNoDisponible, ChatPerdido, EnvioRechazado
from ..dominio.telegram import CLASES, Mensaje, Vinculo, agrupar
from .puertos import AbrirTransaccion, Catalogo, Mensajero

log = logging.getLogger("portal.telegram")


class ServicioDeEnvios:
    def __init__(self, transaccion: AbrirTransaccion, catalogo: Catalogo, mensajero: Mensajero):
        self._transaccion, self._catalogo, self._mensajero = transaccion, catalogo, mensajero
        self._turno = threading.Lock()
        self._caida = False

    def enviar_pendientes(self) -> bool:
        """False si el bot no responde: conviene esperar antes de volver a intentarlo."""
        with self._turno:
            with self._transaccion() as t:
                vinculos = t.vinculos.activos()
            try:
                for v in vinculos:
                    if mensaje := self._siguiente(v):
                        self._enviar(v, mensaje)
            except BotNoDisponible as e:
                if not self._caida:
                    log.warning("el bot no responde (%s); los avisos esperan", e)
                self._caida = True
                return False
            if self._caida and vinculos:
                log.info("el bot vuelve a responder")
            self._caida = False
            return True

    def _siguiente(self, v: Vinculo) -> Mensaje | None:
        with self._transaccion() as t:
            usuario = t.usuarios.buscar_id(v.usuario)
            if not usuario or t.vinculos.de_usuario(v.usuario) != v:
                return None  # cambió entretanto
            visibles = {a.id: a for a in t.avisos.visibles(usuario)
                        if not a.leido and a.clase in CLASES and a.entrega.tipo in self._catalogo}
            lote, ids = t.envios.pendiente(v.usuario)
            if not lote:
                ids = [i for i in visibles if i > v.ultimo_aviso]
                if not ids:
                    return None
                lote = uuid.uuid4().hex
                t.envios.crear(lote, v.usuario, ids)
            # Lo que ya se leyó o dejó de ser cierto mientras esperaba no se cuenta
            vigentes = [visibles[i] for i in ids if i in visibles]
            if not vigentes:
                t.envios.terminar(lote)
                return None
            return Mensaje(lote, v.cuenta.numero, agrupar(vigentes), t.ajustes.plazo())

    def _enviar(self, v: Vinculo, mensaje: Mensaje) -> None:
        try:
            self._mensajero.enviar(mensaje)
        except ChatPerdido:
            log.info("el usuario %d bloqueó el bot", v.usuario)
            with self._transaccion() as t:
                t.vinculos.desactivar(v)
            return
        except EnvioRechazado as e:  # repetirlo daría lo mismo
            log.error("el bot no admite el lote %s: %s", mensaje.lote, e)
        with self._transaccion() as t:
            t.envios.terminar(mensaje.lote)
