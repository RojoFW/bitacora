#!/usr/bin/env python3
"""Sirve la interfaz compilada (frontend/dist) con datos de ejemplo, sin backend ni Docker.
Uso: vista_previa.py [puerto]     /acceso muestra la entrada; / el dashboard del administrador. Se detiene con Ctrl+C."""
import json
import random
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIST = next((p / "frontend/dist" for p in Path(__file__).resolve().parents if (p / "frontend/dist/index.html").is_file()), None)
TIPO = "ejemplo"
NOMBRES = {11: ("Sucursal Este", ["2026-11", "2026-10", "2025-12"]), 12: ("Sucursal Norte", ["2026-11"]), 13: ("Sucursal Sur", [])}
random.seed(2)


def aviso(id: int, clase: str, institucion: int, detalle: str) -> dict:
    return {"id": id, "clase": clase, "tipo": TIPO, "institucion": institucion, "nombre": NOMBRES[institucion][0], "mes": "2026-11",
            "detalle": detalle, "creado": "2026-12-06T09:00:00-04:00", "leido": id == 3}


def panel(tipo: str, titulo: str, color: str, valor: int | None = None, filas: list | None = None, campo: str | None = None,
          ayuda: str = "", nombres: dict | None = None) -> dict:
    return {"tipo": tipo, "titulo": titulo, "color": color, "total": int(color == "alerta"), "campo": campo, "ayuda": ayuda, "nombres": nombres or {}, "mes_anterior": "octubre",
            "valor": valor, "anterior": valor and valor * 4 // 5, "filas": filas,
            "filas_anteriores": filas and [n * random.randint(60, 130) // 100 for _, n in filas]}


def dias(maximo: int) -> list:
    return [[d, random.randint(maximo // 4, maximo)] for d in range(1, 31)]


RESPUESTAS = {
    "/api/estado": {
        "telegram": {"bot": "ejemplo_bot"}, "envio_de_informes": {"telegram": True, "correo": True},
        "hoy": "2026-12-10", "plazo": 5, "meses": ["2026-11", "2026-10"], "en_curso": [],
        "tipos": [{"id": TIPO, "nombre": "Eventos de seguridad de la red"}],
        "instituciones": [{"id": i, "nombre": n, "entregas": {TIPO: e}, "debe_desde": {TIPO: "2026-10"},
                           "corresponde": {TIPO: "2026-11" if e else "2026-10"}} for i, (n, e) in NOMBRES.items()],
        "avisos": [aviso(1, "vencido", 13, ""), aviso(2, "rechazado", 12, "El archivo está vacío."), aviso(3, "entregado", 11, "6 000")]},
    f"/api/dashboard/{TIPO}": {"tipo": TIPO, "nombre": "Eventos de seguridad de la red", "con_datos": 2, "paneles": [
        panel("total", "Eventos", "marca", 48210), panel("total", "Alertas", "alerta", 1320),
        panel("por_dia", "Eventos por día", "marca", filas=dias(3000), ayuda="Todo lo que registró la red, sea normal o sospechoso."),
        panel("por_dia", "Alertas por día", "alerta", filas=dias(90), ayuda="Actividad sospechosa. Fíjate en los días que destacan."),
        panel("top", "Direcciones con más alertas", "alerta", campo="ip_origen", ayuda="Empieza a revisar por la primera.",
              filas=[["203.0.113.45", 600], ["10.0.0.7", 310], ["198.51.100.23", 190], ["10.0.0.12", 140], ["203.0.113.9", 80]]),
        panel("top", "Alertas más repetidas", "alerta", campo="firma", ayuda="Qué se detectó y cuántas veces.",
              filas=[["ET SCAN Suspicious inbound to MSSQL port 1433", 500], ["ET MALWARE Suspicious User-Agent", 250], ["Regla propia de la empresa", 90]]),
        panel("top", "Direcciones con más eventos", "marca", campo="ip_origen", ayuda="Mucha actividad no es mala por sí sola.",
              filas=[[f"10.0.0.{i}", 9000 // i] for i in range(1, 6)]),
        panel("top", "Eventos más comunes", "marca", campo="clase", ayuda="Qué clase de actividad registró la red.",
              filas=[["flow", 21000], ["dns", 14000], ["alert", 1320]], nombres={"flow": "Conexiones", "dns": "Consultas de nombres (DNS)", "alert": "Alertas de seguridad"})]},
    "/api/usuarios": [{"id": n, "usuario": u, "institucion": i, "estrenado": n != 3, "telegram": n % 2 and {"alias": f"cuenta_{n}", "nombre": "Ana Pérez", "comprobado": True, "activo": n > 1} or None}
                      for n, (u, i) in enumerate([("este", 11), ("este.redes", 11), ("norte", 12), ("norte.guardia", 12), ("sur", 13)], 1)],
    "/api/programados": {"personas": [{"id": 1, "usuario": "este", "institucion": 11, "telegram": {"alias": "cuenta_1", "nombre": "Ana Pérez", "comprobado": True, "activo": True}}],
                         "programados": [{"id": "a", "dia": 6, "usuario": 1, "correo": None, "institucion": 11, "proximo": "2027-01-06", "fallo": ""},
                                         {"id": "b", "dia": 10, "usuario": 9, "correo": "direccion@empresa.cu", "institucion": None, "proximo": "2026-12-10", "fallo": "No se pudo hablar con el servidor de correo."}]},
    "/api/telegram": None}
PERFIL = {"usuario": "admin", "admin": True, "institucion": None, "cambiar_clave": False}


class Vista(SimpleHTTPRequestHandler):
    def __init__(self, *a):
        super().__init__(*a, directory=str(DIST))

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if ruta in ("/acceso", "/estreno", "/cliente"):
            self.path = "/index.html"
        elif ruta == "/api/sesion":
            desde = self.headers.get("Referer", "").split("?")[0]
            fuera = desde.endswith("/acceso")
            if desde.endswith("/cliente"):
                return self.responder(200, {**PERFIL, "usuario": "este", "admin": False, "institucion": 11})
            if desde.endswith("/estreno"):
                return self.responder(200, {**PERFIL, "cambiar_clave": True})
            return self.responder(401 if fuera else 200, {"detail": "Entra para continuar."} if fuera else PERFIL)
        elif ruta.startswith("/api/"):
            return self.responder(200 if ruta in RESPUESTAS else 404, RESPUESTAS[ruta] if ruta in RESPUESTAS else {"detail": "No está en la vista previa."})
        super().do_GET()

    def do_POST(self):
        if self.path.endswith("/avisos/leidos"):
            estado = RESPUESTAS["/api/estado"]
            estado["avisos"] = [{**a, "leido": True} for a in estado["avisos"] if a["clase"] == "vencido"]
            return self.responder(204, {})
        if self.path.endswith("/usuarios"):
            nuevo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            return self.responder(201, {"usuario": nuevo["usuario"], "clave": "abcd-efgh-2345"})
        return self.responder(401, {"detail": "Usuario o contraseña incorrectos."})

    def do_PUT(self):
        datos = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/plazo":
            RESPUESTAS["/api/estado"]["plazo"] = datos["dia"]
        elif self.path == "/api/telegram":
            alias = datos["telegram"].removeprefix("@")
            if alias == "noexiste":
                return self.responder(400, {"detail": "No existe esa cuenta de Telegram."})
            RESPUESTAS[self.path] = {"alias": alias, "nombre": "", "comprobado": True, "activo": False} if alias else None
        return self.responder(204, {})

    def responder(self, codigo: int, datos: object) -> None:
        cuerpo = json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if not DIST:
        sys.exit("Falta frontend/dist: ejecuta antes «npm run build» en frontend/")
    puerto = int(sys.argv[1]) if len(sys.argv) > 1 else 8790
    print(f"http://127.0.0.1:{puerto}/  y  http://127.0.0.1:{puerto}/acceso", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", puerto), Vista).serve_forever()
    except KeyboardInterrupt:
        pass
