"""Cliente mínimo de la API de bots: https://core.telegram.org/bots/api"""
import http.client
import json
import time
import urllib.error
import urllib.request
import uuid


_INTENTOS = 3


class ErrorTelegram(Exception):
    """codigo 0: no hubo respuesta."""

    def __init__(self, codigo: int, descripcion: str, espera: int = 0):
        super().__init__(f"{codigo} {descripcion}")
        self.codigo, self.descripcion, self.espera = codigo, descripcion, espera

    @property
    def chat_perdido(self) -> bool:
        return self.codigo == 403 or (self.codigo == 400 and "chat not found" in self.descripcion.lower())


class Telegram:
    def __init__(self, token: str, api: str):
        self._metodos = f"{api}/bot{token}"

    def pedir(self, metodo: str, _espera: int = 15, **datos):
        return self._llamar(metodo, json.dumps(datos).encode(), "application/json", _espera)

    def _llamar(self, metodo: str, cuerpo: bytes, clase: str, espera: int):
        with self._abrir(urllib.request.Request(f"{self._metodos}/{metodo}", cuerpo, {"Content-Type": clase}), espera) as r:
            try:
                return json.load(r)["result"]
            except (OSError, ValueError, KeyError, http.client.HTTPException) as e:
                raise ErrorTelegram(0, type(e).__name__) from None

    def novedades(self, desde: int | None, espera: int = 50) -> list[dict]:
        datos = {"timeout": espera, "allowed_updates": ["message", "callback_query"]} | ({"offset": desde} if desde else {})
        return self.pedir("getUpdates", espera + 15, **datos)

    def enviar(self, chat: int, texto: str, botones: list | None = None, responde_a: int | None = None) -> None:
        datos = {"chat_id": chat, "text": texto, "parse_mode": "HTML", "link_preview_options": {"is_disabled": True}}
        if botones:
            datos["reply_markup"] = {"inline_keyboard": botones}
        if responde_a:
            datos["reply_parameters"] = {"message_id": responde_a, "allow_sending_without_reply": True}
        self.pedir("sendMessage", **datos)

    def editar(self, chat: int, mensaje: int, texto: str, botones: list | None = None) -> None:
        try:
            self.pedir("editMessageText", chat_id=chat, message_id=mensaje, text=texto, parse_mode="HTML", reply_markup={"inline_keyboard": botones or []})
        except ErrorTelegram as e:
            if "not modified" not in e.descripcion:
                raise

    def documento(self, chat: int, nombre: str, contenido: bytes, texto: str) -> None:
        limite = uuid.uuid4().hex
        campos = "".join(f'--{limite}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n' for n, v in (("chat_id", chat), ("caption", texto), ("parse_mode", "HTML")))
        archivo = f'--{limite}\r\nContent-Disposition: form-data; name="document"; filename="{nombre}"\r\nContent-Type: application/pdf\r\n\r\n'
        self._llamar("sendDocument", (campos + archivo).encode() + contenido + f"\r\n--{limite}--\r\n".encode(),
                     f"multipart/form-data; boundary={limite}", 120)

    def borrar(self, chat: int, mensaje: int) -> None:
        self.pedir("deleteMessage", chat_id=chat, message_id=mensaje)

    @staticmethod
    def _abrir(peticion: urllib.request.Request, espera: int):
        """Repite si se corta la conexión: es frecuente detrás de una VPN o un proxy."""
        for intento in range(1, _INTENTOS + 1):
            try:
                return urllib.request.urlopen(peticion, timeout=espera)
            except urllib.error.HTTPError as e:
                with e:
                    try:
                        d = json.load(e)
                    except (OSError, ValueError):
                        d = {}
                raise ErrorTelegram(e.code, str(d.get("description", "")), int(d.get("parameters", {}).get("retry_after", 0))) from None
            except (OSError, http.client.HTTPException) as e:
                motivo = getattr(e, "reason", e)
                if intento == _INTENTOS or isinstance(motivo, TimeoutError):
                    raise ErrorTelegram(0, type(motivo).__name__) from None
            time.sleep(intento)
