"""Cuentas de Telegram asociadas y avisos en camino."""
import datetime as dt
import sqlite3
from collections.abc import Sequence

from ...dominio.modelos import Usuario
from ...dominio.telegram import Cuenta, Vinculo
from .repositorios import _Repositorio, _sello, _usuario


def _vinculo(f: sqlite3.Row) -> Vinculo:
    return Vinculo(f["usuario"], Cuenta(f["alias"], f["cuenta"], f["nombre"]), f["desde"], f["ultimo_aviso"])


class Vinculos(_Repositorio):
    def activos(self) -> list[Vinculo]:
        return [_vinculo(f) for f in self._con.execute("SELECT * FROM vinculos WHERE desde IS NOT NULL ORDER BY usuario")]

    def con_usuario(self) -> list[tuple[Usuario, Vinculo]]:
        return [(_usuario(f), self.de_usuario(f["id"])) for f in self._con.execute(
            "SELECT u.* FROM usuarios u JOIN vinculos v ON v.usuario = u.id ORDER BY u.institucion IS NOT NULL, u.usuario")]

    def de_usuario(self, usuario: int) -> Vinculo | None:
        f = self._con.execute("SELECT * FROM vinculos WHERE usuario = ?", (usuario,)).fetchone()
        return _vinculo(f) if f else None

    def asociar(self, usuario: int, cuenta: Cuenta) -> None:
        """Si es la misma persona, conserva la conversación."""
        self._insertar("INSERT INTO vinculos (usuario, alias, cuenta, nombre) VALUES (?, ?, ?, ?) ON CONFLICT (usuario) DO UPDATE SET "
                       "desde = CASE WHEN cuenta = excluded.cuenta THEN desde END, "
                       "alias = excluded.alias, cuenta = excluded.cuenta, nombre = excluded.nombre",
                       (usuario, cuenta.alias, cuenta.numero, cuenta.nombre), f"@{cuenta.alias} ya está asociado a otro usuario.")

    def reconocer(self, numero: int, alias: str, ahora: dt.datetime) -> Usuario | None:
        """Por su número o, si aún no se conoce, por el alias. Al empezar solo se envían los avisos posteriores."""
        f = self._con.execute("SELECT * FROM vinculos WHERE cuenta = ? OR (cuenta IS NULL AND alias = ?) ORDER BY cuenta IS NULL",
                              (numero, alias)).fetchone()
        if not f:
            return None
        if f["desde"] is None:
            self._con.execute("UPDATE vinculos SET cuenta = ?, desde = ?, ultimo_aviso = (SELECT COALESCE(MAX(id), 0) FROM avisos) "
                              "WHERE usuario = ?", (numero, _sello(ahora), f["usuario"]))
        return _usuario(self._con.execute("SELECT * FROM usuarios WHERE id = ?", (f["usuario"],)).fetchone())

    def desactivar(self, v: Vinculo) -> None:
        """Hasta que vuelva a escribir. Si entretanto se asoció otra cuenta, no se toca."""
        if self._con.execute("UPDATE vinculos SET desde = NULL WHERE usuario = ? AND cuenta = ?", (v.usuario, v.cuenta.numero)).rowcount:
            self._con.execute("DELETE FROM envios WHERE usuario = ?", (v.usuario,))

    def borrar(self, usuario: int) -> None:
        """Con él se van sus avisos en camino."""
        self._con.execute("DELETE FROM vinculos WHERE usuario = ?", (usuario,))


class Envios(_Repositorio):
    def pendiente(self, usuario: int) -> tuple[str, list[int]]:
        filas = self._con.execute("SELECT lote, aviso FROM envios WHERE usuario = ? ORDER BY aviso", (usuario,)).fetchall()
        return (filas[0]["lote"], [f["aviso"] for f in filas]) if filas else ("", [])

    def crear(self, lote: str, usuario: int, avisos: Sequence[int]) -> None:
        self._con.executemany("INSERT INTO envios VALUES (?, ?, ?)", [(lote, usuario, a) for a in avisos])
        self._con.execute("UPDATE vinculos SET ultimo_aviso = ? WHERE usuario = ?", (max(avisos), usuario))

    def terminar(self, lote: str) -> None:
        self._con.execute("DELETE FROM envios WHERE lote = ?", (lote,))
