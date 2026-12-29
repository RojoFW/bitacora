"""python -m bot          atiende el chat y reparte los avisos
python -m bot nombre   comprueba la configuración y dice cómo se llama el bot; lo usa el instalador
python -m bot correo   comprueba que el servidor de correo responde, sin enviar nada; también"""
import logging
import os
import signal
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import registro
from .avisos import Reparto, crear_servidor
from .config import ConfigNoValida, cargar
from .consulta import Consulta
from .conversacion import Conversacion
from .correo import Correo, SinCorreo
from .memoria import Memoria
from .portal import Portal
from .telegram import ErrorTelegram, Telegram

log = logging.getLogger("bot")
_ORDENES = [("informe", "Descargar el informe de un mes"), ("estado", "Ver qué falta por entregar"), ("ayuda", "Ver qué puede hacer el bot")]
_MAX_ESPERA = 60


class Turnos:
    """Cada chat se atiende en orden; un informe lento no detiene a los demás."""

    def __init__(self, conversacion: Conversacion, memoria: Memoria, hilos: int = 8):
        self._conversacion, self._memoria = conversacion, memoria
        self._hilos = [ThreadPoolExecutor(1, thread_name_prefix=f"chat-{n}") for n in range(hilos)]

    def dar(self, novedad: dict) -> None:
        origen = novedad.get("message") or (novedad.get("callback_query") or {}).get("message") or {}
        self._hilos[origen.get("chat", {}).get("id", 0) % len(self._hilos)].submit(self._atender, novedad)

    def _atender(self, novedad: dict) -> None:
        self._conversacion.atender(novedad)
        self._memoria.atendido(novedad["update_id"])


def escuchar(telegram: Telegram, memoria: Memoria, turnos: Turnos) -> None:
    espera = 0
    while True:
        try:
            for novedad in telegram.novedades(memoria.siguiente()):
                memoria.recibir(novedad)  # antes de atenderla: la próxima petición la da por recibida en Telegram
                turnos.dar(novedad)
            espera = 0
        except ErrorTelegram as e:
            espera = e.espera or min(espera * 2 or 2, _MAX_ESPERA)
            motivo = {401: "BOT_TOKEN no es válido", 404: "BOT_TOKEN no es válido",
                      409: "otro programa está usando este bot"}.get(e.codigo, str(e))
            log.warning("sin mensajes de Telegram: %s. Se reintenta en %d s", motivo, espera)
            time.sleep(espera)


def _abandonar(motivo: str) -> None:
    """Con el código 2 el instalador sabe que hay que corregir el .env."""
    print(f"[error] {motivo}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    try:
        c = cargar()
    except ConfigNoValida as e:
        _abandonar(str(e))
    registro.preparar([c.token, c.secreto, c.api_hash, c.correo.clave if c.correo else ""])
    if sys.argv[1:] == ["correo"]:
        try:
            return Correo(c.correo).comprobar()
        except SinCorreo as e:
            sys.exit(f"[aviso] El servidor de correo no está disponible: {e}")
    if sys.argv[1:] == ["nombre"]:
        try:
            return print(Telegram(c.token, c.api).pedir("getMe")["username"])
        except ErrorTelegram as e:
            if e.codigo in (401, 404):
                _abandonar("BOT_TOKEN no es válido.")
            sys.exit(f"[aviso] No se pudo hablar con Telegram: {e}")
    telegram, memoria = Telegram(c.token, c.api) if c.token else None, Memoria(c.memoria)
    reparto = Reparto(telegram, memoria, Correo(c.correo) if c.correo else None)
    servidor = crear_servidor(reparto, Consulta(c.token, c.api_id, c.api_hash, c.sesion), c.secreto)

    def detener(*_):
        """Lo que quede a medias se retoma al arrancar; solo se espera al aviso que se esté entregando."""
        reparto.turno.acquire(timeout=8)
        os._exit(0)
    signal.signal(signal.SIGTERM, detener)
    signal.signal(signal.SIGINT, detener)

    if not telegram:
        log.info("en marcha, solo para el correo")
        return servidor.serve_forever()
    turnos = Turnos(Conversacion(telegram, Portal(c.portal, c.secreto)), memoria)
    for novedad in memoria.sin_atender():
        turnos.dar(novedad)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    log.info("en marcha")
    try:
        telegram.pedir("setMyCommands", commands=[{"command": o, "description": d} for o, d in _ORDENES])
    except ErrorTelegram as e:
        log.warning("no se pudo publicar el menú de órdenes: %s", e)
    escuchar(telegram, memoria, turnos)


if __name__ == "__main__":
    main()
