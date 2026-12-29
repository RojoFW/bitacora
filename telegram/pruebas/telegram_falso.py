"""Un Telegram de mentira, local, para las pruebas. Cumple lo que usal bot de la API de bots.
  python telegram_falso.py PUERTO   lo deja en marcha; las rutas /control/ hacen de usuario."""
import email
import email.policy
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = "123456:" + "A" * 35


class TelegramFalso:
    def __init__(self):
        self.candado = threading.Condition()
        self.novedades, self.mensajes, self.respuestas = [], [], []
        self.bloqueados, self.falla, self.sin_documentos = set(), None, False
        self.numero, self.peticiones = 1000, []

    # --- Lo que hace el usuario ---

    def _nuevo(self, chat, tipo="private", **datos):
        self.numero += 1
        m = {"message_id": self.numero, "date": int(time.time()), "chat": {"id": chat, "type": tipo},
             "from": {"id": chat, "first_name": "Ana", "last_name": "Pérez", "username": f"cuenta_{chat}"}, **datos}
        self.mensajes.append({**m, "de": "usuario"})
        return m

    def _encolar(self, **novedad):
        self.numero += 1
        self.novedades.append({"update_id": self.numero, **novedad})
        self.candado.notify_all()
        return self.novedades[-1]

    def escribir(self, chat, texto, tipo="private"):
        with self.candado:
            return self._encolar(message=self._nuevo(chat, tipo, text=texto))

    def adjuntar(self, chat, nombre):
        with self.candado:
            return self._encolar(message=self._nuevo(chat, document={"file_id": "archivo", "file_name": nombre, "file_size": 5}))

    def pulsar(self, chat, dato):
        """El último botón con ese comienzo que se ve en el chat."""
        with self.candado:
            for m in reversed(self.mensajes):
                for fila in m.get("botones") or []:
                    for b in fila:
                        if m["chat"]["id"] == chat and b["callback_data"].startswith(dato):
                            origen = next((x for x in self.mensajes if x["message_id"] == m.get("responde_a")), None)
                            visto = {k: m[k] for k in ("message_id", "date", "chat", "text")} | ({"reply_to_message": origen} if origen else {})
                            self.numero += 1
                            return self._encolar(callback_query={"id": str(self.numero), "from": {"id": chat, "first_name": "Ana", "username": f"cuenta_{chat}"}, "message": visto, "data": b["callback_data"]})
            raise LookupError(dato)

    def del_bot(self, chat):
        with self.candado:
            return [m for m in self.mensajes if m["chat"]["id"] == chat and m["de"] == "bot"]

    def pedidos(self):
        """Cuántas veces se ha pedido un archivo."""
        return sum("getFile" in p for p in self.peticiones)

    # --- API de bots ---

    def getUpdates(self, d):
        limite = time.time() + min(d.get("timeout", 0), 5)
        with self.candado:
            if d.get("offset"):
                self.novedades = [n for n in self.novedades if n["update_id"] >= d["offset"]]
            while not self.novedades and (falta := limite - time.time()) > 0:
                self.candado.wait(falta)
            return list(self.novedades)

    def sendMessage(self, d):
        with self.candado:
            if d["chat_id"] in self.bloqueados:
                raise Rechazo(403, "Forbidden: bot was blocked by the user")
            assert len(d["text"]) <= 4096 and d["parse_mode"] == "HTML"
            self.numero += 1
            self.mensajes.append({"message_id": self.numero, "date": int(time.time()), "chat": {"id": d["chat_id"], "type": "private"}, "de": "bot",
                                  "text": d["text"], "botones": d.get("reply_markup", {}).get("inline_keyboard"),
                                  "responde_a": d.get("reply_parameters", {}).get("message_id")})
            return {"message_id": self.numero}

    def editMessageText(self, d):
        with self.candado:
            m = next(m for m in self.mensajes if m["message_id"] == d["message_id"] and m["de"] == "bot")
            botones = d.get("reply_markup", {}).get("inline_keyboard") or None
            if (m["text"], m["botones"]) == (d["text"], botones):
                raise Rechazo(400, "Bad Request: message is not modified")
            m.update(text=d["text"], botones=botones)
            return True

    def deleteMessage(self, d):
        with self.candado:
            self.mensajes = [m for m in self.mensajes if m["message_id"] != d["message_id"]]
            return True

    def answerCallbackQuery(self, d):
        self.respuestas.append(d.get("text"))
        return True

    def setMyCommands(self, _):
        return True

    def sendDocument(self, d):
        if self.sin_documentos:
            raise Rechazo(400, "Bad Request: x")
        with self.candado:
            self.numero += 1
            self.mensajes.append({"message_id": self.numero, "date": int(time.time()), "chat": {"id": int(d["chat_id"]), "type": "private"}, "de": "bot",
                                  "text": d["caption"], "botones": None, "documento": d["document"]})
            return {"message_id": self.numero}


class Rechazo(Exception):
    pass


def servir(falso: TelegramFalso, puerto: int = 0, equipo: str = "127.0.0.1") -> ThreadingHTTPServer:
    class Peticion(BaseHTTPRequestHandler):
        def _cuerpo(self):
            return self.rfile.read(int(self.headers.get("Content-Length") or 0))

        def _responder(self, codigo, datos):
            crudo = json.dumps(datos).encode()
            self.send_response(codigo)
            self.send_header("Content-Length", str(len(crudo)))
            self.end_headers()
            self.wfile.write(crudo)

        def do_POST(self):
            cuerpo = self._cuerpo()
            _, raiz, resto = self.path.split("/", 2)
            falso.peticiones.append(resto)
            if raiz == "control":
                return self._control(resto, cuerpo)
            if raiz != f"bot{TOKEN}":
                return self._responder(401, {"ok": False, "description": "Unauthorized"})
            if falso.falla:
                return self._responder(falso.falla, {"ok": False, "description": "x", "parameters": {"retry_after": 1}})
            try:
                self._responder(200, {"ok": True, "result": getattr(falso, resto)(self._leer(cuerpo))})
            except Rechazo as e:
                self._responder(e.args[0], {"ok": False, "description": e.args[1]})

        def _leer(self, cuerpo):
            """JSON o, al enviar un archivo, un formulario: de él se guarda el nombre, el tamaño y el comienzo."""
            clase = self.headers["Content-Type"]
            if clase == "application/json":
                return json.loads(cuerpo)
            partes = email.message_from_bytes(f"Content-Type: {clase}\r\n\r\n".encode() + cuerpo, policy=email.policy.HTTP).iter_parts()
            d = {}
            for p in partes:
                crudo = p.get_payload(decode=True)
                d[p.get_param("name", header="content-disposition")] = \
                    {"nombre": p.get_filename(), "bytes": len(crudo), "comienzo": crudo[:5].decode("latin-1")} if p.get_filename() else crudo.decode()
            return d

        def _control(self, que, cuerpo):
            que, _, resto = que.partition("/")
            if que == "adjuntar":  # /control/adjuntar/CHAT/NOMBRE
                chat, nombre = resto.split("/")
                return self._responder(200, falso.adjuntar(int(chat), nombre))
            d = json.loads(cuerpo)
            if que == "poner":
                for k, v in d.items():
                    setattr(falso, k, set(v) if k == "bloqueados" else v)
                return self._responder(200, True)
            try:
                self._responder(200, getattr(falso, que)(**d))
            except LookupError as e:
                self._responder(404, str(e))

        def log_message(self, *_):
            pass

    s = ThreadingHTTPServer((equipo, puerto), Peticion)
    s.daemon_threads = True
    return s


if __name__ == "__main__":
    servir(TelegramFalso(), int(sys.argv[1]), "").serve_forever()
