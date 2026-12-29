import hashlib
import re
import secrets
import threading
from dataclasses import dataclass

from ..dominio.errores import AccesoDenegado, DatosNoValidos, NoEncontrado, Ocupado, SinSesion
from ..dominio.modelos import NOMBRE_DE_USUARIO, Usuario
from .puertos import AbrirTransaccion, Claves, Reloj, Transaccion

DURACION_SESION = 12 * 3600
MIN_CLAVE = 10
_VENTANA = 600  # segundos que se recuerda un intento fallido


def _huella(token: str) -> str:
    """En la base solo se guarda la huella: leerla no permite usar la sesión."""
    return hashlib.sha256(token.encode()).hexdigest()


class LimiteDeIntentos:
    """Cuenta fallos recientes por clave. En memoria: hay un solo proceso."""

    def __init__(self, reloj: Reloj):
        self._reloj = reloj
        self._fallos: dict[str, list[float]] = {}
        self._candado = threading.Lock()

    def anotar(self, limites: dict[str, int]) -> None:
        """Se anota antes de comprobar la contraseña: así una ráfaga simultánea no supera el límite."""
        with self._candado:
            self._olvidar()
            if any(len(self._fallos.get(k, ())) >= maximo for k, maximo in limites.items()):
                raise Ocupado("Demasiados intentos. Espera diez minutos.")
            for k in limites:
                self._fallos.setdefault(k, []).append(self._reloj().timestamp())

    def acierto(self, cuenta: str, *otras: str) -> None:
        """Olvida los fallos de la cuenta y descuenta este intento de las demás claves."""
        with self._candado:
            self._fallos.pop(cuenta, None)
            for k in otras:
                if self._fallos.get(k):
                    self._fallos[k].pop()

    def _olvidar(self) -> None:
        corte = self._reloj().timestamp() - _VENTANA
        self._fallos = {k: v for k, f in self._fallos.items() if (v := [x for x in f if x > corte])}


@dataclass(frozen=True)
class SesionAbierta:
    token: str
    usuario: Usuario


class ServicioDeAcceso:
    def __init__(self, transaccion: AbrirTransaccion, claves: Claves, reloj: Reloj, limite: LimiteDeIntentos):
        self._transaccion, self._claves, self._reloj, self._limite = transaccion, claves, reloj, limite
        self._senuelo = claves.cifrar(secrets.token_hex(8))

    def entrar(self, nombre: str, clave: str, origen: str, token_previo: str = "") -> SesionAbierta:
        # Por cuenta y origen: nadie puede bloquear a otra persona desde otro equipo
        cuenta = f"cuenta:{nombre.lower()}:{origen}"
        equipo = f"origen:{origen}"
        self._limite.anotar({cuenta: 8, equipo: 40})
        with self._transaccion() as t:
            usuario = t.usuarios.buscar(nombre)
        # Se deriva siempre: el tiempo de respuesta no revela si el usuario existe
        correcta = self._claves.verificar(clave, usuario.clave if usuario else self._senuelo)
        if not (usuario and correcta):
            raise SinSesion("Usuario o contraseña incorrectos.")
        self._limite.acierto(cuenta, equipo)
        token, ahora = secrets.token_urlsafe(32), self._reloj().timestamp()
        with self._transaccion() as t:
            self._exigir_vigente(t, usuario)
            t.sesiones.retirar_vencidas(ahora)
            t.sesiones.cerrar(_huella(token_previo))
            t.sesiones.abrir(_huella(token), usuario.id, ahora + DURACION_SESION)
        return SesionAbierta(token, usuario)

    def identificar(self, token: str) -> Usuario:
        """Usuario de la sesión, aunque aún deba cambiar la contraseña temporal."""
        with self._transaccion() as t:
            usuario = t.sesiones.usuario(_huella(token), self._reloj().timestamp())
        if not usuario:
            raise SinSesion("Inicia sesión para continuar.")
        return usuario

    def identificar_activo(self, token: str) -> Usuario:
        usuario = self.identificar(token)
        if usuario.cambiar_clave:
            raise AccesoDenegado("Cambia la contraseña temporal para continuar.")
        return usuario

    def salir(self, token: str) -> None:
        with self._transaccion() as t:
            t.sesiones.cerrar(_huella(token))

    def cambiar_clave(self, usuario: Usuario, actual: str, nueva: str, token: str) -> None:
        """Con la temporal no se pide la actual: se acaba de escribir para entrar, y hasta cambiarla no se puede hacer otra cosa."""
        cuenta = f"cambio:{usuario.id}"
        self._limite.anotar({cuenta: 8})
        if not usuario.cambiar_clave and not self._claves.verificar(actual, usuario.clave):
            raise DatosNoValidos("La contraseña actual no es correcta.")
        self._limite.acierto(cuenta)
        if len(nueva) < MIN_CLAVE:
            raise DatosNoValidos(f"La contraseña nueva debe tener al menos {MIN_CLAVE} caracteres.")
        if self._claves.verificar(nueva, usuario.clave):
            raise DatosNoValidos("La contraseña nueva debe ser distinta de la actual.")
        cifrada = self._claves.cifrar(nueva)
        with self._transaccion() as t:
            self._exigir_vigente(t, usuario)
            t.usuarios.cambiar_clave(usuario.id, cifrada, temporal=False)
            t.sesiones.cerrar_todas(usuario.id, salvo=_huella(token))

    @staticmethod
    def _exigir_vigente(t: Transaccion, usuario: Usuario) -> None:
        """Si la contraseña se restableció mientras se comprobaba la anterior, manda el restablecimiento."""
        if t.usuarios.buscar(usuario.usuario) != usuario:
            raise SinSesion("La contraseña acaba de cambiar. Vuelve a entrar.")

    # --- Tareas del servidor (cli.py) ---

    def hay_administrador(self) -> bool:
        with self._transaccion() as t:
            return bool(t.usuarios.administradores())

    def crear_admin(self, nombre: str) -> str | None:
        """Contraseña temporal, o None si el usuario ya existe."""
        if not re.fullmatch(NOMBRE_DE_USUARIO, nombre):
            raise DatosNoValidos("El usuario debe tener de 3 a 64 letras sin acentos, números, puntos o guiones, y empezar por letra o número.")
        with self._transaccion() as t:
            if t.usuarios.buscar(nombre):
                return None
            temporal = self._claves.temporal()
            t.usuarios.crear(nombre, self._claves.cifrar(temporal), None)
        return temporal

    def restablecer(self, nombre: str) -> str:
        temporal = self._claves.temporal()
        with self._transaccion() as t:
            usuario = t.usuarios.buscar(nombre)
            if not usuario:
                raise NoEncontrado(f"No existe el usuario {nombre}.")
            t.usuarios.cambiar_clave(usuario.id, self._claves.cifrar(temporal), temporal=True)
            t.sesiones.cerrar_todas(usuario.id)
        return temporal
