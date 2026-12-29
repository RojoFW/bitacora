"""Cuándo una entrega está pendiente. El mes anterior se entrega hasta un día fijo del mes en curso."""
import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass

from .errores import ArchivoRechazado, DatosNoValidos
from .modelos import ClaseAviso, Institucion
from .periodo import Mes

DIAS_RECORDATORIO = 3
AVISOS_DE_PLAZO = (ClaseAviso.VENCIDO, ClaseAviso.ULTIMO_DIA, ClaseAviso.RECORDATORIO)


def validar_plazo(dia: int) -> int:
    if not 1 <= dia <= 28:  # 28: existe en todos los meses
        raise DatosNoValidos("El plazo debe ser un día entre 1 y 28.")
    return dia


def mes_exigido(hoy: dt.date) -> Mes:
    return Mes.de(hoy).mover(-1)


@dataclass(frozen=True)
class Calendario:
    """Entregas de una institución y un tipo de log. Los meses se entregan en orden: nunca queda un hueco."""
    inicio: Mes  # el primero que debe
    exigido: Mes
    minimo: Mes  # el más antiguo que guarda el portal
    entregados: frozenset[Mes]

    @classmethod
    def crear(cls, hoy: dt.date, meses: int, institucion: Institucion, activado: Mes | None, entregados: Iterable[Mes]) -> "Calendario":
        """No se deben los meses anteriores al alta ni a la activación del tipo, salvo que ya se haya empezado antes."""
        minimo = Mes.de(hoy).mover(-meses)
        vigentes = frozenset(m for m in entregados if m >= minimo)
        inicio = max(Mes.de(institucion.creada), activado or minimo)
        return cls(max(minimo, min(inicio, *vigentes)) if vigentes else max(minimo, inicio), mes_exigido(hoy), minimo, vigentes)

    @property
    def corresponde(self) -> Mes:
        """El más antiguo que se debe; si está al día, el último exigido."""
        return self._primera_falta(self.inicio, self.exigido.mover(1)) or self.exigido

    @property
    def debidos(self) -> list[Mes]:
        """Todos los que faltan por entregar, del más antiguo al más reciente."""
        faltan, mes = [], self.inicio
        while mes <= self.exigido:
            if mes not in self.entregados:
                faltan.append(mes)
            mes = mes.mover(1)
        return faltan

    def debe(self, mes: Mes) -> bool:
        return self.inicio <= mes <= self.exigido and mes not in self.entregados

    def falta_antes_de(self, mes: Mes) -> Mes | None:
        """El mes que hay que entregar antes que este para no dejar un hueco."""
        if mes in self.entregados:
            return None
        if mes >= self.inicio:
            return self._primera_falta(self.inicio, mes)
        # Hacia atrás se añade de uno en uno a partir de lo que ya hay
        siguiente = min(self.entregados, default=mes.mover(1))
        return None if siguiente == mes.mover(1) else siguiente.mover(-1)

    def _primera_falta(self, desde: Mes, hasta: Mes) -> Mes | None:
        while desde < hasta:
            if desde not in self.entregados:
                return desde
            desde = desde.mover(1)
        return None


def exigir_mes_admitido(mes: Mes, calendario: Calendario, es_admin: bool) -> None:
    """La institución entrega el mes que le corresponde; el administrador, cualquiera de los que se guardan. Siempre en orden."""
    datos = f"Los datos son de {mes.nombre} de {mes.anio}"
    if not es_admin and mes != (toca := calendario.corresponde):
        motivo = ("Los meses se entregan en orden." if toca < calendario.exigido else "Para otros meses, pide ayuda al administrador.")
        raise ArchivoRechazado(f"{datos}. Te corresponde entregar {toca.nombre} de {toca.anio}. {motivo}")
    if not calendario.minimo <= mes <= calendario.exigido.mover(1):
        raise ArchivoRechazado(f"{datos}, fuera del período que guarda el portal.")
    if falta := calendario.falta_antes_de(mes):
        raise ArchivoRechazado(f"{datos}. Antes hay que entregar {falta.nombre} de {falta.anio}: los meses se entregan en orden.")


def aviso_que_corresponde(hoy: dt.date, plazo: int) -> ClaseAviso | None:
    """Aviso para una entrega que se debe y no ha llegado."""
    if hoy.day > plazo:
        return ClaseAviso.VENCIDO
    if hoy.day == plazo:
        return ClaseAviso.ULTIMO_DIA
    if hoy.day >= plazo - DIAS_RECORDATORIO:
        return ClaseAviso.RECORDATORIO
    return None
