"""Tareas del servidor:
  python -m app.cli admin USUARIO         crea un administrador si no existe
  python -m app.cli quitar-admin USUARIO  quita un administrador, salvo el último
  python -m app.cli restablecer USUARIO   da una contraseña temporal nueva
  python -m app.cli tipos                 comprueba las definiciones de tipos/
Las usa portal.sh:
  python -m app.cli primer-admin          crea «admin» si no hay ningún administrador
  python -m app.cli copiar [antes]        hace una copia de seguridad; «antes», la previa a restaurar
  python -m app.cli copias                lista las copias
  python -m app.cli comprobar COPIA       verifica sus sumas
  python -m app.cli restaurar COPIA       sustituye los datos por los de la copia, con el portal parado"""
import logging
import sys

from .composicion import componer, componer_copias
from .config import cargar
from .dominio.copias import Copia, Motivo
from .dominio.errores import ErrorPortal
from .infraestructura.catalogo import DefinicionInvalida, leer_catalogo
from .infraestructura.lector import comprobar_lector


def _credenciales(usuario: str, clave: str) -> str:
    return f"Usuario: {usuario}\nContraseña temporal: {clave}\nDeberá cambiarla al entrar."


def _linea(c: Copia) -> str:
    """Identificador y descripción, separados por un tabulador."""
    detalle = (f"{c.motivo}, {c.instituciones} instituciones, {c.entregas} entregas, {c.eventos} eventos"
               if c.legible else "DAÑADA: no se puede restaurar")
    return f"{c.id}\t{c.momento:%d/%m/%Y %H:%M}  {detalle}"


def ejecutar(args: list[str]) -> str:
    match args:
        case ["tipos"]:
            tipos = leer_catalogo(cargar().tipos).values()
            for t in tipos:
                if error := comprobar_lector(t.lector):
                    raise DefinicionInvalida(f"{t.id}: lector.yaml: {error}")
            return "\n".join(f"[ok] {t.id}: {t.nombre}, {len(t.paneles)} paneles" for t in tipos)
        case ["primer-admin"]:
            acceso = componer(cargar()).acceso
            if acceso.hay_administrador():
                return "Ya hay al menos uno. No se ha cambiado nada."
            return _credenciales("admin", acceso.crear_admin("admin"))
        case ["quitar-admin", usuario]:
            heredados = componer(cargar()).usuarios.quitar_admin(usuario)
            aviso = f"\nEnvíos por correo que programó y siguen activos: {heredados}. Revisa sus destinos en «Envío de informes»." if heredados else ""
            return f"{usuario} ya no es administrador ni puede entrar.{aviso}"
        case ["admin", usuario]:
            clave = componer(cargar()).acceso.crear_admin(usuario)
            return _credenciales(usuario, clave) if clave else f"El usuario {usuario} ya existe. No se ha cambiado nada."
        case ["restablecer", usuario]:
            return _credenciales(usuario, componer(cargar()).acceso.restablecer(usuario))
        case ["copiar", *antes] if antes in ([], ["antes"]):
            copia = componer_copias(cargar()).copiar(Motivo.ANTES_DE_RESTAURAR if antes else Motivo.MANUAL)
            return _linea(copia) if copia else ""
        case ["copias"]:
            return "\n".join(map(_linea, componer_copias(cargar()).listar()))
        case ["comprobar", id]:
            componer_copias(cargar()).comprobar(id)
            return "La copia está completa."
        case ["restaurar", id]:
            componer_copias(cargar()).restaurar(id)
            return "Datos restaurados."
    raise ErrorPortal(__doc__)


if __name__ == "__main__":
    logging.basicConfig(level=logging.ERROR, format="%(message)s")
    try:
        print(ejecutar(sys.argv[1:]))
    except (ErrorPortal, DefinicionInvalida) as e:
        sys.exit(f"[error] {e}")
