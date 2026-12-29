import datetime as dt
import json

import pytest

from app.dominio.errores import AccesoDenegado, ArchivoRechazado, DatosNoValidos
from app.dominio.lectura import Lector
from app.dominio.modelos import Institucion, Usuario
from app.dominio.periodo import Mes, Periodo
from app.dominio.plazos import Calendario, exigir_mes_admitido
from conftest import ZONA, leer_lineas

NOVIEMBRE = Mes(2026, 11)


def test_meses():
    assert Mes(2026, 1).mover(-1) == Mes(2025, 12) and NOVIEMBRE.mover(2) == Mes(2027, 1)
    assert Mes(2028, 2).dias == 29 and str(Mes(2026, 3)) == "2026-03"
    for malo in ("2026-13", "26-01", "2026-1", "", "2026-11\n"):
        with pytest.raises(DatosNoValidos):
            Mes.leer(malo)


def test_periodos():
    p = Periodo.crear(NOVIEMBRE)
    assert p.completo and p.hasta == 30 and str(p) == "Noviembre de 2026"
    assert str(Periodo.crear(NOVIEMBRE, 2, 9)) == "Del 2 al 9 de noviembre de 2026"
    inicio, fin = p.limites(ZONA)
    assert (inicio.date().isoformat(), inicio.hour) == ("2026-11-01", 0)
    assert (fin.date().isoformat(), fin.hour) == ("2026-12-01", 0)
    with pytest.raises(DatosNoValidos):
        Periodo.crear(NOVIEMBRE, 9, 2)


def test_ambito():
    admin, cliente = Usuario(1, "a", "", None, False), Usuario(2, "c", "", 3, False)
    assert (admin.ambito(None), admin.ambito(5), cliente.ambito(None), cliente.ambito(3)) == (None, 5, 3, 3)
    for ajena in (9, 0):
        with pytest.raises(AccesoDenegado):
            cliente.ambito(ajena)


def linea(fecha="2026-11-03T10:00:00.123456+0000", **mas):
    return json.dumps({"timestamp": fecha, "event_type": "flow", **mas}).encode()


def comprobar(*lineas):
    c, _ = leer_lineas(Lector("timestamp", ("clase",), extraer={"clase": ("event_type",)}), *lineas)
    c.exigir_formato("Suricata")
    return c


def test_acepta_y_descarta_alguna_linea_mala():
    assert comprobar(*[linea()] * 200, b"", b"cortad").buenas == 200


@pytest.mark.parametrize("lineas, motivo", [
    ([b"hola", b"[1]", b"3"], "formato"), ([linea()] * 50 + [b"mala"], "formato"), ([], "formato"),
    ([linea("2026-11-03T10:00:00")], "formato"),  # sin zona horaria
    ([b'{"timestamp": "2026-11-03T10:00:00Z"}'], "formato")])
def test_rechaza(lineas, motivo):
    with pytest.raises(ArchivoRechazado, match=motivo):
        comprobar(*lineas)


def test_el_mes_se_decide_en_la_zona_del_portal():
    assert comprobar(linea("2026-11-01T02:00:00Z")).mes == Mes(2026, 10)  # todavía 31 de octubre en La Habana


def test_el_mes_es_el_que_tiene_mas_eventos():
    octubre, noviembre = linea("2026-10-03T10:00:00Z"), linea()
    c = comprobar(octubre, octubre, noviembre)
    assert (c.mes, c.del_mes, c.buenas) == (Mes(2026, 10), 2, 3)
    assert comprobar(octubre, noviembre).mes == NOVIEMBRE  # si empatan, el más reciente


def calendario(*entregados, inicio=Mes(2026, 9)):
    return Calendario(inicio, NOVIEMBRE, Mes(2025, 12), frozenset(Mes(2026, m) for m in entregados))


@pytest.mark.parametrize("entregados, mes, es_admin, motivo", [
    ((9, 10), NOVIEMBRE, False, None), ((9, 10, 11), NOVIEMBRE, False, None),
    ((9, 10), Mes(2026, 12), False, "Te corresponde entregar noviembre"), ((9, 10), Mes(2026, 10), False, "pide ayuda"),
    ((9,), NOVIEMBRE, False, "Te corresponde entregar octubre de 2026. Los meses se entregan en orden"),
    ((9, 11), Mes(2026, 10), False, None),  # un hueco de antes se puede cubrir
    ((9,), NOVIEMBRE, True, "Antes hay que entregar octubre"), ((9,), Mes(2026, 10), True, None), ((9, 10), Mes(2026, 9), True, None),
    ((9, 10, 11), Mes(2026, 12), True, None), ((9,), Mes(2026, 8), True, None),
    ((9,), Mes(2026, 6), True, "Antes hay que entregar agosto"), ((), Mes(2026, 6), True, None),
    ((9,), Mes(2025, 11), True, "fuera del período"), ((9,), Mes(2027, 1), True, "fuera del período")])
def test_que_mes_puede_subir_cada_uno(entregados, mes, es_admin, motivo):
    if not motivo:
        return exigir_mes_admitido(mes, calendario(*entregados), es_admin)
    with pytest.raises(ArchivoRechazado, match=motivo):
        exigir_mes_admitido(mes, calendario(*entregados), es_admin)


def test_no_se_deben_los_meses_de_antes_del_alta_ni_los_que_ya_no_se_guardan():
    def inicio(alta, activado=None, entregados=()):
        return Calendario.crear(dt.date(2026, 12, 3), 12, Institucion(1, "Sur", alta), activado, entregados).inicio
    assert inicio(dt.datetime(2026, 9, 1)) == Mes(2026, 9)
    assert inicio(dt.datetime(2024, 1, 1)) == Mes(2025, 12)
    assert inicio(dt.datetime(2026, 9, 1), activado=NOVIEMBRE) == NOVIEMBRE
    assert inicio(dt.datetime(2026, 9, 1), entregados=[Mes(2026, 7)]) == Mes(2026, 7)  # se empezó antes
