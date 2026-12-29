import logging


class SinSecretos(logging.Formatter):
    """El token va dentro de las direcciones de Telegram: se borra de todo lo que se escriba, también de las trazas."""

    def __init__(self, secretos: list[str]):
        super().__init__("%(asctime)s %(name)s %(levelname)s %(message)s")
        self._secretos = [s for s in secretos if s]

    def format(self, record: logging.LogRecord) -> str:
        texto = super().format(record)
        for s in self._secretos:
            texto = texto.replace(s, "***")
        return texto


def preparar(secretos: list[str]) -> None:
    salida = logging.StreamHandler()
    salida.setFormatter(SinSecretos(secretos))
    logging.basicConfig(level=logging.INFO, handlers=[salida], force=True)
    logging.getLogger("telethon").setLevel(logging.WARNING)  # cuenta cada conexión
