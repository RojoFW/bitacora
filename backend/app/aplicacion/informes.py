import re
import threading
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from ..dominio.errores import NoEncontrado, Ocupado
from ..dominio.modelos import Usuario
from ..dominio.periodo import Periodo
from .puertos import AbrirTransaccion, Catalogo, GeneradorDeInformes
from .tableros import ServicioDeTableros

MAX_EN_ESPERA = 5


@dataclass(frozen=True)
class Informe:
    archivo: str
    contenido: bytes
    titulo: str


def nombre_de_archivo(titulo: str, periodo: Periodo) -> str:
    simple = unicodedata.normalize("NFD", titulo).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", simple).strip("-") or "institucion"
    dias = "" if periodo.completo else f"-dias-{periodo.desde}-{periodo.hasta}"
    return f"informe-{base}-{periodo.mes}{dias}.pdf"


class ServicioDeInformes:
    def __init__(self, transaccion: AbrirTransaccion, catalogo: Catalogo, tableros: ServicioDeTableros,
                 generador: GeneradorDeInformes):
        self._transaccion, self._catalogo = transaccion, catalogo
        self._tableros, self._generador = tableros, generador
        self._en_curso: set[int] = set()
        self._candado = threading.Lock()

    def exportar(self, usuario: Usuario, institucion: int | None, periodo: Periodo) -> Informe:
        """Todos los dashboards de una institución, o el informe conjunto si no se indica ninguna."""
        with self._turno(usuario):
            return self._exportar(usuario, institucion, periodo)

    @contextmanager
    def _turno(self, usuario: Usuario) -> Iterator[None]:
        """Un PDF ocupa al servidor varios segundos: uno por usuario y pocos en espera."""
        with self._candado:
            if usuario.id in self._en_curso or len(self._en_curso) >= MAX_EN_ESPERA:
                raise Ocupado("Se está generando otro informe. Vuelve a intentarlo en un momento.")
            self._en_curso.add(usuario.id)
        try:
            yield
        finally:
            with self._candado:
                self._en_curso.discard(usuario.id)

    def _exportar(self, usuario: Usuario, institucion: int | None, periodo: Periodo) -> Informe:
        ambito = usuario.ambito(institucion)
        titulo, entregas = "Todas las instituciones", None
        if ambito is None:
            entregas = self._entregas(periodo)
        else:
            with self._transaccion() as t:
                encontrada = t.instituciones.buscar(ambito)
            if not encontrada:
                raise NoEncontrado("Esa institución no existe.")
            titulo = encontrada.nombre
        tableros = self._tableros.todos(usuario, ambito, periodo)
        if not any(x.con_datos for x in tableros):
            raise NoEncontrado(f"No hay datos de {periodo.mes.nombre} para exportar.")
        return Informe(nombre_de_archivo(titulo, periodo), self._generador.generar(titulo, periodo, tableros, entregas), titulo)

    def _entregas(self, periodo: Periodo) -> list[tuple[str, list[tuple[str, bool]]]]:
        with self._transaccion() as t:
            hechas = {(s.entrega.tipo, s.entrega.institucion)
                      for tipo in self._catalogo for s in t.subidas.vigentes(tipo, periodo.mes, None)}
            return [(i.nombre, [(d.nombre, (d.id, i.id) in hechas) for d in self._catalogo.values()])
                    for i in t.instituciones.todas()]
