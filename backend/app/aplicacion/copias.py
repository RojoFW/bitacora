"""Copias de seguridad: una cada madrugada, las que se pidan a mano y la restauración, que se hace con el portal parado."""
import logging

from ..dominio.copias import Copia, Motivo, sobrantes, toca
from ..dominio.errores import ErrorPortal, NoEncontrado, Ocupado
from ..dominio.modelos import ClaseAviso
from .puertos import AbrirTransaccion, AlmacenDeCopias, Reloj

log = logging.getLogger("portal.copias")


class ServicioDeCopias:
    def __init__(self, transaccion: AbrirTransaccion, almacen: AlmacenDeCopias, reloj: Reloj):
        self._transaccion, self._almacen, self._reloj = transaccion, almacen, reloj

    def revisar(self) -> None:
        """Hace la copia del día si falta. Si no puede, lo dice en la campana y lo reintenta en la siguiente revisión."""
        try:
            if toca(self._reloj(), self._almacen.listar()):
                self.copiar(Motivo.DIARIA)
        except Ocupado:
            return  # hay otra en marcha: se comprueba en la siguiente
        except Exception as e:
            log.error("no se pudo hacer la copia de seguridad: %s", e, exc_info=not isinstance(e, ErrorPortal))
            motivo = str(e) if isinstance(e, ErrorPortal) else "Error inesperado. Consulta el registro del servidor."
            with self._transaccion() as t:
                t.avisos.crear(ClaseAviso.COPIA_FALLIDA, None, self._reloj(), motivo)
        else:
            with self._transaccion() as t:
                t.avisos.retirar([ClaseAviso.COPIA_FALLIDA], None)

    def copiar(self, motivo: Motivo) -> Copia | None:
        """None: el portal todavía no tiene datos."""
        copia = self._almacen.crear(self._reloj(), motivo)
        # Antes de restaurar no se borra ninguna: podría ser la elegida
        if copia and motivo is not Motivo.ANTES_DE_RESTAURAR:
            self._almacen.borrar(sobrantes(self._almacen.listar()))
        return copia

    def listar(self) -> list[Copia]:
        """De la más reciente a la más antigua."""
        return sorted(self._almacen.listar(), key=lambda c: c.id, reverse=True)

    def comprobar(self, id: str) -> None:
        self._almacen.comprobar(self._buscar(id))

    def restaurar(self, id: str) -> None:
        self._almacen.restaurar(self._buscar(id))

    def _buscar(self, id: str) -> Copia:
        copia = next((c for c in self._almacen.listar() if c.id == id), None)
        if not copia:
            raise NoEncontrado("Esa copia no existe.")
        return copia
