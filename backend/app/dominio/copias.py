"""Cuándo toca una copia de seguridad y cuáles se conservan."""
import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

HORA = 3  # de la madrugada
DIAS = 7


class Motivo(StrEnum):
    DIARIA = "diaria"
    MANUAL = "manual"
    ANTES_DE_RESTAURAR = "antes de restaurar"


@dataclass(frozen=True)
class Copia:
    id: str
    momento: dt.datetime
    motivo: Motivo | None = None  # None: su manifiesto no se puede leer
    instituciones: int = 0
    entregas: int = 0
    eventos: int = 0

    @property
    def legible(self) -> bool:
        return self.motivo is not None


def toca(ahora: dt.datetime, copias: Iterable[Copia]) -> bool:
    """Si falta la de la última madrugada. Las de antes de restaurar guardan un estado que ya no es el del portal,
    y una con fecha futura es de cuando el reloj estaba mal."""
    ultima = ahora.replace(hour=HORA, minute=0, second=0, microsecond=0)
    if ahora < ultima:
        ultima -= dt.timedelta(days=1)
    return not any(c.legible and c.motivo is not Motivo.ANTES_DE_RESTAURAR and ultima <= c.momento <= ahora for c in copias)


def sobrantes(copias: Iterable[Copia]) -> list[Copia]:
    """Las anteriores a los siete últimos días que tienen copia: si dejan de hacerse, no se pierden las que hay."""
    copias = list(copias)
    dias = sorted({c.momento.date() for c in copias if c.legible}, reverse=True)[:DIAS]
    return [c for c in copias if dias and c.momento.date() < dias[-1]]
