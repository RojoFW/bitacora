"""Un servidor de correo de mentira, local, para las pruebas. No envía nada: guarda lo que recibe.
  python correo_falso.py PUERTO   lo deja en marcha y escribe en pantalla cada mensaje."""
import email
import email.policy
import socketserver
import sys
import threading


class CorreoFalso:
    def __init__(self, puerto: int = 0, equipo: str = "127.0.0.1"):
        self.recibidos, self.ordenes, self.al_destino = [], [], 250
        yo = self

        class Conversacion(socketserver.StreamRequestHandler):
            def decir(self, texto):
                self.wfile.write(texto.encode() + b"\r\n")

            def handle(self):
                self.decir("220 falso")
                de, para = "", []
                while linea := self.rfile.readline():
                    orden = linea.decode("latin-1").strip()
                    yo.ordenes.append(orden)
                    match orden.split(" ")[0].upper():
                        case "EHLO" | "HELO" | "RSET" | "NOOP":
                            self.decir("250 falso")
                        case "MAIL":
                            de, para = orden.split("<")[1].split(">")[0], []
                            self.decir("250 bien")
                        case "RCPT":
                            para.append(orden.split("<")[1].split(">")[0])
                            self.decir(f"{yo.al_destino} destino")
                        case "DATA":
                            self.decir("354 adelante")
                            crudo = b""
                            while (linea := self.rfile.readline()) not in (b".\r\n", b""):
                                crudo += linea.removeprefix(b".") if linea.startswith(b"..") else linea
                            yo.recibidos.append((de, para, email.message_from_bytes(crudo, policy=email.policy.default)))
                            self.decir("250 guardado")
                        case "QUIT":
                            return self.decir("221 adiós")
                        case _:
                            self.decir("502 no se admite")
        self._servidor = socketserver.ThreadingTCPServer((equipo, puerto), Conversacion)
        self._servidor.handle_error = lambda *_: None  # quien prueba el cifrado cuelga de golpe
        self._servidor.daemon_threads = True
        self.puerto = self._servidor.server_address[1]
        threading.Thread(target=self._servidor.serve_forever, daemon=True).start()

    def cerrar(self):
        self._servidor.shutdown()
        self._servidor.server_close()


if __name__ == "__main__":
    falso = CorreoFalso(int(sys.argv[1]), "")
    while True:
        threading.Event().wait(1)
        while falso.recibidos:
            de, para, m = falso.recibidos.pop(0)
            print(de, para, m["Subject"], [(a.get_filename(), len(a.get_content())) for a in m.iter_attachments()], flush=True)
