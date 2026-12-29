import os
import re
from dataclasses import dataclass, field
from pathlib import Path


class ConfigNoValida(Exception):
    pass


@dataclass(frozen=True)
class ServidorDeCorreo:
    equipo: str
    puerto: int
    seguridad: str  # starttls, ssl o no
    remitente: str
    usuario: str = ""
    clave: str = field(default="", repr=False)


@dataclass(frozen=True)
class Config:
    token: str = field(repr=False)  # vacío: solo se envía correo
    secreto: str = field(repr=False)
    portal: str = "backend:8000"
    memoria: Path = Path("/data/bot.sqlite3")
    sesion: Path = Path("/data/consulta.session")
    api: str = "https://api.telegram.org"
    api_id: int = 0  # 0: no se comprueban los usuarios
    api_hash: str = field(default="", repr=False)
    correo: ServidorDeCorreo | None = None


def _correo(e) -> ServidorDeCorreo | None:
    leer = lambda nombre, defecto="": e.get(nombre, "").strip() or defecto
    if not (equipo := leer("CORREO_SERVIDOR")):
        return None
    puerto, seguridad = leer("CORREO_PUERTO", "587"), leer("CORREO_SEGURIDAD", "starttls")
    c = ServidorDeCorreo(equipo, int(puerto) if puerto.isdecimal() else 0, seguridad, leer("CORREO_REMITENTE", leer("CORREO_USUARIO")),
                         leer("CORREO_USUARIO"), e.get("CORREO_CLAVE", ""))
    if not re.fullmatch(r"[\w.-]+", equipo) or not 0 < c.puerto < 65536:
        raise ConfigNoValida("CORREO_SERVIDOR es solo el nombre o la IP, y CORREO_PUERTO, su número.")
    if seguridad not in ("starttls", "ssl", "no"):
        raise ConfigNoValida("CORREO_SEGURIDAD debe ser «starttls», «ssl» o «no».")
    if not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+", c.remitente):
        raise ConfigNoValida("CORREO_REMITENTE debe ser una dirección, como portal@empresa.cu.")
    if bool(c.usuario) != bool(c.clave):
        raise ConfigNoValida("CORREO_USUARIO y CORREO_CLAVE van juntos. Si el servidor no los pide, deja los dos vacíos.")
    if c.clave and seguridad == "no":
        raise ConfigNoValida("Con CORREO_SEGURIDAD=no la contraseña viajaría sin cifrar: usa «starttls» o «ssl».")
    return c


def cargar(e=os.environ) -> Config:
    numero = e.get("API_ID", "").strip()
    c = Config(token=e.get("BOT_TOKEN", "").strip(), secreto=e.get("BOT_SECRETO", "").strip(),
               api=e.get("TELEGRAM_API", Config.api).rstrip("/"),  # solo la cambian las pruebas
               api_id=int(numero) if numero.isdecimal() else 0, api_hash=e.get("API_HASH", "").strip(), correo=_correo(e))
    if not (c.token or c.correo):
        raise ConfigNoValida("Falta BOT_TOKEN o CORREO_SERVIDOR.")
    if c.token and not re.fullmatch(r"\d+:[\w-]{30,}", c.token):
        raise ConfigNoValida("BOT_TOKEN no parece un token de @BotFather.")
    if bool(numero) != bool(c.api_hash) or (numero and not c.api_id):
        raise ConfigNoValida("API_ID y API_HASH van juntos: el primero es un número. Sin comprobar usuarios, deja los dos vacíos.")
    return c
