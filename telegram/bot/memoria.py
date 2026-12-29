"""Lo que hay que recordar para que un reinicio no pierda ni repita nada. Sin contenido de los logs."""
import json
import sqlite3
import threading
import time
from pathlib import Path

_DIA = 86400
_ESQUEMA = """
CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS entrantes (id INTEGER PRIMARY KEY, datos TEXT NOT NULL);  -- recibidos y sin terminar de atender
CREATE TABLE IF NOT EXISTS lotes (lote TEXT PRIMARY KEY, cuando REAL NOT NULL);      -- avisos ya entregados
"""


class Memoria:
    def __init__(self, ruta: Path, ahora=time.time):
        self._con = sqlite3.connect(ruta, check_same_thread=False, isolation_level=None)
        self._con.row_factory = sqlite3.Row
        self._con.executescript("PRAGMA journal_mode = WAL;" + _ESQUEMA)
        self._candado, self._ahora = threading.Lock(), ahora

    def _hacer(self, *ordenes: tuple[str, tuple]) -> list[sqlite3.Row]:
        with self._candado:
            self._con.execute("BEGIN IMMEDIATE")
            try:
                for sql, valores in ordenes:
                    filas = self._con.execute(sql, valores).fetchall()
            except BaseException:
                self._con.execute("ROLLBACK")
                raise
            self._con.execute("COMMIT")
            return filas

    # --- Mensajes recibidos ---

    def siguiente(self) -> int | None:
        """Tras una semana sin mensajes Telegram vuelve a numerar al azar: un número viejo ocultaría los nuevos.
        A los dos días ya no hace falta, porque Telegram solo guarda lo pendiente 24 horas."""
        d = {f["clave"]: f["valor"] for f in self._hacer(("SELECT * FROM ajustes", ()))}
        return d["ultimo"] + 1 if "ultimo" in d and self._ahora() - d["cuando"] < 2 * _DIA else None

    def recibir(self, novedad: dict) -> None:
        self._hacer(("INSERT OR IGNORE INTO entrantes VALUES (?, ?)", (novedad["update_id"], json.dumps(novedad))),
                    ("INSERT OR REPLACE INTO ajustes VALUES ('ultimo', ?), ('cuando', ?)", (novedad["update_id"], int(self._ahora()))))

    def atendido(self, id: int) -> None:
        self._hacer(("DELETE FROM entrantes WHERE id = ?", (id,)))

    def sin_atender(self) -> list[dict]:
        return [json.loads(f["datos"]) for f in self._hacer(("SELECT datos FROM entrantes ORDER BY id", ()))]

    # --- Avisos entregados ---

    def entregado(self, lote: str) -> bool:
        return bool(self._hacer(("SELECT 1 FROM lotes WHERE lote = ?", (lote,))))

    def anotar_entregado(self, lote: str) -> None:
        self._hacer(("DELETE FROM lotes WHERE cuando < ?", (self._ahora() - 90 * _DIA,)),
                    ("INSERT OR IGNORE INTO lotes VALUES (?, ?)", (lote, self._ahora())))
