from collections.abc import Mapping, Sequence
from dataclasses import replace

from ..dominio.errores import DatosNoValidos, NoEncontrado
from ..dominio.modelos import Subida, Usuario
from ..dominio.periodo import Periodo
from ..dominio.tablero import Medida, Panel, PanelCalculado, Tablero, TipoDeLog, TipoPanel
from .puertos import AbrirTransaccion, Catalogo, ConsultaDeEventos


class ServicioDeTableros:
    def __init__(self, transaccion: AbrirTransaccion, catalogo: Catalogo, eventos: ConsultaDeEventos):
        self._transaccion, self._catalogo, self._eventos = transaccion, catalogo, eventos

    def ver(self, usuario: Usuario, tipo: str, institucion: int | None, periodo: Periodo,
            filtros: Mapping[str, str] | None = None) -> Tablero:
        """filtros: campo y valor. Solo por los campos de las listas del dashboard."""
        definicion = self._catalogo.get(tipo)
        if not definicion:
            raise NoEncontrado("Ese tipo de log no existe.")
        ambito, filtros = usuario.ambito(institucion), filtros or {}
        if filtros.keys() - {p.campo for p in definicion.paneles if p.tipo is TipoPanel.TOP}:
            raise DatosNoValidos("No se puede filtrar por ese campo.")
        return self._calcular(definicion, ambito, periodo, filtros)

    def todos(self, usuario: Usuario, institucion: int | None, periodo: Periodo) -> list[Tablero]:
        ambito = usuario.ambito(institucion)
        return [self._calcular(d, ambito, periodo, {}) for d in self._catalogo.values()]

    def _calcular(self, d: TipoDeLog, institucion: int | None, periodo: Periodo, filtros: Mapping[str, str]) -> Tablero:
        vigentes = self._vigentes(d.id, institucion, periodo)
        if not vigentes:
            return Tablero(d.id, d.nombre, 0)
        # Una lista no se filtra por su propio campo: así se ve el resto y se puede cambiar de elegido
        paneles = [replace(p, filtro={c: v for c, v in filtros.items() if c != p.campo} | p.filtro) for p in d.paneles]
        # Lo que exige el propio panel manda en la consulta: si el filtro pide otra cosa, no hay nada que contar
        vacios = [any(p.filtro.get(c, v) != v for c, v in filtros.items() if c != p.campo) for p in d.paneles]
        medidas = self._vaciar(self._eventos.medir(d.id, institucion, periodo, vigentes, paneles), vacios)
        anteriores = self._vaciar(self._anteriores(d.id, paneles, institucion, periodo, vigentes, medidas), vacios)
        mes = periodo.mes.mover(-1).nombre if anteriores else None
        totales = {frozenset(p.filtro.items()): j for j, p in enumerate(d.paneles) if p.tipo is TipoPanel.TOTAL}
        return Tablero(d.id, d.nombre, len(vigentes), tuple(
            replace(self._componer(p, m, a, periodo, mes), campo=p.campo, total=totales.get(frozenset(p.filtro.items())))
            for p, m, a in zip(d.paneles, medidas, anteriores or [None] * len(medidas))))

    @staticmethod
    def _vaciar(medidas: Sequence[Medida], vacios: Sequence[bool]) -> list[Medida]:
        return [Medida(0) if vacio else m for m, vacio in zip(medidas, vacios)]

    def _vigentes(self, tipo: str, institucion: int | None, periodo: Periodo) -> list[Subida]:
        """Solo se leen las entregas vigentes: mientras se reemplaza un mes se siguen viendo los datos anteriores."""
        with self._transaccion() as t:
            return t.subidas.vigentes(tipo, periodo.mes, institucion)

    def _anteriores(self, tipo: str, paneles: Sequence[Panel], institucion: int | None, periodo: Periodo, actuales: Sequence[Subida],
                    medidas: Sequence[Medida]) -> list[Medida]:
        """Los mismos paneles en el mes previo. Solo es comparable con las mismas instituciones."""
        if not (previo := periodo.anterior()):
            return []
        vigentes = self._vigentes(tipo, institucion, previo)
        if {s.entrega.institucion for s in vigentes} != {s.entrega.institucion for s in actuales}:
            return []
        # De una lista interesa cómo estaban los que aparecen ahora, aunque entonces no fueran los primeros
        comparados = [replace(p, valores=tuple(v for v, _ in m.desglose)) if p.tipo is TipoPanel.TOP else p
                   for p, m in zip(paneles, medidas)]
        return self._eventos.medir(tipo, institucion, previo, vigentes, comparados)

    @staticmethod
    def _componer(p: Panel, m: Medida, anterior: Medida | None, periodo: Periodo, mes_anterior: str | None) -> PanelCalculado:
        comun = {"tipo": p.tipo, "titulo": p.titulo, "color": p.color, "ayuda": p.ayuda, "nombres": p.nombres, "mes_anterior": mes_anterior}
        if p.tipo is TipoPanel.TOTAL:
            return PanelCalculado(**comun, valor=m.total, anterior=anterior.total if anterior else None)
        filas = m.desglose
        if p.tipo is TipoPanel.POR_DIA:  # los días sin eventos también se dibujan
            por_dia = {int(dia): n for dia, n in m.desglose}
            filas = tuple((dia, por_dia.get(dia, 0)) for dia in range(periodo.desde, periodo.hasta + 1))
        if not anterior:
            return PanelCalculado(**comun, filas=filas)
        antes, dias = dict(anterior.desglose), periodo.mes.mover(-1).dias
        existia = [p.tipo is not TipoPanel.POR_DIA or clave <= dias for clave, _ in filas]
        return PanelCalculado(**comun, filas=filas, filas_anteriores=tuple(
            antes.get(str(clave), 0) if si else None for (clave, _), si in zip(filas, existia)))
