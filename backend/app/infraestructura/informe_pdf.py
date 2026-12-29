import datetime as dt
import threading
from collections.abc import Callable, Sequence
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..dominio.periodo import Periodo
from ..dominio.tablero import Tablero


def miles(n: int) -> str:
    return f"{n:,}".replace(",", "\u202f")


def diferencia(valor: int, anterior: int) -> str:
    """Con el mes anterior: «+120», «−3» o «=». Como en frontend/src/utiles/formato.js."""
    n = valor - anterior
    return f"{'+' if n > 0 else '−'}{miles(abs(n))}" if n else "="


def variacion(valor: int, anterior: int) -> str:
    if valor == anterior:
        return "Sin cambios"
    n = diferencia(valor, anterior)
    return f"{n} ({n[0]}{abs(valor / anterior - 1) * 100:.1f} %)".replace(".", ",") if anterior else n


def tope(maximo: int) -> int:
    """Valor redondo para el eje de un gráfico."""
    if maximo <= 0:
        return 1
    potencia = 10 ** (len(str(maximo)) - 1)
    return next(x * potencia for x in (1, 2, 4, 5, 10) if x * potencia >= maximo)


class InformesPDF:
    def __init__(self, plantillas: Path, reloj: Callable[[], dt.datetime]):
        self._plantillas, self._reloj = plantillas, reloj
        self._uno = threading.Lock()  # WeasyPrint consume bastante memoria: un PDF cada vez
        self._env = Environment(loader=FileSystemLoader(plantillas), autoescape=True, undefined=StrictUndefined,
                                trim_blocks=True, lstrip_blocks=True)
        self._env.filters["miles"] = miles
        self._env.globals.update(variacion=variacion, diferencia=diferencia, tope=tope)

    def html(self, titulo: str, periodo: Periodo, tableros: Sequence[Tablero], entregas) -> str:
        return self._env.get_template("base.html").render(
            titulo=titulo, periodo=str(periodo), completo=periodo.completo, secciones=tableros, entregas=entregas,
            generado=f"{self._reloj():%d/%m/%Y %H:%M}")

    def generar(self, titulo: str, periodo: Periodo, tableros: Sequence[Tablero], entregas) -> bytes:
        from weasyprint import HTML  # tarda en cargar y solo hace falta aquí
        contenido = self.html(titulo, periodo, tableros, entregas)
        with self._uno:
            return HTML(string=contenido, base_url=str(self._plantillas)).write_pdf()
