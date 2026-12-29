"""Comprueba si existe un usuario de Telegram. La API de bots no sabe hacerlo: hace falta la de las aplicaciones, con Telethon.
Entra con el mismo bot, así que no usa la cuenta de nadie."""
import asyncio
import logging
import threading
from pathlib import Path

from telethon import TelegramClient
from telethon.errors import RPCError, UsernameInvalidError, UsernameNotOccupiedError
from telethon.tl.functions.contacts import ResolveUsernameRequest

log = logging.getLogger("bot.consulta")
_ESPERA = 20


class SinConsulta(Exception):
    """No se puede saber ahora."""


class Consulta:
    def __init__(self, token: str, api_id: int, api_hash: str, sesion: Path):
        """Sin api_id no se comprueba nada."""
        self._token, self._id, self._hash, self._sesion = token, api_id, api_hash, sesion
        self._turno = threading.Lock()  # la sesión es un archivo: una consulta cada vez

    def buscar(self, alias: str) -> dict | None:
        """None: no existe, o es un bot, un grupo o un canal."""
        if not self._id:
            raise SinConsulta()
        with self._turno:
            try:
                return asyncio.run(asyncio.wait_for(self._buscar(alias), _ESPERA))
            except (UsernameNotOccupiedError, UsernameInvalidError):
                return None
            except (RPCError, OSError, ValueError, asyncio.TimeoutError) as e:  # también si pide esperar por exceso de consultas
                log.warning("no se pudo comprobar un usuario: %s", type(e).__name__)
                raise SinConsulta() from None

    async def _buscar(self, alias: str) -> dict | None:
        cliente = TelegramClient(str(self._sesion), self._id, self._hash, receive_updates=False, flood_sleep_threshold=0,
                                 connection_retries=2)
        try:
            await cliente.start(bot_token=self._token)
            r = await cliente(ResolveUsernameRequest(alias))
        finally:
            await cliente.disconnect()
        numero = getattr(r.peer, "user_id", None)
        return next(({"id": u.id, "alias": alias, "nombre": " ".join(filter(None, (u.first_name, u.last_name)))}
                     for u in r.users if u.id == numero and not u.bot), None)
