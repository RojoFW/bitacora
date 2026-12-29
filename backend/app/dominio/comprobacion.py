"""Decide si un archivo es del tipo de log que se dice y de qué mes es."""
from collections.abc import Mapping
from dataclasses import dataclass, field

from .errores import ArchivoRechazado
from .periodo import Mes

MAX_LINEA = 1024 * 1024  # bytes; un evento normal ocupa pocos KB
MALAS_AL_EMPEZAR = 20  # si ninguna de las primeras vale, no es este formato: no hace falta leer el resto
_PROPORCION_MALAS = 0.01


@dataclass(frozen=True)
class Recuento:
    """Lo que se encontró al leer un archivo."""
    buenas: int
    malas: int
    meses: Mapping[Mes, int]  # eventos de cada uno
    fallos: tuple[tuple[int, str], ...] = field(default=(), repr=False)  # número de línea y motivo de las primeras rechazadas
    patrones: tuple[int, ...] = ()  # líneas que reconoció cada uno

    def exigir_formato(self, tipo: str) -> None:
        if not self.buenas or self.malas > (self.buenas + self.malas) * _PROPORCION_MALAS:
            raise ArchivoRechazado(f"No tiene el formato de {tipo}.")

    @property
    def mes(self) -> Mes:
        """El que tiene más eventos; si empatan, el más reciente."""
        return max(self.meses, key=lambda m: (self.meses[m], m))

    @property
    def del_mes(self) -> int:
        return self.meses[self.mes]
