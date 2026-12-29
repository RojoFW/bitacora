"""Lee los logs con lector-logs, el programa de lector/. Va aparte y en Rust porque es lo único que gasta procesador de verdad,
y así un archivo malicioso no comparte proceso con el portal."""
import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from zoneinfo import ZoneInfo

from ..dominio.comprobacion import MALAS_AL_EMPEZAR, MAX_LINEA, Recuento
from ..dominio.errores import ArchivoDemasiadoGrande, ArchivoRechazado
from ..dominio.lectura import FECHA, MAX_TEXTO, Lector
from ..dominio.periodo import Mes

_PROGRAMA = "lector-logs"
_REVISAR_CADA = 1  # segundos
_MIB = 1024 * 1024


def _encargo(lector: Lector, actual: Mes, zona: ZoneInfo, maximo: int) -> str:
    return json.dumps({
        "zona": zona.key, "actual": [actual.anio, actual.numero], "fecha": lector.fecha, "campos": lector.todos, "auxiliares": lector.auxiliares,
        "requeridos": lector.requeridos, "patrones": [p.pattern for p in lector.patrones], "extraer": list(lector.extraer.items()),
        "reglas": [([(c, e.pattern) for c, e in r.si.items()], list(r.poner.items())) for r in lector.reglas],
        "guardar_fecha": FECHA, "max_texto": MAX_TEXTO, "max_linea": MAX_LINEA, "maximo": maximo, "malas_al_empezar": MALAS_AL_EMPEZAR})


def comprobar_lector(lector: Lector) -> str:
    """Qué hay mal escrito, si lo hay. Sus expresiones regulares no son exactamente las de Python."""
    encargo = _encargo(lector, Mes(2026, 1), ZoneInfo("UTC"), 0)
    return subprocess.run([_PROGRAMA, "--comprobar"], input=encargo, capture_output=True, encoding="utf-8").stderr.strip()


def leer_log(entrada: Path, salida: Path, lector: Lector, actual: Mes, zona: ZoneInfo, maximo: int,
             vigilar: Callable[[], None] = lambda: None) -> Recuento:
    """Deja en la salida un evento JSON por línea. El mes actual solo sirve para las fechas que no traen año.
    maximo: bytes ya descomprimidos. vigilar: se llama mientras lee; si lanza un error, se detiene."""
    p = subprocess.Popen([_PROGRAMA, entrada, salida], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    encargo: str | None = _encargo(lector, actual, zona, maximo)
    with p:
        try:
            while True:
                try:
                    resultado, error = p.communicate(encargo, timeout=_REVISAR_CADA)
                    break
                except subprocess.TimeoutExpired:
                    encargo = None  # ya está entregado
                    vigilar()
        except BaseException:
            p.kill()
            raise
    if p.returncode:
        raise RuntimeError(f"{_PROGRAMA} terminó con {p.returncode}: {error[:400]}")
    r = json.loads(resultado)
    if r["problema"] == "dañado":
        raise ArchivoRechazado("El archivo .gz está dañado o incompleto.")
    if r["problema"] == "grande":
        raise ArchivoDemasiadoGrande(f"El contenido del archivo supera el máximo de {maximo // _MIB} MB.")
    return Recuento(r["buenas"], r["malas"], {Mes(*map(int, m.split("-"))): n for m, n in r["meses"].items()}, tuple((n, m) for n, m in r["fallos"]), tuple(r["patrones"]))
