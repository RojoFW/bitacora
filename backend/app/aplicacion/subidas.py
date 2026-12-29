"""Recorrido de un archivo: recibir → leer y averiguar su mes → guardar aparte → confirmar, si hay algo que decidir → publicar.
El archivo original es temporal y se borra al terminar. La entrega anterior sigue vigente hasta que la nueva está completa."""
import logging
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import replace

from ..dominio.errores import (ArchivoDemasiadoGrande, ArchivoRechazado, Conflicto, DatosNoValidos, ErrorPortal, NoEncontrado,
                               SinEspacio)
from ..dominio.modelos import EN_CURSO, ClaseAviso, Decision, Entrega, Estado, Revision, Subida, Usuario
from ..dominio.periodo import Mes, Periodo
from ..dominio.plazos import AVISOS_DE_PLAZO, Calendario, exigir_mes_admitido, mes_exigido
from ..dominio.tablero import Medida, Panel, TipoDeLog, TipoPanel
from .calendarios import calendarios
from .puertos import AbrirTransaccion, AlmacenDeArchivos, AlmacenDeEventos, Catalogo, Reloj, Transaccion

log = logging.getLogger("portal.subidas")
_INTERRUMPIDA = "La subida se interrumpió."
_MAX_EQUIPOS = 20


class ServicioDeSubidas:
    def __init__(self, transaccion: AbrirTransaccion, catalogo: Catalogo, archivos: AlmacenDeArchivos,
                 eventos: AlmacenDeEventos, reloj: Reloj, meses: int,
                 en_segundo_plano: Callable[[Callable[[], None]], object]):
        self._transaccion, self._catalogo, self._archivos, self._eventos = transaccion, catalogo, archivos, eventos
        self._reloj, self._meses = reloj, meses
        self._en_segundo_plano = en_segundo_plano

    # --- Desde la API ---

    def preparar(self, usuario: Usuario, tipo: str, institucion: int | None) -> Subida:
        """Reserva el turno antes de recibir el primer byte. El mes es provisional: el real sale del archivo."""
        destino = usuario.ambito(institucion)
        if destino is None:
            raise DatosNoValidos("Elige la institución a la que pertenecen los logs.")
        if tipo not in self._catalogo:
            raise NoEncontrado("Ese tipo de log no existe.")
        subida = Subida(uuid.uuid4().hex, Entrega(tipo, destino, mes_exigido(self._reloj())), Estado.RECIBIENDO, usuario.id)
        with self._transaccion() as t:
            if not t.instituciones.buscar(destino):
                raise NoEncontrado("Esa institución no existe.")
            t.subidas.crear(subida, self._reloj())
            # Quien elige otro archivo descarta el que tenía sin confirmar
            olvidadas = [s for s in t.subidas.con_estado([Estado.POR_CONFIRMAR], destino)
                         if s.autor == usuario.id and s.entrega.tipo == tipo]
            for s in olvidadas:
                t.subidas.cambiar(s.id, Estado.CANCELADA)
        for s in olvidadas:
            self._eventos.borrar_subida(s)
        return subida

    async def recibir(self, usuario: Usuario, subida: Subida, trozos: AsyncIterator[bytes], anunciado: int) -> None:
        try:
            await self._archivos.recibir(subida, trozos, anunciado)
        except BaseException as e:  # también si el navegador corta la conexión
            self._archivos.limpiar_temporales(subida)
            self._cambiar(subida, Estado.ERROR, detalle=str(e) if isinstance(e, ErrorPortal) else _INTERRUMPIDA)
            raise
        self._cambiar(subida, Estado.COMPROBANDO)
        self._en_segundo_plano(lambda: self.procesar(subida.id, usuario.es_admin))

    def ver(self, usuario: Usuario, id: str) -> tuple[Subida, Subida | None]:
        """La subida y, si su mes ya tiene datos, la entrega vigente."""
        with self._transaccion() as t:
            subida = t.subidas.buscar(id)
            # Una subida ajena se trata como inexistente
            if not subida or not (usuario.es_admin or subida.entrega.institucion == usuario.institucion):
                raise NoEncontrado("Esa subida no existe.")
            return subida, t.subidas.vigente(subida.entrega)

    def confirmar(self, usuario: Usuario, id: str, decision: Decision) -> None:
        with self._transaccion() as t:
            subida = self._por_confirmar(t, usuario, id)
            if t.subidas.con_estado(EN_CURSO, subida.entrega.institucion):
                raise Conflicto("Ya hay una subida en curso. Espera a que termine.")
            if decision is Decision.GUARDAR and t.subidas.vigente(subida.entrega):
                raise Conflicto("Ese mes ya tiene datos. Elige si los reemplazas o agregas los nuevos.")
            t.subidas.cambiar(id, Estado.PROCESANDO)
        self._en_segundo_plano(lambda: self._terminar(subida, decision))

    def cancelar(self, usuario: Usuario, id: str) -> None:
        with self._transaccion() as t:
            subida = self._por_confirmar(t, usuario, id)
            t.subidas.cambiar(id, Estado.CANCELADA)
        self._eventos.borrar_subida(subida)

    @staticmethod
    def _por_confirmar(t: Transaccion, usuario: Usuario, id: str) -> Subida:
        """Decide quien la subió o el administrador."""
        subida = t.subidas.buscar(id)
        if not subida or not (usuario.es_admin or subida.autor == usuario.id):
            raise NoEncontrado("Esa subida no existe.")
        if subida.estado is not Estado.POR_CONFIRMAR:
            raise Conflicto("Esa subida ya no está pendiente de confirmar.")
        return subida

    # --- En segundo plano ---

    def reanudar(self) -> None:
        """Tras un reinicio descarta lo que quedó a medias; lo que está por confirmar sigue esperando.
        No se reintenta: si un archivo provocó el reinicio, lo provocaría otra vez."""
        with self._transaccion() as t:
            en_curso = t.subidas.con_estado(EN_CURSO)
        for s in en_curso:
            self._archivos.limpiar_temporales(s)
            self._rechazar(s, _INTERRUMPIDA)

    def procesar(self, id: str, de_admin: bool) -> None:
        with self._transaccion() as t:
            subida = t.subidas.buscar(id)
        try:
            tipo = self._catalogo[subida.entrega.tipo]
            archivo, leido = self._archivos.leer(subida, tipo.lector, Mes.de(self._reloj()))
            leido.exigir_formato(tipo.nombre)
            exigir_mes_admitido(leido.mes, self._calendario(subida.entrega), de_admin)
            if leido.malas:
                log.warning("%s: %d líneas no válidas descartadas", id, leido.malas)
            subida = replace(subida, entrega=replace(subida.entrega, mes=leido.mes), eventos=leido.del_mes)
            self._cambiar(subida, Estado.PROCESANDO, mes=leido.mes, eventos=leido.del_mes)
            guardados = self._eventos.guardar(subida, tipo.lector, archivo)
            if guardados != leido.del_mes:
                raise RuntimeError(f"se guardaron {guardados} de {leido.del_mes} eventos")
            revision = self._revisar(subida, tipo, leido.buenas - leido.del_mes)
            with self._transaccion() as t:
                # El administrador elige el archivo, no el mes: siempre ve antes cuál es
                esperar = de_admin or revision.advierte or t.subidas.vigente(subida.entrega) is not None
                t.subidas.cambiar(id, Estado.POR_CONFIRMAR if esperar else Estado.PROCESANDO, revision=revision)
            if not esperar:
                self._publicar(subida)
        except (ArchivoRechazado, ArchivoDemasiadoGrande, SinEspacio) as e:
            self._rechazar(subida, str(e))
        except Exception:
            self._fallar(subida)
        finally:
            self._archivos.limpiar_temporales(subida)

    def _calendario(self, entrega: Entrega) -> Calendario:
        with self._transaccion() as t:
            institucion = t.instituciones.buscar(entrega.institucion)
            (calendario,) = calendarios(t, [entrega.tipo], [institucion], self._reloj().date(), self._meses).values()
        return calendario

    def _terminar(self, subida: Subida, decision: Decision) -> None:
        try:
            if decision is Decision.AGREGAR:
                with self._transaccion() as t:
                    previa = t.subidas.vigente(subida.entrega)
                if previa:
                    subida = replace(subida, eventos=self._eventos.agregar(subida, previa))
            self._publicar(subida)
        except Exception:
            self._fallar(subida)

    def _revisar(self, subida: Subida, tipo: TipoDeLog, fuera: int) -> Revision:
        mes, hoy = subida.entrega.mes, self._reloj().date()
        paneles = [Panel(TipoPanel.POR_DIA, "")]
        if equipo := tipo.lector.identidad:
            paneles.append(Panel(TipoPanel.TOP, "", campo=equipo, limite=_MAX_EQUIPOS))
        por_dia, *por_equipo = self._medir(subida, paneles)
        con_datos = tuple(int(d) for d, _ in por_dia.desglose)
        ultimo = hoy.day - 1 if mes == Mes.de(hoy) else mes.dias
        nuevos = [e for m in por_equipo for e, _ in m.desglose]
        habituales = self._equipos_habituales(subida, paneles[-1]) if nuevos else []
        ajeno = bool(habituales) and not set(nuevos) & set(habituales)
        return Revision(fuera, con_datos, tuple(d for d in range(1, ultimo + 1) if d not in con_datos),
                        tuple(nuevos) if ajeno else (), tuple(habituales) if ajeno else ())

    def _equipos_habituales(self, subida: Subida, panel: Panel) -> list[str]:
        """Los de las entregas vigentes de la institución, sin repetir."""
        with self._transaccion() as t:
            entregas = [s for s in t.subidas.con_estado([Estado.LISTO], subida.entrega.institucion)
                        if s.entrega.tipo == subida.entrega.tipo]
        return list(dict.fromkeys(e for s in entregas for e, _ in self._medir(s, [panel])[0].desglose))

    def _medir(self, s: Subida, paneles: Sequence[Panel]) -> list[Medida]:
        return self._eventos.medir(s.entrega.tipo, s.entrega.institucion, Periodo.crear(s.entrega.mes), [s], paneles)

    def _publicar(self, subida: Subida) -> None:
        with self._transaccion() as t:  # el cambio de una entrega a otra es indivisible
            previa = t.subidas.vigente(subida.entrega)
            if previa:
                t.subidas.cambiar(previa.id, Estado.REEMPLAZADA)
            t.subidas.cambiar(subida.id, Estado.LISTO, eventos=subida.eventos)
            t.avisos.retirar(AVISOS_DE_PLAZO, subida.entrega)
            t.avisos.crear(ClaseAviso.ENTREGADO, subida.entrega, self._reloj(), str(subida.eventos), subida.autor)
        if previa:
            try:
                self._eventos.borrar_subida(previa)
            except OSError as e:  # no afecta a las cifras: solo se consultan entregas vigentes
                log.warning("quedaron datos sin borrar de %s: %s", previa.id, e)

    def _fallar(self, subida: Subida) -> None:
        log.exception("falló la subida %s", subida.id)
        self._rechazar(subida, "No se pudo procesar el archivo. Vuelve a intentarlo.")

    def _rechazar(self, subida: Subida, motivo: str) -> None:
        with self._transaccion() as t:
            t.subidas.cambiar(subida.id, Estado.ERROR, detalle=motivo)
            t.avisos.retirar([ClaseAviso.RECHAZADO], subida.entrega)  # basta el último intento
            t.avisos.crear(ClaseAviso.RECHAZADO, subida.entrega, self._reloj(), motivo)  # sin leer también para quien lo subió: ahí está el motivo
        self._eventos.borrar_subida(subida)

    def _cambiar(self, subida: Subida, estado: Estado, **datos) -> None:
        with self._transaccion() as t:
            t.subidas.cambiar(subida.id, estado, **datos)
