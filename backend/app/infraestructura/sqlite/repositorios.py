"""Traducen entre filas y modelos del dominio. Aquí vive todo el SQL."""
import datetime as dt
import json
import secrets
import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import asdict

from ...dominio.errores import Conflicto
from ...dominio.modelos import EN_CURSO, SOLO_INSTITUCION, Aviso, ClaseAviso, Entrega, Estado, Institucion, Revision, Subida, Usuario
from ...dominio.periodo import Mes

_ENTREGA = "tipo IS ? AND institucion IS ? AND mes IS ?"  # IS: los avisos del portal no tienen entrega
_MAX_AVISOS = 200
_HASTA_RESOLVERSE = "('vencido', 'copia_fallida')"  # siguen a la vista aunque se hayan leído


def _clave(e: Entrega | None) -> tuple[str, int, str] | tuple[None, None, None]:
    return (e.tipo, e.institucion, str(e.mes)) if e else (None, None, None)


def _entrega(f: sqlite3.Row) -> Entrega:
    return Entrega(f["tipo"], f["institucion"], Mes.leer(f["mes"]))


def _marcas(valores: Sequence) -> str:
    return ", ".join("?" * len(valores))


def _sello(momento: dt.datetime) -> str:
    return momento.isoformat(timespec="seconds")


class _Repositorio:
    def __init__(self, con: sqlite3.Connection):
        self._con = con

    def _insertar(self, sql: str, valores: tuple, si_existe: str) -> int:
        try:
            return self._con.execute(sql, valores).lastrowid
        except sqlite3.IntegrityError as e:
            if e.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                raise Conflicto(si_existe) from None
            raise


class Instituciones(_Repositorio):
    def todas(self) -> list[Institucion]:
        return [self._leer(f) for f in self._con.execute("SELECT * FROM instituciones ORDER BY nombre")]

    def buscar(self, id: int) -> Institucion | None:
        f = self._con.execute("SELECT * FROM instituciones WHERE id = ?", (id,)).fetchone()
        return self._leer(f) if f else None

    def crear(self, nombre: str, creada: dt.datetime) -> int:
        id = secrets.randbelow(900_000_000) + 100_000_000
        return self._insertar("INSERT INTO instituciones VALUES (?, ?, ?)", (id, nombre, _sello(creada)),
                              "Esa institución ya existe.")

    @staticmethod
    def _leer(f: sqlite3.Row) -> Institucion:
        return Institucion(f["id"], f["nombre"], dt.datetime.fromisoformat(f["creada"]))


def _usuario(f: sqlite3.Row | None) -> Usuario | None:
    return Usuario(f["id"], f["usuario"], f["clave"], f["institucion"], bool(f["cambiar_clave"])) if f else None


class Usuarios(_Repositorio):
    def buscar(self, usuario: str) -> Usuario | None:
        return _usuario(self._con.execute("SELECT * FROM usuarios WHERE usuario = ?", (usuario,)).fetchone())

    def buscar_id(self, id: int) -> Usuario | None:
        return _usuario(self._con.execute("SELECT * FROM usuarios WHERE id = ?", (id,)).fetchone())

    def de_instituciones(self) -> list[Usuario]:
        return [_usuario(f) for f in self._con.execute(
            "SELECT * FROM usuarios WHERE institucion IS NOT NULL ORDER BY usuario COLLATE NOCASE")]

    def administradores(self) -> list[Usuario]:
        return [_usuario(f) for f in self._con.execute("SELECT * FROM usuarios WHERE institucion IS NULL ORDER BY id")]

    def crear(self, usuario: str, clave: str, institucion: int | None) -> int:
        """Lo que pasó antes de su alta no es nuevo para quien llega; los plazos y los atrasos sí le tocan."""
        id = self._insertar("INSERT INTO usuarios (usuario, clave, institucion) VALUES (?, ?, ?)",
                            (usuario, clave, institucion), "Ese usuario ya existe.")
        self._con.execute("INSERT INTO leidos (usuario, aviso) SELECT ?, id FROM avisos "
                          "WHERE clase IN ('entregado', 'rechazado') AND (? IS NULL OR institucion = ?)", (id, institucion, institucion))
        return id

    def cambiar_clave(self, id: int, clave: str, temporal: bool) -> None:
        self._con.execute("UPDATE usuarios SET clave = ?, cambiar_clave = ? WHERE id = ?", (clave, temporal, id))

    def borrar(self, id: int) -> None:
        self._con.execute("UPDATE subidas SET autor = NULL WHERE autor = ?", (id,))
        self._con.execute("DELETE FROM usuarios WHERE id = ?", (id,))  # y con él, sus sesiones y lecturas


class Sesiones(_Repositorio):
    def abrir(self, huella: str, usuario: int, vence: float) -> None:
        self._con.execute("INSERT INTO sesiones VALUES (?, ?, ?)", (huella, usuario, vence))

    def usuario(self, huella: str, ahora: float) -> Usuario | None:
        return _usuario(self._con.execute(
            "SELECT u.* FROM sesiones s JOIN usuarios u ON u.id = s.usuario WHERE s.token = ? AND s.vence > ?",
            (huella, ahora)).fetchone())

    def cerrar(self, huella: str) -> None:
        self._con.execute("DELETE FROM sesiones WHERE token = ?", (huella,))

    def cerrar_todas(self, usuario: int, salvo: str = "") -> None:
        self._con.execute("DELETE FROM sesiones WHERE usuario = ? AND token != ?", (usuario, salvo))

    def retirar_vencidas(self, ahora: float) -> None:
        self._con.execute("DELETE FROM sesiones WHERE vence <= ?", (ahora,))


def _revision(texto: str | None) -> Revision | None:
    return Revision(**{c: tuple(v) if isinstance(v, list) else v for c, v in json.loads(texto).items()}) if texto else None


class Subidas(_Repositorio):
    def crear(self, subida: Subida, creada: dt.datetime) -> None:
        self._insertar("INSERT INTO subidas (id, tipo, institucion, mes, estado, autor, creada) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (subida.id, *_clave(subida.entrega), subida.estado, subida.autor, _sello(creada)),
                       "Ya hay una subida en curso. Espera a que termine.")

    def buscar(self, id: str) -> Subida | None:
        return next(iter(self._leer("id = ?", (id,))), None)

    def vigente(self, entrega: Entrega) -> Subida | None:
        return next(iter(self._leer(f"{_ENTREGA} AND estado = ?", (*_clave(entrega), Estado.LISTO))), None)

    def vigentes(self, tipo: str, mes: Mes, institucion: int | None) -> list[Subida]:
        return self._leer("tipo = ? AND mes = ? AND estado = ? AND (? IS NULL OR institucion = ?)",
                          (tipo, str(mes), Estado.LISTO, institucion, institucion))

    def con_estado(self, estados: Sequence[Estado], institucion: int | None = None) -> list[Subida]:
        return self._leer(f"estado IN ({_marcas(estados)}) AND (? IS NULL OR institucion = ?)",
                          (*estados, institucion, institucion))

    def cambiar(self, id: str, estado: Estado, *, mes: Mes | None = None, eventos: int | None = None,
                detalle: str | None = None, revision: Revision | None = None) -> None:
        self._con.execute("UPDATE subidas SET estado = ?, mes = COALESCE(?, mes), eventos = COALESCE(?, eventos), "
                          "detalle = COALESCE(?, detalle), revision = COALESCE(?, revision) WHERE id = ?",
                          (estado, str(mes) if mes else None, eventos, detalle, json.dumps(asdict(revision)) if revision else None, id))

    def anteriores_a(self, mes: Mes) -> list[Entrega]:
        return [_entrega(f) for f in self._con.execute(
            "SELECT tipo, institucion, mes FROM subidas WHERE mes < ? GROUP BY tipo, institucion, mes "
            f"HAVING SUM(estado IN ({_marcas(EN_CURSO)})) = 0", (str(mes), *EN_CURSO)).fetchall()]

    def borrar(self, entrega: Entrega) -> None:
        self._con.execute(f"DELETE FROM subidas WHERE {_ENTREGA}", _clave(entrega))

    def _leer(self, donde: str, valores: tuple) -> list[Subida]:
        return [Subida(f["id"], _entrega(f), Estado(f["estado"]), f["autor"], f["eventos"], f["detalle"],
                       _revision(f["revision"]))
                for f in self._con.execute(f"SELECT * FROM subidas WHERE {donde}", valores)]


class Avisos(_Repositorio):
    def crear(self, clase: ClaseAviso, entrega: Entrega | None, creado: dt.datetime, detalle: str = "",
              leido_por: int | None = None) -> None:
        """Los de plazo y el de las copias no se repiten: se conserva el primero, con el último detalle."""
        cur = self._con.execute(
            "INSERT INTO avisos (clase, tipo, institucion, mes, detalle, creado) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT DO UPDATE SET detalle = excluded.detalle", (clase, *_clave(entrega), detalle, _sello(creado)))
        if leido_por is not None:  # quien hizo la acción no necesita que se la anuncien
            self.marcar_leidos(leido_por, [cur.lastrowid])

    def retirar(self, clases: Sequence[ClaseAviso], entrega: Entrega | None) -> None:
        self._con.execute(f"DELETE FROM avisos WHERE clase IN ({_marcas(clases)}) AND {_ENTREGA}",
                          (*clases, *_clave(entrega)))

    def retirar_anteriores_a(self, mes: Mes) -> None:
        self._con.execute("DELETE FROM avisos WHERE mes < ?", (str(mes),))

    def visibles(self, usuario: Usuario) -> list[Aviso]:
        """Primero los pendientes. La institución ve solo los suyos. Lo leído desaparece, solo para quien lo leyó."""
        donde, valores = (f"a.clase NOT IN ({_marcas(SOLO_INSTITUCION)})", SOLO_INSTITUCION) if usuario.es_admin else ("a.institucion = ?", (usuario.institucion,))
        filas = self._con.execute(
            f"""SELECT a.*, i.nombre, l.usuario IS NOT NULL AS leido
                FROM avisos a LEFT JOIN instituciones i ON i.id = a.institucion
                LEFT JOIN leidos l ON l.aviso = a.id AND l.usuario = ?
                WHERE {donde} AND (l.usuario IS NULL OR a.clase IN {_HASTA_RESOLVERSE})
                ORDER BY a.clase IN ('vencido', 'ultimo_dia', 'recordatorio', 'copia_fallida') DESC, a.id DESC LIMIT {_MAX_AVISOS}""",
            (usuario.id, *valores))
        return [Aviso(f["id"], ClaseAviso(f["clase"]), _entrega(f) if f["tipo"] else None, f["nombre"] or "", f["detalle"], f["creado"], bool(f["leido"]))
                for f in filas]

    def marcar_leidos(self, usuario: int, avisos: Iterable[int]) -> None:
        self._con.executemany("INSERT INTO leidos VALUES (?, ?) ON CONFLICT DO NOTHING", [(usuario, a) for a in avisos])


class Ajustes(_Repositorio):
    def plazo(self) -> int:
        return int(self._con.execute("SELECT valor FROM ajustes WHERE clave = 'plazo'").fetchone()["valor"])

    def fijar_plazo(self, dia: int) -> None:
        self._con.execute("UPDATE ajustes SET valor = ? WHERE clave = 'plazo'", (str(dia),))

    def tipos_activados(self) -> dict[str, Mes]:
        return {f["clave"].removeprefix("desde:"): Mes.leer(f["valor"])
                for f in self._con.execute("SELECT * FROM ajustes WHERE clave LIKE 'desde:%'")}

    def activar_tipo(self, tipo: str, desde: Mes) -> None:
        self._con.execute("INSERT INTO ajustes VALUES (?, ?)", (f"desde:{tipo}", str(desde)))
