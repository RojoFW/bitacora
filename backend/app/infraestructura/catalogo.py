"""Lee las definiciones de tipos/: una carpeta por tipo de log."""
import re
from pathlib import Path

import yaml

from ..dominio.lectura import FECHA, Lector, Regla
from ..dominio.tablero import Panel, TipoDeLog, TipoPanel

_CLAVES_DE_PANEL = {"tipo", "titulo", "filtro", "campo", "limite", "color", "ayuda", "nombres"}
_CLAVES_DE_LECTOR = {"fecha", "requeridos", "patrones", "extraer", "reglas", "numeros", "identidad"}
_CAMPO = re.compile("_?[a-z][a-z0-9_]*")


class DefinicionInvalida(Exception):
    pass


def leer_catalogo(raiz: Path) -> dict[str, TipoDeLog]:
    tipos = {c.name: _LectorDeTipo(c).leer() for c in sorted(raiz.iterdir()) if c.is_dir()}
    if not tipos:
        raise DefinicionInvalida("no hay ningún tipo de log")
    return tipos


class _LectorDeTipo:
    def __init__(self, carpeta: Path):
        self._carpeta, self._id = carpeta, carpeta.name

    def leer(self) -> TipoDeLog:
        self._exigir(re.fullmatch(r"[a-z][a-z0-9]{1,30}", self._id), "la carpeta solo admite minúsculas y números")
        d = self._abrir("dashboard.yaml")
        self._exigir(isinstance(d, dict) and d.get("nombre"), "falta nombre")
        self._exigir(isinstance(d["nombre"], str) and len(d["nombre"]) <= 40, "nombre debe ser un texto de 40 letras como máximo")
        self._exigir(isinstance(d.get("paneles"), list) and d["paneles"], "falta la lista de paneles")
        lector = self._lector(self._abrir("lector.yaml"))
        campos = set(lector.campos)
        return TipoDeLog(self._id, d["nombre"], lector,
                         tuple(self._panel(n, p, campos) for n, p in enumerate(d["paneles"], 1)))

    def _lector(self, d: object) -> Lector:
        self._exigir(isinstance(d, dict) and isinstance(d.get("fecha"), str), "lector.yaml: falta fecha")
        self._exigir(d.keys() <= _CLAVES_DE_LECTOR, f"lector.yaml: no se reconoce {sorted(d.keys() - _CLAVES_DE_LECTOR)}")
        self._exigir(bool(d.get("patrones")) != bool(d.get("extraer")), "lector.yaml: usa patrones (texto) o extraer (JSON)")
        try:
            patrones = tuple(re.compile(p) for p in d.get("patrones", ()))
            reglas = tuple(Regla(dict(r["poner"]), {c: re.compile(e) for c, e in r.get("si", {}).items()}) for r in d.get("reglas", ()))
            extraer = {c: (r,) if isinstance(r, str) else tuple(r) for c, r in d.get("extraer", {}).items()}
        except (re.error, TypeError, KeyError, AttributeError, ValueError) as e:
            raise DefinicionInvalida(f"{self._id}: lector.yaml: patrón o regla mal escritos: {e!r}") from e
        self._exigir(all(d["fecha"] in p.groupindex for p in patrones), f"lector.yaml: todo patrón debe capturar {d['fecha']}")
        lector = Lector(d["fecha"], tuple(d.get("requeridos", ())), patrones, extraer, reglas, frozenset(d.get("numeros", ())),
                        d.get("identidad"))
        self._exigir(lector.campos, "lector.yaml: no guarda ningún campo")
        for campo in (*lector.campos, *lector.requeridos):
            self._exigir(_CAMPO.fullmatch(campo) and campo != FECHA, f"lector.yaml: {campo} no es un nombre de campo válido")
        sobran = lector.numeros - set(lector.campos)
        self._exigir(not sobran, f"lector.yaml: numeros incluye campos que no se guardan: {sorted(sobran)}")
        self._exigir(lector.identidad is None or lector.identidad in lector.campos, "lector.yaml: identidad debe ser un campo que se guarde")
        return lector

    def _panel(self, numero: int, p: object, campos: set[str]) -> Panel:
        donde = f"panel {numero}"
        self._exigir(isinstance(p, dict) and p.get("titulo"), f"{donde}: falta titulo")
        self._exigir(p.keys() <= _CLAVES_DE_PANEL, f"{donde}: no se reconoce {sorted(p.keys() - _CLAVES_DE_PANEL)}")
        self._exigir(p.get("tipo") in list(TipoPanel), f"{donde}: tipo debe ser {', '.join(TipoPanel)}")
        self._exigir(p.get("color", "marca") in ("marca", "alerta"), f"{donde}: color debe ser marca o alerta")
        self._exigir(isinstance(p.get("filtro", {}), dict), f"{donde}: filtro debe ser campo: valor")
        usados = [*p.get("filtro", {}), *([p.get("campo")] if p["tipo"] == TipoPanel.TOP else [])]
        for campo in usados:
            self._exigir(campo in campos, f"{donde}: el campo {campo} no lo guarda lector.yaml")
        self._exigir(isinstance(p.get("ayuda", ""), str), f"{donde}: ayuda debe ser un texto")
        nombres = p.get("nombres", {})
        self._exigir(isinstance(nombres, dict) and all(isinstance(x, str) for par in nombres.items() for x in par), f"{donde}: nombres debe ser valor: texto")
        limite = p.get("limite", 5)
        self._exigir(isinstance(limite, int) and 1 <= limite <= 20, f"{donde}: limite entre 1 y 20")
        return Panel(**{**p, "tipo": TipoPanel(p["tipo"])})

    def _abrir(self, archivo: str) -> object:
        try:
            return yaml.load((self._carpeta / archivo).read_text("utf-8"), yaml.CSafeLoader)  # safe_load, pero en C
        except FileNotFoundError:
            raise DefinicionInvalida(f"{self._id}: falta {archivo}") from None
        except (yaml.YAMLError, ValueError) as e:
            raise DefinicionInvalida(f"{self._id}: {archivo} está mal escrito: {e}") from e

    def _exigir(self, condicion: object, texto: str) -> None:
        if not condicion:
            raise DefinicionInvalida(f"{self._id}: {texto}")
