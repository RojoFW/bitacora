"""Errores con un mensaje que puede leer el usuario. La capa HTTP decide su código de estado."""


class ErrorPortal(Exception):
    pass


class DatosNoValidos(ErrorPortal):
    pass


class SinSesion(ErrorPortal):
    pass


class AccesoDenegado(ErrorPortal):
    pass


class NoEncontrado(ErrorPortal):
    pass


class Conflicto(ErrorPortal):
    pass


class ArchivoRechazado(ErrorPortal):
    """El archivo no corresponde al tipo de log o al mes indicados."""


class ArchivoDemasiadoGrande(ErrorPortal):
    pass


class SinEspacio(ErrorPortal):
    pass


class CopiaFallida(ErrorPortal):
    """No se pudo hacer, comprobar o restaurar una copia de seguridad."""


class Ocupado(ErrorPortal):
    """Hay que esperar: demasiados intentos o demasiado trabajo en curso."""


class BotNoDisponible(ErrorPortal):
    """El bot de Telegram no responde: hay que reintentarlo."""


class ChatPerdido(ErrorPortal):
    """El usuario bloqueó el bot o borró el chat."""


class EnvioRechazado(ErrorPortal):
    """El bot no entiende el mensaje: reintentarlo no sirve."""


class DatosNoDisponibles(ErrorPortal):
    """El almacén de eventos no responde."""

    def __init__(self, detalle: str = ""):
        super().__init__("Los datos no están disponibles ahora. Vuelve a intentarlo en unos minutos.")
        self.detalle = detalle  # para el registro; no se muestra
