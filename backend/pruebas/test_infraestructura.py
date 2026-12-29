import ast
import datetime as dt
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from app.dominio.lectura import Lector, microsegundos
from app.dominio.modelos import ClaseAviso, Entrega, Estado, Revision, Subida
from app.dominio.periodo import Mes, Periodo
from app.dominio.tablero import Panel, PanelCalculado, Tablero, TipoPanel
from app.infraestructura.catalogo import DefinicionInvalida, leer_catalogo
from app.infraestructura.eventos import EventosDuckDB
from app.infraestructura.informe_pdf import InformesPDF, tope, variacion
from app.infraestructura.sqlite.base import BaseSQLite
from conftest import ZONA

APP = Path(__file__).resolve().parents[1] / "app"


@pytest.mark.parametrize("capa, prohibidas", [
    ("dominio", ("aplicacion", "infraestructura", "api", "composicion", "config", "fastapi", "sqlite3")),
    ("aplicacion", ("infraestructura", "api", "composicion", "config", "fastapi", "sqlite3")),
    ("infraestructura", ("aplicacion", "api", "composicion", "config", "fastapi")),
    ("api", ("infraestructura", "sqlite3"))])
def test_las_dependencias_apuntan_hacia_dentro(capa, prohibidas):
    for archivo in (APP / capa).rglob("*.py"):
        for nodo in ast.walk(ast.parse(archivo.read_text("utf-8"))):
            nombres = [a.name for a in nodo.names] if isinstance(nodo, ast.Import) else [nodo.module or ""] if isinstance(nodo, ast.ImportFrom) else []
            assert not {n.split(".")[0] for n in nombres} & set(prohibidas), f"{archivo}: {nombres}"


# --- D3: el programador agrega un tipo sin tocar el código ---

@pytest.fixture
def tipos(config, tmp_path):
    return shutil.copytree(config.tipos, tmp_path / "tipos", copy_function=shutil.copyfile)


def test_d3_un_tipo_nuevo_se_reconoce(tipos):
    shutil.copytree(tipos / "suricata", tipos / "firewall")
    assert list(leer_catalogo(tipos)) == ["firewall", "suricata"]


@pytest.mark.parametrize("antes, despues, mensaje", [
    ("tipo: total", "tipo: tarta", "tipo debe ser"), ("campo: ip_origen", "campo: no_existe", "no lo guarda lector.yaml"),
    ("limite: 5", "limite: 99", "entre 1 y 20"), ("ayuda: Todo", "ayuda: 3 #", "ayuda debe ser"), ("alert: Alertas de seguridad", "alert: 3", "valor: texto"), ("nombre: Eventos de seguridad de la red", "", "falta nombre"), ("nombre: Eventos", "nombre: " + "x" * 40, "40 letras"), ("paneles:", "paneles: [", "mal escrito")])
def test_d3_los_errores_se_explican(tipos, antes, despues, mensaje):
    f = tipos / "suricata" / "dashboard.yaml"
    f.write_text(f.read_text("utf-8").replace(antes, despues, 1), "utf-8")
    with pytest.raises(DefinicionInvalida, match=mensaje):
        leer_catalogo(tipos)


@pytest.mark.parametrize("lector, mensaje", [
    ("requeridos: [x]", "falta fecha"), ("fecha: f\npatrones: ['(']", "mal escritos"), ("fecha: f\npatrones: ['.*']", "debe capturar f"),
    ("fecha: f\nreglas: [{poner: {a: b}}]", "usa patrones"),
    ("fecha: f\notra: 1", "no se reconoce"), ("fecha: f\nextraer: {fecha: a}", "no es un nombre"), ("fecha: f\nextraer: {'a\"b': a}", "no es un nombre"),
    ("fecha: f\nextraer: {a: b}\nnumeros: [c]", "no se guardan"), ("fecha: f\nextraer: {_a: b}", "ningún campo"),
    ("fecha: f\nextraer: {a: b}\nidentidad: c", "identidad debe ser")])
def test_d3_los_errores_del_lector_se_explican(tipos, lector, mensaje):
    (tipos / "suricata" / "lector.yaml").write_text(lector, "utf-8")
    with pytest.raises(DefinicionInvalida, match=mensaje):
        leer_catalogo(tipos)


# --- Eventos ---

ENTREGA = Entrega("t", 1, Mes(2026, 11))
LECTOR = Lector("f", extraer={"ip": ("ip",), "bytes": ("b",)}, numeros=frozenset({"bytes"}))


@pytest.fixture
def almacen(tmp_path):
    return EventosDuckDB(tmp_path / "con espacio y 'comilla'", ZONA)


def guardar(almacen, tmp_path, id, *eventos, lector=LECTOR):
    origen = tmp_path / id
    origen.write_text("".join(json.dumps({"fecha": microsegundos(dt.datetime(*f, tzinfo=ZONA)), **e}) + "\n" for f, e in eventos))
    s = Subida(id, ENTREGA, Estado.PROCESANDO, None)
    assert almacen.guardar(s, lector, origen) == sum(f[:2] == (2026, 11) for f, _ in eventos)
    return s


def medir(almacen, subidas, *paneles, desde=1, hasta=31):
    return almacen.medir("t", 1, Periodo.crear(Mes(2026, 11), desde, hasta), subidas, [Panel(p.pop("tipo"), "x", **p) for p in paneles])


def test_los_dias_empiezan_y_acaban_en_la_zona_del_portal(almacen, tmp_path):
    s = guardar(almacen, tmp_path, "a", ((2026, 10, 31, 23, 59, 59), {}), ((2026, 11, 1), {}), ((2026, 11, 1, 23, 59, 59, 999999), {}),
                ((2026, 11, 2), {}), ((2026, 11, 30, 23, 59, 59), {}), ((2026, 12, 1), {}))
    total, dias = medir(almacen, [s], {"tipo": TipoPanel.TOTAL}, {"tipo": TipoPanel.POR_DIA})
    assert total.total == 4 and dict(dias.desglose) == {"1": 2, "2": 1, "30": 1}
    assert medir(almacen, [s], {"tipo": TipoPanel.TOTAL}, desde=2, hasta=2)[0].total == 1


def test_filtros_y_mas_frecuentes(almacen, tmp_path):
    dia = (2026, 11, 3)
    a = guardar(almacen, tmp_path, "a", *[(dia, {"ip": "1", "bytes": 5})] * 2, (dia, {"ip": "' OR 1=1 --"}), (dia, {"bytes": "no es un número"}))
    b = guardar(almacen, tmp_path, "b", (dia, {"ip": "2"}))
    top, inyeccion, numero = medir(almacen, [a, b], {"tipo": TipoPanel.TOP, "campo": "ip", "limite": 2},
                                   {"tipo": TipoPanel.TOTAL, "filtro": {"ip": "' OR 1=1 --"}}, {"tipo": TipoPanel.TOTAL, "filtro": {"bytes": 5}})
    assert top.desglose == (("1", 2), ("' OR 1=1 --", 1)) and inyeccion.total == 1 and numero.total == 2


def test_un_campo_nuevo_no_rompe_las_entregas_anteriores(almacen, tmp_path):
    vieja = guardar(almacen, tmp_path, "a", ((2026, 11, 3), {"ip": "1"}))
    nueva = guardar(almacen, tmp_path, "b", ((2026, 11, 3), {"ip": "1", "pais": "CU"}), lector=Lector("f", extraer={"ip": ("ip",), "pais": ("p",)}))
    panel = {"tipo": TipoPanel.TOP, "campo": "pais"}
    assert medir(almacen, [vieja], dict(panel))[0].desglose == ()
    assert medir(almacen, [vieja, nueva], dict(panel))[0].desglose == (("CU", 1),)


def test_agregar_a_una_entrega_leida_con_otros_campos(almacen, tmp_path):
    dia = (2026, 11, 3)
    vieja = guardar(almacen, tmp_path, "a", (dia, {"ip": "1"}), (dia, {"ip": "1"}), (dia, {}), lector=Lector("f", extraer={"ip": ("ip",), "antiguo": ("x",)}))
    nueva = guardar(almacen, tmp_path, "b", (dia, {"ip": "1", "bytes": 5}), *[(dia, {"bytes": 7})] * 3)
    assert almacen.agregar(nueva, vieja) == 5
    ips, tamanos = medir(almacen, [nueva], {"tipo": TipoPanel.TOP, "campo": "ip"}, {"tipo": TipoPanel.TOP, "campo": "bytes"})
    assert ips.desglose == (("1", 2),) and tamanos.desglose == (("7", 2),)
    assert medir(almacen, [vieja], {"tipo": TipoPanel.TOTAL})[0].total == 3


# --- Base de datos ---

def test_una_base_de_la_version_anterior_se_actualiza_con_sus_datos(tmp_path):
    ruta = tmp_path / "portal.sqlite3"
    with sqlite3.connect(ruta) as con:
        con.executescript((Path(__file__).parent / "esquema-2.1.sql").read_text("utf-8"))
        con.execute("INSERT INTO instituciones VALUES (1, 'Sur', '2026-09-01T00:00:00-04:00')")
        con.execute("INSERT INTO subidas VALUES ('a', 't', 1, '2026-11', 'listo', 7, '', NULL, '2026-12-01T00:00:00-05:00')")
        con.execute("INSERT INTO usuarios VALUES (5, 'ana', 'x', NULL, 0)")
        con.execute("INSERT INTO usuarios VALUES (6, 'eva', 'x', NULL, 0)")
        con.execute("INSERT INTO avisos VALUES (9, 'entregado', 't', 1, '2026-11', '7', '2026-12-01T00:00:00-05:00')")
        con.execute("INSERT INTO leidos VALUES (5, 9)")
    base = BaseSQLite(ruta)
    base.preparar()
    base.preparar()  # en cada arranque
    revision = Revision(3, (1, 2), (4,), ("x",), ("y",))
    with base.transaccion() as t:
        s = t.subidas.vigente(ENTREGA)
        assert (s.id, s.eventos, s.revision) == ("a", 7, None)
        # Los avisos conservan su número y sus lecturas, y ahora caben los que no son de una entrega
        for detalle in ("uno", "dos"):
            t.avisos.crear(ClaseAviso.COPIA_FALLIDA, None, dt.datetime(2026, 12, 2, tzinfo=ZONA), detalle)
        (fallo,) = t.avisos.visibles(t.usuarios.buscar("ana"))  # el entregado ya lo había leído
        entregado = t.avisos.visibles(t.usuarios.buscar("eva"))[1]
        assert (entregado.id, entregado.entrega, entregado.leido) == (9, ENTREGA, False)
        assert (fallo.entrega, fallo.detalle, fallo.leido) == (None, "dos", False)
        t.subidas.crear(Subida("b", ENTREGA, Estado.RECIBIENDO, None), dt.datetime(2026, 12, 2, tzinfo=ZONA))
        t.subidas.cambiar("b", Estado.POR_CONFIRMAR, mes=Mes(2026, 10), eventos=2, revision=revision)
    with base.transaccion() as t:
        s = t.subidas.buscar("b")
        assert (s.entrega.mes, s.eventos, s.revision) == (Mes(2026, 10), 2, revision)


# --- Informe ---

@pytest.mark.parametrize("ahora, antes, texto", [(6000, 5000, "+1\u202f000 (+20,0 %)"), (3, 4, "−1 (−25,0 %)"), (5, 0, "+5"), (0, 0, "Sin cambios")])
def test_diferencia_con_el_mes_anterior(ahora, antes, texto):
    assert variacion(ahora, antes) == texto


def test_ejes_redondos():
    assert [tope(n) for n in (0, 1, 7, 41, 100, 1234)] == [1, 1, 10, 50, 100, 2000]


@pytest.fixture
def informe(config, reloj):
    tablero = Tablero("suricata", "Eventos de la red", 1, (
        PanelCalculado(TipoPanel.TOTAL, "Eventos", "marca", valor=12345, anterior=10000, mes_anterior="octubre"),
        PanelCalculado(TipoPanel.POR_DIA, "Eventos por día", "marca", filas=tuple((d, d) for d in range(1, 31)),
                       mes_anterior="octubre", filas_anteriores=(77,) * 29 + (None,)),
        PanelCalculado(TipoPanel.TOP, "Firmas", "alerta", filas=(("<script>x</script>", 3),), mes_anterior="octubre",
                       filas_anteriores=(0,))))
    return InformesPDF(config.informes, reloj), ("Empresa Sur", Periodo.crear(Mes(2026, 11)), [tablero])


def test_el_informe_contiene_las_cifras_y_escapa_los_logs(informe):
    pdf, datos = informe
    html = pdf.html(*datos, None)
    assert "12\u202f345" in html and "+2\u202f345 (+23,4 %) respecto a octubre" in html and "Noviembre de 2026" in html
    assert "<h2>Eventos de la red</h2>" in html  # el nombre configurado, sin añadidos
    assert "el mismo día de octubre" in html and '<td class="diferencia">+3</td>' in html
    assert "<script>" not in html and "Entregas</h2>" not in html
    assert "Sin entregar" in pdf.html(*datos, [("Empresa Sur", [("Suricata", False)])])


def test_a6_c5_el_pdf_se_genera(informe):
    pytest.importorskip("weasyprint")
    pdf, datos = informe
    assert pdf.generar(*datos, None).startswith(b"%PDF")
