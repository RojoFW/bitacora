import shutil
from collections.abc import Sequence
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from ..dominio.errores import DatosNoDisponibles
from ..dominio.lectura import FECHA, Lector, microsegundos
from ..dominio.modelos import Entrega, Subida
from ..dominio.periodo import Periodo
from ..dominio.tablero import Medida, Panel, TipoPanel


def _carpeta(e: Entrega) -> Path:
    return Path(e.tipo, f"i{e.institucion:04d}", f"{e.mes.anio:04d}.{e.mes.numero:02d}")


def ruta_de(s: Subida) -> Path:
    """Dentro de la raíz. Las copias de seguridad usan la misma."""
    return _carpeta(s.entrega) / f"{s.id}.parquet"


class EventosDuckDB:
    """Cumple ConsultaDeEventos y AlmacenDeEventos. Cada entrega es un archivo Parquet
    en <raíz>/<tipo>/i<institución>/<AAAA.MM>/<subida>.parquet y DuckDB los consulta."""

    def __init__(self, raiz: Path, zona: ZoneInfo):
        self._raiz, self._zona = raiz, zona
        raiz.mkdir(parents=True, exist_ok=True)
        self._base = duckdb.connect(config={
            "memory_limit": "384MB", "threads": 2, "temp_directory": str(raiz / ".temporal"),
            "preserve_insertion_order": False,  # gasta menos memoria al escribir; las consultas no dependen del orden
            "autoinstall_known_extensions": False})  # el servidor no tiene internet

    def guardar(self, subida: Subida, lector: Lector, origen: Path) -> int:
        """Guarda los eventos del mes de la entrega que dejó el lector y devuelve cuántos hay."""
        self._carpeta(subida.entrega).mkdir(parents=True, exist_ok=True)
        inicio, fin = (microsegundos(x) for x in Periodo.crear(subida.entrega.mes).limites(self._zona))
        # Se lee todo como texto: un número mal escrito queda vacío en vez de estropear la entrega
        columnas = ", ".join(f"{_id(c)}: 'VARCHAR'" for c in lector.campos)
        campos = ", ".join(f"TRY_CAST({_id(c)} AS BIGINT) AS {_id(c)}" if c in lector.numeros else _id(c) for c in lector.campos)
        return self._escribir(subida, f"SELECT {FECHA}, {campos} FROM read_json({_texto(origen)}, format = 'newline_delimited', "
                    f"columns = {{{FECHA}: 'BIGINT', {columnas}}}) WHERE {FECHA} >= {inicio} AND {FECHA} < {fin}")

    def agregar(self, subida: Subida, previa: Subida) -> int:
        """Suma a la subida los eventos de la previa, que no se toca, y devuelve cuántos hay. Un evento que está en las dos
        cuenta una vez; el que se repite dentro de un mismo archivo conserva sus repeticiones."""
        nueva, vieja = (f"read_parquet({_texto(self._archivo(s))}, file_row_number = true)" for s in (subida, previa))
        propios, anteriores = ([c for c, *_ in self._pedir(f"DESCRIBE SELECT * EXCLUDE (file_row_number) FROM {x}")] for x in (nueva, vieja))
        # Se comparan los campos que tienen las dos: quizá el lector guarda más que antes. Basta una huella de
        # 64 bits junto a la fecha, y así no hay que tener los eventos enteros en memoria
        huella = f"{FECHA}, hash({', '.join(f'{_id(c)}::VARCHAR' for c in propios if c in anteriores and c != FECHA) or '0'}) AS h"
        return self._escribir(subida, f"""
            WITH numeradas AS (SELECT n, {FECHA}, h, row_number() OVER (PARTITION BY {FECHA}, h) AS vez
                               FROM (SELECT file_row_number AS n, {huella} FROM {nueva})),
                 previas AS (SELECT {FECHA}, h, count(*) AS veces FROM (SELECT {huella} FROM {vieja}) GROUP BY ALL),
                 repetidas AS (SELECT n FROM numeradas JOIN previas USING ({FECHA}, h) WHERE vez <= veces)
            SELECT * EXCLUDE (file_row_number) FROM {vieja}
            UNION ALL BY NAME
            SELECT * EXCLUDE (file_row_number) FROM {nueva} WHERE file_row_number NOT IN (SELECT n FROM repetidas)""")

    def _escribir(self, subida: Subida, seleccion: str) -> int:
        final = self._archivo(subida)
        parcial = final.with_suffix(".parte")
        # Grupos pequeños: cada hilo tiene uno entero en memoria, y con el tamaño normal escribía varios GB en el temporal
        self._pedir(f"COPY ({seleccion}) TO {_texto(parcial)} (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 20480)")
        eventos = self._pedir("SELECT count(*) FROM read_parquet(?)", [str(parcial)])[0][0]
        parcial.replace(final)
        return eventos

    def medir(self, tipo: str, institucion: int | None, periodo: Periodo, subidas: Sequence[Subida],
              paneles: Sequence[Panel]) -> list[Medida]:
        archivos = [str(self._archivo(s)) for s in subidas]
        return [self._medir(p, periodo, archivos) for p in paneles]

    def borrar_subida(self, subida: Subida) -> None:
        final = self._archivo(subida)
        final.unlink(missing_ok=True)
        final.with_suffix(".parte").unlink(missing_ok=True)

    def borrar_entrega(self, entrega: Entrega) -> None:
        shutil.rmtree(self._carpeta(entrega), ignore_errors=True)

    def _medir(self, p: Panel, periodo: Periodo, archivos: list[str]) -> Medida:
        inicio, fin = (microsegundos(x) for x in periodo.limites(self._zona))
        usados = {*p.filtro, *([p.campo] if p.campo else [])}
        # Una entrega anterior a que se guardara un campo lo tiene vacío
        vacios = f" UNION ALL BY NAME SELECT {', '.join(f'NULL::VARCHAR AS {_id(c)}' for c in usados)} WHERE false" if usados else ""
        desde = (f"FROM (SELECT * FROM read_parquet(?, union_by_name = true){vacios}) "
                 f"WHERE {FECHA} >= ? AND {FECHA} < ?" + "".join(f" AND {_id(c)}::VARCHAR = ?" for c in p.filtro))
        datos = [archivos, inicio, fin, *(str(v) for v in p.filtro.values())]
        if p.tipo is TipoPanel.TOTAL:
            return Medida(self._pedir(f"SELECT count(*) {desde}", datos)[0][0])
        if p.tipo is TipoPanel.POR_DIA:
            filas = self._pedir(f"SELECT {self._dia(periodo)} AS dia, count(*) {desde} GROUP BY dia ORDER BY dia", datos)
        else:
            if p.valores is not None:
                desde += f" AND {_id(p.campo)}::VARCHAR IN (SELECT unnest(?::VARCHAR[]))"
                datos.append(list(p.valores))
            filas = self._pedir(f"SELECT {_id(p.campo)}::VARCHAR AS valor, count(*) AS n {desde} AND {_id(p.campo)} IS NOT NULL "
                                f"GROUP BY valor ORDER BY n DESC, valor LIMIT {p.limite:d}", datos)
        return Medida(sum(n for _, n in filas), tuple((str(v), n) for v, n in filas))

    def _dia(self, periodo: Periodo) -> str:
        """Los límites de cada día los calcula Python, que conoce los cambios de hora."""
        fines = ((d, microsegundos(Periodo(periodo.mes, d, d).limites(self._zona)[1])) for d in range(periodo.desde, periodo.hasta + 1))
        return "CASE " + " ".join(f"WHEN {FECHA} < {fin} THEN {d}" for d, fin in fines) + " END"

    def _pedir(self, sql: str, datos: list | None = None) -> list[tuple]:
        try:
            with self._base.cursor() as c:  # cada hilo necesita el suyo
                return c.execute(sql, datos).fetchall()
        except duckdb.Error as e:  # mejor un error que una cifra falsa
            raise DatosNoDisponibles(str(e)[:400]) from e

    def _carpeta(self, e: Entrega) -> Path:
        return self._raiz / _carpeta(e)

    def _archivo(self, s: Subida) -> Path:
        return self._raiz / ruta_de(s)


def _id(campo: str) -> str:
    return '"' + campo.replace('"', '""') + '"'


def _texto(ruta: Path) -> str:
    return "'" + str(ruta).replace("'", "''") + "'"
