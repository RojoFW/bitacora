#!/usr/bin/env python3
"""Busca los olvidos típicos al cambiar la identidad del portal. Uso, desde cualquier carpeta del proyecto:
comprobar_tema.py [--anterior PALABRA_O_COLOR ...]      Sale con 1 si hay algún FALLO."""
import argparse
import re
import sys
from pathlib import Path

RAIZ = next((p for p in Path(__file__).resolve().parents if (p / "frontend/src/estilos/base.css").is_file()), None)
PAREJAS = {"--azul": "marca", "--alerta": "alerta", "--negro": "texto", "--tenue": "tenue", "--linea": "linea"}
VARIABLES = [*PAREJAS, "--circuito", "--claro", "--suave", "--fondo", "--hecho", "--atraso"]
LOGOS = ("logo-vertical.svg", "isotipo.svg")
fallos = 0


def decir(bien: bool, texto: str, aviso: bool = False) -> None:
    global fallos
    fallos += not bien and not aviso
    print(f"{'ok   ' if bien else 'AVISO' if aviso else 'FALLO'}  {texto}")


def rgb(color: str) -> tuple[float, ...]:
    c = color.strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{3}|[0-9a-fA-F]{6}", c):
        sys.exit(f"FALLO  «{color}» no es un color #rgb o #rrggbb")
    c = "".join(x * 2 for x in c) if len(c) == 3 else c
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lineal(color: str) -> list[float]:
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in rgb(color)]


def contraste(a: str, b: str) -> float:
    la, lb = (sum(p * x for p, x in zip((.2126, .7152, .0722), lineal(c))) for c in (a, b))
    return (max(la, lb) + .05) / (min(la, lb) + .05)


def oklab(lin: list[float]) -> list[float]:
    r, g, b = (min(1, max(0, x)) for x in lin)
    l, m, s = ((x * r + y * g + z * b) ** (1 / 3) for x, y, z in (
        (.4122214708, .5363325363, .0514459929), (.2119034982, .6806995451, .1073969566), (.0883024619, .2817188376, .6299787005)))
    return [.2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s,
            .0259040371 * l + .7827717662 * m - .808675766 * s]


# Machado et al. 2009, severidad máxima
VISION = {"normal": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
          "protanopia": ((.152286, 1.052583, -.204868), (.114503, .786281, .099216), (-.003882, -.048116, 1.051998)),
          "deuteranopia": ((.367322, .860646, -.227968), (.280085, .672501, .047413), (-.01182, .04294, .968881))}


def distancia(a: str, b: str, vision: str) -> float:
    va, vb = (oklab([sum(m * x for m, x in zip(f, lineal(c))) for f in VISION[vision]]) for c in (a, b))
    return 100 * sum((x - y) ** 2 for x, y in zip(va, vb)) ** .5


def colores(css: str, informe: str) -> None:
    v = dict(re.findall(r"(--[a-z]+):\s*(#[0-9a-fA-F]+)", css))
    if faltan := [x for x in VARIABLES if x not in v]:
        return decir(False, f"base.css no define {', '.join(faltan)}: cambia los valores, no los nombres")
    bloque = re.search(r"set COLORES = \{(.*?)\}", informe, re.S)
    pdf = dict(re.findall(r'"(\w+)":\s*"(#[0-9a-fA-F]+)"', bloque[1])) if bloque else {}
    for var, clave in PAREJAS.items():
        igual = clave in pdf and rgb(pdf[clave]) == rgb(v[var])
        decir(igual, f"{var} {v[var]} y «{clave}» del informe {pdf.get(clave, 'no existe')}")
    sueltos = set(re.findall(r"#[0-9a-fA-F]{3,6}\b", informe.replace(bloque[0], "") if bloque else informe))
    decir(not sueltos, f"informe sin colores escritos fuera de COLORES {sorted(sueltos) or ''}")
    for a, b, minimo, que in (("--azul", "#fff", 4.5, "texto blanco sobre el color principal"),
                              ("--tenue", v["--fondo"], 4.5, "texto secundario sobre el fondo"),
                              ("--negro", v["--fondo"], 7, "texto normal sobre el fondo"),
                              ("--azul", v["--suave"], 4.5, "color principal sobre su versión clara"),
                              ("--alerta", "#fff", 3, "cifras de alerta sobre blanco")):
        c = contraste(v[a], b)
        decir(c >= minimo, f"contraste {c:.1f}:1 (mínimo {minimo}): {que}")
    for var, que in (("--hecho", "entregado"), ("--atraso", "atrasado")):
        fondo, signo = contraste(v[var], v["--azul"]), contraste(v[var], "#000")
        decir(min(fondo, signo) >= 3, f"mes {que}: contraste {fondo:.1f}:1 con la barra y {signo:.1f}:1 con su signo (mínimo 3)")
    c = contraste(v["--claro"], v["--azul"])
    decir(c >= 4.5, f"contraste {c:.1f}:1 (mínimo 4.5): texto secundario sobre el color principal")
    c = contraste(v["--circuito"], v["--azul"])
    decir(c >= 3, f"contraste {c:.1f}:1 (mínimo 3): líneas sobre el color principal", aviso=True)
    for vision in VISION:
        for var, que in (("--azul", "color principal"), ("--circuito", "color de las líneas")):
            d = distancia(v[var], v["--alerta"], vision)
            decir(d >= 15, f"alertas distintas del {que}, visión {vision}: {d:.0f} (mínimo 15)")


def logos(css: str) -> None:
    for nombre in LOGOS:
        f = RAIZ / "frontend/public" / nombre
        if not f.is_file():
            decir(False, f"falta frontend/public/{nombre}")
            continue
        svg = f.read_text("utf-8")
        caja = re.search(r'viewBox="([^"]+)"', svg)
        decir(bool(caja), f"{nombre} tiene viewBox")
        malos = re.findall(r"<(?:script|foreignObject|image)\b|\bon\w+=|(?:href|src)=\"https?:", svg)
        decir(not malos, f"{nombre} sin código ni recursos externos {sorted(set(malos)) or ''}")
        decir("<text" not in svg, f"{nombre} con el texto convertido en trazos")
        if caja and nombre == LOGOS[0]:
            # La de tablero.css: en adaptable.css hay otra que solo la oculta en el móvil
            regla = next((r for r in re.findall(r"\.marca-de-agua \{([^}]*)\}", css) if "aspect-ratio" in r), "")
            hueco = re.search(r"aspect-ratio:\s*([\d.]+)\s*/\s*([\d.]+)", regla)
            decir("padding" not in regla or "content-box" in regla, "marca de agua con padding y box-sizing: content-box, para no deformar el logo"
                  if "padding" in regla else "marca de agua sin padding que deforme el logo")
            ancho, alto = map(float, re.split(r"[\s,]+", caja[1].strip())[2:])
            real = float(hueco[1]) / float(hueco[2]) if hueco else 0
            decir(abs(real / (ancho / alto) - 1) < .02, f"proporción de la marca de agua {real:.2f} y del logo {ancho / alto:.2f}")


def restos(anterior: list[str]) -> None:
    archivos = [f for d in ("frontend/src", "frontend/public", "backend/informes") for f in (RAIZ / d).rglob("*")
                if f.suffix in {".css", ".vue", ".js", ".html", ".svg"}]
    archivos += [RAIZ / x for x in ("frontend/index.html", "docs/IDENTIDAD.md", "AGENTS.md", "scripts/construir.sh")]
    textos = {f.relative_to(RAIZ): f.read_text("utf-8") for f in archivos if f.is_file()}
    for palabra in anterior:
        donde = [f"{f}:{n}" for f, t in textos.items() for n, l in enumerate(t.splitlines(), 1) if palabra.lower() in l.lower()]
        decir(not donde, f"sin restos de «{palabra}» {', '.join(donde[:8])}")
    externos = [str(f) for f, t in textos.items() if f.suffix != ".md" and f.name != "construir.sh"
                and re.search(r"""(?:url\(|src=|href=|@import)\s*["']?(?:https?:)?//""", t)]
    decir(not externos, f"sin recursos de internet {', '.join(externos)}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--anterior", nargs="+", default=[], help="nombre y colores de la marca que se retira")
    anterior = p.parse_args().anterior
    if not RAIZ:
        sys.exit("FALLO  no se encuentra frontend/src/estilos/base.css: ¿está la skill dentro del proyecto?")
    css = "\n".join(f.read_text("utf-8") for f in sorted((RAIZ / "frontend/src/estilos").glob("*.css")))
    colores((RAIZ / "frontend/src/estilos/base.css").read_text("utf-8"), (RAIZ / "backend/informes/base.html").read_text("utf-8"))
    logos(css)
    restos(anterior)
    print(f"\n{fallos} fallos")
    sys.exit(bool(fallos))


if __name__ == "__main__":
    main()
