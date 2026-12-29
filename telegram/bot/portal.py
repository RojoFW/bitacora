"""Cliente de la API del portal. Están en la misma red interna del servidor: no pasa por internet."""
import http.client
import json
import logging
from typing import NamedTuple
from urllib.parse import urlencode

log = logging.getLogger("bot.portal")


class Quien(NamedTuple):
    """Quien escribe. En un chat privado, su número es también el del chat."""
    numero: int
    alias: str
    nombre: str = ""


class ErrorDelPortal(Exception):
    """El portal contestó que no; el mensaje es para el usuario."""

    def __init__(self, estado: int, detalle: str):
        super().__init__(detalle)
        self.estado = estado


class SinPortal(Exception):
    """No hubo respuesta, o fue un fallo del servidor."""


class Portal:
    def __init__(self, equipo: str, secreto: str):
        self._equipo, self._secreto = equipo, secreto

    def estado(self, quien: Quien) -> dict:
        _, texto = self._enviar("/estado", quien)
        return json.loads(texto)

    def informe(self, quien: Quien, mes: str, institucion: int | None) -> tuple[str, bytes]:
        """El nombre del archivo y el PDF."""
        datos = {"mes": mes} | ({"institucion": institucion} if institucion else {})
        r, pdf = self._enviar("/informe?" + urlencode(datos), quien, espera=180)
        return r.headers.get_filename() or "informe.pdf", pdf

    def _enviar(self, ruta: str, quien: Quien, espera: int = 20) -> tuple[http.client.HTTPResponse, bytes]:
        cabeceras = {"Authorization": f"Bearer {self._secreto}", "X-Cuenta": str(quien.numero), "X-Alias": quien.alias}
        conexion = http.client.HTTPConnection(self._equipo, timeout=espera)
        try:
            conexion.request("GET", "/api/bot" + ruta, headers=cabeceras)
            r = conexion.getresponse()
            texto = r.read()
        except (OSError, http.client.HTTPException) as e:
            log.warning("el portal no responde: %s", type(e).__name__)
            raise SinPortal() from None
        finally:
            conexion.close()
        if r.status < 300:
            return r, texto
        try:
            detalle = json.loads(texto)["detail"]
        except (ValueError, KeyError, TypeError):
            detalle = None
        if r.status >= 500 or not isinstance(detalle, str):
            log.warning("el portal respondió %d", r.status)
            raise SinPortal()
        if r.status == 403 and ruta == "/estado":
            log.error("el portal no admite el secreto del bot: ejecuta ./portal.sh instalar")
        raise ErrorDelPortal(r.status, detalle)
