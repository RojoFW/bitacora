"""Forma de los datos que entran y salen por HTTP."""
import datetime as dt
from collections.abc import Callable
from dataclasses import asdict
from typing import Annotated

from fastapi import Response
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from ..aplicacion.informes import Informe
from ..aplicacion.portal import Resumen
from ..aplicacion.programados import Persona
from ..dominio.modelos import NOMBRE_DE_USUARIO, Aviso, Decision, Institucion, Subida, Usuario
from ..dominio.plazos import Calendario
from ..dominio.programados import Programado
from ..dominio.telegram import Vinculo


def _codificable(texto: str) -> str:
    texto.encode()  # JSON admite medios caracteres Unicode que no se pueden guardar
    return texto


Texto = Annotated[str, AfterValidator(_codificable)]
Clave = Annotated[Texto, Field(max_length=200)]


class Credenciales(BaseModel):
    usuario: Annotated[Texto, Field(max_length=64)]
    clave: Clave


class CambioDeClave(BaseModel):
    actual: Clave = ""  # no se pide al estrenar la temporal
    nueva: Clave


NombreDeUsuario = Annotated[str, StringConstraints(strip_whitespace=True, pattern=NOMBRE_DE_USUARIO)]


Alias = Annotated[Texto, Field(max_length=64)]  # lo comprueba el portal, que explica qué falta


class NuevoUsuario(BaseModel):
    usuario: NombreDeUsuario
    telegram: Alias = ""


class NuevaInstitucion(BaseModel):
    nombre: Annotated[Texto, StringConstraints(strip_whitespace=True, min_length=2, max_length=64)]
    usuario: NombreDeUsuario
    telegram: Alias = ""


class Plazo(BaseModel):
    dia: int


class Lectura(BaseModel):
    aviso: int | None = None


class Confirmacion(BaseModel):
    accion: Decision


class CuentaDeTelegram(BaseModel):
    telegram: Alias


class DiaDeEnvio(BaseModel):
    dia: int


class NuevoProgramado(BaseModel):
    dia: int
    institucion: int | None = None
    usuario: int | None = None  # por Telegram; si no, por correo
    correo: Annotated[Texto, Field(max_length=254)] = ""


def perfil(u: Usuario) -> dict:
    return {"usuario": u.usuario, "admin": u.es_admin, "institucion": u.institucion, "cambiar_clave": u.cambiar_clave}


def usuario(u: Usuario, v: Vinculo | None) -> dict:
    return {"id": u.id, "usuario": u.usuario, "institucion": u.institucion, "estrenado": not u.cambiar_clave, "telegram": vinculo(v)}


def subida(s: Subida, vigente: Subida | None) -> dict:
    """vigente: los datos que ya tiene ese mes."""
    return {"id": s.id, "tipo": s.entrega.tipo, "institucion": s.entrega.institucion, "mes": str(s.entrega.mes),
            "estado": s.estado, "eventos": s.eventos, "detalle": s.detalle,
            "revision": asdict(s.revision) if s.revision else None, "actuales": vigente.eventos if vigente else None}


def aviso(a: Aviso) -> dict:
    e = a.entrega
    return {"id": a.id, "clase": a.clase, "tipo": e and e.tipo, "institucion": e and e.institucion, "nombre": a.nombre,
            "mes": str(e.mes) if e else None, "detalle": a.detalle, "creado": a.creado, "leido": a.leido}


def resumen(r: Resumen) -> dict:
    def por_tipo(institucion: int, dato: Callable[[Calendario], object]) -> dict:
        return {t.id: dato(r.calendarios[institucion, t.id]) for t in r.tipos}
    return {
        "hoy": r.hoy, "plazo": r.plazo, "meses": [str(m) for m in r.meses],
        "tipos": [{"id": t.id, "nombre": t.nombre} for t in r.tipos],
        "instituciones": [{"id": i.id, "nombre": i.nombre, "entregas": por_tipo(i.id, lambda c: [str(m) for m in sorted(c.entregados)]),
                           "debe_desde": por_tipo(i.id, lambda c: str(c.inicio)), "corresponde": por_tipo(i.id, lambda c: str(c.corresponde))}
                          for i in r.instituciones],
        "en_curso": [s.id for s in r.en_curso],
        "avisos": [aviso(a) for a in r.avisos],
    }


def pdf(i: Informe) -> Response:
    return Response(i.contenido, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{i.archivo}"'})


def vinculo(v: Vinculo | None) -> dict | None:
    """activo: ya escribió al bot y recibe los avisos."""
    return {"alias": v.cuenta.alias, "nombre": v.cuenta.nombre, "comprobado": v.cuenta.numero is not None, "activo": v.desde is not None} if v else None


def programados(todos: list[Programado], personas: list[Persona], hoy: dt.date) -> dict:
    return {
        "programados": [{"id": p.id, "dia": p.dia, "usuario": p.usuario, "correo": p.correo, "institucion": p.institucion,
                         "proximo": p.proximo(hoy).isoformat(), "fallo": p.fallo} for p in todos],
        "personas": [{"id": x.usuario.id, "usuario": x.usuario.usuario, "institucion": x.usuario.institucion, "telegram": vinculo(x.vinculo)}
                     for x in personas]}


# --- Para el bot: solo lo que se cuenta en el chat ---

def entregas_del_chat(u: Usuario, r: Resumen, informes: bool) -> dict:
    def de(i: Institucion) -> dict:
        suyos = {t.id: r.calendarios[i.id, t.id] for t in r.tipos}
        con_datos = {m for c in suyos.values() for m in c.entregados}
        return {"id": i.id, "nombre": i.nombre, "debe": {t: [str(m) for m in c.debidos] for t, c in suyos.items()},
                "con_datos": [str(m) for m in sorted(con_datos, reverse=True)]}
    return {"usuario": u.usuario, "admin": u.es_admin, "hoy": r.hoy, "plazo": r.plazo, "informes": informes,
            "tipos": [{"id": t.id, "nombre": t.nombre} for t in r.tipos], "instituciones": [de(i) for i in r.instituciones]}
