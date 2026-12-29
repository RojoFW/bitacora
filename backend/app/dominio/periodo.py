"""Meses (AAAA-MM) y rangos de días."""
import calendar
import datetime as dt
import re
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from .errores import DatosNoValidos

_NOMBRES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
            "septiembre", "octubre", "noviembre", "diciembre")


@dataclass(frozen=True, order=True)
class Mes:
    anio: int
    numero: int

    @classmethod
    def leer(cls, texto: str) -> "Mes":
        if not re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", texto):
            raise DatosNoValidos("El mes debe tener el formato AAAA-MM.")
        return cls(int(texto[:4]), int(texto[5:]))

    @classmethod
    def de(cls, fecha: dt.date) -> "Mes":
        return cls(fecha.year, fecha.month)

    def mover(self, meses: int) -> "Mes":
        anio, indice = divmod(self.anio * 12 + self.numero - 1 + meses, 12)
        return Mes(anio, indice + 1)

    @property
    def dias(self) -> int:
        return calendar.monthrange(self.anio, self.numero)[1]

    @property
    def nombre(self) -> str:
        return _NOMBRES[self.numero - 1]

    def __str__(self) -> str:
        return f"{self.anio:04d}-{self.numero:02d}"


@dataclass(frozen=True)
class Periodo:
    """Días consecutivos de un mismo mes, ambos incluidos."""
    mes: Mes
    desde: int
    hasta: int

    @classmethod
    def crear(cls, mes: Mes, desde: int = 1, hasta: int = 31) -> "Periodo":
        hasta = min(hasta, mes.dias)
        if not 1 <= desde <= hasta:
            raise DatosNoValidos("El primer día debe ser anterior al último.")
        return cls(mes, desde, hasta)

    @property
    def completo(self) -> bool:
        return self.desde == 1 and self.hasta == self.mes.dias

    def anterior(self) -> "Periodo | None":
        """El mes previo entero o, si son días sueltos, esos mismos días. Ninguno si entonces no existían."""
        previo = self.mes.mover(-1)
        if self.completo:
            return Periodo.crear(previo)
        return Periodo.crear(previo, self.desde, self.hasta) if self.desde <= previo.dias else None

    def limites(self, zona: ZoneInfo) -> tuple[dt.datetime, dt.datetime]:
        """Inicio del primer día e inicio del siguiente al último."""
        primero = dt.date(self.mes.anio, self.mes.numero, self.desde)
        siguiente = dt.date(self.mes.anio, self.mes.numero, self.hasta) + dt.timedelta(days=1)
        return (dt.datetime.combine(primero, dt.time(), zona), dt.datetime.combine(siguiente, dt.time(), zona))

    def __str__(self) -> str:
        if self.completo:
            return f"{self.mes.nombre.capitalize()} de {self.mes.anio}"
        return f"Del {self.desde} al {self.hasta} de {self.mes.nombre} de {self.mes.anio}"
