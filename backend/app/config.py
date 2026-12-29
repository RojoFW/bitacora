import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Config:
    datos: Path
    copias: Path
    tipos: Path
    informes: Path
    zona: ZoneInfo
    meses_retencion: int
    max_subida: int
    cookie_segura: bool
    version: str = ""
    bot_secreto: str = field(default="", repr=False)  # vacío: Telegram apagado
    telegram_bot: str = ""
    correo_secreto: str = field(default="", repr=False)  # el mismo del bot, que es quien envía; vacío: sin correo
    telegram_informes: bool = True  # no: el bot solo da avisos


def _si_o_no(nombre: str, defecto: str) -> bool:
    """Detiene el arranque ante cualquier otra cosa: una errata no debe permitir lo que se quiso prohibir."""
    valor = os.environ.get(nombre, defecto)
    if valor not in ("si", "no"):
        raise SystemExit(f"[error] {nombre} debe ser «si» o «no», en minúsculas y sin tilde. Vale «{valor}».")
    return valor == "si"


def cargar() -> Config:
    e = os.environ.get
    return Config(
        datos=Path("/data"),
        copias=Path("/copias"),
        tipos=Path("/tipos"),
        informes=Path("/informes"),
        zona=ZoneInfo(e("ZONA_HORARIA", "America/Havana")),
        meses_retencion=int(e("MESES_RETENCION", "12")),
        max_subida=int(e("MAX_SUBIDA_MB", "2048")) * 1024 * 1024,
        cookie_segura=e("COOKIE_SEGURA", "no") == "si",
        version=e("VERSION", ""),
        bot_secreto=e("BOT_SECRETO", ""),
        correo_secreto=e("CORREO_SECRETO", ""),
        telegram_bot=e("TELEGRAM_BOT", "").removeprefix("@"),
        telegram_informes=_si_o_no("TELEGRAM_INFORMES", "si"),
    )
