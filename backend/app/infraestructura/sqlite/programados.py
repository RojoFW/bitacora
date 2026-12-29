"""Informes que se envían solos."""
from ...dominio.periodo import Mes
from ...dominio.programados import Programado
from .repositorios import _Repositorio


class Programados(_Repositorio):
    def todos(self) -> list[Programado]:
        return [Programado(f["id"], f["dia"], f["usuario"], f["correo"], f["institucion"], Mes.leer(f["ultimo"]), f["fallo"])
                for f in self._con.execute("SELECT * FROM programados ORDER BY dia, rowid")]

    def crear(self, p: Programado) -> None:
        self._con.execute("INSERT INTO programados (id, dia, usuario, correo, institucion, ultimo) VALUES (?, ?, ?, ?, ?, ?)",
                          (p.id, p.dia, p.usuario, p.correo, p.institucion, str(p.ultimo)))

    def guardar(self, p: Programado) -> None:
        self._con.execute("UPDATE programados SET dia = ?, ultimo = ?, fallo = ? WHERE id = ?", (p.dia, str(p.ultimo), p.fallo, p.id))

    def traspasar_correos(self, de: int, a: int) -> int:
        return self._con.execute("UPDATE programados SET usuario = ? WHERE usuario = ? AND correo IS NOT NULL", (a, de)).rowcount

    def anotar(self, id: str, ultimo: Mes, fallo: str) -> None:
        self._con.execute("UPDATE programados SET ultimo = ?, fallo = ? WHERE id = ?", (str(ultimo), fallo, id))

    def borrar(self, id: str) -> None:
        self._con.execute("DELETE FROM programados WHERE id = ?", (id,))
