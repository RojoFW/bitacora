from dataclasses import asdict

from fastapi import APIRouter

from .. import esquemas
from ..dependencias import Activo, PortalDep

rutas = APIRouter()


@rutas.get("/estado")
def estado(portal: PortalDep, usuario: Activo):
    return esquemas.resumen(portal.inicio.resumen(usuario)) | {
        "telegram": {"bot": portal.vinculos.bot} if portal.vinculos.activo else None,
        "envio_de_informes": {"telegram": portal.programados.por_telegram, "correo": portal.programados.por_correo} if portal.programados.activo else None}


@rutas.post("/instituciones", status_code=201)
def crear_institucion(datos: esquemas.NuevaInstitucion, portal: PortalDep, usuario: Activo):
    return asdict(portal.inicio.crear_institucion(usuario, datos.nombre, datos.usuario, datos.telegram))


@rutas.get("/usuarios")
def ver_usuarios(portal: PortalDep, usuario: Activo):
    return [esquemas.usuario(*u) for u in portal.usuarios.listar(usuario)]


@rutas.post("/instituciones/{id}/usuarios", status_code=201)
def crear_usuario(id: int, datos: esquemas.NuevoUsuario, portal: PortalDep, usuario: Activo):
    return asdict(portal.usuarios.crear(usuario, id, datos.usuario, datos.telegram))


@rutas.post("/usuarios/{id}/clave")
def restablecer_clave(id: int, portal: PortalDep, usuario: Activo):
    return asdict(portal.usuarios.restablecer(usuario, id))


@rutas.put("/usuarios/{id}/telegram", status_code=204)
def asociar_telegram(id: int, datos: esquemas.CuentaDeTelegram, portal: PortalDep, usuario: Activo):
    portal.vinculos.asociar(usuario, id, datos.telegram)


@rutas.delete("/usuarios/{id}", status_code=204)
def borrar_usuario(id: int, portal: PortalDep, usuario: Activo):
    portal.usuarios.borrar(usuario, id)


@rutas.post("/avisos/leidos", status_code=204)
def leer_avisos(datos: esquemas.Lectura, portal: PortalDep, usuario: Activo):
    portal.inicio.marcar_leidos(usuario, datos.aviso)


@rutas.put("/plazo", status_code=204)
def cambiar_plazo(datos: esquemas.Plazo, portal: PortalDep, usuario: Activo):
    portal.plazos.cambiar(usuario, datos.dia)
