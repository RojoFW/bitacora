"""Lo que se ve al entrar: instituciones, entregas y avisos; y el alta de instituciones."""
from collections.abc import Sequence
from dataclasses import dataclass

from ..dominio.modelos import Aviso, Estado, Institucion, Subida, Usuario
from ..dominio.periodo import Mes
from ..dominio.plazos import Calendario
from ..dominio.tablero import TipoDeLog
from .calendarios import calendarios
from .puertos import AbrirTransaccion, Catalogo, Claves, Reloj
from .vinculos import ServicioDeVinculos


@dataclass(frozen=True)
class Resumen:
    hoy: str
    plazo: int
    meses: list[Mes]
    tipos: list[TipoDeLog]  # los activos: lo demás solo se refiere a ellos
    instituciones: list[Institucion]
    calendarios: dict[tuple[int, str], Calendario]  # por institución y tipo
    en_curso: Sequence[Subida]  # las que empezó el usuario: puede retomarlas
    avisos: list[Aviso]


@dataclass(frozen=True)
class AltaDeInstitucion:
    id: int
    nombre: str
    usuario: str
    clave: str  # temporal: solo se muestra una vez


class ServicioDelPortal:
    def __init__(self, transaccion: AbrirTransaccion, catalogo: Catalogo, claves: Claves, reloj: Reloj, meses: int,
                 vinculos: ServicioDeVinculos):
        self._transaccion, self._catalogo, self._claves = transaccion, catalogo, claves
        self._reloj, self._meses, self._vinculos = reloj, meses, vinculos

    def resumen(self, usuario: Usuario) -> Resumen:
        suya, hoy = usuario.ambito(None), self._reloj().date()
        with self._transaccion() as t:
            instituciones = [i for i in t.instituciones.todas() if suya in (None, i.id)]
            return Resumen(
                hoy=hoy.isoformat(), plazo=t.ajustes.plazo(),
                meses=[Mes.de(hoy).mover(-n) for n in range(self._meses + 1)],
                tipos=list(self._catalogo.values()),
                instituciones=instituciones,
                calendarios=calendarios(t, list(self._catalogo), instituciones, hoy, self._meses),
                en_curso=[s for s in t.subidas.con_estado([Estado.COMPROBANDO, Estado.PROCESANDO, Estado.POR_CONFIRMAR], suya)
                          if s.autor == usuario.id and s.entrega.tipo in self._catalogo],
                avisos=[a for a in t.avisos.visibles(usuario) if not a.entrega or a.entrega.tipo in self._catalogo])

    def crear_institucion(self, usuario: Usuario, nombre: str, usuario_cliente: str, telegram: str) -> AltaDeInstitucion:
        usuario.exigir_admin()
        cuenta = self._vinculos.comprobar(telegram)
        temporal = self._claves.temporal()
        cifrada = self._claves.cifrar(temporal)
        with self._transaccion() as t:  # la institución y su usuario se crean juntos o no se crean
            id = t.instituciones.crear(nombre, self._reloj())
            cliente = t.usuarios.crear(usuario_cliente, cifrada, id)
            if cuenta:
                t.vinculos.asociar(cliente, cuenta)
        return AltaDeInstitucion(id, nombre, usuario_cliente, temporal)

    def marcar_leidos(self, usuario: Usuario, aviso: int | None) -> None:
        """None marca todos. Solo afecta a los avisos que el usuario puede ver."""
        with self._transaccion() as t:
            visibles = [a.id for a in t.avisos.visibles(usuario)]
            t.avisos.marcar_leidos(usuario.id, visibles if aviso is None else [i for i in visibles if i == aviso])
