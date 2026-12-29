#!/bin/bash
# CON internet: descarga imágenes base y paquetes. Si se corta, repítelo: continúa donde quedó.
# Con «aqui» no baja Docker para otros servidores, que solo hace falta en el paquete.
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON=python:3.14.10-slim-trixie
BASES=("$PYTHON" caddy:2.11.9)

. scripts/herramientas.sh

paquetes_npm() {
  rm -rf frontend/node_modules   # un intento cortado deja carpetas a medias que hacen fallar el siguiente
  npm_ "$@" --no-audit --no-fund --maxsockets=3 --fetch-timeout=120000 --fetch-retries=5 --loglevel=error
}

paso "Imágenes base"
node_vale || BASES+=("$NODE")
rust_vale || BASES+=("$RUST")
for i in "${BASES[@]}"; do tener "$i"; done

paso "Paquetes de Python"
mkdir -p backend/wheels
# Uno a uno: lo descargado se conserva aunque falle el siguiente
while read -r paquete; do
  [ -n "$paquete" ] || continue
  insistir docker run --rm --network host -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/backend/wheels:/w" "$PYTHON" \
    pip download --quiet --disable-pip-version-check --timeout 120 --retries 10 --only-binary=:all: --find-links=/w -d /w "$paquete"
  echo "  $paquete"
done < backend/requirements.txt

paso "Paquetes del bot"
mkdir -p telegram/wheels
# «wheel» y no «download»: uno de ellos solo se publica sin compilar
insistir docker run --rm --network host -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/telegram:/p" -w /tmp "$PYTHON" \
  pip wheel --quiet --disable-pip-version-check --timeout 120 --retries 10 --find-links=/p/wheels -w /p/wheels -r /p/requirements.txt

paso "Paquetes del lector"
insistir cargo_ fetch --locked

if [ "${1:-}" != aqui ]; then
  paso "Docker para servidores que no lo tengan"
  bajar() { # archivo, dirección, huella
    echo "$3  $1" | sha256sum --status -c 2>/dev/null && { echo "  ya está $1"; return; }
    insistir curl -fL --no-progress-meter -C - -o "$1" "$2"
    echo "$3  $1" | sha256sum --quiet -c || { rm -f "$1"; echo "[error] $1 no es el esperado: repite." >&2; exit 1; }
  }
  mkdir -p descargas
  bajar descargas/docker.tgz https://download.docker.com/linux/static/stable/x86_64/docker-29.10.2.tgz 6813af07af22b513006ef8c5a06ce9de8e19342274fdd300999ebd11ef5501d9
  bajar descargas/docker-compose https://github.com/docker/compose/releases/download/v5.8.1/docker-compose-linux-x86_64 cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359
fi

paso "Paquetes de la interfaz"
# Primero la lista exacta de versiones; después los archivos, que npm conserva en su caché entre intentos
[ -f frontend/package-lock.json ] || insistir paquetes_npm install --package-lock-only --prefer-online
insistir paquetes_npm ci --prefer-offline
