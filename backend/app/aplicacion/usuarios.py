"""Usuarios de cada institución. Los gestiona el administrador; todos actúan en nombre de su institución."""
from dataclasses import dataclass

from ..dominio.errores import Conflicto, NoEncontrado
from ..dominio.modelos import EN_CURSO, Estado, Subida, Usuario
from ..dominio.telegram import Vinculo
from .acceso import ServicioDeAcceso
from .puertos import AbrirTransaccion, AlmacenDeEventos, Claves, Transaccion
from .vinculos import ServicioDeVinculos


@dataclass(frozen=True)
class Credenciales:
    usuario: str
    clave: str  # temporal: solo se muestra una vez


class ServicioDeUsuarios:
    def __init__(self, transaccion: AbrirTransaccion, claves: Claves, acceso: ServicioDeAcceso, eventos: AlmacenDeEventos,
                 vinculos: ServicioDeVinculos):
        self._transaccion, self._claves, self._acceso, self._eventos = transaccion, claves, acceso, eventos
        self._vinculos = vinculos

    def listar(self, admin: Usuario) -> list[tuple[Usuario, Vinculo | None]]:
        """Los de todas las instituciones. Los administradores solo se gestionan desde el servidor."""
        admin.exigir_admin()
        with self._transaccion() as t:
            return [(u, t.vinculos.de_usuario(u.id)) for u in t.usuarios.de_instituciones()]

    def crear(self, admin: Usuario, institucion: int, nombre: str, telegram: str) -> Credenciales:
        admin.exigir_admin()
        cuenta = self._vinculos.comprobar(telegram)
        temporal = self._claves.temporal()
        cifrada = self._claves.cifrar(temporal)
        with self._transaccion() as t:
            self._exigir_institucion(t, institucion)
            id = t.usuarios.crear(nombre, cifrada, institucion)
            if cuenta:
                t.vinculos.asociar(id, cuenta)
        return Credenciales(nombre, temporal)

    def restablecer(self, admin: Usuario, id: int) -> Credenciales:
        admin.exigir_admin()
        with self._transaccion() as t:
            nombre = self._de_cliente(t, id).usuario
        return Credenciales(nombre, self._acceso.restablecer(nombre))

    def borrar(self, admin: Usuario, id: int) -> None:
        """Cierra sus sesiones y descarta lo que dejó sin confirmar. Lo que ya entregó es de la institución y se conserva."""
        admin.exigir_admin()
        with self._transaccion() as t:
            suyas = self._borrar(t, self._de_cliente(t, id))
        self._descartar(suyas)

    def quitar_admin(self, nombre: str) -> int:
        """Tarea del servidor (cli.py). Los envíos por correo que programó pasan a otro administrador; devuelve cuántos."""
        with self._transaccion() as t:
            admins = t.usuarios.administradores()
            usuario = t.usuarios.buscar(nombre)
            if usuario not in admins:
                raise NoEncontrado(f"No existe el administrador {nombre}.")
            otros = [a for a in admins if a != usuario]
            if not otros:
                raise Conflicto(f"{usuario.usuario} es el único administrador. Crea otro antes de quitarlo.")
            heredados = t.programados.traspasar_correos(usuario.id, otros[0].id)
            suyas = self._borrar(t, usuario)
        self._descartar(suyas)
        return heredados

    @staticmethod
    def _borrar(t: Transaccion, usuario: Usuario) -> list[Subida]:
        """Devuelve las entregas sin confirmar que dejó: sus archivos se borran después de guardar el cambio."""
        suyas = [s for s in t.subidas.con_estado([*EN_CURSO, Estado.POR_CONFIRMAR], usuario.institucion) if s.autor == usuario.id]
        if any(s.estado in EN_CURSO for s in suyas):
            raise Conflicto(f"{usuario.usuario} está subiendo un archivo. Espera a que termine.")
        for s in suyas:
            t.subidas.cambiar(s.id, Estado.CANCELADA)
        t.usuarios.borrar(usuario.id)
        return suyas

    def _descartar(self, subidas: list[Subida]) -> None:
        for s in subidas:
            self._eventos.borrar_subida(s)

    @staticmethod
    def _exigir_institucion(t: Transaccion, id: int) -> None:
        if not t.instituciones.buscar(id):
            raise NoEncontrado("Esa institución no existe.")

    @staticmethod
    def _de_cliente(t: Transaccion, id: int) -> Usuario:
        """Los administradores solo se gestionan desde el servidor."""
        usuario = t.usuarios.buscar_id(id)
        if not usuario or usuario.es_admin:
            raise NoEncontrado("Ese usuario no existe.")
        return usuario
