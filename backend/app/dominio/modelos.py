import datetime as dt
from dataclasses import dataclass
from enum import StrEnum

from .errores import AccesoDenegado
from .periodo import Mes

NOMBRE_DE_USUARIO = r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$"


@dataclass(frozen=True)
class Usuario:
    id: int
    usuario: str
    clave: str  # derivada, nunca en claro
    institucion: int | None  # None: administrador
    cambiar_clave: bool

    @property
    def es_admin(self) -> bool:
        return self.institucion is None

    def exigir_admin(self) -> None:
        if not self.es_admin:
            raise AccesoDenegado("Solo el administrador puede hacer esto.")

    def ambito(self, pedida: int | None) -> int | None:
        """Institución sobre la que actúa. El cliente queda siempre en la suya; None son todas."""
        if self.es_admin:
            return pedida
        if pedida not in (None, self.institucion):
            raise AccesoDenegado("No tienes acceso a esa institución.")
        return self.institucion


@dataclass(frozen=True)
class Institucion:
    id: int
    nombre: str
    creada: dt.datetime


class Estado(StrEnum):
    RECIBIENDO = "recibiendo"
    COMPROBANDO = "comprobando"
    PROCESANDO = "procesando"
    POR_CONFIRMAR = "por_confirmar"  # leída y guardada, pero no cuenta hasta que alguien decida
    LISTO = "listo"
    ERROR = "error"
    REEMPLAZADA = "reemplazada"
    CANCELADA = "cancelada"


EN_CURSO = (Estado.RECIBIENDO, Estado.COMPROBANDO, Estado.PROCESANDO)


@dataclass(frozen=True)
class Entrega:
    """Lo que una institución debe entregar: un tipo de log de un mes."""
    tipo: str
    institucion: int
    mes: Mes


class Decision(StrEnum):
    """Qué hacer con una subida por confirmar."""
    GUARDAR = "guardar"  # el mes no tenía datos
    REEMPLAZAR = "reemplazar"
    AGREGAR = "agregar"


@dataclass(frozen=True)
class Revision:
    """Lo que se encontró en el archivo y conviene ver antes de guardarlo."""
    fuera: int = 0  # eventos de otros meses, que no se guardan
    con_datos: tuple[int, ...] = ()  # días
    sin_datos: tuple[int, ...] = ()  # días ya pasados
    equipos: tuple[str, ...] = ()  # solo si ninguno coincide con los habituales
    habituales: tuple[str, ...] = ()

    @property
    def advierte(self) -> bool:
        return bool(self.fuera or self.sin_datos or self.equipos)


@dataclass(frozen=True)
class Subida:
    """Un archivo enviado para cumplir una entrega."""
    id: str
    entrega: Entrega
    estado: Estado
    autor: int | None
    eventos: int = 0
    detalle: str = ""
    revision: Revision | None = None


class ClaseAviso(StrEnum):
    ENTREGADO = "entregado"
    RECHAZADO = "rechazado"
    VENCIDO = "vencido"
    RECORDATORIO = "recordatorio"
    ULTIMO_DIA = "ultimo_dia"
    COPIA_FALLIDA = "copia_fallida"  # solo para el administrador


SOLO_INSTITUCION = (ClaseAviso.RECORDATORIO, ClaseAviso.ULTIMO_DIA)  # el administrador ve los atrasos


@dataclass(frozen=True)
class Aviso:
    id: int
    clase: ClaseAviso
    entrega: Entrega | None  # None: es del portal, no de una entrega
    nombre: str  # de la institución
    detalle: str
    creado: str
    leido: bool
