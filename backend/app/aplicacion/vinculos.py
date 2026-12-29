"""Asocia cada usuario con su cuenta de Telegram. La elige el administrador; el bot solo dice qué cuenta le escribe."""
import secrets

from ..dominio.errores import AccesoDenegado, BotNoDisponible, DatosNoValidos, NoEncontrado, SinSesion
from ..dominio.modelos import Usuario
from ..dominio.telegram import Cuenta, Vinculo, leer_alias
from .puertos import AbrirTransaccion, Mensajero, Reloj


class ServicioDeVinculos:
    def __init__(self, transaccion: AbrirTransaccion, reloj: Reloj, mensajero: Mensajero, secreto: str, bot: str, informes: bool):
        """Sin secreto, la función está apagada."""
        self._transaccion, self._reloj, self._mensajero = transaccion, reloj, mensajero
        self._secreto, self.bot, self.informes = secreto, bot, informes

    @property
    def activo(self) -> bool:
        return bool(self._secreto)

    # --- Desde el portal ---

    def comprobar(self, texto: str) -> Cuenta | None:
        """La cuenta que se va a asociar. None: Telegram está apagado o esa persona no lo usa."""
        if not self.activo or not texto.strip():
            return None
        alias = leer_alias(texto)
        try:
            cuenta = self._mensajero.consultar(alias)
        except BotNoDisponible:
            return Cuenta(alias)  # no impide el alta: se reconocerá por el alias la primera vez que escriba
        if not cuenta:
            raise DatosNoValidos(f"@{alias} no existe en Telegram o no es una persona.")
        return cuenta

    def ver(self, admin: Usuario) -> Vinculo | None:
        """El del propio administrador. Los demás se ven en la lista de usuarios."""
        admin.exigir_admin()
        self._exigir_activo()
        with self._transaccion() as t:
            return t.vinculos.de_usuario(admin.id)

    def asociar(self, admin: Usuario, id: int, texto: str) -> None:
        """Vacío: deja de estar asociado. Un administrador solo puede cambiar el suyo."""
        admin.exigir_admin()
        self._exigir_activo()
        cuenta = self.comprobar(texto)
        with self._transaccion() as t:
            usuario = t.usuarios.buscar_id(id)
            if not usuario or (usuario.es_admin and usuario.id != admin.id):
                raise NoEncontrado("Ese usuario no existe.")
            if cuenta:
                t.vinculos.asociar(id, cuenta)
            else:
                t.vinculos.borrar(id)

    # --- Desde el bot ---

    def exigir_bot(self, secreto: str) -> None:
        self._exigir_activo()
        if not secrets.compare_digest(secreto.encode(), self._secreto.encode()):
            raise AccesoDenegado("Petición no permitida.")

    def identificar(self, numero: int, alias: str) -> Usuario:
        """Al reconocerla por primera vez queda ligada al número: quien herede después el alias no entra."""
        with self._transaccion() as t:
            usuario = t.vinculos.reconocer(numero, alias, self._reloj())
        if not usuario:
            raise SinSesion("Esa cuenta no está asociada a ningún usuario del portal.")
        return usuario

    def exigir_informes(self) -> None:
        """La empresa puede no permitir que los informes, con sus IP y firmas, pasen por Telegram."""
        if not self.informes:
            raise AccesoDenegado("Por Telegram solo llegan avisos. Descarga los informes desde el portal.")

    def _exigir_activo(self) -> None:
        if not self.activo:
            raise NoEncontrado("Telegram no está activado en este portal.")
