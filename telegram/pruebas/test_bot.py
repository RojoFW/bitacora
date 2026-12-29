"""python -m unittest discover -s pruebas   Sin red: Telegram y el portal son servidores locales de mentira."""
import base64
import io
import json
import logging
import socket
import ssl
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from html import unescape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from bot import registro, telegram, textos  # noqa: E402
from bot.avisos import Reparto, crear_servidor  # noqa: E402
from bot import consulta as modulo_consulta  # noqa: E402
from bot.consulta import Consulta, SinConsulta  # noqa: E402
from bot.config import ConfigNoValida, ServidorDeCorreo, cargar  # noqa: E402
from bot.conversacion import Conversacion  # noqa: E402
from bot.correo import Correo, SinCorreo  # noqa: E402
from bot.memoria import Memoria  # noqa: E402
from bot.portal import ErrorDelPortal, Portal, Quien, SinPortal  # noqa: E402
from bot.telegram import Telegram  # noqa: E402
from telethon.errors import FloodWaitError, UsernameInvalidError, UsernameNotOccupiedError  # noqa: E402
from telethon.tl.types import PeerChannel, PeerUser, User  # noqa: E402
from telethon.tl.types.contacts import ResolvedPeer  # noqa: E402
from correo_falso import CorreoFalso  # noqa: E402
from telegram_falso import TOKEN, TelegramFalso, servir  # noqa: E402

ANA = Quien(7, "cuenta_7", "Ana")
SECRETO, PDF = "s" * 64, b"%PDF-" + bytes(range(256)) * 40
SURICATA = [{"id": "suricata", "nombre": "Suricata"}]


def estado(*nombres, admin=False, debe=("2026-11",), con_datos=("2026-10", "2026-09"), informes=True):
    return {"usuario": "u", "admin": admin, "hoy": "2026-12-03", "plazo": 5, "informes": informes, "tipos": SURICATA,
            "instituciones": [{"id": n, "nombre": x, "debe": {"suricata": list(debe)}, "con_datos": list(con_datos)} for n, x in enumerate(nombres, 1)]}


class PortalDoble:
    """Responde lo que se le diga y apunta lo que se le pide."""

    def __init__(self):
        self.pedido, self.actual, self.falla = [], estado("Empresa Sur"), None

    def _hecho(self, *que):
        if self.falla:
            raise self.falla
        self.pedido.append(que)

    def estado(self, _):
        if self.falla:
            raise self.falla
        return self.actual

    def informe(self, *a):
        self._hecho("informe", *a)
        return "informe-x.pdf", PDF


class Caso(unittest.TestCase):
    def setUp(self):
        self.falso = TelegramFalso()
        self.servidor = servir(self.falso)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.carpeta = tempfile.TemporaryDirectory()
        self.tg = Telegram(TOKEN, f"http://127.0.0.1:{self.servidor.server_port}")
        self.memoria = Memoria(Path(self.carpeta.name) / "m.sqlite3")
        self.portal = PortalDoble()
        self.bot = Conversacion(self.tg, self.portal)
        logging.disable(logging.CRITICAL)

    def tearDown(self):
        logging.disable(logging.NOTSET)
        self.servidor.shutdown()
        self.servidor.server_close()
        self.memoria._con.close()
        self.carpeta.cleanup()

    def dice(self, chat=7):
        return self.falso.del_bot(chat)[-1]

    def botones(self, chat=7):
        return [b["text"] for fila in self.dice(chat)["botones"] or [] for b in fila]


class Conversar(Caso):
    def escribir(self, texto, chat=7, tipo="private"):
        self.bot.atender(self.falso.escribir(chat, texto, tipo))

    def test_bienvenida(self):
        self.escribir("/start")
        self.assertEqual(self.dice()["text"], """<b>Hola, Ana. Te doy la bienvenida al portal de logs.</b>
Tu cuenta está asociada a <b>Empresa Sur</b>.

Puedo:
• Avisarte del plazo, de los atrasos y de cada entrega
• Enviarte el informe PDF del mes que elijas
• Decirte qué falta por entregar

<b>Ahora mismo</b>
Falta entregar:
• Noviembre de 2026: vence el 5 de diciembre

Los logs se entregan siempre desde el portal.""")
        self.assertEqual(self.botones(), ["Descargar informe", "Ver estado"])
        self.bot.atender(self.falso.pulsar(7, "o:/estado"))
        self.assertEqual((len(self.falso.del_bot(7)), self.botones()), (2, ["Descargar informe"]))  # la bienvenida se conserva
        self.bot.atender(self.falso.pulsar(7, "o:/informe"))
        self.assertEqual(self.dice()["text"], textos.elige_mes("Empresa Sur"))

    def test_ordenes(self):
        for texto, espera in [("hola", textos.NO_ENTIENDO), ("/ayuda@portal_bot", textos.ayuda(True)), ("/estado", "<b>Empresa Sur</b>\nFalta entregar:\n• Noviembre de 2026: vence el 5 de diciembre")]:
            self.escribir(texto)
            self.assertEqual(self.dice()["text"], espera)

    def test_estado(self):
        def de(*nombres, hoy="2026-12-03", **mas):
            return textos.estado(estado(*nombres, **mas) | {"hoy": hoy})
        self.assertTrue(de("A", hoy="2026-12-05").endswith("vence hoy"))
        self.assertTrue(de("A", hoy="2027-01-04", debe=("2026-11", "2026-12")).endswith("• Noviembre de 2026: venció el 5 de diciembre\n• Diciembre de 2026: vence el 5 de enero"))
        self.assertEqual(de("A & <B>", debe=()), "<b>A &amp; &lt;B&gt;</b>\nAl día: no falta ninguna entrega.")
        self.assertEqual(de("A", "B", admin=True), "<b>Estado de las entregas</b>\nFalta la entrega de 2 de 2 instituciones:\n• A: noviembre de 2026\n• B: noviembre de 2026")
        self.assertIn("• y 5 más: consúltalas en el portal", de(*(f"E{n}" for n in range(25)), admin=True))
        self.assertIn("Todavía no hay ninguna institución", textos.bienvenida("", estado(admin=True)))

    def test_a_un_desconocido_no_se_le_contesta_nada(self):
        self.portal.falla = ErrorDelPortal(401, "x")
        for texto in ("/start", "/estado", "/informe", "hola"):
            self.escribir(texto)
        self.bot.atender(self.falso.adjuntar(7, "eve.json"))
        self.portal.falla = SinPortal()  # sin el portal no se sabe quién es
        self.escribir("/estado")
        self.assertEqual((self.falso.del_bot(7), self.falso.pedidos()), ([], 0))

    def test_en_un_grupo_calla(self):
        self.escribir("/estado", -5, "group")
        self.assertEqual(self.falso.del_bot(-5), [])

    def test_si_el_portal_no_responde_se_dice_a_quien_ya_se_conoce(self):
        self.escribir("/estado")
        self.portal.falla = SinPortal()
        self.escribir("/estado")
        self.assertEqual(self.dice()["text"], textos.SIN_PORTAL)
        self.portal.falla = ErrorDelPortal(401, "x")  # le quitaron el acceso
        self.escribir("/estado")
        self.portal.falla = SinPortal()
        self.escribir("/estado")
        self.assertEqual(len(self.falso.del_bot(7)), 2)


class Consultar(unittest.TestCase):
    """Con un Telethon de mentira: las pruebas nunca llegan a Telegram."""

    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.verdadero, caso = modulo_consulta.TelegramClient, self
        self.usos, self.respuesta = [], None

        class Cliente:
            def __init__(self, sesion, api_id, api_hash, **_):
                caso.usos.append((sesion, api_id, api_hash))

            async def start(self, bot_token):
                caso.usos.append(bot_token)

            async def __call__(self, peticion):
                caso.usos.append(peticion.username)
                if isinstance(caso.respuesta, Exception):
                    raise caso.respuesta
                return caso.respuesta

            async def disconnect(self):
                caso.usos.append("fin")
        modulo_consulta.TelegramClient = Cliente
        self.consulta = Consulta(TOKEN, 1, "h", Path("/x/s"))

    def tearDown(self):
        modulo_consulta.TelegramClient = self.verdadero
        logging.disable(logging.NOTSET)

    def test_persona_bot_y_canal(self):
        ana = User(id=7, first_name="Ana", last_name=None)
        self.respuesta = ResolvedPeer(PeerUser(7), [], [ana])
        self.assertEqual(self.consulta.buscar("ana_p"), {"id": 7, "alias": "ana_p", "nombre": "Ana"})
        self.assertEqual(self.usos, [("/x/s", 1, "h"), TOKEN, "ana_p", "fin"])
        for otra in (ResolvedPeer(PeerUser(8), [], [User(id=8, first_name="B", bot=True)]), ResolvedPeer(PeerChannel(9), [], [ana])):
            self.respuesta = otra
            self.assertIsNone(self.consulta.buscar("ana_p"))

    def test_no_existe_o_no_se_puede_saber(self):
        for clase in (UsernameNotOccupiedError, UsernameInvalidError):
            self.respuesta = clase(None)
            self.assertIsNone(self.consulta.buscar("ana_p"))
        for fallo in (FloodWaitError(None, 30), ConnectionError()):
            self.respuesta = fallo
            with self.assertRaises(SinConsulta):
                self.consulta.buscar("ana_p")
        self.assertEqual(self.usos[-1], "fin")
        with self.assertRaises(SinConsulta):
            Consulta(TOKEN, 0, "", Path("/x/s")).buscar("ana_p")


class Informes(Caso):
    def escribir(self, texto="/informe"):
        self.bot.atender(self.falso.escribir(7, texto))

    def pulsar(self, dato):
        self.bot.atender(self.falso.pulsar(7, dato))

    def test_una_institucion_elige_el_mes_y_recibe_el_pdf(self):
        self.escribir()
        self.assertEqual((self.dice()["text"], self.botones()), (textos.elige_mes("Empresa Sur"), ["Octubre de 2026", "Septiembre de 2026", "Cancelar"]))
        self.pulsar("m:1:2026-10")
        self.assertEqual(self.portal.pedido, [("informe", ANA, "2026-10", 1)])
        (pdf,) = self.falso.del_bot(7)  # el menú se retira
        self.assertEqual((pdf["text"], pdf["documento"]), ("<b>Informe de octubre de 2026</b>\nEmpresa Sur", {"nombre": "informe-x.pdf", "bytes": len(PDF), "comienzo": "%PDF-"}))
        self.assertEqual(self.falso.respuestas, [None])

    def test_el_administrador_elige_una_o_todas(self):
        self.portal.actual = estado(*(f"Empresa {n:02d}" for n in range(1, 13)), admin=True)
        self.portal.actual["instituciones"][11]["con_datos"] = ["2026-11"]
        self.portal.actual["instituciones"][0]["con_datos"] = []  # nada que exportar: no se ofrece
        self.escribir()
        self.assertEqual((self.dice()["text"], self.botones()[:2], len(self.botones())), (textos.ELIGE_INSTITUCION, [textos.TODAS, "Empresa 02"], 12))
        self.pulsar("p:1")
        self.assertEqual(self.botones(), ["Empresa 11", "Empresa 12", "‹ Anteriores", "Cancelar"])
        self.pulsar("n:12")
        self.assertEqual(self.botones(), ["Noviembre de 2026", "‹ Instituciones", "Cancelar"])
        self.pulsar("p:0")
        self.pulsar("n:0")
        self.assertEqual(self.botones()[0], "Noviembre de 2026")
        self.pulsar("m:0:2026-11")
        self.assertEqual((self.portal.pedido, self.dice()["text"]), ([("informe", ANA, "2026-11", None)], "<b>Informe de noviembre de 2026</b>\nTodas las instituciones"))

    def test_sin_datos_y_cancelar(self):
        self.escribir()
        self.pulsar("x:")
        self.assertEqual((self.dice()["text"], self.botones()), (textos.CANCELADO, []))
        self.portal.actual = estado("Empresa Sur", con_datos=())
        self.escribir()
        self.assertEqual((self.dice()["text"], self.botones()), (textos.SIN_DATOS, []))

    def test_si_no_se_puede_se_explica(self):
        for falla, espera in ((ErrorDelPortal(429, "Se está generando otro informe."), "Se está generando otro informe."), (SinPortal(), textos.SIN_PORTAL)):
            self.portal.falla = None
            self.escribir()
            self.portal.informe = lambda *_, falla=falla: (_ for _ in ()).throw(falla)
            self.pulsar("m:1:2026-10")
            self.assertEqual((self.dice()["text"], self.botones()), (espera, []))
        self.portal.informe = lambda *_: ("x.pdf", PDF)
        self.falso.sin_documentos = True
        self.escribir()
        self.pulsar("m:1:2026-10")
        self.assertEqual(self.dice()["text"], textos.SIN_ENVIAR)

    def test_solo_avisos(self):
        """TELEGRAM_INFORMES=no en el portal, también con un menú abierto antes de apagarlo."""
        self.escribir()
        self.portal.actual = estado("Empresa Sur", informes=False)
        self.pulsar("m:1:2026-10")
        self.assertEqual((self.dice()["text"], self.botones()), (textos.SOLO_AVISOS, []))
        self.escribir()
        self.assertEqual(self.dice()["text"], textos.SOLO_AVISOS)
        for texto in ("/ayuda", "/start"):
            self.escribir(texto)
            self.assertNotIn("/informe", self.dice()["text"])
        self.assertNotIn("informe", [p[0] for p in self.portal.pedido])

    def test_un_mensaje_antiguo_no_se_puede_usar(self):
        self.escribir()
        n = self.falso.pulsar(7, "m:1:2026-10")
        n["callback_query"]["message"]["date"] = 0
        self.bot.atender(n)
        self.assertEqual((self.falso.respuestas, self.portal.pedido), ([textos.CADUCADO], []))

    def test_un_archivo_no_se_descarga_ni_llega_al_portal(self):
        self.bot.atender(self.falso.adjuntar(7, "eve.json"))
        self.assertEqual((self.dice()["text"], self.falso.pedidos(), self.portal.pedido), (textos.EN_EL_PORTAL, 0, []))


class Avisar(Caso):
    AVISO = {"lote": "l1", "chat": 7, "plazo": 5, "avisos": [
        {"clase": "vencido", "mes": "2026-11", "instituciones": [f"Empresa {n}" for n in range(1, 24)]}, {"clase": "rechazado", "mes": "2026-11", "instituciones": ["Sur"]}]}

    def entregar(self, **cambio):
        return Reparto(self.tg, self.memoria).entregar(json.dumps(self.AVISO | cambio).encode())

    def test_se_entrega_una_sola_vez(self):
        self.assertEqual([self.entregar(), self.entregar()], [200, 200])
        (m,) = self.falso.del_bot(7)
        self.assertTrue(m["text"].startswith("<b>Entrega atrasada</b>\nFaltan los logs de noviembre de 2026. El plazo terminó el 5 de diciembre.\n• Empresa 1\n"))
        self.assertIn("• Empresa 20\n• y 3 más\n\n<b>Archivo rechazado</b>\n", m["text"])

    def test_un_mensaje_largo_no_se_corta_por_la_mitad(self):
        texto = textos.avisos([{"clase": "vencido", "mes": f"2026-{n:02d}", "instituciones": ["&" * 60] * 20} for n in range(1, 13)], 5)
        self.assertTrue(len(unescape(texto)) <= textos.MAXIMO and texto.count("<b>") == texto.count("</b>") > 0)

    def test_si_se_corta_la_conexion_se_repite(self):
        original, veces = telegram.urllib.request.urlopen, []

        def cortar(*a, **k):
            veces.append(1)
            if len(veces) < 3:
                raise urllib.error.URLError(ssl.SSLEOFError())
            return original(*a, **k)
        telegram.urllib.request.urlopen, espera = cortar, telegram.time.sleep
        telegram.time.sleep = lambda _: None
        try:
            self.assertEqual(self.entregar(), 200)
        finally:
            telegram.urllib.request.urlopen, telegram.time.sleep = original, espera
        self.assertEqual((len(veces), len(self.falso.del_bot(7))), (3, 1))

    def test_cada_fallo_tiene_su_respuesta(self):
        self.falso.bloqueados = {8}
        self.assertEqual(self.entregar(chat=8), 410)
        self.assertEqual(self.entregar(avisos=[{"clase": "nueva", "mes": "2026-11", "instituciones": ["x"]}]), 422)
        self.falso.falla = 429
        self.assertEqual(self.entregar(), 503)
        self.falso.falla = None
        self.assertEqual((self.entregar(), len(self.falso.del_bot(7))), (200, 1))


class EnviarInformes(Caso):
    """Los programados: el portal da el PDF y el destino."""

    def setUp(self):
        super().setUp()
        self.buzon = CorreoFalso()
        self.correo = Correo(ServidorDeCorreo("127.0.0.1", self.buzon.puerto, "no", "portal@empresa.cu"))

    def tearDown(self):
        self.buzon.cerrar()
        super().tearDown()

    def informe(self, correo=None, chat=None, lote="l1", titulo="Empresa Sur", **cambio):
        d = {"lote": lote, "correo": correo, "chat": chat, "mes": "2026-11", "titulo": titulo, "archivo": "informe-sur-2026-11.pdf", "pdf": base64.b64encode(PDF).decode()}
        return Reparto(self.tg, self.memoria, self.correo).informe(json.dumps(d | cambio).encode())

    def test_por_telegram_una_sola_vez(self):
        self.assertEqual([self.informe(chat=7), self.informe(chat=7)], [200, 200])
        (m,) = self.falso.del_bot(7)
        self.assertEqual((m["text"], m["documento"]["nombre"], m["documento"]["bytes"]), ("<b>Informe de noviembre de 2026</b>\nEmpresa Sur", "informe-sur-2026-11.pdf", len(PDF)))

    def test_por_correo_una_sola_vez(self):
        self.assertEqual([self.informe("jefe@empresa.cu", titulo="Peñas\r\nBcc: x@y.cu")] * 2, [200, 200])
        self.assertEqual(self.informe("jefe@empresa.cu"), 200)
        ((de, para, m),) = self.buzon.recibidos
        self.assertEqual((de, para, m["To"], m["Bcc"]), ("portal@empresa.cu", ["jefe@empresa.cu"], "jefe@empresa.cu", None))
        self.assertEqual(m["Subject"], "Informe de noviembre de 2026: Peñas Bcc: x@y.cu")
        (pdf,) = m.iter_attachments()
        self.assertEqual((pdf.get_filename(), pdf.get_content_type(), pdf.get_content()), ("informe-sur-2026-11.pdf", "application/pdf", PDF))
        self.assertIn("no lo reenvíes", m.get_body().get_content())

    def test_cada_fallo_del_correo_tiene_su_respuesta(self):
        for codigo, espera in ((550, 422), (451, 503)):
            self.buzon.al_destino = codigo
            self.assertEqual(self.informe("a@b.cu"), espera)
        self.buzon.cerrar()
        self.assertEqual(self.informe("a@b.cu"), 503)
        self.assertEqual(self.informe("a@b.cu", pdf="ñ"), 422)
        self.correo = None  # se quitó del .env
        self.assertEqual(self.informe("a@b.cu"), 503)

    def test_no_se_envia_sin_cifrar_si_se_pidio_cifrado(self):
        for seguridad in ("starttls", "ssl"):
            self.correo = Correo(ServidorDeCorreo("127.0.0.1", self.buzon.puerto, seguridad, "p@e.cu", "p@e.cu", "clave-secreta"))
            with self.assertRaises(SinCorreo) as fallo:
                self.correo.comprobar()
            self.assertNotIn("clave-secreta", str(fallo.exception))
            self.assertEqual(self.informe("a@b.cu"), 503)
        self.assertEqual((self.buzon.recibidos, "AUTH" in " ".join(self.buzon.ordenes)), ([], False))


class Recordar(unittest.TestCase):
    def test_no_repite_ni_se_queda_sordo(self):
        ahora = [1_000_000.0]
        with tempfile.TemporaryDirectory() as d:
            m = Memoria(Path(d) / "m", lambda: ahora[0])
            self.assertIsNone(m.siguiente())
            m.recibir({"update_id": 41})
            self.assertEqual(m.sin_atender(), [{"update_id": 41}])  # lo retoma tras un reinicio
            m.atendido(41)
            self.assertEqual((m.siguiente(), m.sin_atender()), (42, []))
            ahora[0] += 3 * 86400  # Telegram pudo volver a numerar
            self.assertIsNone(m.siguiente())
            m._con.close()


class Configurar(unittest.TestCase):
    BIEN = {"BOT_TOKEN": TOKEN, "BOT_SECRETO": SECRETO}

    def test_lo_que_no_vale(self):
        self.assertNotIn(TOKEN, repr(cargar(self.BIEN)))
        for cambio in ({"BOT_TOKEN": "x"}, {"API_ID": "12"}, {"API_HASH": "h"}, {"API_ID": "x", "API_HASH": "h"}):
            with self.assertRaises(ConfigNoValida):
                cargar(self.BIEN | cambio)
        self.assertEqual(cargar(self.BIEN | {"API_ID": "12", "API_HASH": "h"}).api_id, 12)

    def test_el_correo(self):
        solo = {"BOT_SECRETO": SECRETO, "CORREO_SERVIDOR": "correo.empresa.cu", "CORREO_USUARIO": "portal@empresa.cu", "CORREO_CLAVE": "muy-secreta"}
        c = cargar(solo)  # sin Telegram
        self.assertEqual((c.token, c.correo.puerto, c.correo.seguridad, c.correo.remitente), ("", 587, "starttls", "portal@empresa.cu"))
        self.assertNotIn("muy-secreta", repr(c))
        self.assertIsNone(cargar(self.BIEN).correo)
        for cambio in ({"CORREO_SEGURIDAD": "no"}, {"CORREO_SEGURIDAD": "tls"}, {"CORREO_PUERTO": "x"}, {"CORREO_CLAVE": ""}, {"CORREO_REMITENTE": "Portal"},
                       {"CORREO_SERVIDOR": "smtp://x"}, {"CORREO_SERVIDOR": ""}):
            with self.assertRaises(ConfigNoValida):
                cargar(solo | cambio)
        self.assertEqual(cargar({"CORREO_SERVIDOR": "10.0.0.5", "CORREO_PUERTO": "25", "CORREO_SEGURIDAD": "no", "CORREO_REMITENTE": "p@e.cu"}).correo.usuario, "")

    def test_el_token_no_llega_al_registro(self):
        salida = io.StringIO()
        registro.preparar([TOKEN, SECRETO])
        logging.getLogger().handlers[0].setStream(salida)
        try:
            urllib.request.urlopen(f"http://127.0.0.1:1/bot{TOKEN}/getMe")
        except urllib.error.URLError:
            logging.exception("falló https://api.telegram.org/bot%s/x", TOKEN)
        self.assertIn("bot***", salida.getvalue())
        self.assertNotIn(TOKEN, salida.getvalue())


class PorLaRed(unittest.TestCase):
    """Las dos partes se hablan por la red interna y comprueban el secreto."""

    def setUp(self):
        logging.disable(logging.CRITICAL)

    def tearDown(self):
        logging.disable(logging.NOTSET)

    def test_el_portal(self):
        vistos = []

        class PortalFalso(BaseHTTPRequestHandler):
            def do_GET(self):
                vistos.append((self.path, dict(self.headers)))
                if self.path.endswith("/estado"):
                    return self._responder(409, json.dumps({"detail": "Ocupado."}).encode())
                self._responder(200, PDF, ("Content-Disposition", 'attachment; filename="informe-sur-2026-11.pdf"'))

            def _responder(self, codigo, crudo, *cabeceras):
                self.send_response(codigo)
                for c in (("Content-Length", str(len(crudo))), *cabeceras):
                    self.send_header(*c)
                self.end_headers()
                self.wfile.write(crudo)

            def log_message(self, *_):
                pass
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), PortalFalso)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        portal = Portal(f"127.0.0.1:{servidor.server_port}", SECRETO)
        self.assertEqual(portal.informe(ANA, "2026-11", 1), ("informe-sur-2026-11.pdf", PDF))
        ruta, cabeceras = vistos[-1]
        self.assertEqual((ruta, cabeceras["Authorization"], cabeceras["X-Cuenta"], cabeceras["X-Alias"]), ("/api/bot/informe?mes=2026-11&institucion=1", f"Bearer {SECRETO}", "7", "cuenta_7"))
        portal.informe(ANA, "2026-11", None)
        self.assertEqual(vistos[-1][0], "/api/bot/informe?mes=2026-11")
        with self.assertRaisesRegex(ErrorDelPortal, "Ocupado."):
            portal.estado(ANA)
        servidor.shutdown()
        servidor.server_close()
        with self.assertRaises(SinPortal):
            portal.estado(ANA)

    def test_la_puerta_de_los_avisos(self):
        class RepartoDoble:
            def entregar(self, cuerpo):
                return 200 if cuerpo == b"{}" else 422

            informe = entregar

        class ConsultaDoble:
            def buscar(self, alias):
                if alias == "caida":
                    raise SinConsulta()
                return {"id": 7, "alias": alias, "nombre": "Ana"} if alias == "ana_p" else None
        s = crear_servidor(RepartoDoble(), ConsultaDoble(), SECRETO, 0)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        callado = socket.create_connection(("127.0.0.1", s.server_port))  # no saluda: los demás no esperan

        def pedir(ruta="/avisos", secreto=SECRETO, cuerpo=b"{}"):
            p = urllib.request.Request(f"http://127.0.0.1:{s.server_port}{ruta}", cuerpo, {"Authorization": f"Bearer {secreto}"})
            try:
                with urllib.request.urlopen(p, timeout=5) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                e.close()
                return e.code
        inicio = time.time()
        self.assertEqual([pedir(), pedir(secreto="x"), pedir("/otra"), pedir(cuerpo=b"x")], [200, 403, 404, 422])
        self.assertEqual([pedir("/usuario", cuerpo=json.dumps({"alias": a}).encode()) for a in ("ana_p", "nadie", "caida")], [200, 404, 503])
        self.assertEqual([pedir("/usuario", cuerpo=b"x"), pedir("/usuario", secreto="x")], [422, 403])
        self.assertEqual([pedir("/informe"), pedir("/informe", secreto="x"), pedir("/informe", cuerpo=b"x" * 2 ** 21)], [200, 403, 422])
        self.assertLess(time.time() - inicio, 5)
        callado.close()
        s.shutdown()
        s.server_close()


if __name__ == "__main__":
    unittest.main()
