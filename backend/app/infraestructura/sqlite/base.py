import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from ...dominio.modelos import EN_CURSO, Estado
from .programados import Programados
from .repositorios import Ajustes, Avisos, Instituciones, Sesiones, Subidas, Usuarios
from .telegram import Envios, Vinculos

ESQUEMA = Path(__file__).with_name("esquema.sql")
# SQLite no puede quitar un NOT NULL: hay que rehacer la tabla
_AVISOS_SIN_ENTREGA = """
BEGIN IMMEDIATE;
CREATE TABLE avisos_nuevos (id INTEGER PRIMARY KEY AUTOINCREMENT, clase TEXT NOT NULL, tipo TEXT,
    institucion INTEGER REFERENCES instituciones(id), mes TEXT, detalle TEXT NOT NULL DEFAULT '', creado TEXT NOT NULL);
INSERT INTO avisos_nuevos SELECT id, clase, tipo, institucion, mes, detalle, creado FROM avisos;
DROP TABLE avisos;
ALTER TABLE avisos_nuevos RENAME TO avisos;
COMMIT;
"""


class TransaccionSQLite:
    def __init__(self, con: sqlite3.Connection):
        self.instituciones = Instituciones(con)
        self.usuarios = Usuarios(con)
        self.sesiones = Sesiones(con)
        self.subidas = Subidas(con)
        self.avisos = Avisos(con)
        self.ajustes = Ajustes(con)
        self.vinculos = Vinculos(con)
        self.envios = Envios(con)
        self.programados = Programados(con)


class BaseSQLite:
    def __init__(self, ruta: Path):
        self._ruta = ruta

    def preparar(self) -> None:
        self._ruta.parent.mkdir(parents=True, exist_ok=True)
        with self._conexion() as con:
            con.execute("PRAGMA journal_mode = WAL")
            con.executescript(ESQUEMA.read_text("utf-8"))
            # Bases creadas antes de la versión 2.2
            if "revision" not in {c["name"] for c in con.execute("PRAGMA table_info(subidas)")}:
                con.execute("ALTER TABLE subidas ADD COLUMN revision TEXT")

            # Bases creadas antes de la versión 2.4: los avisos eran siempre de una entrega
            if any(c["name"] == "mes" and c["notnull"] for c in con.execute("PRAGMA table_info(avisos)")):
                con.execute("PRAGMA foreign_keys = OFF")  # al borrar la tabla se perderían las lecturas
                con.executescript(_AVISOS_SIN_ENTREGA + ESQUEMA.read_text("utf-8"))  # y con él, sus índices

    def copiar_a(self, destino: Path) -> None:
        """Copia coherente aunque el portal esté escribiendo. Sin sesiones ni avisos en camino, para que al
        restaurar no revivan, y sin las subidas a medias o por confirmar: sus archivos todavía cambian."""
        for sufijo in ("", "-wal", "-shm", "-journal"):
            destino.with_name(destino.name + sufijo).unlink(missing_ok=True)
        with self._conexion() as con, closing(sqlite3.connect(destino)) as copia:
            con.backup(copia)
            pendientes = (*EN_CURSO, Estado.POR_CONFIRMAR)
            with copia:
                # Las que haya: puede ser una base que esta versión todavía no ha preparado
                for (tabla,) in copia.execute("SELECT name FROM sqlite_master WHERE name IN ('sesiones', 'envios')").fetchall():
                    copia.execute(f"DELETE FROM {tabla}")
                copia.execute(f"UPDATE subidas SET estado = ? WHERE estado IN ({', '.join('?' * len(pendientes))})",
                              (Estado.CANCELADA, *pendientes))
            copia.execute("PRAGMA journal_mode = DELETE")  # un solo archivo
            copia.execute("VACUUM")
            if (estado := copia.execute("PRAGMA integrity_check").fetchone()[0]) != "ok":
                raise sqlite3.DatabaseError(estado)

    @contextmanager
    def transaccion(self) -> Iterator[TransaccionSQLite]:
        """Se confirma al salir y se revierte si hay un error."""
        with self._conexion() as con, con:
            # IMMEDIATE: lo que se lee sigue siendo cierto cuando se escribe
            con.execute("BEGIN IMMEDIATE")
            yield TransaccionSQLite(con)

    @contextmanager
    def _conexion(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self._ruta, timeout=15)
        try:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys = ON")
            yield con
        finally:
            con.close()
