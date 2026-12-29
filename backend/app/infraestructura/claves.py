import hashlib
import hmac
import secrets

_LETRAS = "abcdefghjkmnpqrstuvwxyz23456789"  # sin las que se confunden


class ClavesScrypt:
    def cifrar(self, clave: str) -> str:
        sal = secrets.token_bytes(16)
        return f"{sal.hex()}${self._derivar(clave, sal).hex()}"

    def verificar(self, clave: str, cifrada: str) -> bool:
        sal, esperada = cifrada.split("$")
        return hmac.compare_digest(self._derivar(clave, bytes.fromhex(sal)).hex(), esperada)

    def temporal(self) -> str:
        return "-".join("".join(secrets.choice(_LETRAS) for _ in range(4)) for _ in range(3))

    @staticmethod
    def _derivar(clave: str, sal: bytes) -> bytes:
        return hashlib.scrypt(clave.encode(), salt=sal, n=2**14, r=8, p=5, maxmem=64 * 1024 * 1024)
