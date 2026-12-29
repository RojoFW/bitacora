"""Informes que se envían solos: cuándo, a quién y qué pasa si no se puede."""
import base64
import datetime as dt
import json
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.composicion import componer
from app.dominio.errores import BotNoDisponible, ChatPerdido, DatosNoValidos, EnvioRechazado
from app.dominio.periodo import Mes
from app.dominio.programados import EnvioDeInforme, Programado, leer_correo
from app.infraestructura.bot import BotHTTP
from app.main import crear_app
from conftest import ClavesRapidas, Navegador, suricata
from test_telegram import SECRETO, MensajeroEspia, asociar, enlazar, mensajero  # noqa: F401
from test_usuarios import lista

RUTA = "/api/programados"


@pytest.fixture
def portal(config, reloj, generador, mensajero):  # noqa: F811
    con_todo = replace(config, bot_secreto=SECRETO, telegram_bot="portal_bot", correo_secreto=SECRETO)
    return componer(con_todo, reloj=reloj, generador=generador, claves=ClavesRapidas(), mensajero=mensajero)


@pytest.fixture
def ver(admin):
    return lambda: admin.get(RUTA).json()["programados"]


@pytest.fixture
def pasar(portal, admin, mensajero, reloj):  # noqa: F811
    """Lo que se envía ese día, revisando varias veces: (chat o correo, mes, título)."""
    def pasar(*fecha):
        reloj.ir_a(*fecha)
        for _ in range(3):
            portal.programados.enviar_pendientes()
        enviados = [(e.chat or e.correo, str(e.mes), e.titulo) for e in mensajero.informes]
        mensajero.informes.clear()
        admin.entrar("admin")  # con el paso de los días caducó su sesión
        return enviados
    return pasar


def numero(admin, institucion, usuario):
    return lista(admin, institucion)[usuario]["id"]


def test_cada_mes_sale_el_del_mes_anterior_una_sola_vez(admin, sur, reloj, pasar, ver):
    sur[1].subir(suricata(3))
    assert admin.post(RUTA, json={"dia": 6, "correo": "jefe@empresa.cu"}).status_code == 201
    assert ver()[0]["proximo"] == "2026-12-06"
    assert pasar(2026, 12, 5) == []
    assert pasar(2026, 12, 6) == [("jefe@empresa.cu", "2026-11", "Todas las instituciones")]
    assert pasar(2026, 12, 7) == [] and ver()[0]["proximo"] == "2027-01-06"
    reloj.ir_a(2027, 1, 2)
    sur[1].entrar("sur")
    sur[1].subir(suricata(3, mes="2026-12"))
    assert pasar(2027, 1, 9) == [("jefe@empresa.cu", "2026-12", "Todas las instituciones")]  # el 6 el servidor estaba apagado


@pytest.mark.parametrize("hoy, hora, dia, toca, proximo", [
    ((2026, 12, 3), 12, 3, True, "2026-12-03"), ((2026, 12, 3), 7, 3, False, "2026-12-03"), ((2026, 12, 3), 12, 2, False, "2027-01-02"),
    ((2026, 12, 3), 12, 4, False, "2026-12-04"), ((2027, 1, 1), 8, 1, True, "2027-01-01")])
def test_cuando_empieza(hoy, hora, dia, toca, proximo):
    ahora = dt.datetime(*hoy, hora)
    p = Programado("x", dia, 1, None, None, Programado.inicio(ahora.date(), dia))
    assert (p.toca(ahora) is not None, p.proximo(ahora.date()).isoformat()) == (toca, proximo)


def test_por_telegram_un_cliente_solo_recibe_lo_suyo(admin, sur, norte, enlazar, pasar, ver):  # noqa: F811
    enlazar(sur[1], 7), enlazar(admin, 8)
    for x in (sur, norte):
        x[1].subir(suricata(3))
    de_sur = numero(admin, sur[0], "sur")
    assert admin.post(RUTA, json={"dia": 6, "usuario": de_sur, "institucion": norte[0]}).status_code == 403
    assert admin.post(RUTA, json={"dia": 6, "usuario": de_sur}).status_code == 201
    yo = next(p["id"] for p in admin.get(RUTA).json()["personas"] if p["usuario"] == "admin")
    assert admin.post(RUTA, json={"dia": 6, "usuario": yo, "institucion": norte[0]}).status_code == 201
    assert [p["institucion"] for p in ver()] == [sur[0], norte[0]]
    assert pasar(2026, 12, 6) == [(7, "2026-11", "Empresa Sur"), (8, "2026-11", "Empresa Norte")]
    assert admin.delete(f"/api/usuarios/{de_sur}").status_code == 204
    assert [p["institucion"] for p in ver()] == [norte[0]]  # se va con quien lo recibía


def test_sin_los_logs_espera_a_que_lleguen(admin, sur, pasar, ver):
    admin.post(RUTA, json={"dia": 6, "correo": "a@b.cu", "institucion": sur[0]})
    assert pasar(2026, 12, 6) == [] and "No hay datos de noviembre" in ver()[0]["fallo"]
    sur[1].entrar("sur")
    sur[1].subir(suricata(3))
    assert pasar(2026, 12, 9) == [("a@b.cu", "2026-11", "Empresa Sur")] and ver()[0]["fallo"] == ""


def test_si_el_bot_no_responde_se_reintenta_con_el_mismo_lote(admin, sur, portal, mensajero, pasar, ver):  # noqa: F811
    sur[1].subir(suricata(3))
    admin.post(RUTA, json={"dia": 6, "correo": "a@b.cu"})
    mensajero.falla = BotNoDisponible("caído")
    assert pasar(2026, 12, 6) == [] and "servidor de correo" in ver()[0]["fallo"]
    mensajero.falla = None
    portal.programados.enviar_pendientes()
    assert [e.lote for e in mensajero.informes] == [f"{ver()[0]['id']}-2026-11"]


def test_un_destino_rechazado_no_se_repite_ni_atasca_a_los_demas(admin, sur, mensajero, enlazar, pasar, ver):  # noqa: F811
    enlazar(sur[1], 7)
    sur[1].subir(suricata(3))
    admin.post(RUTA, json={"dia": 6, "correo": "a@b.cu"})
    admin.post(RUTA, json={"dia": 6, "usuario": numero(admin, sur[0], "sur")})
    mensajero.intentos, mensajero.falla = 0, EnvioRechazado("x")
    assert pasar(2026, 12, 6) == [] and mensajero.intentos == 2
    assert all("no admitió" in p["fallo"] for p in ver())


def test_si_bloquea_el_bot_espera_a_que_vuelva_a_escribir(admin, sur, mensajero, enlazar, pasar, ver):  # noqa: F811
    chat = enlazar(sur[1], 7)
    sur[1].subir(suricata(3))
    admin.post(RUTA, json={"dia": 6, "usuario": numero(admin, sur[0], "sur")})
    mensajero.falla = ChatPerdido()
    assert pasar(2026, 12, 6) == [] and "sin activar" in ver()[0]["fallo"]
    mensajero.falla = None
    assert pasar(2026, 12, 7) == []
    chat.estado()
    assert pasar(2026, 12, 7) == [(7, "2026-11", "Empresa Sur")]


def test_enviar_ahora_comprueba_el_destino_y_no_cuenta(admin, sur, mensajero, pasar, ver):  # noqa: F811
    admin.post(RUTA, json={"dia": 6, "correo": "a@b.cu"})
    ruta = f"{RUTA}/{ver()[0]['id']}/enviar"
    assert admin.post(ruta).status_code == 404  # todavía no hay datos
    sur[1].subir(suricata(3))
    assert admin.post(ruta).status_code == 204
    mensajero.falla = BotNoDisponible("caído")
    r = admin.post(ruta)
    assert r.status_code == 503 and "servidor de correo" in r.json()["detail"]
    mensajero.falla = None
    assert len(pasar(2026, 12, 6)) == 2  # el de prueba y el del mes


def test_cambiar_el_dia(admin, sur, pasar, ver):
    sur[1].subir(suricata(3))
    admin.post(RUTA, json={"dia": 6, "correo": "a@b.cu"})
    ruta = f"{RUTA}/{ver()[0]['id']}"
    assert [admin.put(ruta, json={"dia": d}).status_code for d in (0, 29, 10)] == [400, 400, 204]
    assert ver()[0]["proximo"] == "2026-12-10" and pasar(2026, 12, 6) == []
    assert len(pasar(2026, 12, 10)) == 1
    admin.put(ruta, json={"dia": 20})
    assert pasar(2026, 12, 20) == [] and ver()[0]["proximo"] == "2027-01-20"  # el de este mes ya salió


def test_cambiar_a_un_dia_que_ya_paso_empieza_el_mes_que_viene(admin, sur, pasar, ver):
    sur[1].subir(suricata(3))
    admin.post(RUTA, json={"dia": 20, "correo": "a@b.cu"})
    admin.put(f"{RUTA}/{ver()[0]['id']}", json={"dia": 1})  # hoy es 3
    assert ver()[0]["proximo"] == "2027-01-01" and pasar(2026, 12, 20) == []


def test_solo_el_administrador(admin, sur, ver):
    admin.post(RUTA, json={"dia": 6, "correo": "a@b.cu"})
    id = ver()[0]["id"]
    for metodo, ruta in (("GET", RUTA), ("POST", RUTA), ("PUT", f"{RUTA}/{id}"), ("DELETE", f"{RUTA}/{id}"), ("POST", f"{RUTA}/{id}/enviar")):
        assert sur[1].request(metodo, ruta, json={"dia": 6, "correo": "a@b.cu"}).status_code == 403
    assert admin.delete(f"{RUTA}/{id}").status_code == 204 and ver() == []
    assert admin.delete(f"{RUTA}/{id}").status_code == 404


@pytest.mark.parametrize("datos, estado", [({"dia": 0}, 400), ({"dia": 29}, 400), ({"correo": "sin-arroba"}, 400), ({"correo": ""}, 400),
                                           ({"correo": "a@b.cu\nBcc: c@d.cu"}, 400), ({"institucion": 5}, 404), ({"usuario": 999}, 404)])
def test_datos_no_validos(admin, ver, datos, estado):
    assert admin.post(RUTA, json={"dia": 6, "correo": "a@b.cu"} | datos).status_code == estado and ver() == []


def test_a_quien_no_tiene_telegram_no_se_le_puede_programar(admin, sur, asociar):  # noqa: F811
    asociar(sur[1], "")
    assert admin.post(RUTA, json={"dia": 6, "usuario": numero(admin, sur[0], "sur")}).status_code == 404


@pytest.mark.parametrize("secretos, informes, medios", [
    ({}, True, None), ({"bot_secreto": SECRETO}, True, {"telegram": True, "correo": False}), ({"bot_secreto": SECRETO}, False, None),
    ({"correo_secreto": SECRETO}, True, {"telegram": False, "correo": True})])
def test_solo_se_ofrece_lo_configurado(config, reloj, secretos, informes, medios):
    p = componer(replace(config, telegram_informes=informes, **secretos), reloj=reloj, claves=ClavesRapidas(), mensajero=MensajeroEspia())
    admin = Navegador(crear_app(p)).estrenar("admin", p.acceso.crear_admin("admin"))
    estado = admin.get("/api/estado").json()
    assert estado["envio_de_informes"] == medios and (estado["telegram"] is not None) == ("bot_secreto" in secretos)
    r = admin.post(RUTA, json={"dia": 6, "correo": "a@b.cu"})
    assert r.status_code == (404 if not medios else 201 if medios["correo"] else 409)


@pytest.mark.parametrize("texto, vale", [(" ana.perez@empresa.cu ", True), ("a+b@sub.empresa.co.cu", True), ("a@b", False), ("a b@c.cu", False), ("a@b.cu, c@d.cu", False), ("<a@b.cu>", False), ("a" * 250 + "@b.cu", False)])
def test_como_se_escribe_un_correo(texto, vale):
    if vale:
        assert leer_correo(texto) == texto.strip()
    else:
        with pytest.raises(DatosNoValidos):
            leer_correo(texto)


def test_la_peticion_al_bot():
    vistos = []

    class Servidor(BaseHTTPRequestHandler):
        def do_POST(self):
            vistos.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_):
            pass
    servidor = HTTPServer(("127.0.0.1", 0), Servidor)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    BotHTTP(f"http://127.0.0.1:{servidor.server_port}", SECRETO).enviar_informe(EnvioDeInforme("l1", None, "a@b.cu", Mes(2026, 11), "Empresa Sur", "i.pdf", b"%PDF"))
    servidor.shutdown()
    servidor.server_close()
    assert vistos == [("/informe", {"lote": "l1", "chat": None, "correo": "a@b.cu", "mes": "2026-11", "titulo": "Empresa Sur", "archivo": "i.pdf", "pdf": base64.b64encode(b"%PDF").decode()})]
