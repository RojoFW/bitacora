#!/usr/bin/env python3
"""Prueba un tipo de log con un archivo de muestra, usando el código real del portal y sin instalar nada.

  python3 probar_tipo.py CARPETA_DEL_TIPO MUESTRA

Muestra las líneas rechazadas, los campos guardados, los datos del JSON que nadie guarda y lo que saldría en cada panel.
Termina con 1 si el portal rechazaría el archivo. Se ejecuta dentro de la imagen bitacora-backend, sin red."""
import argparse
import datetime as dt
import gzip
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

DENTRO = "PROBAR_TIPO_DENTRO"


def en_la_imagen(tipo: Path, muestra: Path) -> int:
    raiz = Path(__file__).resolve().parents[4]
    imagen = f"bitacora-backend:{(raiz / 'VERSION').read_text().strip()}"
    if subprocess.run(["docker", "image", "inspect", imagen], capture_output=True).returncode:
        sys.exit(f"[error] falta la imagen {imagen}: ejecuta ./portal.sh construir")
    compilado = raiz / "lector/target/release/lector-logs"  # el de la imagen no tiene lo que se acabe de cambiar en lector/

    def montar(origen: Path, destino: str) -> list[str]:
        return ["--mount", f"type=bind,source={origen},target={destino},readonly"]
    return subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", f"{os.getuid()}:{os.getgid()}", "-e", f"{DENTRO}=1",
                           "-e", "PYTHONPATH=/p/backend", "-e", "PYTHONDONTWRITEBYTECODE=1", *montar(raiz / "backend", "/p/backend"),
                           *montar(Path(__file__).resolve(), "/probar.py"), *montar(tipo, f"/t/{tipo.name}"), *montar(muestra, "/muestra"),
                           *(montar(compilado, "/usr/local/bin/lector-logs") if compilado.is_file() else []),
                           *(x for c in {c.name: c for r in ("tipos-preparados", "tipos") for c in (raiz / r).iterdir() if c.is_dir()}.values()
                             for x in montar(c, f"/otros/{c.name}")),
                           "--entrypoint", "python", imagen, "/probar.py", f"/t/{tipo.name}", "/muestra"]).returncode


def hojas(dato: object, ruta: str = ""):
    """Rutas con dato de un JSON. En las listas solo se mira el primer elemento."""
    if isinstance(dato, dict):
        for clave, valor in dato.items():
            yield from hojas(valor, f"{ruta}.{clave}" if ruta else clave)
    elif isinstance(dato, list) and dato and isinstance(dato[0], (dict, list)):
        yield from hojas(dato[0], f"{ruta}.0")
    elif dato not in (None, "", []):
        yield ruta, dato


def corto(valor: object, largo: int = 70) -> str:
    texto = str(valor).replace("\n", " ")
    return texto if len(texto) <= largo else texto[:largo] + "…"


def probar(carpeta: Path, muestra: Path) -> int:
    from zoneinfo import ZoneInfo

    from app.dominio.comprobacion import MALAS_AL_EMPEZAR
    from app.dominio.errores import ArchivoRechazado
    from app.dominio.lectura import FECHA
    from app.dominio.modelos import Entrega, Estado, Subida
    from app.dominio.periodo import Mes, Periodo
    from app.infraestructura.catalogo import DefinicionInvalida, leer_catalogo
    from app.infraestructura.eventos import EventosDuckDB
    from app.infraestructura.lector import comprobar_lector, leer_log

    zona = ZoneInfo(os.environ.get("ZONA_HORARIA", "America/Havana"))
    try:
        tipo = leer_catalogo(carpeta.parent)[carpeta.name]
    except DefinicionInvalida as e:
        sys.exit(f"[error] {e}")
    if error := comprobar_lector(tipo.lector):
        sys.exit(f"[error] {tipo.id}: lector.yaml: {error}")
    lector, actual = tipo.lector, Mes.de(dt.datetime.now(zona))
    print(f"{tipo.id}: «{tipo.nombre}», {len(lector.campos)} campos, {len(tipo.paneles)} paneles")

    temporal = tempfile.TemporaryDirectory()
    leidos = Path(temporal.name) / "eventos"
    leido = leer_log(muestra, leidos, lector, actual, zona, 1 << 40)
    llenos, ejemplos, libres, malas = Counter(), {}, {}, []
    with open(leidos, "rb") as f:
        for evento in map(json.loads, f):
            del evento[FECHA]
            for campo, valor in evento.items():
                llenos[campo] += 1
                vistos = ejemplos.setdefault(campo, [])
                if len(vistos) < 3 and valor not in vistos:
                    vistos.append(valor)
    fallos, buenas = dict(leido.fallos), leido.buenas
    usadas = {lector.fecha, *(r for rutas in lector.extraer.values() for r in rutas)}
    with open(muestra, "rb") as f:
        comprimida = f.read(2) == b"\x1f\x8b"
    with (gzip.open if comprimida else open)(muestra, "rb") as f:
        for n, linea in enumerate(f, 1):
            if n in fallos:
                malas.append((n, fallos[n], linea.strip()[:160].decode("utf-8", "replace")))
            elif linea.strip() and not lector.patrones:
                try:
                    datos = json.loads(linea)
                except ValueError:  # más allá de los rechazos que se detallan
                    continue
                for ruta, valor in hojas(datos):
                    if ruta not in usadas:
                        cuenta, ejemplo = libres.get(ruta, (0, valor))
                        libres[ruta] = (cuenta + 1, ejemplo)

    total = buenas + leido.malas
    print(f"\nLíneas: {buenas} válidas y {leido.malas} rechazadas ({100 * leido.malas / max(total, 1):.2f} %; el portal admite hasta el 1 %)")
    for motivo, cuantas in Counter(m for _, m, _ in malas).most_common(5):
        print(f"  {cuantas} × {corto(motivo)}")
        distintas = {}  # una por comienzo parecido, sin contar cifras: así se ven los distintos programas
        for n, m, texto in malas:
            if m == motivo:
                distintas.setdefault(re.sub(r"\d+", "", texto)[:60], (n, texto))
        for n, texto in list(distintas.values())[:6]:
            print(f"      línea {n}: {texto}")
    if not buenas:
        print(f"\n[RECHAZADO] No vale ninguna línea. Se deja de leer tras las {MALAS_AL_EMPEZAR} primeras, como en el portal: puede haber otras distintas después.")
        return 1
    print("Meses:", ", ".join(f"{m}: {c}" for m, c in sorted(leido.meses.items())))
    for i, usos in enumerate(leido.patrones, 1):
        print(f"  patrón {i}: {usos} líneas{'' if usos else '   <- ninguna'}")

    print("\nCampos guardados (porcentaje de líneas con dato y hasta tres valores)")
    for campo in sorted(lector.campos, key=lambda c: -llenos[c]):
        valores = ejemplos.get(campo, [])
        aviso = "  <- sin datos en esta muestra" if not llenos[campo] else ""
        if campo in lector.numeros and llenos[campo] and not all(re.fullmatch(r"-?\d+", str(v)) for v in valores):
            aviso = "  <- está en numeros y no es un entero"
        if re.search(r"(?i)passw|contrase|token|secret|authoriz|cookie", f"{campo} {valores}"):
            aviso += "  <- ¿dato secreto?"
        print(f"  {100 * llenos[campo] / buenas:5.1f} %  {campo:22} {' | '.join(corto(v, 32) for v in valores)}{aviso}")
    if lector.patrones:
        print("  En un log de texto no se puede saber qué falta: compara los campos con las líneas de la muestra.")
    if libres:
        print(f"\nDatos de la muestra que NO se guardan ({len(libres)}). Agrega los que sirvan para seguridad:")
        for ruta, (cuenta, ejemplo) in sorted(libres.items(), key=lambda x: -x[1][0])[:80]:
            print(f"  {100 * cuenta / buenas:5.1f} %  {ruta:34} {corto(ejemplo, 50)}")

    if lector.identidad:
        print(f"\nEl equipo se reconoce por {lector.identidad}: {', '.join(map(str, ejemplos.get(lector.identidad, []))) or 'sin datos en esta muestra'}")
    with temporal:
        try:
            leido.exigir_formato(tipo.nombre)
        except ArchivoRechazado as e:
            print(f"\n[RECHAZADO] {e}")
            return 1
        mes = leido.mes  # el que detectaría el portal; lo de otros meses no se guarda
        almacen = EventosDuckDB(Path(temporal.name) / "datos", zona)
        subida = Subida("muestra", Entrega(tipo.id, 1, mes), Estado.PROCESANDO, None)
        almacen.guardar(subida, lector, leidos)
        print(f"\nPaneles de {mes.nombre} de {mes.anio}")
        for panel, medida in zip(tipo.paneles, almacen.medir(tipo.id, 1, Periodo.crear(mes), [subida], tipo.paneles)):
            print(f"  {panel.titulo} [{panel.tipo}]: {medida.total}{'' if medida.total else '   <- cero: revisa el filtro o la muestra'}")
            if panel.tipo == "por_dia":
                print("      " + ", ".join(f"{dia}: {veces}" for dia, veces in medida.desglose))
            if panel.tipo == "top":
                for valor, veces in medida.desglose:
                    print(f"      {veces:8}  {corto(valor)}")
    for otro in leer_catalogo(Path("/otros")).values():
        try:
            leer_log(muestra, Path(os.devnull), otro.lector, actual, zona, 1 << 40).exigir_formato(otro.nombre)
        except ArchivoRechazado:
            continue
        if otro.id != tipo.id:
            print(f"\n[AVISO] El tipo «{otro.id}» también acepta esta muestra: alguno de los dos es demasiado amplio.")
    print("\n[ACEPTADO] Contrasta estas cifras con un recuento aparte.")
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("tipo", type=Path)
    a.add_argument("muestra", type=Path)
    o = a.parse_args()
    if os.environ.get(DENTRO):
        sys.exit(probar(o.tipo, o.muestra))
    if not (o.tipo / "lector.yaml").is_file() or not o.muestra.is_file():
        sys.exit("[error] indica la carpeta del tipo, con su lector.yaml, y el archivo de muestra")
    sys.exit(en_la_imagen(o.tipo.resolve(), o.muestra.resolve()))
