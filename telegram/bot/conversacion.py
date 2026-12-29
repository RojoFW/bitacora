"""Atiende lo que escriben los usuarios. Los botones llevan en sí mismos lo necesario: no hay conversaciones a medias que recordar.
Solo se contesta a quien el portal reconoce; los demás no reciben nada, ni siquiera un rechazo."""
import logging
from html import escape

from . import textos
from .portal import ErrorDelPortal, Portal, Quien, SinPortal
from .telegram import ErrorTelegram, Telegram

log = logging.getLogger("bot.chat")
_POR_PAGINA = 10
_TODAS = 0  # en los botones; el portal nunca da ese número a una institución


def boton(texto: str, dato: str) -> dict:
    return {"text": texto, "callback_data": dato}


def _opciones(informes: bool) -> list:
    return [[*([boton("Descargar informe", "o:/informe")] if informes else []), boton("Ver estado", "o:/estado")]]


def _quien(d: dict) -> Quien:
    return Quien(d["from"]["id"], d["from"].get("username") or "", d["from"].get("first_name") or "")


class Conversacion:
    def __init__(self, telegram: Telegram, portal: Portal):
        self._tg, self._portal = telegram, portal
        self._conocidos: set[int] = set()  # a ellos sí se les dice que el portal no responde

    def atender(self, novedad: dict) -> None:
        try:
            if m := novedad.get("message"):
                self._mensaje(m)
            elif c := novedad.get("callback_query"):
                self._pulsacion(c)
        except ErrorTelegram as e:
            log.warning("Telegram no aceptó la respuesta: %s", e)
        except Exception:
            log.exception("no se pudo atender un mensaje")

    def _estado(self, quien: Quien) -> dict:
        e = self._portal.estado(quien)
        self._conocidos.add(quien.numero)
        return e

    def _explicar(self, quien: Quien, e: Exception) -> str | None:
        """None: no hay que contestar."""
        if isinstance(e, SinPortal):
            return textos.SIN_PORTAL if quien.numero in self._conocidos else None
        if e.estado == 401:
            self._conocidos.discard(quien.numero)
            log.info("no se contesta a una cuenta sin asociar")
            return None
        return escape(str(e))

    # --- Mensajes ---

    def _mensaje(self, m: dict) -> None:
        if m["chat"]["type"] != "private":
            return
        quien = _quien(m)
        try:
            if "document" in m:  # no se pide a Telegram: por aquí no entra ningún log
                self._estado(quien)
                return self._tg.enviar(quien.numero, textos.EN_EL_PORTAL, responde_a=m["message_id"])
            respuesta, botones = self._orden(quien, (m.get("text") or "").split(" ")[0].split("@")[0].lower())
        except (ErrorDelPortal, SinPortal) as e:
            respuesta, botones = self._explicar(quien, e), None
        if respuesta:
            self._tg.enviar(quien.numero, respuesta, botones)

    def _orden(self, quien: Quien, orden: str) -> tuple[str, list | None]:
        if orden == "/informe":
            return self._instituciones(quien)
        e = self._estado(quien)
        opciones = _opciones(e["informes"])
        match orden:
            case "/start":
                return textos.bienvenida(quien.nombre, e), opciones
            case "/estado":
                return textos.estado(e), [opciones[0][:1]] if e["informes"] else None
            case "/ayuda":
                return textos.ayuda(e["informes"]), opciones
        return textos.NO_ENTIENDO, opciones

    # --- Informes: institución, si hay varias, y mes ---

    def _con_datos(self, quien: Quien) -> dict[int, tuple[str, list[str]]]:
        """{institución: (nombre, meses)}. Las que el portal le deja ver y tienen algo que exportar."""
        e = self._estado(quien)
        if not e["informes"]:
            raise ErrorDelPortal(403, textos.SOLO_AVISOS)
        unas = {i["id"]: (i["nombre"], i["con_datos"]) for i in e["instituciones"] if i["con_datos"]}
        if len(unas) < 2:
            return unas
        return {_TODAS: (textos.TODAS, sorted({m for _, meses in unas.values() for m in meses}, reverse=True))} | unas

    def _instituciones(self, quien: Quien, pagina: int = 0) -> tuple[str, list | None]:
        opciones = self._con_datos(quien)
        if not opciones:
            return textos.SIN_DATOS, None
        if len(opciones) == 1:
            return self._meses(opciones, next(iter(opciones)))
        desde = pagina * _POR_PAGINA
        filas = [[boton(nombre, f"n:{id}")] for id, (nombre, _) in list(opciones.items())[desde:desde + _POR_PAGINA]]
        mover = [boton("‹ Anteriores", f"p:{pagina - 1}")] if pagina else []
        if len(opciones) > desde + _POR_PAGINA:
            mover.append(boton("Más ›", f"p:{pagina + 1}"))
        return textos.ELIGE_INSTITUCION, [*filas, *([mover] if mover else []), [boton("Cancelar", "x:")]]

    @staticmethod
    def _meses(opciones: dict[int, tuple[str, list[str]]], id: int) -> tuple[str, list | None]:
        if id not in opciones:
            return textos.SIN_DATOS, None
        nombre, meses = opciones[id]
        botones = [boton(textos.mes(m).capitalize(), f"m:{id}:{m}") for m in meses]
        volver = [boton("‹ Instituciones", "p:0")] if len(opciones) > 1 else []
        return textos.elige_mes(nombre), [*(botones[n:n + 2] for n in range(0, len(botones), 2)), [*volver, boton("Cancelar", "x:")]]

    def _informe(self, quien: Quien, mensaje: int, id: int, mes: str) -> str | None:
        """Del portal al chat, sin pasar por el disco. Devuelve qué falló."""
        nombre = self._con_datos(quien).get(id, ("", []))[0]
        self._tg.editar(quien.numero, mensaje, textos.PREPARANDO)
        archivo, pdf = self._portal.informe(quien, mes, id or None)
        try:
            self._tg.documento(quien.numero, archivo, pdf, textos.informe(mes, nombre))
        except ErrorTelegram as e:
            log.warning("informe sin enviar: %s", e)
            return textos.SIN_ENVIAR
        self._tg.borrar(quien.numero, mensaje)  # el menú ya no hace falta
        return None

    # --- Botones ---

    def _pulsacion(self, c: dict) -> None:
        m = c.get("message")
        if not (m and m.get("date") and m["chat"]["type"] == "private"):
            return self._contestar(c, textos.CADUCADO)  # Telegram ya no enseña a qué mensaje pertenece
        self._contestar(c)  # ya: preparar un informe tarda más de lo que Telegram espera
        quien, mensaje = _quien(c), m["message_id"]
        que, *datos = (c.get("data") or "").split(":")
        try:
            match que, datos:
                case "o", [orden]:
                    texto, botones = self._orden(quien, orden)
                case "m", [id, mes]:
                    texto, botones = self._informe(quien, mensaje, int(id), mes), None
                case "n", [id]:
                    texto, botones = self._meses(self._con_datos(quien), int(id))
                case "p", [n]:
                    texto, botones = self._instituciones(quien, int(n))
                case "x", _:
                    texto, botones = textos.CANCELADO, None
                case _:
                    texto, botones = textos.CADUCADO, None
        except (ErrorDelPortal, SinPortal) as e:
            texto, botones = self._explicar(quien, e), None
        if texto and que == "o":  # aparte: el mensaje que lleva el botón se conserva
            self._tg.enviar(quien.numero, texto, botones)
        elif texto:
            self._tg.editar(quien.numero, mensaje, texto, botones)

    def _contestar(self, c: dict, aviso: str = "") -> None:
        """Quita el reloj del botón."""
        try:
            self._tg.pedir("answerCallbackQuery", callback_query_id=c["id"], **({"text": aviso, "show_alert": True} if aviso else {}))
        except ErrorTelegram as e:
            log.info("pulsación sin responder: %s", e)
