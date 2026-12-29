"""Definición de los dashboards y sus resultados. La pantalla y el PDF usan los mismos."""
from dataclasses import dataclass, field
from enum import StrEnum

from .lectura import Lector


class TipoPanel(StrEnum):
    TOTAL = "total"
    POR_DIA = "por_dia"
    TOP = "top"


@dataclass(frozen=True)
class Panel:
    tipo: TipoPanel
    titulo: str
    color: str = "marca"
    filtro: dict[str, object] = field(default_factory=dict)
    campo: str | None = None  # solo TOP
    limite: int = 5  # solo TOP
    ayuda: str = ""  # una frase que explica qué se está viendo
    nombres: dict[str, str] = field(default_factory=dict)  # solo TOP: cómo se lee cada valor guardado
    valores: tuple[str, ...] | None = None  # solo TOP: medir estos en lugar de los más frecuentes


@dataclass(frozen=True)
class TipoDeLog:
    id: str
    nombre: str
    lector: Lector
    paneles: tuple[Panel, ...]


@dataclass(frozen=True)
class Medida:
    """Respuesta del almacén para un panel: el total y, si procede, su desglose."""
    total: int
    desglose: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True)
class PanelCalculado:
    tipo: TipoPanel
    titulo: str
    color: str
    ayuda: str = ""
    nombres: dict[str, str] = field(default_factory=dict)
    total: int | None = None  # posición del panel «total» que mide lo mismo: la pantalla los relaciona
    campo: str | None = None  # solo TOP: por él se puede filtrar todo el dashboard
    valor: int | None = None
    filas: tuple[tuple[str | int, int], ...] | None = None
    # Lo mismo en el mes anterior. Vacío si no se puede comparar
    mes_anterior: str | None = None
    anterior: int | None = None
    filas_anteriores: tuple[int | None, ...] | None = None  # en el orden de filas; None: ese día no existía


@dataclass(frozen=True)
class Tablero:
    tipo: str
    nombre: str
    con_datos: int  # instituciones que aportan datos
    paneles: tuple[PanelCalculado, ...] = ()
