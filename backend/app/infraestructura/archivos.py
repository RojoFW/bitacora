import shutil
from collections.abc import AsyncIterator
from pathlib import Path
from zoneinfo import ZoneInfo

from ..dominio.comprobacion import Recuento
from ..dominio.errores import ArchivoDemasiadoGrande, DatosNoValidos, SinEspacio
from ..dominio.lectura import Lector
from ..dominio.modelos import Subida
from ..dominio.periodo import Mes
from .lector import leer_log

_MIB = 1024 * 1024
_LIBRE_MINIMO = 1024 * _MIB  # para que la base de datos siga funcionando
_REVISAR_CADA = 64 * _MIB
_VECES_DESCOMPRIMIDO = 5  # un .gz pequeño puede ocupar miles de veces más al abrirlo


class ArchivosEnDisco:
    """Archivos temporales de cada subida: el que llega y los eventos que se leen de él."""

    def __init__(self, raiz: Path, maximo: int, zona: ZoneInfo):
        self._raiz, self._maximo, self._zona = raiz, maximo, zona
        raiz.mkdir(parents=True, exist_ok=True)

    async def recibir(self, subida: Subida, trozos: AsyncIterator[bytes], anunciado: int) -> None:
        if not anunciado:
            raise DatosNoValidos("El archivo está vacío o no indica su tamaño.")
        self._exigir_tamano(anunciado)
        entrada = self._entrada(subida)
        # Conviven el original, los eventos leídos y los guardados
        self._exigir_espacio(anunciado * 3)
        recibido = revisado = 0
        with open(entrada, "wb") as f:
            async for trozo in trozos:
                recibido += len(trozo)
                self._exigir_tamano(recibido)
                if recibido - revisado > _REVISAR_CADA:  # puede haber otras subidas a la vez
                    self._exigir_espacio(0)
                    revisado = recibido
                f.write(trozo)
        if not recibido:
            raise DatosNoValidos("El archivo está vacío.")

    def leer(self, subida: Subida, lector: Lector, actual: Mes) -> tuple[Path, Recuento]:
        """Convierte el original en eventos, lo borra y devuelve el resultado."""
        entrada, leido = self._entrada(subida), self._leido(subida)
        recuento = leer_log(entrada, leido, lector, actual, self._zona, self._maximo * _VECES_DESCOMPRIMIDO, lambda: self._exigir_espacio(0))
        entrada.unlink()  # puede ocupar varios GB
        return leido, recuento

    def limpiar_temporales(self, subida: Subida) -> None:
        self._entrada(subida).unlink(missing_ok=True)
        self._leido(subida).unlink(missing_ok=True)

    def _exigir_tamano(self, n: int) -> None:
        if n > self._maximo:
            raise ArchivoDemasiadoGrande(f"El archivo supera el máximo de {self._maximo // _MIB} MB.")

    def _exigir_espacio(self, necesario: int) -> None:
        if shutil.disk_usage(self._raiz).free < necesario + _LIBRE_MINIMO:
            raise SinEspacio("No queda espacio suficiente en el servidor para este archivo.")

    def _entrada(self, s: Subida) -> Path:
        return self._raiz / f"{s.id}.original"

    def _leido(self, s: Subida) -> Path:
        return self._raiz / f"{s.id}.eventos"
