"""Copias de seguridad: qué guardan, cuándo se hacen y qué pasa si algo falla."""
import datetime as dt
import errno
import json
import shutil
import sqlite3
import time
from dataclasses import replace
from pathlib import Path

import pytest

from app import main
from app.composicion import componer
from app.dominio.copias import Copia, Motivo, sobrantes, toca
from app.dominio.errores import CopiaFallida, Ocupado
from app.infraestructura import copias as disco
from app.infraestructura.copias import MARCA, CopiasEnDisco, _numeros
from app.infraestructura.sqlite.base import BaseSQLite
from app.main import crear_app
from conftest import ZONA, ClavesRapidas, Navegador, suricata


def copia(*fecha, motivo=Motivo.DIARIA):
    m = dt.datetime(*fecha, tzinfo=ZONA)
    return Copia(m.strftime("%Y-%m-%d_%H%M%S"), m, motivo)


# --- Cuándo y cuáles ---

@pytest.mark.parametrize("ahora, hechas, esperado", [
    ((2026, 12, 3, 3, 0), [], True),
    ((2026, 12, 3, 3, 5), [copia(2026, 12, 2, 3, 0)], True),
    ((2026, 12, 3, 2, 59), [copia(2026, 12, 2, 3, 0)], False),
    ((2026, 12, 3, 2, 59), [copia(2026, 12, 2, 2, 0)], True),  # el servidor estaba apagado a su hora
    ((2026, 12, 3, 12, 0), [copia(2026, 12, 3, 9, 0, motivo=Motivo.MANUAL)], False),
    ((2026, 12, 3, 12, 0), [copia(2026, 12, 3, 9, 0, motivo=Motivo.ANTES_DE_RESTAURAR)], True),
    ((2026, 12, 3, 12, 0), [copia(2026, 12, 3, 9, 0, motivo=None)], True),  # dañada
    ((2026, 12, 3, 12, 0), [copia(2027, 1, 1)], True)])  # el reloj estuvo mal
def test_cuando_toca(ahora, hechas, esperado):
    assert toca(dt.datetime(*ahora, tzinfo=ZONA), hechas) is esperado


def test_se_conservan_siete_dias_con_copia():
    todas = [copia(2026, 11, d, h) for d in (1, 2, 3, 4, 20, 21, 22, 23) for h in (3, 9)]
    assert {c.momento.day for c in sobrantes(todas)} == {1}
    assert sobrantes([copia(2026, 1, 1)]) == [] and sobrantes([copia(2026, 1, 1, motivo=None)]) == []


# --- Copiar y restaurar ---

@pytest.fixture(autouse=True)
def sin_vigilante(monkeypatch, request):
    """El portal hace una copia al arrancar; aquí las pide cada prueba."""
    async def nada(_):
        pass
    if request.function is not test_al_arrancar_se_hace_la_que_falta:
        monkeypatch.setattr(main, "_vigilar", nada)


def test_al_arrancar_se_hace_la_que_falta(app, portal):
    for _ in range(300):
        if hechas := portal.copias.listar():
            break
        time.sleep(0.01)
    assert [c.motivo for c in hechas] == [Motivo.DIARIA]


def otro_servidor(config, tmp_path):
    nueva = replace(config, datos=tmp_path / "otro")
    return nueva, CopiasEnDisco(nueva.datos, nueva.copias, espera=0)


def abrir(config, reloj):
    return crear_app(componer(config, reloj=reloj, claves=ClavesRapidas()))


def archivos(raiz):
    return {str(a.relative_to(raiz)): a.read_bytes() for a in raiz.rglob("*") if a.is_file()}


def test_se_restaura_en_un_servidor_vacio(admin, sur, norte, portal, config, reloj, tmp_path):
    sur[1].subir(suricata(1, (2, "1.1.1.1"), (2, "1.1.1.1")))
    norte[1].subir(suricata((5, "2.2.2.2")))
    pendiente = sur[1].subir(suricata(9), accion=None)
    hecha = portal.copias.copiar(Motivo.MANUAL)
    assert (hecha.instituciones, hecha.entregas, hecha.eventos) == (2, 2, 4)
    antes = admin.tablero(), sur[1].tablero()
    nueva, almacen = otro_servidor(config, tmp_path)
    almacen.comprobar(hecha)
    almacen.restaurar(hecha)
    app = abrir(nueva, reloj)
    a, s = Navegador(app), Navegador(app)
    assert a.get("/api/estado").status_code == 401
    assert a.entrar("admin").status_code == s.entrar("sur").status_code == 200
    assert (a.tablero(), s.tablero()) == antes
    # La que estaba por confirmar no se copia, y en el portal original sigue ahí
    assert s.get("/api/estado").json()["en_curso"] == [] and sur[1].get("/api/estado").json()["en_curso"] == [pendiente["id"]]
    assert s.subir(suricata(9), accion="reemplazar")["estado"] == "listo"
    with sqlite3.connect(config.copias / "dias" / hecha.id / "portal.sqlite3") as con:
        assert con.execute("SELECT count(*) FROM sesiones").fetchone() == (0,)


def test_solo_se_copia_lo_nuevo_y_se_borra_lo_que_nadie_usa(admin, sur, portal, config, reloj):
    sur[1].subir(suricata(1))
    portal.copias.revisar()
    (unico,) = (config.copias / "eventos").rglob("*.parquet")
    sello = unico.stat().st_ino
    for dia in range(4, 11):
        reloj.ir_a(2026, 12, dia)
        if dia == 5:
            sur[1].entrar("sur")
            sur[1].subir(suricata(1, 2), accion="reemplazar")
        portal.copias.revisar()
        portal.copias.revisar()  # cada hora: la del día ya está
        if dia == 4:
            assert unico.stat().st_ino == sello
        assert len(portal.copias.listar()) == min(dia - 2, 7) and unico.exists()  # lo usan las copias del 3 y del 4
    reloj.ir_a(2026, 12, 11)
    portal.copias.revisar()
    assert not unico.exists() and len(list((config.copias / "eventos").rglob("*.parquet"))) == 1


def test_agregar_no_deja_en_las_copias_la_version_por_confirmar(sur, portal, config, reloj, tmp_path):
    sur[1].subir(suricata(1))
    s = sur[1].subir(suricata(2, 3), accion=None)
    portal.copias.copiar(Motivo.MANUAL)
    sur[1].confirmar(s["id"], "agregar")  # el mismo archivo pasa a tener también lo anterior
    reloj.ir_a(2026, 12, 4)
    hecha = portal.copias.copiar(Motivo.MANUAL)
    nueva, almacen = otro_servidor(config, tmp_path)
    almacen.restaurar(hecha)
    s = Navegador(abrir(nueva, reloj))
    s.entrar("sur")
    assert hecha.eventos == 3 and s.tablero()["paneles"][0]["valor"] == 3


def test_una_entrega_reemplazada_mientras_se_copia(sur, portal, config, monkeypatch):
    sur[1].subir(suricata(1))
    original, veces = BaseSQLite.copiar_a, []

    def copiar_y_reemplazar(self, destino):
        original(self, destino)
        veces.append(1)
        if len(veces) == 1:
            sur[1].subir(suricata(1, 2), accion="reemplazar")
    monkeypatch.setattr(BaseSQLite, "copiar_a", copiar_y_reemplazar)
    assert portal.copias.copiar(Motivo.MANUAL).eventos == 2 and len(veces) == 2


def test_si_falta_una_entrega_no_hay_copia(sur, portal, config, monkeypatch):
    sur[1].subir(suricata(1))
    monkeypatch.setattr(disco.time, "sleep", lambda _: None)
    next((config.datos / "eventos").rglob("*.parquet")).unlink()
    antes = portal.copias.listar()
    with pytest.raises(CopiaFallida, match="Faltan los eventos"):
        portal.copias.copiar(Motivo.MANUAL)
    assert portal.copias.listar() == antes and not list((config.copias / "dias").glob(".*"))


@pytest.fixture
def hecha(sur, portal):
    sur[1].subir(suricata(1, (2, "1.1.1.1")))
    return portal.copias.copiar(Motivo.MANUAL)


def _estropear(archivo):
    datos = bytearray(archivo.read_bytes())
    datos[len(datos) // 2] ^= 1
    archivo.write_bytes(datos)


@pytest.mark.parametrize("dano", ["eventos", "base", "falta", "manifiesto", "sin manifiesto"])
def test_una_copia_danada_no_cambia_nada(hecha, config, dano):
    dia = config.copias / "dias" / hecha.id
    evento = next((config.copias / "eventos").rglob("*.parquet"))
    {"eventos": lambda: _estropear(evento), "base": lambda: _estropear(dia / "portal.sqlite3"), "falta": evento.unlink,
     "manifiesto": lambda: (dia / "manifiesto.json").write_text((dia / "manifiesto.json").read_text()[:80]),
     "sin manifiesto": (dia / "manifiesto.json").unlink}[dano]()
    almacen = CopiasEnDisco(config.datos, config.copias)
    datos = archivos(config.datos)
    for accion in (almacen.comprobar, almacen.restaurar):
        with pytest.raises(CopiaFallida, match="dañada"):
            accion(hecha)
    assert archivos(config.datos) == datos
    assert next(c for c in almacen.listar() if c.id == hecha.id).legible == ("manifiesto" not in dano)


def test_un_archivo_danado_se_vuelve_a_copiar(hecha, portal, config, reloj):
    evento = next((config.copias / "eventos").rglob("*.parquet"))
    bueno = evento.read_bytes()
    _estropear(evento)
    reloj.ir_a(2026, 12, 4)
    portal.copias.copiar(Motivo.MANUAL)
    assert evento.read_bytes() == bueno
    portal.copias.comprobar(hecha.id)


@pytest.mark.parametrize("paso", range(1, 9))
@pytest.mark.parametrize("apagon", [False, True])
def test_si_se_corta_al_restaurar_vuelve_el_estado_anterior(hecha, sur, config, reloj, monkeypatch, paso, apagon):
    """En cada cambio de nombre: por un error o porque se apaga el servidor, y entonces se arregla al arrancar."""
    sur[1].subir(suricata(1, 2, 3), accion="reemplazar")
    (config.datos / "entrada" / "resto").write_text("x")
    guardar = archivos(config.datos)
    almacen, original, veces = CopiasEnDisco(config.datos, config.copias), Path.rename, []

    def renombrar(self, destino):
        veces.append(1)
        if len(veces) == paso:
            raise OSError(errno.EIO, "corte")
        return original(self, destino)
    with monkeypatch.context() as m:
        m.setattr(Path, "rename", renombrar)
        if apagon:
            m.setattr(CopiasEnDisco, "_deshacer", lambda self: None)
        try:
            almacen.restaurar(hecha)
            terminada = True
        except CopiaFallida:
            terminada = False
    CopiasEnDisco(config.datos, config.copias).recuperar()
    if terminada:
        assert len(veces) < paso
    else:
        assert {k: v for k, v in archivos(config.datos).items() if k != "copias.turno"} == {k: v for k, v in guardar.items() if k != "copias.turno"}
    assert not [r for r in config.datos.iterdir() if r.name.startswith("restauracion") and r.name != "restauracion-nuevo"]


def test_la_copia_de_una_version_posterior_no_se_restaura(hecha, config):
    manifiesto = config.copias / "dias" / hecha.id / "manifiesto.json"
    manifiesto.write_text(json.dumps(json.loads(manifiesto.read_text()) | {"version": "2.10"}))
    with pytest.raises(CopiaFallida, match="Instala primero"):
        CopiasEnDisco(config.datos, config.copias, "2.4").comprobar(hecha)
    CopiasEnDisco(config.datos, config.copias, "2.10").comprobar(hecha)


def test_antes_de_restaurar_no_se_retira_ninguna(admin, portal, reloj):
    for dia in range(4, 11):
        reloj.ir_a(2026, 12, dia)
        portal.copias.copiar(Motivo.MANUAL)
    reloj.ir_a(2026, 12, 11)
    antes = portal.copias.listar()
    portal.copias.copiar(Motivo.ANTES_DE_RESTAURAR)
    assert set(antes) < set(portal.copias.listar())


def test_sin_datos_no_hay_nada_que_copiar(tmp_path, config):
    assert CopiasEnDisco(tmp_path / "vacio", config.copias).crear(dt.datetime(2026, 12, 3, tzinfo=ZONA), Motivo.MANUAL) is None


def test_una_operacion_a_la_vez(admin, portal, config, reloj):
    reloj.ir_a(2026, 12, 4)
    with CopiasEnDisco(config.datos, config.copias)._turno():
        with pytest.raises(Ocupado):
            portal.copias.copiar(Motivo.MANUAL)
        portal.copias.revisar()  # espera su turno sin avisar
    admin.entrar("admin")
    assert admin.avisos("copia_fallida") == []


# --- Aviso ---

def test_el_administrador_se_entera_de_que_fallan(admin, sur, portal, config, reloj, monkeypatch):
    reloj.ir_a(2026, 12, 4)
    (config.copias / MARCA).unlink()
    admin.entrar("admin"), sur[1].entrar("sur")
    portal.copias.revisar()
    portal.copias.revisar()
    (aviso,) = admin.avisos("copia_fallida")
    assert "disco" in aviso["detalle"] and aviso["mes"] is None and not aviso["leido"]
    assert sur[1].avisos("copia_fallida") == []
    assert admin.post("/api/avisos/leidos", json={"aviso": aviso["id"]}).status_code == 204
    (config.copias / MARCA).touch()
    with monkeypatch.context() as m:  # cambia la causa: el mismo aviso, con el motivo nuevo
        m.setattr(disco.shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(1, 1, 0))
        portal.copias.revisar()
    (otro,) = admin.avisos("copia_fallida")
    assert otro["id"] == aviso["id"] and otro["leido"] and "espacio" in otro["detalle"]
    portal.copias.revisar()
    assert admin.avisos("copia_fallida") == [] and portal.copias.listar()[0].momento.day == 4


def test_la_version_no_cuenta_el_nombre_de_la_empresa():
    assert _numeros("3.0-empresa") == _numeros("3.0") < _numeros("3.1-empresa")
