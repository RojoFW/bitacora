"""Único lugar donde se eligen las tecnologías concretas y se conectan con los casos de uso."""
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from .aplicacion.acceso import LimiteDeIntentos, ServicioDeAcceso
from .aplicacion.copias import ServicioDeCopias
from .aplicacion.envios import ServicioDeEnvios
from .aplicacion.informes import ServicioDeInformes
from .aplicacion.plazos import ServicioDePlazos
from .aplicacion.portal import ServicioDelPortal
from .aplicacion.programados import ServicioDeProgramados
from .aplicacion.puertos import Claves, GeneradorDeInformes, Mensajero, Reloj
from .aplicacion.retencion import ServicioDeRetencion
from .aplicacion.subidas import ServicioDeSubidas
from .aplicacion.tableros import ServicioDeTableros
from .aplicacion.usuarios import ServicioDeUsuarios
from .aplicacion.vinculos import ServicioDeVinculos
from .config import Config
from .infraestructura.archivos import ArchivosEnDisco
from .infraestructura.catalogo import leer_catalogo
from .infraestructura.claves import ClavesScrypt
from .infraestructura.copias import BASE, EVENTOS, CopiasEnDisco
from .infraestructura.eventos import EventosDuckDB
from .infraestructura.informe_pdf import InformesPDF
from .infraestructura.bot import BotHTTP
from .infraestructura.sqlite.base import BaseSQLite


@dataclass(frozen=True)
class Portal:
    config: Config
    base: BaseSQLite
    reloj: Reloj
    acceso: ServicioDeAcceso
    usuarios: ServicioDeUsuarios
    inicio: ServicioDelPortal
    plazos: ServicioDePlazos
    subidas: ServicioDeSubidas
    tableros: ServicioDeTableros
    informes: ServicioDeInformes
    retencion: ServicioDeRetencion
    copias: ServicioDeCopias
    vinculos: ServicioDeVinculos
    envios: ServicioDeEnvios
    programados: ServicioDeProgramados


def componer(config: Config, *, reloj: Reloj | None = None,
             generador: GeneradorDeInformes | None = None, claves: Claves | None = None,
             mensajero: Mensajero | None = None) -> Portal:
    """Las pruebas sustituyen por parámetro lo que no quieren usar de verdad."""
    reloj = reloj or (lambda: dt.datetime.now(config.zona))
    almacen = CopiasEnDisco(config.datos, config.copias, config.version)
    almacen.recuperar()  # antes de abrir los datos
    eventos = EventosDuckDB(config.datos / EVENTOS, config.zona)
    generador = generador or InformesPDF(config.informes, reloj)
    catalogo = leer_catalogo(config.tipos)
    archivos = ArchivosEnDisco(config.datos / "entrada", config.max_subida, config.zona)
    base = BaseSQLite(config.datos / BASE)
    base.preparar()
    t, claves, meses = base.transaccion, claves or ClavesScrypt(), config.meses_retencion
    trabajos = ThreadPoolExecutor(max_workers=2, thread_name_prefix="subida")
    tableros = ServicioDeTableros(t, catalogo, eventos)
    acceso = ServicioDeAcceso(t, claves, reloj, LimiteDeIntentos(reloj))
    secreto = config.bot_secreto
    mensajero = mensajero or BotHTTP("http://bot:8080", secreto or config.correo_secreto)
    vinculos = ServicioDeVinculos(t, reloj, mensajero, secreto, config.telegram_bot, config.telegram_informes)
    informes = ServicioDeInformes(t, catalogo, tableros, generador)
    return Portal(
        config=config, base=base, reloj=reloj,
        acceso=acceso,
        usuarios=ServicioDeUsuarios(t, claves, acceso, eventos, vinculos),
        inicio=ServicioDelPortal(t, catalogo, claves, reloj, meses, vinculos),
        plazos=ServicioDePlazos(t, catalogo, reloj, meses),
        subidas=ServicioDeSubidas(t, catalogo, archivos, eventos, reloj, meses, trabajos.submit),
        tableros=tableros,
        informes=informes,
        retencion=ServicioDeRetencion(t, eventos, reloj, meses),
        copias=ServicioDeCopias(t, almacen, reloj),
        vinculos=vinculos,
        envios=ServicioDeEnvios(t, catalogo, mensajero),
        programados=ServicioDeProgramados(t, informes, mensajero, vinculos, reloj, bool(config.correo_secreto)))


def componer_copias(config: Config) -> ServicioDeCopias:
    """Solo las copias, para la línea de órdenes: sin crear ni abrir los datos, que pueden faltar o estar dañados."""
    return ServicioDeCopias(BaseSQLite(config.datos / BASE).transaccion, CopiasEnDisco(config.datos, config.copias, config.version),
                            lambda: dt.datetime.now(config.zona))
