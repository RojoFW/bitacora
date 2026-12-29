"""Informes que se envían solos: qué día del mes, cuál y a quién."""
import datetime as dt
import re
from dataclasses import dataclass, replace

from .errores import DatosNoValidos
from .periodo import Mes

HORA = 8  # no antes: a nadie le hace falta un informe de madrugada
_CORREO = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z0-9-]{2,63}")


def leer_correo(texto: str) -> str:
    texto = texto.strip()
    if len(texto) > 254 or not _CORREO.fullmatch(texto):
        raise DatosNoValidos("Escribe una dirección de correo, como nombre@empresa.cu.")
    return texto


def validar_dia(dia: int) -> int:
    if not 1 <= dia <= 28:  # todos los meses lo tienen
        raise DatosNoValidos("El envío debe ser un día entre 1 y 28.")
    return dia


@dataclass(frozen=True)
class Programado:
    """Cada mes, el informe del mes anterior."""
    id: str  # al azar: ni restaurando una copia se repite
    dia: int
    usuario: int  # en su nombre se genera: por Telegram, quien lo recibe; por correo, el administrador que lo programó
    correo: str | None  # None: por Telegram
    institucion: int | None  # None: todas
    ultimo: Mes  # último mes del que ya no hay nada que enviar
    fallo: str = ""  # por qué no salió el último intento

    @staticmethod
    def inicio(hoy: dt.date, dia: int) -> Mes:
        """«ultimo» al programarlo: si el día ya pasó, se empieza el mes que viene."""
        return Mes.de(hoy).mover(-1 if hoy.day > dia else -2)

    def mover(self, hoy: dt.date, dia: int) -> "Programado":
        """Con otro día. Lo ya enviado no se repite, y si el nuevo ya pasó, se empieza el mes que viene."""
        return replace(self, dia=dia, ultimo=max(self.ultimo, self.inicio(hoy, dia)), fallo="")

    def toca(self, ahora: dt.datetime) -> Mes | None:
        """El mes que hay que enviar ya. Si ese día no se pudo, sigue tocando los siguientes."""
        mes = Mes.de(ahora).mover(-1)
        return mes if self.ultimo < mes and (ahora.day, ahora.hour) >= (self.dia, HORA) else None

    def proximo(self, hoy: dt.date) -> dt.date:
        """Si es una fecha pasada, está pendiente."""
        mes = Mes.de(hoy)
        if self.ultimo >= mes.mover(-1):
            mes = mes.mover(1)
        return dt.date(mes.anio, mes.numero, self.dia)


@dataclass(frozen=True)
class EnvioDeInforme:
    lote: str  # el bot no entrega dos veces el mismo
    chat: int | None  # uno de los dos
    correo: str | None
    mes: Mes
    titulo: str
    archivo: str
    pdf: bytes
