"""El portal visto desde el bot de Telegram: quién es cada chat, qué puede hacer y qué avisos le llegan."""
import datetime as dt
import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from app.composicion import componer
from app.dominio.copias import Motivo
from app.dominio.errores import ChatPerdido, DatosNoValidos, EnvioRechazado, BotNoDisponible
from app.dominio.modelos import ClaseAviso
from app.dominio.periodo import Mes
from app.dominio.telegram import Cuenta, Mensaje, Novedad, leer_alias
from app.infraestructura.copias import MARCA, CopiasEnDisco
from app.infraestructura.bot import BotHTTP
from app.main import crear_app
from conftest import ClavesRapidas, Navegador, suricata
from test_acceso import CUERPOS, DEL_BOT, RUTAS
from test_usuarios import alta, lista

SECRETO = "s" * 40


class MensajeroEspia:
    def __init__(self):
        self.recibidos, self.falla, self.intentos = [], None, 0
        self.sin_consulta, self.numeros, self.informes = False, {}, []

    def consultar(self, alias):
        """cuenta_N tiene el número N; nadie_N no existe; a los demás se les da uno."""
        if self.sin_consulta:
            raise BotNoDisponible("caída")
        clase, _, n = alias.partition("_")
        if clase == "nadie":
            return None
        return Cuenta(alias, int(n) if clase == "cuenta" else self.numeros.setdefault(alias, 1000 + len(self.numeros)), "Ana Pérez")

    def enviar(self, mensaje):
        self.intentos += 1
        if self.falla:
            raise self.falla
        self.recibidos.append(mensaje)

    def enviar_informe(self, envio):
        self.intentos += 1
        if self.falla:
            raise self.falla
        self.informes.append(envio)

    def textos(self):
        """Lo recibido desde la última vez: (chat, clase, mes, instituciones)."""
        leidos = [(m.chat, str(n.clase), str(n.mes), n.instituciones) for m in self.recibidos for n in m.novedades]
        self.recibidos.clear()
        return leidos


@pytest.fixture
def mensajero():
    return MensajeroEspia()


@pytest.fixture
def portal(config, reloj, generador, mensajero):
    con_telegram = replace(config, bot_secreto=SECRETO, telegram_bot="portal_bot")
    return componer(con_telegram, reloj=reloj, generador=generador, claves=ClavesRapidas(), mensajero=mensajero)


class Chat(TestClient):
    """Lo que el bot pide en nombre de quien escribe."""

    def __init__(self, app, numero, secreto=SECRETO, alias=""):
        super().__init__(app, headers={b"Authorization": f"Bearer {secreto}".encode(), b"X-Cuenta": str(numero).encode(), b"X-Alias": alias.encode()})

    def estado(self):
        return self.get("/api/bot/estado")

    def informe(self, **params):
        return self.get("/api/bot/informe", params={"mes": "2026-11"} | params)


@pytest.fixture
def asociar(admin, portal):
    """El administrador asocia una cuenta de Telegram a quien tiene esa sesión."""
    def asociar(navegador, alias):
        u = portal.acceso.identificar(navegador.cookies["portal_sesion"])
        return admin.put("/api/telegram" if u.es_admin else f"/api/usuarios/{u.id}/telegram", json={"telegram": alias})
    return asociar


@pytest.fixture
def enlazar(app, asociar):
    """Asocia la cuenta con ese número y escribe por primera vez al bot."""
    def enlazar(navegador, numero):
        assert asociar(navegador, f"cuenta_{numero}").status_code == 204
        chat = Chat(app, numero)
        assert chat.estado().status_code == 200
        return chat
    return enlazar


# --- Asociar ---

def telegram_de(admin, institucion, usuario):
    return lista(admin, institucion)[usuario]["telegram"]


def test_el_administrador_asocia_la_cuenta_al_crear_el_usuario(app, admin, sur, mensajero):
    assert admin.get("/api/estado").json()["telegram"] == {"bot": "portal_bot"}
    ruta = f"/api/instituciones/{sur[0]}/usuarios"
    assert admin.post(ruta, json={"usuario": "ana", "telegram": "ana pérez"}).status_code == 400
    r = admin.post(ruta, json={"usuario": "ana", "telegram": "@nadie_1"})
    assert r.status_code == 400 and "@nadie_1 no existe" in r.json()["detail"]
    assert admin.post("/api/instituciones", json={"nombre": "Otra", "usuario": "otra", "telegram": "@nadie_1"}).status_code == 400
    assert list(lista(admin, sur[0])) == ["sur"] and len(admin.get("/api/estado").json()["instituciones"]) == 1
    assert admin.post(ruta, json={"usuario": "ana", "telegram": "https://t.me/cuenta_7"}).status_code == 201
    assert telegram_de(admin, sur[0], "ana") == {"alias": "cuenta_7", "nombre": "Ana Pérez", "comprobado": True, "activo": False}
    assert Chat(app, 7).estado().json()["usuario"] == "ana"  # sin códigos, y aunque no haya estrenado su contraseña
    assert telegram_de(admin, sur[0], "ana")["activo"] is True
    r = admin.post(ruta, json={"usuario": "luis", "telegram": "@CUENTA_7"})
    assert r.status_code == 409 and list(lista(admin, sur[0])) == ["ana", "sur"]  # la misma persona no puede ser dos


def test_telegram_es_opcional_al_crear_un_usuario(admin, sur):
    assert admin.post(f"/api/instituciones/{sur[0]}/usuarios", json={"usuario": "ana"}).status_code == 201
    assert admin.post(f"/api/instituciones/{sur[0]}/usuarios", json={"usuario": "luis", "telegram": " "}).status_code == 201
    r = admin.post("/api/instituciones", json={"nombre": "Otra", "usuario": "otra"})
    assert r.status_code == 201
    assert [telegram_de(admin, *x) for x in ((sur[0], "ana"), (sur[0], "luis"), (r.json()["id"], "otra"))] == [None] * 3


@pytest.mark.parametrize("texto, alias", [("ana_perez", "ana_perez"), (" @Ana1 ", "Ana1"), ("t.me/ana_p", "ana_p"), ("", None), ("@ana", None), ("ana pérez", None),
                                          ("@1ana2", None), ("https://otro.com/ana_p", None), ("+5355555555", None)])
def test_como_se_escribe_el_alias(texto, alias):
    if alias:
        assert leer_alias(texto) == alias
    else:
        with pytest.raises(DatosNoValidos):
            leer_alias(texto)


def test_a_un_desconocido_no_se_le_reconoce(app, sur, enlazar):
    enlazar(sur[1], 7)
    assert Chat(app, 8, alias="cuenta_7").estado().status_code == 401  # heredó el alias, pero no es la misma persona
    assert Chat(app, 7, alias="otro_alias").estado().status_code == 200  # cambió de alias y sigue siendo quien era


def test_sin_poder_comprobar_se_reconoce_la_primera_vez_que_escribe(app, admin, sur, asociar, mensajero):
    mensajero.sin_consulta = True
    assert asociar(sur[1], "@cuenta_7").status_code == 204
    assert telegram_de(admin, sur[0], "sur") == {"alias": "cuenta_7", "nombre": "", "comprobado": False, "activo": False}
    assert Chat(app, 9, alias="").estado().status_code == Chat(app, 9, alias="cuenta_70").estado().status_code == 401
    assert Chat(app, 7, alias="Cuenta_7").estado().status_code == 200
    assert Chat(app, 8, alias="cuenta_7").estado().status_code == 401
    assert telegram_de(admin, sur[0], "sur")["comprobado"] is True


def test_cambiar_la_cuenta_corta_la_anterior(app, admin, sur, asociar, enlazar):
    viejo = enlazar(sur[1], 7)
    assert asociar(sur[1], "@cuenta_7").status_code == 204 and telegram_de(admin, sur[0], "sur")["activo"]  # la misma: sigue hablando con el bot
    nuevo = enlazar(sur[1], 8)
    assert viejo.estado().status_code == 401 and nuevo.estado().status_code == 200
    assert asociar(sur[1], "").status_code == 204
    assert nuevo.estado().status_code == 401 and telegram_de(admin, sur[0], "sur") is None


def test_quitar_al_usuario_corta_solo_su_chat(app, admin, sur, enlazar):
    ana = alta(app, admin, sur[0], "ana")
    de_ana, de_sur = enlazar(ana, 1), enlazar(sur[1], 2)
    assert admin.delete(f"/api/usuarios/{lista(admin, sur[0])['ana']['id']}").status_code == 204
    assert de_ana.estado().status_code == 401 and de_sur.estado().status_code == 200


def test_cada_administrador_solo_cambia_el_suyo(app, admin, sur, portal, enlazar):
    enlazar(admin, 7)
    assert admin.get("/api/telegram").json()["alias"] == "cuenta_7"
    otro = Navegador(app).estrenar("jefa", portal.acceso.crear_admin("jefa"))
    yo = portal.acceso.identificar(admin.cookies["portal_sesion"]).id
    assert otro.put(f"/api/usuarios/{yo}/telegram", json={"telegram": "@cuenta_8"}).status_code == 404
    assert otro.get("/api/telegram").json() is None
    assert sur[1].get("/api/telegram").status_code == sur[1].put("/api/telegram", json={"telegram": "@cuenta_8"}).status_code == 403


# --- Permisos ---

@pytest.mark.parametrize("metodo, ruta", DEL_BOT)
def test_el_bot_necesita_su_secreto_y_una_cuenta_asociada(app, admin, enlazar, metodo, ruta):
    enlazar(admin, 7)
    for secreto in ("", "otro", "ñandú"):
        assert Chat(app, 7, secreto).request(metodo, ruta).status_code == 403
    assert admin.request(metodo, ruta).status_code == 403  # la sesión del navegador no vale aquí
    assert Chat(app, 99).request(metodo, ruta).status_code == 401


@pytest.mark.parametrize("metodo, ruta", RUTAS)
def test_el_secreto_no_abre_el_resto_del_portal(app, admin, enlazar, metodo, ruta):
    chat = enlazar(admin, 7)
    assert chat.request(metodo, ruta, json=CUERPOS.get(ruta), headers={"X-Portal": "1"}).status_code == 401


def test_cada_chat_se_queda_en_su_institucion(admin, sur, norte, enlazar):
    de_sur, de_admin = enlazar(sur[1], 1), enlazar(admin, 2)
    assert "Norte" not in de_sur.get("/api/bot/estado").text
    norte[1].subir(suricata(3))
    assert de_sur.informe(institucion=norte[0]).status_code == 403
    assert de_sur.informe().status_code == 404  # lo suyo, y no tiene datos: no el conjunto
    assert len(de_admin.get("/api/bot/estado").json()["instituciones"]) == 2


def test_apagado_no_existe(config, reloj):
    apagado = componer(config, reloj=reloj, claves=ClavesRapidas())
    app = crear_app(apagado)
    admin = Navegador(app).estrenar("admin", apagado.acceso.crear_admin("admin"))
    assert admin.get("/api/estado").json()["telegram"] is None
    assert {admin.request(m, r.replace("/x/", "/1/"), json={"telegram": "@cuenta_7"}).status_code for m, r in RUTAS if "telegram" in r} == {404}
    assert admin.post("/api/instituciones", json={"nombre": "Sur", "usuario": "sur"}).status_code == 201  # no se pide
    for secreto in ("", "corto", SECRETO):
        assert Chat(app, 7, secreto).get("/api/bot/estado").status_code == 404


# --- Informes ---

def test_descarga_los_informes_de_los_meses_con_datos(admin, sur, norte, generador, enlazar):
    for mes in ("2026-11", "2026-10"):
        assert admin.subir(suricata(3, mes=mes), institucion=sur[0])["estado"] == "listo"
    de_sur, de_admin = enlazar(sur[1], 1), enlazar(admin, 2)
    meses = {i["nombre"]: i["con_datos"] for i in de_admin.get("/api/bot/estado").json()["instituciones"]}
    assert meses == {"Empresa Norte": [], "Empresa Sur": ["2026-11", "2026-10"]}
    r = de_sur.informe(mes="2026-10")
    assert r.content == b"%PDF-prueba" and "informe-empresa-sur-2026-10.pdf" in r.headers["content-disposition"]
    assert generador.recibido[0] == "Empresa Sur" and generador.recibido[3] is None  # sin las entregas de los demás
    assert de_admin.informe().status_code == 200 and generador.recibido[0] == "Todas las instituciones"
    assert de_admin.informe(mes="2026-09").status_code == 404


def test_por_el_chat_no_entra_ningun_log(app, admin, enlazar):
    chat = enlazar(admin, 7)
    for ruta, codigos in (("/api/bot/subidas", (404, 405)), ("/api/subidas", (401,))):
        assert chat.post(ruta, params={"tipo": "suricata"}, content=suricata(3), headers={"X-Portal": "1"}).status_code in codigos


def test_solo_avisos_cierra_los_informes_y_deja_lo_demas(app, admin, sur, norte, enlazar, portal, mensajero):
    """TELEGRAM_INFORMES=no."""
    norte[1].subir(suricata(3))
    portal.vinculos.informes = False
    chat, de_norte = enlazar(sur[1], 7), enlazar(norte[1], 8)
    assert chat.get("/api/bot/estado").json()["informes"] is False
    r = de_norte.informe()
    assert r.status_code == 403 and "desde el portal" in r.json()["detail"]
    assert norte[1].get("/api/informe", params={"mes": "2026-11"}).status_code == 200  # desde el portal, como siempre
    portal.plazos.revisar()
    portal.envios.enviar_pendientes()
    assert (7, "recordatorio", "2026-11", ("Empresa Sur",)) in mensajero.textos()


@pytest.mark.parametrize("valor, resultado", [(None, "True"), ("si", "True"), ("no", "False"), ("", None), ("No", None), ("sí", None), ("false", None)])
def test_un_valor_dudoso_detiene_el_arranque(valor, resultado):
    entorno = {k: v for k, v in os.environ.items() if k != "TELEGRAM_INFORMES"} | ({} if valor is None else {"TELEGRAM_INFORMES": valor})
    r = subprocess.run([sys.executable, "-c", "from app.config import cargar; print(cargar().telegram_informes)"], env=entorno, capture_output=True, text=True)
    if resultado:
        assert r.stdout.strip() == resultado
    else:
        assert r.returncode and r.stderr.startswith("[error] TELEGRAM_INFORMES debe ser «si» o «no»") and "Traceback" not in r.stderr


# --- Usuarios de la institución: lo que necesita el bot ---

def test_diez_personas_de_una_institucion_cada_una_con_su_chat(app, admin, sur, norte, enlazar, portal, mensajero):
    personas = [alta(app, admin, sur[0], f"sur-{n}") for n in range(9)] + [sur[1]]
    chats = [enlazar(p, n) for n, p in enumerate(personas, 1)]
    enlazar(norte[1], 50)
    assert {c.get("/api/bot/estado").json()["usuario"] for c in chats} == {f"sur-{n}" for n in range(9)} | {"sur"}
    personas[0].subir(suricata(3))
    portal.envios.enviar_pendientes()
    # Lo saben los demás de su institución, no quien lo hizo ni las otras
    assert sorted(mensajero.textos()) == [(n, "entregado", "2026-11", ("Empresa Sur",)) for n in range(2, 11)]


# --- Avisos ---

def test_cada_uno_recibe_lo_que_ve_en_su_campana(admin, sur, norte, portal, mensajero, enlazar):
    enlazar(admin, 1), enlazar(sur[1], 2)
    portal.plazos.revisar()
    portal.envios.enviar_pendientes()
    assert mensajero.textos() == [(2, "recordatorio", "2026-11", ("Empresa Sur",))]  # el administrador no lo ve
    admin.put("/api/plazo", json={"dia": 2})
    portal.envios.enviar_pendientes()
    portal.envios.enviar_pendientes()
    assert mensajero.textos() == [(1, "vencido", "2026-11", ("Empresa Norte", "Empresa Sur")), (2, "vencido", "2026-11", ("Empresa Sur",))]
    norte[1].subir(b"no es un log\n" * 30)
    norte[1].subir(suricata(3))
    portal.envios.enviar_pendientes()
    assert mensajero.textos() == [(1, "entregado", "2026-11", ("Empresa Norte",)), (1, "rechazado", "2026-11", ("Empresa Norte",))]


def test_al_empezar_no_llegan_los_avisos_antiguos(admin, norte, portal, mensajero, enlazar):
    norte[1].subir(suricata(3))
    enlazar(admin, 1)
    portal.envios.enviar_pendientes()
    assert mensajero.textos() == []


def test_sin_bot_los_avisos_esperan_y_no_se_repiten(admin, norte, portal, mensajero, enlazar):
    enlazar(admin, 1)
    norte[1].subir(suricata(3))
    mensajero.falla = BotNoDisponible("caída")
    assert portal.envios.enviar_pendientes() is False and portal.envios.enviar_pendientes() is False
    with portal.base.transaccion() as t:
        lote, _ = t.envios.pendiente(t.vinculos.activos()[0].usuario)
    mensajero.falla = None
    assert portal.envios.enviar_pendientes() and portal.envios.enviar_pendientes()
    assert [m.lote for m in mensajero.recibidos] == [lote]  # el mismo: así el bot reconoce una repetición


def test_lo_que_deja_de_ser_cierto_no_se_envia(admin, sur, norte, portal, mensajero, enlazar):
    enlazar(admin, 1)
    admin.put("/api/plazo", json={"dia": 2})
    mensajero.falla = BotNoDisponible("caída")
    portal.envios.enviar_pendientes()
    s = admin.subir(suricata(3), institucion=sur[0])  # entrega mientras el bot está caída
    assert s["estado"] == "listo"
    mensajero.falla = None
    portal.envios.enviar_pendientes()
    assert mensajero.textos() == [(1, "vencido", "2026-11", ("Empresa Norte",))]
    admin.put("/api/plazo", json={"dia": 10})
    admin.put("/api/plazo", json={"dia": 2})
    admin.post("/api/avisos/leidos", json={})  # ya lo vio en el portal
    portal.envios.enviar_pendientes()
    assert mensajero.textos() == []


def test_bloquear_el_bot_detiene_los_avisos_hasta_que_vuelva_a_escribir(admin, norte, portal, mensajero, enlazar):
    chat = enlazar(admin, 1)
    norte[1].subir(suricata(3))
    mensajero.falla = ChatPerdido()
    assert portal.envios.enviar_pendientes() and portal.envios.enviar_pendientes() and mensajero.intentos == 1
    assert admin.get("/api/telegram").json()["activo"] is False
    mensajero.falla = None
    assert chat.estado().status_code == 200  # sigue asociado
    norte[1].subir(suricata(4), accion="agregar")
    portal.envios.enviar_pendientes()
    assert mensajero.textos() == [(1, "entregado", "2026-11", ("Empresa Norte",))]


def test_un_lote_que_no_se_entiende_no_atasca_los_demas(admin, norte, portal, mensajero, enlazar):
    enlazar(admin, 1)
    norte[1].subir(suricata(3))
    mensajero.falla = EnvioRechazado("x")
    assert portal.envios.enviar_pendientes() and portal.envios.enviar_pendientes() and mensajero.intentos == 1


def test_el_ultimo_dia_avisa_a_quien_no_ha_entregado(admin, sur, norte, portal, mensajero, enlazar, reloj):
    """El día 5, si faltan los logs, a los de la institución les llega la alerta. Al día siguiente, el atraso."""
    enlazar(admin, 1), enlazar(sur[1], 2), enlazar(norte[1], 3)
    norte[1].subir(suricata(3))
    recibido = {}
    for dia in (4, 5, 6):
        reloj.ir_a(2026, 12, dia)
        for _ in range(3):  # cada hora
            portal.plazos.revisar()
            portal.envios.enviar_pendientes()
        recibido[dia] = [x for x in mensajero.textos() if x[1] != "entregado"]
    sur_ = ("2026-11", ("Empresa Sur",))
    assert recibido == {4: [(2, "recordatorio", *sur_)], 5: [(2, "ultimo_dia", *sur_)], 6: [(1, "vencido", *sur_), (2, "vencido", *sur_)]}


def test_la_peticion_al_bot():
    codigos, vistos, cuerpos = [200, 410, 422, 502], [], {}

    class Servidor(BaseHTTPRequestHandler):
        def do_POST(self):
            vistos.append((self.path, self.headers["Authorization"], json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(codigos[len(vistos) - 1])
            self.end_headers()
            self.wfile.write(json.dumps(cuerpos.get(len(vistos) - 1)).encode())

        def log_message(self, *_):
            pass
    servidor = HTTPServer(("127.0.0.1", 0), Servidor)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    bot = BotHTTP(f"http://127.0.0.1:{servidor.server_port}/", SECRETO)
    mensaje = Mensaje("l1", 7, [Novedad(ClaseAviso.VENCIDO, Mes(2026, 11), ("Empresa Sur",))], 5)
    bot.enviar(mensaje)
    assert vistos == [("/avisos", f"Bearer {SECRETO}", {"lote": "l1", "chat": 7, "plazo": 5, "avisos": [
        {"clase": "vencido", "mes": "2026-11", "instituciones": ["Empresa Sur"]}]})]
    for error in (ChatPerdido, EnvioRechazado, BotNoDisponible):
        with pytest.raises(error):
            bot.enviar(mensaje)
    codigos += [200, 404, 503, 200]
    cuerpos[4], cuerpos[7] = {"id": 7, "alias": "ana_p", "nombre": "Ana"}, {"otra": "cosa"}
    assert bot.consultar("ana_p") == Cuenta("ana_p", 7, "Ana") and vistos[-1][0] == "/usuario" and vistos[-1][2] == {"alias": "ana_p"}
    assert bot.consultar("ana_p") is None
    for _ in range(2):
        with pytest.raises(BotNoDisponible):
            bot.consultar("ana_p")
    servidor.shutdown()
    servidor.server_close()
    with pytest.raises(BotNoDisponible):
        bot.enviar(mensaje)


def test_una_base_anterior_se_actualiza_sola(tmp_path):
    from app.infraestructura.sqlite.base import BaseSQLite
    base = BaseSQLite(tmp_path / "p.sqlite3")
    base.preparar()
    with base._conexion() as con, con:
        for tabla in ("envios", "vinculos", "programados"):
            con.execute(f"DROP TABLE {tabla}")
    base.preparar()
    with base.transaccion() as t:
        assert t.vinculos.activos() == [] and t.programados.todos() == []


# --- Con las copias de seguridad ---

def test_al_restaurar_siguen_los_chats_pero_no_lo_que_estaba_en_camino(admin, sur, portal, config, reloj, mensajero, enlazar, tmp_path):
    enlazar(sur[1], 7)
    mensajero.falla = BotNoDisponible("parada")
    admin.subir(suricata(1), institucion=sur[0])
    assert portal.envios.enviar_pendientes() is False  # deja un lote en camino
    reloj.ahora += dt.timedelta(minutes=1)  # la del arranque ya se hizo
    hecha = portal.copias.copiar(Motivo.MANUAL)
    nueva = replace(portal.config, datos=tmp_path / "otro")
    CopiasEnDisco(nueva.datos, nueva.copias, espera=0).restaurar(hecha)
    otro = componer(nueva, reloj=reloj, claves=ClavesRapidas(), mensajero=MensajeroEspia())
    app = crear_app(otro)
    assert Chat(app, 7).get("/api/bot/estado").status_code == 200
    with otro.base.transaccion() as t:
        assert t.envios.pendiente(t.vinculos.activos()[0].usuario) == ("", [])


def test_que_fallen_las_copias_no_sale_por_telegram_ni_frena_lo_demas(admin, sur, portal, config, mensajero, enlazar):
    enlazar(admin, 7)
    (config.copias / MARCA).unlink()
    portal.copias.revisar()
    assert "copia_fallida" in {a["clase"] for a in admin.get("/api/estado").json()["avisos"]}
    sur[1].subir(suricata(1))
    portal.envios.enviar_pendientes()
    assert [t[1] for t in mensajero.textos()] == ["entregado"]
