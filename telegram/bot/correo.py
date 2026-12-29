"""Envía los informes por el servidor de correo de la empresa. Solo salida: no lee ningún buzón."""
import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import ServidorDeCorreo

log = logging.getLogger("bot.correo")
_ESPERA = 30


class SinCorreo(Exception):
    """El servidor no responde o no deja enviar ahora: hay que reintentarlo."""


class CorreoRechazado(Exception):
    """No admite esa dirección o ese mensaje: repetirlo daría lo mismo."""


class Correo:
    def __init__(self, servidor: ServidorDeCorreo, contexto: ssl.SSLContext | None = None):
        self._s, self._contexto = servidor, contexto or ssl.create_default_context()

    def comprobar(self) -> None:
        """Conecta y se identifica, sin enviar nada."""
        try:
            with self._conectar():
                pass
        except (OSError, smtplib.SMTPException) as e:
            raise SinCorreo(_motivo(e)) from None

    def enviar(self, destino: str, asunto: str, texto: str, archivo: str, pdf: bytes) -> None:
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = self._s.remitente, destino, asunto
        m["Auto-Submitted"] = "auto-generated"  # para que no contesten los «fuera de la oficina»
        m.set_content(texto)
        m.add_attachment(pdf, maintype="application", subtype="pdf", filename=archivo)
        try:
            with self._conectar() as c:
                c.send_message(m)
        except smtplib.SMTPRecipientsRefused as e:
            codigo, _ = next(iter(e.recipients.values()))
            raise (CorreoRechazado if codigo >= 500 else SinCorreo)(f"{codigo} destino no admitido") from None
        except smtplib.SMTPDataError as e:
            raise (CorreoRechazado if e.smtp_code >= 500 else SinCorreo)(_motivo(e)) from None
        except (OSError, smtplib.SMTPException) as e:
            raise SinCorreo(_motivo(e)) from None

    def _conectar(self) -> smtplib.SMTP:
        if self._s.seguridad == "ssl":
            c = smtplib.SMTP_SSL(self._s.equipo, self._s.puerto, timeout=_ESPERA, context=self._contexto)
        else:
            c = smtplib.SMTP(self._s.equipo, self._s.puerto, timeout=_ESPERA)
        try:
            if self._s.seguridad == "starttls":
                c.starttls(context=self._contexto)
            if self._s.usuario:
                c.login(self._s.usuario, self._s.clave)
        except BaseException:
            c.close()
            raise
        return c


def _motivo(e: Exception) -> str:
    """Sin lo que contesta el servidor, que puede repetir la dirección o el usuario."""
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return "usuario o contraseña no admitidos"
    if isinstance(e, ssl.SSLCertVerificationError):
        return f"certificado no válido: {e.verify_message}"
    return f"{type(e).__name__} {getattr(e, 'smtp_code', '')}".strip()
