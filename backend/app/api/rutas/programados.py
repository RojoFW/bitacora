"""Informes que se envían solos. Solo el administrador."""
from fastapi import APIRouter

from .. import esquemas
from ..dependencias import Activo, PortalDep

rutas = APIRouter(prefix="/programados")


@rutas.get("")
def ver(portal: PortalDep, usuario: Activo):
    return esquemas.programados(*portal.programados.listar(usuario), portal.reloj().date())


@rutas.post("", status_code=201)
def crear(datos: esquemas.NuevoProgramado, portal: PortalDep, usuario: Activo):
    portal.programados.crear(usuario, datos.dia, datos.institucion, datos.usuario, datos.correo)


@rutas.put("/{id}", status_code=204)
def cambiar_dia(id: str, datos: esquemas.DiaDeEnvio, portal: PortalDep, usuario: Activo):
    portal.programados.cambiar_dia(usuario, id, datos.dia)


@rutas.delete("/{id}", status_code=204)
def borrar(id: str, portal: PortalDep, usuario: Activo):
    portal.programados.borrar(usuario, id)


@rutas.post("/{id}/enviar", status_code=204)
def enviar(id: str, portal: PortalDep, usuario: Activo):
    portal.programados.enviar_ahora(usuario, id)
