#!/usr/bin/env python3
"""Genera dos informes PDF con datos de ejemplo y la plantilla y el logo del proyecto: institucion.pdf y conjunto.pdf.
Uso: informe_de_muestra.py CARPETA     Usa una imagen bitacora-backend ya construida, sin red."""
import datetime as dt
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def generar(destino: Path) -> None:
    from app.dominio.periodo import Mes, Periodo
    from app.dominio.tablero import PanelCalculado as P
    from app.dominio.tablero import Tablero, TipoPanel
    from app.infraestructura.informe_pdf import InformesPDF

    antes = {"mes_anterior": "octubre"}
    dias = tuple((d, 900 + d * 37 % 500) for d in range(1, 31))
    nombre = "Eventos de seguridad de la red"
    tablero = Tablero("ejemplo", nombre, 2, (
        P(TipoPanel.TOTAL, "Eventos", "marca", valor=48210, anterior=40000, **antes),
        P(TipoPanel.TOTAL, "Alertas", "alerta", valor=1320, anterior=1056, **antes),
        P(TipoPanel.POR_DIA, "Eventos por día", "marca", filas=dias, filas_anteriores=tuple(800 + d * 53 % 600 for d in range(30)), ayuda="Todo lo que registró la red, sea normal o sospechoso.", **antes),
        P(TipoPanel.POR_DIA, "Alertas por día", "alerta", filas=tuple((d, n // 30) for d, n in dias), ayuda="Actividad sospechosa. Fíjate en los días que destacan."),
        P(TipoPanel.TOP, "Direcciones con más alertas", "alerta", filas=tuple((f"10.0.0.{n}", 600 // n) for n in range(1, 6)), ayuda="Empieza a revisar por la primera."),
        P(TipoPanel.TOP, "Alertas más repetidas", "alerta", filas=(("ET SCAN Suspicious inbound to MSSQL port 1433", 500), ("ET POLICY SSH", 90)), ayuda="Qué se detectó y cuántas veces."),
        P(TipoPanel.TOP, "Direcciones con más eventos", "marca", filas=tuple((f"10.0.0.{n}", 9000 // n) for n in range(1, 6)), filas_anteriores=(8000, 5000, 3100, 2000, 1500),
          ayuda="Mucha actividad no es mala por sí sola.", **antes),
        P(TipoPanel.TOP, "Eventos más comunes", "marca", filas=(("flow", 21000), ("dns", 14000), ("alert", 1320)), ayuda="Qué clase de actividad registró la red.",
          nombres={"flow": "Conexiones", "dns": "Consultas de nombres (DNS)", "alert": "Alertas de seguridad"})))
    informes = InformesPDF(Path("/informes"), lambda: dt.datetime(2026, 12, 5, 9))
    entregas = [("Sucursal Norte", [(nombre, True)]), ("Sucursal Sur", [(nombre, False)])]
    for archivo, titulo, quienes in (("institucion", "Empresa de Servicios Informáticos de la Región Oriental", None), ("conjunto", "Todas las instituciones", entregas)):
        (destino / f"{archivo}.pdf").write_bytes(informes.generar(titulo, Periodo.crear(Mes(2026, 11)), [tablero], quienes))


def en_la_imagen(destino: Path) -> int:
    raiz = Path(__file__).resolve().parents[4]
    imagenes = subprocess.run(["docker", "images", "-q", "bitacora-backend"], capture_output=True, text=True).stdout.split()
    if not imagenes:
        sys.exit("[error] falta la imagen bitacora-backend: ejecuta ./portal.sh construir")
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as informes:  # como los deja backend/Dockerfile
        for f in (*(raiz / "backend/informes").iterdir(), raiz / "frontend/public/logo-vertical.svg"):
            Path(informes, f.name).write_bytes(f.read_bytes())
        montar = [x for origen, sitio in ((informes, "/informes,readonly"), (raiz / "backend/app", "/srv/app,readonly"), (Path(__file__).resolve(), "/informe.py,readonly"),
                                          (destino.resolve(), "/salida")) for x in ("--mount", f"type=bind,source={origen},target={sitio}")]
        return subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp", "-e", "PYTHONPATH=/srv",
                               "-e", "PYTHONDONTWRITEBYTECODE=1", *montar, "--entrypoint", "python", imagenes[0], "/informe.py", "/salida"]).returncode


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if Path("/salida").is_dir() and Path("/srv/app").is_dir():
        generar(Path(sys.argv[1]))
    else:
        sys.exit(en_la_imagen(Path(sys.argv[1])))
