"""Envía solo, cada mes, los informes que programa el administrador. Sale por el bot, por Telegram o por correo."""
import logging
import threading
import uuid
from dataclasses import dataclass, replace

from ..dominio.errores import BotNoDisponible, ChatPerdido, Conflicto, EnvioRechazado, ErrorPortal, NoEncontrado
from ..dominio.modelos import Usuario
from ..dominio.periodo import Mes, Periodo
from ..dominio.programados import EnvioDeInforme, Programado, leer_correo, validar_dia
from ..dominio.telegram import Vinculo
from .informes import ServicioDeInformes
from .puertos import AbrirTransaccion, Mensajero, Reloj
from .vinculos import ServicioDeVinculos

log = logging.getLogger("portal.programados")
_SIN_EMPEZAR = "Telegram sin activar."


@dataclass(frozen=True)
class Persona:
    """A quien se le puede enviar por Telegram."""
    usuario: Usuario
    vinculo: Vinculo


class ServicioDeProgramados:
    def __init__(self, transaccion: AbrirTransaccion, informes: ServicioDeInformes, mensajero: Mensajero, vinculos: ServicioDeVinculos,
                 reloj: Reloj, correo: bool):
        self._transaccion, self._informes, self._mensajero = transaccion, informes, mensajero
        self._vinculos, self._reloj, self.por_correo = vinculos, reloj, correo
        self._turno = threading.Lock()

    @property
    def por_telegram(self) -> bool:
        return self._vinculos.activo and self._vinculos.informes

    @property
    def activo(self) -> bool:
        return self.por_telegram or self.por_correo

    # --- Lo que hace el administrador ---

    def listar(self, admin: Usuario) -> tuple[list[Programado], list[Persona]]:
        self._exigir(admin)
        with self._transaccion() as t:
            return t.programados.todos(), [Persona(*x) for x in t.vinculos.con_usuario()]

    def crear(self, admin: Usuario, dia: int, institucion: int | None, usuario: int | None, correo: str) -> None:
        """Por Telegram, a un usuario asociado; si no se indica ninguno, por correo."""
        self._exigir(admin)
        por_correo = usuario is None
        self._exigir_canal(por_correo)
        validar_dia(dia)
        direccion = leer_correo(correo) if por_correo else None
        with self._transaccion() as t:
            quien = admin if usuario is None else t.usuarios.buscar_id(usuario)
            if not quien or not (por_correo or t.vinculos.de_usuario(quien.id)):
                raise NoEncontrado("Ese usuario no existe o no tiene Telegram asociado.")
            ambito = quien.ambito(institucion)  # un cliente solo recibe lo suyo
            if ambito is not None and not t.instituciones.buscar(ambito):
                raise NoEncontrado("Esa institución no existe.")
            t.programados.crear(Programado(uuid.uuid4().hex, dia, quien.id, direccion, ambito, Programado.inicio(self._reloj().date(), dia)))

    def cambiar_dia(self, admin: Usuario, id: str, dia: int) -> None:
        self._exigir(admin)
        validar_dia(dia)
        with self._transaccion() as t:
            t.programados.guardar(self._buscar(t.programados.todos(), id).mover(self._reloj().date(), dia))

    def borrar(self, admin: Usuario, id: str) -> None:
        self._exigir(admin)
        with self._transaccion() as t:
            t.programados.borrar(self._buscar(t.programados.todos(), id).id)

    def enviar_ahora(self, admin: Usuario, id: str) -> None:
        """El del mes pasado, para comprobar que llega. No cuenta como el envío del mes."""
        self._exigir(admin)
        with self._transaccion() as t:
            p = self._buscar(t.programados.todos(), id)
        self._enviar(p, Mes.de(self._reloj()).mover(-1), uuid.uuid4().hex)

    # --- Lo que hace el portal ---

    def enviar_pendientes(self) -> None:
        with self._turno:
            with self._transaccion() as t:
                todos = t.programados.todos()
            for p in todos:
                if not (mes := p.toca(self._reloj())):
                    continue
                try:
                    self._enviar(p, mes, f"{p.id}-{mes}")
                    self._anotar(replace(p, ultimo=mes, fallo=""))
                except EnvioRechazado as e:  # repetirlo daría lo mismo
                    self._anotar(replace(p, ultimo=mes, fallo=str(e)))
                except ErrorPortal as e:
                    self._anotar(replace(p, fallo=str(e)))
                    if isinstance(e, BotNoDisponible):
                        return  # con los demás pasaría igual
                except Exception:
                    log.exception("no se pudo enviar un informe programado")
                    self._anotar(replace(p, fallo="Error inesperado. Consulta el registro del servidor."))

    def _enviar(self, p: Programado, mes: Mes, lote: str) -> None:
        self._exigir_canal(p.correo is not None)
        with self._transaccion() as t:
            usuario, vinculo = t.usuarios.buscar_id(p.usuario), t.vinculos.de_usuario(p.usuario)
        if not usuario:
            raise NoEncontrado("Ese usuario ya no existe.")
        if not p.correo and not (vinculo and vinculo.desde):
            raise Conflicto(_SIN_EMPEZAR)
        informe = self._informes.exportar(usuario, p.institucion, Periodo.crear(mes))
        chat = vinculo.cuenta.numero if vinculo and not p.correo else None
        try:
            self._mensajero.enviar_informe(EnvioDeInforme(lote, chat, p.correo, mes, informe.titulo, informe.archivo, informe.contenido))
        except ChatPerdido:
            with self._transaccion() as t:
                t.vinculos.desactivar(vinculo)
            raise Conflicto(_SIN_EMPEZAR) from None
        except EnvioRechazado as e:
            log.error("informe no admitido: %s", e)
            raise EnvioRechazado("El destino no admitió el informe. Revisa la dirección.") from None
        except BotNoDisponible as e:
            log.warning("informe sin enviar: %s", e)
            raise BotNoDisponible(f"No se pudo hablar con {'el servidor de correo' if p.correo else 'Telegram'}. Vuelve a intentarlo más tarde.") from None

    def _anotar(self, p: Programado) -> None:
        with self._transaccion() as t:
            t.programados.anotar(p.id, p.ultimo, p.fallo)

    @staticmethod
    def _buscar(todos: list[Programado], id: str) -> Programado:
        if not (p := next((p for p in todos if p.id == id), None)):
            raise NoEncontrado("Ese envío ya no existe.")
        return p

    def _exigir(self, admin: Usuario) -> None:
        admin.exigir_admin()
        if not self.activo:
            raise NoEncontrado("El envío de informes no está activado en este portal.")

    def _exigir_canal(self, por_correo: bool) -> None:
        if not (self.por_correo if por_correo else self.por_telegram):
            raise Conflicto(f"El envío por {'correo' if por_correo else 'Telegram'} no está activado.")
