#!/bin/bash
# Prueba la interfaz y construye las imágenes del portal.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${VERSION:-$(cat VERSION)}"; export VERSION
. scripts/herramientas.sh

paso "Interfaz"
npm_ test --silent
npm_ run build
paso "Lector de logs"
cargo_ test --release --locked --offline --quiet
cargo_ build --release --locked --offline --quiet
paso "Imágenes"
DOCKER_BUILDKIT=1 docker build --network host -t "bitacora-backend:$VERSION" -f backend/Dockerfile .
docker compose build portal
DOCKER_BUILDKIT=1 docker build --network none -t "bitacora-bot:$VERSION" -f telegram/Dockerfile .
paso "Pruebas del bot"
docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD/telegram/pruebas:/srv/pruebas:ro" "bitacora-bot:$VERSION" python -m unittest discover -s pruebas
paso "Prueba del PDF"
docker run --rm --network none "bitacora-backend:$VERSION" python -c "
from weasyprint import HTML
assert HTML(string='<p>Bitácora</p>').write_pdf().startswith(b'%PDF'); print('  ok')"
