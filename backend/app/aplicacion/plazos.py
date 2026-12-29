from ..dominio.modelos import ClaseAviso, Entrega, Usuario
from ..dominio.periodo import Mes
from ..dominio.plazos import AVISOS_DE_PLAZO, aviso_que_corresponde, mes_exigido, validar_plazo
from .calendarios import calendarios
from .puertos import AbrirTransaccion, Catalogo, Reloj


class ServicioDePlazos:
    def __init__(self, transaccion: AbrirTransaccion, catalogo: Catalogo, reloj: Reloj, meses: int):
        self._transaccion, self._catalogo, self._reloj, self._meses = transaccion, catalogo, reloj, meses

    def cambiar(self, usuario: Usuario, dia: int) -> None:
        usuario.exigir_admin()
        with self._transaccion() as t:
            t.ajustes.fijar_plazo(validar_plazo(dia))
        self.revisar()

    def registrar_tipos(self) -> None:
        """Un tipo que se activa con el portal en marcha se exige desde entonces, no desde el alta de cada institución."""
        with self._transaccion() as t:
            conocidos = t.ajustes.tipos_activados()
            desde = mes_exigido(self._reloj().date()) if conocidos else Mes(2000, 1)
            for tipo in self._catalogo.keys() - conocidos.keys():
                t.ajustes.activar_tipo(tipo, desde)

    def revisar(self) -> None:
        """Deja, para cada entrega exigida, solo el aviso que le corresponde hoy."""
        ahora = self._reloj()
        mes = mes_exigido(ahora.date())
        with self._transaccion() as t:
            aviso = aviso_que_corresponde(ahora.date(), t.ajustes.plazo())
            for (institucion, tipo), c in calendarios(t, list(self._catalogo), t.instituciones.todas(), ahora.date(), self._meses).items():
                entrega = Entrega(tipo, institucion, mes)
                procede: ClaseAviso | None = aviso if c.debe(mes) else None
                t.avisos.retirar([a for a in AVISOS_DE_PLAZO if a != procede], entrega)
                if procede:
                    t.avisos.crear(procede, entrega, ahora)
