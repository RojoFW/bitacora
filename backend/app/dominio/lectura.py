"""Cómo se lee cada tipo de log: lo que dice su tipos/<tipo>/lector.yaml. Lo aplica el programa de lector/, en Rust."""
import datetime as dt
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cached_property

_INICIO = dt.datetime(1970, 1, 1, tzinfo=dt.UTC)
MAX_TEXTO = 1024  # caracteres por campo
FECHA = "fecha"  # nombre con que se guarda: microsegundos desde 1970


@dataclass(frozen=True)
class Regla:
    """Si todos los campos cumplen su expresión, añade valores. Sin condición, se aplica siempre."""
    poner: Mapping[str, str]
    si: Mapping[str, re.Pattern[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class Lector:
    fecha: str
    requeridos: tuple[str, ...] = ()
    patrones: tuple[re.Pattern[str], ...] = ()  # log de texto; sin ellos, un objeto JSON por línea
    extraer: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # campo: rutas en el JSON; vale la primera con dato
    reglas: tuple[Regla, ...] = ()
    numeros: frozenset[str] = frozenset()
    identidad: str | None = None  # campo que distingue un equipo de otro: avisa si un log parece ajeno

    @cached_property
    def todos(self) -> list[str]:
        return list(dict.fromkeys([*self.extraer, *(c for p in self.patrones for c in p.groupindex),
                                   *(c for r in self.reglas for c in r.poner)]))

    @cached_property
    def auxiliares(self) -> list[str]:
        """Los que empiezan por _ solo sirven a las reglas; la fecha se guarda aparte."""
        return [c for c in self.todos if c.startswith("_") or c == self.fecha]

    @cached_property
    def campos(self) -> list[str]:
        """Los que se guardan."""
        return [c for c in self.todos if c not in self.auxiliares]


def microsegundos(fecha: dt.datetime) -> int:
    return (fecha - _INICIO) // dt.timedelta(microseconds=1)
