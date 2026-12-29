"""Portal real con reloj fijo. No necesitan red ni contenedores."""
import datetime as dt
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.composicion import componer
from app.config import Config
from app.infraestructura.claves import ClavesScrypt
from app.dominio.periodo import Mes
from app.infraestructura.copias import MARCA
from app.infraestructura.lector import leer_log
from app.main import crear_app

RAIZ = Path(__file__).resolve().parents[2]
ZONA = ZoneInfo("America/Havana")
CLAVE = "clave-de-prueba"


def pytest_collection_modifyitems(config, items):
    """PARTE=1/4: una de cada cuatro pruebas, para repartirlas entre procesos (scripts/probar.sh)."""
    if parte := os.environ.get("PARTE"):
        cual, partes = map(int, parte.split("/"))
        fuera = [x for n, x in enumerate(items) if n % partes != cual - 1]
        items[:] = items[cual - 1::partes]
        config.hook.pytest_deselected(items=fuera)


class RelojFijo:
    def __init__(self, *fecha):
        self.ahora = dt.datetime(*fecha, 12, tzinfo=ZONA)

    def __call__(self):
        return self.ahora

    def ir_a(self, *fecha):
        self.ahora = dt.datetime(*fecha, 12, tzinfo=ZONA)


class ClavesRapidas(ClavesScrypt):
    """scrypt es lento a propósito; aquí solo haría esperar."""

    @staticmethod
    def _derivar(clave, sal):
        return hashlib.sha256(sal + clave.encode()).digest()


class GeneradorEspia:
    def generar(self, titulo, periodo, tableros, entregas):
        self.recibido = (titulo, periodo, tableros, entregas)
        return b"%PDF-prueba"


@pytest.fixture
def config(tmp_path):
    # Solo un tipo, para que las cifras de estas pruebas no cambien al agregar otros
    shutil.copytree(RAIZ / "tipos" / "suricata", tmp_path / "definiciones" / "suricata", copy_function=shutil.copyfile)
    (tmp_path / "copias").mkdir()
    (tmp_path / "copias" / MARCA).touch()  # la pone el instalador
    return Config(datos=tmp_path / "datos", copias=tmp_path / "copias", tipos=tmp_path / "definiciones",
                  informes=RAIZ / "backend" / "informes", zona=ZONA,
                  meses_retencion=12, max_subida=2 * 1024 * 1024, cookie_segura=False)


@pytest.fixture
def reloj():
    return RelojFijo(2026, 12, 3)


@pytest.fixture
def generador():
    return GeneradorEspia()


@pytest.fixture
def portal(config, reloj, generador):
    return componer(config, reloj=reloj, generador=generador, claves=ClavesRapidas())


@pytest.fixture(scope="session")
def rutas():
    """Montar las rutas es lo más lento y no cambia entre pruebas. Lo que sí cambia, el portal, lo pone «app»."""
    return crear_app(object())


@pytest.fixture
def app(rutas, portal):
    rutas.state.portal = portal
    with TestClient(rutas):  # arranca y detiene las tareas de fondo
        yield rutas


class Navegador(TestClient):
    """Un usuario con su propia sesión."""

    def __init__(self, app):
        super().__init__(app, headers={"X-Portal": "1"})

    def entrar(self, usuario, clave=CLAVE):
        return self.post("/api/sesion", json={"usuario": usuario, "clave": clave})

    def estrenar(self, usuario, temporal):
        assert self.entrar(usuario, temporal).json()["cambiar_clave"]
        assert self.put("/api/clave", json={"nueva": CLAVE}).status_code == 204
        return self

    def subir(self, contenido, institucion=None, accion="guardar"):
        """Sube, confirma si hace falta y espera el resultado. Sin acción, se queda por confirmar.
        Devuelve la respuesta si no se aceptó."""
        params = {"tipo": "suricata"} | ({"institucion": institucion} if institucion else {})
        r = self.post("/api/subidas", params=params, content=contenido)
        if r.status_code != 202:
            return r
        s = self.esperar(r.json()["id"])
        return self.confirmar(s["id"], accion) if s["estado"] == "por_confirmar" and accion else s

    def confirmar(self, id, accion):
        r = self.post(f"/api/subidas/{id}/confirmar", json={"accion": accion})
        return self.esperar(id) if r.status_code == 202 else r

    def esperar(self, id):
        for _ in range(300):
            s = self.get(f"/api/subidas/{id}").json()
            if s["estado"] in ("listo", "error", "por_confirmar"):
                return s
            time.sleep(0.01)
        raise AssertionError(f"la subida no terminó: {s}")

    def tablero(self, mes="2026-11", **params):
        r = self.get("/api/dashboard/suricata", params={"mes": mes, **params})
        assert r.status_code == 200, r.text
        return r.json()

    def avisos(self, clase):
        return [a for a in self.get("/api/estado").json()["avisos"] if a["clase"] == clase]


@pytest.fixture
def admin(app, portal):
    return Navegador(app).estrenar("admin", portal.acceso.crear_admin("admin"))


@pytest.fixture
def nueva(app, admin, reloj):
    """Crea una institución que debe entregar desde noviembre, o desde el mes indicado; devuelve (id, navegador del cliente)."""
    def crear(nombre, usuario, alta=11):
        hoy = reloj.ahora
        reloj.ir_a(2026, alta, 1)
        r = admin.post("/api/instituciones", json={"nombre": nombre, "usuario": usuario, "telegram": f"@{usuario}_tg"})
        reloj.ahora = hoy
        assert r.status_code == 201, r.text
        # La sesión del cliente se abre con la fecha actual
        return r.json()["id"], Navegador(app).estrenar(usuario, r.json()["clave"])
    return crear


@pytest.fixture
def sur(nueva):
    return nueva("Empresa Sur", "sur")


@pytest.fixture
def norte(nueva):
    return nueva("Empresa Norte", "norte")


def leer_lineas(lector, *lineas, mes=Mes(2026, 11), destino=None):
    """Como si fueran un archivo: el recuento y los eventos."""
    with tempfile.TemporaryDirectory() as carpeta:
        entrada, salida = Path(carpeta, "original"), destino or Path(carpeta, "eventos")
        entrada.write_bytes(b"\n".join(x if isinstance(x, bytes) else x.encode() for x in lineas))
        recuento = leer_log(entrada, salida, lector, mes, ZONA, 1 << 30)
        return recuento, [json.loads(x) for x in salida.read_bytes().splitlines()]


def suricata(*eventos, mes="2026-11"):
    """Archivo EVE. Cada evento: (día, ip) es una alerta; un número es un flujo de ese día."""
    lineas = []
    for e in eventos:
        dia, ip = e if isinstance(e, tuple) else (e, None)
        ev = {"timestamp": f"{mes}-{dia:02d}T15:00:00.000000+0000", "event_type": "alert" if ip else "flow", "src_ip": ip or "10.0.0.1"}
        lineas.append(json.dumps(ev | ({"alert": {"signature": "ET SCAN"}} if ip else {})))
    return "\n".join(lineas).encode()
