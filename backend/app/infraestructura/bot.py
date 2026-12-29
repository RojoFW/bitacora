"""Habla con el bot, el único que sale a internet. El portal no conoce su token ni la contraseña del correo."""
import base64
import http.client
import json
import urllib.error
import urllib.request

from ..dominio.errores import BotNoDisponible, ChatPerdido, EnvioRechazado
from ..dominio.programados import EnvioDeInforme
from ..dominio.telegram import Cuenta, Mensaje

_ESPERA = 40  # el bot contesta cuando Telegram ha respondido
_ESPERA_INFORME = 180


class BotHTTP:
    """Cumple Mensajero."""

    def __init__(self, direccion: str, secreto: str):
        self._direccion, self._secreto = direccion.rstrip("/"), secreto
        self._abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open

    def enviar(self, mensaje: Mensaje) -> None:
        self._entregar("/avisos", {"lote": mensaje.lote, "chat": mensaje.chat, "plazo": mensaje.plazo, "avisos": [
            {"clase": n.clase, "mes": str(n.mes), "instituciones": n.instituciones} for n in mensaje.novedades]}, _ESPERA)

    def enviar_informe(self, envio: EnvioDeInforme) -> None:
        self._entregar("/informe", {"lote": envio.lote, "chat": envio.chat, "correo": envio.correo, "mes": str(envio.mes), "titulo": envio.titulo,
                                    "archivo": envio.archivo, "pdf": base64.b64encode(envio.pdf).decode()}, _ESPERA_INFORME)

    def _entregar(self, ruta: str, datos: dict, espera: int) -> None:
        codigo, _ = self._pedir(ruta, datos, espera)
        if codigo == 410:
            raise ChatPerdido()
        if codigo == 422:
            raise EnvioRechazado("contenido no válido")
        if codigo != 200:
            raise BotNoDisponible(f"respondió {codigo}")

    def consultar(self, alias: str) -> Cuenta | None:
        codigo, cuerpo = self._pedir("/usuario", {"alias": alias})
        if codigo == 404:
            return None
        try:
            if codigo == 200:
                d = json.loads(cuerpo)
                return Cuenta(str(d["alias"]), int(d["id"]), str(d["nombre"])[:200])
        except (ValueError, KeyError, TypeError):
            pass
        raise BotNoDisponible(f"respondió {codigo}")

    def _pedir(self, ruta: str, datos: dict, espera: int = _ESPERA) -> tuple[int, bytes]:
        peticion = urllib.request.Request(self._direccion + ruta, json.dumps(datos).encode(), method="POST", headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {self._secreto}"})
        try:
            with self._abrir(peticion, timeout=espera) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            e.close()
            return e.code, b""
        except (OSError, http.client.HTTPException) as e:
            raise BotNoDisponible(type(e).__name__) from None
