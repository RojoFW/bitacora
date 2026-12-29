"""Copias de seguridad en una carpeta del servidor.

  dias/<AAAA-MM-DD_HHMMSS>/   portal.sqlite3, configuracion.env y manifiesto.json, con la suma de cada archivo
  eventos/                    los Parquet, comunes a todas las copias: el de una entrega vigente ya no cambia

Una copia se prepara con otro nombre y aparece en dias/ cuando está completa y comprobada."""
import contextlib
import datetime as dt
import errno
import fcntl
import hashlib
import json
import logging
import os
import shutil
import sqlite3
import time
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..dominio.copias import Copia, Motivo
from ..dominio.errores import CopiaFallida, Ocupado
from ..dominio.modelos import Estado
from .eventos import ruta_de
from .sqlite.base import BaseSQLite

log = logging.getLogger("portal.copias")
MARCA = ".portal-copias"  # la pone el instalador: si falta, el disco no está conectado
BASE, EVENTOS, MANIFIESTO, CONFIGURACION = "portal.sqlite3", "eventos", "manifiesto.json", "configuracion.env"
_NOMBRE = "%Y-%m-%d_%H%M%S"
_PARCIAL = ".parcial-"
_LIBRE_MINIMO = 1024 ** 3  # para que el portal siga funcionando si comparten disco
_TROZO = 1024 * 1024
_INTENTOS = 5
# Lo que se sustituye al restaurar. Los -wal y -shm pertenecen a la base anterior
_DATOS = (BASE, f"{BASE}-wal", f"{BASE}-shm", EVENTOS, "entrada")
_COMPLETO = ".completo"

type Sumas = dict[str, dict]  # ruta relativa → {"sha256": …, "bytes": …}


class CopiasEnDisco:
    """Cumple AlmacenDeCopias."""

    def __init__(self, datos: Path, destino: Path, version: str = "", espera: float = 1):
        self._datos, self._destino, self._version, self._espera = datos, destino, version, espera
        self._dias = destino / "dias"
        self._nuevo, self._anterior, self._descarte = (datos / f"restauracion-{n}" for n in ("nuevo", "anterior", "descarte"))

    # --- Consultar ---

    def listar(self) -> list[Copia]:
        with _con_mensaje():
            self._exigir_destino()
            if not self._dias.exists():
                return []
            return [self._leer(d) for d in self._dias.iterdir() if d.is_dir() and _momento(d.name)]

    def _leer(self, carpeta: Path) -> Copia:
        momento = _momento(carpeta.name)
        try:
            m = self._manifiesto(carpeta.name)
            return Copia(carpeta.name, dt.datetime.fromisoformat(m["momento"]), Motivo(m["motivo"]),
                         m["instituciones"], m["entregas"], m["eventos"])
        except (CopiaFallida, KeyError, ValueError, TypeError):
            return Copia(carpeta.name, momento.astimezone())

    def _manifiesto(self, id: str) -> dict:
        try:
            m = json.loads((self._dias / id / MANIFIESTO).read_text("utf-8"))
            _numeros(m["version"])
            for sumas in (m["archivos"], m["eventos_guardados"]):
                for ruta, s in sumas.items():
                    if Path(ruta).is_absolute() or ".." in Path(ruta).parts or not isinstance(s["sha256"], str) or not isinstance(s["bytes"], int):
                        raise ValueError(ruta)
            return m
        except (FileNotFoundError, ValueError, KeyError, TypeError, AttributeError):
            raise CopiaFallida("La copia está dañada: falta su manifiesto o no se puede leer.") from None

    # --- Copiar ---

    def crear(self, momento: dt.datetime, motivo: Motivo) -> Copia | None:
        with self._turno(), _con_mensaje():
            self._exigir_destino()
            if not (self._datos / BASE).exists():
                return None
            id = momento.strftime(_NOMBRE)
            parcial, final = self._dias / f"{_PARCIAL}{id}", self._dias / id
            if final.exists():
                raise CopiaFallida("Ya hay una copia de este mismo segundo. Vuelve a intentarlo.")
            _carpeta(self._dias)
            self._limpiar_parciales()
            _carpeta(parcial)
            try:
                copia = self._crear(parcial, id, momento, motivo)
                parcial.rename(final)
                _asegurar(self._dias)
            finally:
                shutil.rmtree(parcial, ignore_errors=True)
            return copia

    def _crear(self, parcial: Path, id: str, momento: dt.datetime, motivo: Motivo) -> Copia:
        conocidas = self._sumas_conocidas()
        local = self._datos / "copia.sqlite3"  # en una carpeta de red SQLite no es de fiar
        try:
            for intento in range(_INTENTOS):
                self._exigir_espacio(self._datos, (self._datos / BASE).stat().st_size)
                try:
                    BaseSQLite(self._datos / BASE).copiar_a(local)
                    with BaseSQLite(local).transaccion() as t:
                        instituciones, vigentes = len(t.instituciones.todas()), t.subidas.con_estado([Estado.LISTO])
                except sqlite3.DatabaseError as e:
                    raise CopiaFallida(f"No se pudo leer la base de datos del portal: {e}.") from e
                rutas = [str(ruta_de(s)) for s in vigentes]
                try:
                    eventos = {r: self._guardar_eventos(r, conocidas.get(r)) for r in rutas}
                    break
                except FileNotFoundError as e:
                    if not Path(e.filename or "").is_relative_to(self._datos):
                        raise
                    # Mientras se copiaba se reemplazó o se borró esa entrega: vale el estado de ahora
                    if intento == _INTENTOS - 1:
                        raise CopiaFallida(f"Faltan los eventos de una entrega guardada ({Path(e.filename).name}). "
                                           "Restaura una copia anterior.") from e
                    time.sleep(self._espera)
            self._exigir_espacio(self._destino, local.stat().st_size)
            archivos = {BASE: _copiar(local, parcial / BASE)}
        finally:
            _borrar_base(local)
        if (configuracion := self._destino / CONFIGURACION).exists():
            archivos[CONFIGURACION] = _copiar(configuracion, parcial / CONFIGURACION)
        copia = Copia(id, momento, motivo, instituciones, len(vigentes), sum(s.eventos for s in vigentes))
        _escribir(parcial / MANIFIESTO, json.dumps({
            "version": self._version, "momento": momento.isoformat(timespec="seconds"), "motivo": motivo,
            "instituciones": instituciones, "entregas": copia.entregas, "eventos": copia.eventos,
            "archivos": archivos, "eventos_guardados": eventos}, indent=1))
        for ruta, suma in archivos.items():
            _exigir_suma(parcial / ruta, suma)
        return copia

    def _guardar_eventos(self, ruta: str, conocida: dict | None) -> dict:
        """Copia el archivo si no está ya o si el que está se ha dañado."""
        origen, destino = self._datos / EVENTOS / ruta, self._destino / EVENTOS / ruta
        if conocida and destino.exists() and _suma(destino) == conocida:
            return conocida
        self._exigir_espacio(self._destino, origen.stat().st_size)
        _carpeta(destino.parent, hasta=self._destino)
        parcial = destino.with_suffix(".parte")
        suma = _copiar(origen, parcial)
        _exigir_suma(parcial, suma)
        parcial.replace(destino)
        _asegurar(destino.parent)
        return suma

    def _sumas_conocidas(self) -> Sumas:
        conocidas: Sumas = {}
        for copia in self.listar():
            with contextlib.suppress(CopiaFallida):
                conocidas |= self._manifiesto(copia.id)["eventos_guardados"]
        return conocidas

    # --- Retirar ---

    def borrar(self, copias: Iterable[Copia]) -> None:
        with self._turno(), _con_mensaje():
            self._exigir_destino()
            for c in copias:
                # Primero deja de ser una copia: así no puede quedar una a medio borrar
                retirada = (self._dias / c.id).rename(self._dias / f"{_PARCIAL}{c.id}")
                shutil.rmtree(retirada)
            usados = self._sumas_conocidas()
            raiz = self._destino / EVENTOS
            for archivo in [a for a in raiz.rglob("*") if a.is_file()]:
                if str(archivo.relative_to(raiz)) not in usados:
                    archivo.unlink()
            for carpeta in sorted((c for c in raiz.rglob("*") if c.is_dir()), reverse=True):
                with contextlib.suppress(OSError):  # no está vacía
                    carpeta.rmdir()

    def _limpiar_parciales(self) -> None:
        for resto in self._dias.glob(f"{_PARCIAL}*"):
            shutil.rmtree(resto)

    # --- Restaurar ---

    def comprobar(self, copia: Copia) -> None:
        with _con_mensaje():
            m = self._manifiesto(copia.id)
            self._exigir_version(m["version"])
            for origen, _, suma in self._contenido(copia.id, m):
                _exigir_suma(origen, suma)

    def restaurar(self, copia: Copia) -> None:
        """Prepara los datos aparte y solo entonces los cambia por los actuales. El portal tiene que estar parado."""
        with self._turno(), _con_mensaje():
            self._deshacer()
            m = self._manifiesto(copia.id)
            self._exigir_version(m["version"])
            contenido = list(self._contenido(copia.id, m))
            self._exigir_espacio(self._datos, sum(s["bytes"] for *_, s in contenido))
            try:
                (self._nuevo / EVENTOS).mkdir(parents=True)
                for origen, ruta, suma in contenido:
                    destino = self._nuevo / ruta
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    if not origen.exists() or _copiar(origen, destino) != suma:
                        raise CopiaFallida(f"La copia está dañada: {origen.name} no es el que se guardó.")
                self._exigir_base(self._nuevo)
                self._cambiar()
            finally:
                shutil.rmtree(self._nuevo, ignore_errors=True)

    def recuperar(self) -> None:
        """Al arrancar: si el servidor se apagó en mitad de una restauración, vuelve al estado anterior."""
        if self._anterior.exists() or self._descarte.exists():
            with contextlib.suppress(Ocupado), self._turno():
                self._deshacer()

    def _contenido(self, id: str, manifiesto: dict) -> Iterator[tuple[Path, str, dict]]:
        if BASE not in manifiesto["archivos"]:
            raise CopiaFallida("La copia está dañada: no incluye la base de datos.")
        yield self._dias / id / BASE, BASE, manifiesto["archivos"][BASE]
        for ruta, suma in manifiesto["eventos_guardados"].items():
            yield self._destino / EVENTOS / ruta, f"{EVENTOS}/{ruta}", suma

    def _exigir_base(self, raiz: Path) -> None:
        """La base se abre con esta versión y no le falta ningún archivo de eventos."""
        try:
            base = BaseSQLite(raiz / BASE)
            base.preparar()
            with base.transaccion() as t:
                vigentes = t.subidas.con_estado([Estado.LISTO])
        except sqlite3.DatabaseError as e:
            raise CopiaFallida(f"La copia está dañada: su base de datos no se puede abrir ({e}).") from e
        if any(not (raiz / EVENTOS / ruta_de(s)).exists() for s in vigentes):
            raise CopiaFallida("La copia está dañada: le faltan eventos.")

    def _cambiar(self) -> None:
        try:
            self._anterior.mkdir()
            for n in _DATOS:
                if (self._datos / n).exists():
                    (self._datos / n).rename(self._anterior / n)
            _escribir(self._anterior / _COMPLETO, "")
            for n in _DATOS:
                if (self._nuevo / n).exists():
                    (self._nuevo / n).rename(self._datos / n)
            _asegurar(self._datos)
            self._anterior.rename(self._descarte)  # desde aquí, la restauración está hecha
        except BaseException:
            self._deshacer()
            raise
        shutil.rmtree(self._descarte, ignore_errors=True)

    def _deshacer(self) -> None:
        """Devuelve los datos anteriores si el cambio no terminó. Si también se interrumpe, se puede repetir."""
        if self._anterior.exists():
            if (self._anterior / _COMPLETO).exists():  # todos se habían apartado: los que hay en su sitio son de la copia
                for n in _DATOS:
                    _quitar(self._datos / n)
                (self._anterior / _COMPLETO).unlink()
            for n in _DATOS:
                if (self._anterior / n).exists():
                    (self._anterior / n).rename(self._datos / n)
            shutil.rmtree(self._anterior)
            log.warning("la restauración no terminó: se conserva el estado anterior")
        for resto in (self._nuevo, self._descarte):
            shutil.rmtree(resto, ignore_errors=True)

    # --- Comprobaciones ---

    def _exigir_destino(self) -> None:
        if not (self._destino / MARCA).exists():
            raise CopiaFallida("La carpeta de copias no está disponible. Si es un disco externo o de red, conéctalo y ejecuta ./portal.sh instalar.")

    def _exigir_version(self, version: str) -> None:
        if _numeros(version) > _numeros(self._version) > ():
            raise CopiaFallida(f"La copia es de la versión {version}, más nueva que esta ({self._version}). Instala primero esa versión.")

    @staticmethod
    def _exigir_espacio(donde: Path, necesario: int) -> None:
        if shutil.disk_usage(donde).free < necesario + _LIBRE_MINIMO:
            raise OSError(errno.ENOSPC, "")

    @contextlib.contextmanager
    def _turno(self) -> Iterator[None]:
        """Una operación a la vez, también entre procesos. Si el proceso muere, el sistema libera el turno."""
        self._datos.mkdir(parents=True, exist_ok=True)
        with open(self._datos / "copias.turno", "w") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Ocupado("Hay otra copia o restauración en marcha. Espera a que termine.") from None
            yield


@contextlib.contextmanager
def _con_mensaje() -> Iterator[None]:
    try:
        yield
    except OSError as e:
        log.warning("%s", e)
        raise CopiaFallida({
            errno.ENOSPC: "No queda espacio suficiente en el disco.", errno.EDQUOT: "No queda espacio suficiente en el disco.",
            errno.EACCES: "El portal no tiene permiso para escribir en la carpeta de copias.",
            errno.EPERM: "El portal no tiene permiso para escribir en la carpeta de copias.",
            errno.EROFS: "La carpeta de copias es de solo lectura.",
        }.get(e.errno, "La carpeta de copias no responde. Comprueba que el disco esté conectado y ejecuta ./portal.sh instalar.")) from e


def _momento(nombre: str) -> dt.datetime | None:
    try:
        return dt.datetime.strptime(nombre, _NOMBRE)
    except ValueError:
        return None


def _numeros(version: str) -> tuple[int, ...]:
    """Sin el nombre de la empresa: «3.0-empresa» es la 3.0."""
    return tuple(int(n) for n in version.partition("-")[0].split(".") if n.isdigit())


def _suma(archivo: Path) -> dict:
    with open(archivo, "rb") as f:
        return {"sha256": hashlib.file_digest(f, "sha256").hexdigest(), "bytes": f.tell()}


def _exigir_suma(archivo: Path, suma: dict) -> None:
    if not archivo.exists() or _suma(archivo) != suma:
        raise CopiaFallida(f"La copia está dañada: {archivo.name} no es el que se guardó.")


def _copiar(origen: Path, destino: Path) -> dict:
    """Devuelve la suma de lo leído."""
    suma, n = hashlib.sha256(), 0
    with open(origen, "rb") as o, open(destino, "wb", opener=_privado) as d:
        while trozo := o.read(_TROZO):
            suma.update(trozo)
            n += len(trozo)
            d.write(trozo)
        d.flush()
        os.fsync(d.fileno())
    return {"sha256": suma.hexdigest(), "bytes": n}


def _escribir(destino: Path, texto: str) -> None:
    with open(destino, "w", encoding="utf-8", opener=_privado) as d:
        d.write(texto)
        d.flush()
        os.fsync(d.fileno())


def _privado(ruta: str, modo: int) -> int:
    return os.open(ruta, modo, 0o600)


def _carpeta(ruta: Path, hasta: Path | None = None) -> None:
    """La crea, con las que falten hasta la indicada, solo para el usuario del portal."""
    if hasta and ruta != hasta:
        _carpeta(ruta.parent, hasta)
    ruta.mkdir(mode=0o700, exist_ok=True)


def _asegurar(carpeta: Path) -> None:
    """Que el cambio de nombre llegue al disco. Hay carpetas de red que no lo admiten."""
    with contextlib.suppress(OSError):
        fd = os.open(carpeta, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _quitar(ruta: Path) -> None:
    if ruta.is_dir():
        shutil.rmtree(ruta)
    else:
        ruta.unlink(missing_ok=True)


def _borrar_base(ruta: Path) -> None:
    for sufijo in ("", "-wal", "-shm", "-journal"):
        ruta.with_name(ruta.name + sufijo).unlink(missing_ok=True)
