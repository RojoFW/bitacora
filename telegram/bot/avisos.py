"""Recibe del portal los avisos y los informes, que reparte, y las consultas de usuarios. Es la única puerta del bot y solo debe verla el portal."""
import base64
import json
import logging
import secrets
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import textos
from .consulta import Consulta, SinConsulta
from .correo import Correo, CorreoRechazado, SinCorreo
from .memoria import Memoria
from .telegram import ErrorTelegram, Telegram

log = logging.getLogger("bot.avisos")
_MAX_CUERPO = {"/avisos": 1024 * 1024, "/usuario": 1024, "/informe": 12 * 1024 * 1024}
PUERTO = 8080


class Reparto:
    """Código HTTP: 200 entregado, 410 ese chat ya no existe, 422 no se entiende o no se admite, 503 vuelve a intentarlo."""

    def __init__(self, telegram: Telegram | None, memoria: Memoria, correo: Correo | None = None):
        self._tg, self._memoria, self._correo = telegram, memoria, correo
        self.turno = threading.Lock()  # una repetición espera a que acabe la primera

    def entregar(self, cuerpo: bytes) -> int:
        try:
            d = json.loads(cuerpo)
            lote, chat = str(d["lote"]), int(d["chat"])
            texto = textos.avisos(d["avisos"], int(d["plazo"]))
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
            log.error("aviso no válido: %s", e)
            return 422
        return self._una_vez(lote, lambda: self._tg.enviar(chat, texto))

    def informe(self, cuerpo: bytes) -> int:
        """Un PDF, a un chat o a una dirección de correo. No toca el disco."""
        try:
            d = json.loads(cuerpo)
            lote, mes, titulo, archivo = (str(d[k]) for k in ("lote", "mes", "titulo", "archivo"))
            pdf = base64.b64decode(d["pdf"], validate=True)
            if d["correo"]:
                direccion, (asunto, texto) = str(d["correo"]), textos.correo(mes, titulo)
                enviar = lambda: self._correo.enviar(direccion, asunto, texto, archivo, pdf)
            else:
                chat, texto = int(d["chat"]), textos.informe(mes, titulo)
                enviar = lambda: self._tg.documento(chat, archivo, pdf, texto)
        except (ValueError, KeyError, TypeError, IndexError) as e:
            log.error("informe no válido: %s", e)
            return 422
        if not (self._correo if d["correo"] else self._tg):
            log.error("informe por un medio sin configurar")
            return 503
        return self._una_vez(lote, enviar)

    def _una_vez(self, lote: str, enviar: Callable[[], None]) -> int:
        with self.turno:
            if self._memoria.entregado(lote):
                return 200
            try:
                enviar()
            except ErrorTelegram as e:
                if e.chat_perdido:
                    return 410
                log.warning("Telegram no aceptó un aviso: %s", e)
                return 422 if e.codigo == 400 else 503
            except CorreoRechazado as e:
                log.warning("el servidor de correo no admitió un informe: %s", e)
                return 422
            except SinCorreo as e:
                log.warning("informe sin enviar por correo: %s", e)
                return 503
            self._memoria.anotar_entregado(lote)
        return 200


def comprobar(consulta: Consulta, cuerpo: bytes) -> tuple[int, dict | None]:
    """200 y la persona, 404 no existe, 422 no se entiende, 503 no se puede saber."""
    try:
        encontrada = consulta.buscar(str(json.loads(cuerpo)["alias"]))
    except SinConsulta:
        return 503, None
    except (ValueError, KeyError, TypeError):
        return 422, None
    return (200, encontrada) if encontrada else (404, None)


def crear_servidor(reparto: Reparto, consulta: Consulta, secreto: str, puerto: int = PUERTO) -> ThreadingHTTPServer:
    class Peticion(BaseHTTPRequestHandler):
        timeout = 15
        server_version, sys_version = "bot", ""

        def do_POST(self):
            dado = self.headers.get("Authorization", "").removeprefix("Bearer ")
            largo = self.headers.get("Content-Length", "")
            if not secrets.compare_digest(dado.encode("utf-8", "replace"), secreto.encode()):
                log.warning("petición sin el secreto correcto desde %s", self.client_address[0])
                self._responder(403)
            elif self.path not in _MAX_CUERPO:
                self._responder(404)
            elif not largo.isdecimal() or int(largo) > _MAX_CUERPO[self.path]:
                self._responder(413)
            elif self.path == "/usuario":
                self._responder(*comprobar(consulta, self.rfile.read(int(largo))))
            elif self.path == "/informe":
                self._responder(reparto.informe(self.rfile.read(int(largo))))
            else:
                self._responder(reparto.entregar(self.rfile.read(int(largo))))

        def _responder(self, codigo: int, datos: dict | None = None) -> None:
            cuerpo = json.dumps(datos).encode() if datos else b""
            self.send_response(codigo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *_):
            pass

    class Servidor(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, _, origen):
            log.info("conexión interrumpida desde %s", origen[0])

    return Servidor(("", puerto), Peticion)
