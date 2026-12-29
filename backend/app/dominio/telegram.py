"""Qué se cuenta por Telegram y a quién."""
import re
from collections.abc import Iterable
from dataclasses import dataclass

from .errores import DatosNoValidos
from .modelos import Aviso, ClaseAviso
from .periodo import Mes

CLASES = (ClaseAviso.VENCIDO, ClaseAviso.ULTIMO_DIA, ClaseAviso.RECORDATORIO, ClaseAviso.ENTREGADO, ClaseAviso.RECHAZADO)
_ALIAS = re.compile(r"(?:(?:https://)?t\.me/|@)?([A-Za-z][A-Za-z0-9_]{3,31})")


def leer_alias(texto: str) -> str:
    """El nombre de usuario, escrito con @, sin ella o como enlace."""
    if not (m := _ALIAS.fullmatch(texto.strip())):
        raise DatosNoValidos("Escribe el usuario de Telegram, como @nombre: letras sin acento, números y guion bajo.")
    return m[1]


@dataclass(frozen=True)
class Cuenta:
    """Una persona en Telegram. El alias puede cambiar de dueño; el número, no."""
    alias: str
    numero: int | None = None  # None: no se pudo comprobar
    nombre: str = ""


@dataclass(frozen=True)
class Vinculo:
    """La cuenta que el administrador asoció a un usuario del portal."""
    usuario: int
    cuenta: Cuenta
    desde: str | None  # None: todavía no ha escrito al bot, o lo bloqueó. Un bot no puede hablar primero
    ultimo_aviso: int  # los posteriores están por enviar


@dataclass(frozen=True)
class Novedad:
    """Lo único que lleva un aviso: qué pasó, de qué mes y en qué instituciones."""
    clase: ClaseAviso
    mes: Mes
    instituciones: tuple[str, ...]


@dataclass(frozen=True)
class Mensaje:
    lote: str  # el bot no entrega dos veces el mismo
    chat: int
    novedades: list[Novedad]
    plazo: int  # día límite, para decir cuándo vence o venció


def agrupar(avisos: Iterable[Aviso]) -> list[Novedad]:
    """Al administrador le vencen muchas instituciones a la vez: van juntas, no en un mensaje cada una."""
    grupos: dict[tuple[ClaseAviso, Mes], dict[str, None]] = {}
    for a in avisos:
        grupos.setdefault((a.clase, a.entrega.mes), {})[a.nombre] = None
    return [Novedad(clase, mes, tuple(sorted(nombres, key=str.casefold))) for (clase, mes), nombres in
            sorted(grupos.items(), key=lambda g: (CLASES.index(g[0][0]), g[0][1]))]
