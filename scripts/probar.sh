#!/bin/bash
# Todas las pruebas, sin red y sin tocar ninguna instalación: interfaz, lector, bot y backend. Antes, ./portal.sh construir.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/herramientas.sh
VERSION="$(cat VERSION)"
docker image inspect "bitacora-backend:$VERSION" >/dev/null 2>&1 || { echo "[error] Falta la imagen $VERSION: ejecuta ./portal.sh construir" >&2; exit 1; }
LIBS=descargas/pruebas
if [ ! -d $LIBS/pytest ]; then
  paso "Herramientas de prueba"
  mkdir -p $LIBS
  insistir docker run --rm --network host -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/p:ro" -v "$PWD/$LIBS:/l" python:3.14.10-slim-trixie \
    pip install --quiet --no-warn-script-location --disable-pip-version-check --upgrade -t /l $(grep == backend/requirements-dev.txt)
fi

paso "Lector"
cargo_ test --release --locked --offline --quiet

# Lo demás, a la vez. El backend se reparte en cuatro partes: una de cada cuatro pruebas en cada una
PARTES=4
paso "Interfaz, bot y backend"
mkdir -p descargas/pycache # Python ya compilado, para no repetirlo en cada contenedor
salida=$(mktemp -d); trap 'rm -rf "$salida"' EXIT
bot() { docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD/telegram/pruebas:/srv/pruebas:ro" "bitacora-bot:$VERSION" python -m unittest discover -s pruebas; }
interfaz() { npm_ test --silent; }
backend() { # parte: con el código de ahora y el lector recién compilado. Lo temporal va en memoria: SQLite espera al disco en cada escritura. 4g es un tope: el portal no acepta logs si ve poco sitio libre
  docker run --rm --network none -u "$(id -u):$(id -g)" --tmpfs /tmp:size=4g -e HOME=/tmp -e PARTE="$1/$PARTES" -e PYTHONPATH=/p/backend:/l \
    -e PYTHONDONTWRITEBYTECODE= -e PYTHONPYCACHEPREFIX=/pycache -v "$PWD/descargas/pycache:/pycache" -v "$PWD:/p:ro" -v "$PWD/$LIBS:/l:ro" \
    -v "$PWD/lector/target/release/lector-logs:/usr/local/bin/lector-logs:ro" -w /p/backend --entrypoint python "bitacora-backend:$VERSION" \
    -m pytest -p no:cacheprovider -q pruebas
}
nombres=() trabajos=() mal=0
lanzar() { local n=$1; shift; "$@" > "$salida/$n" 2>&1 & trabajos+=($!); nombres+=("$n"); }
lanzar interfaz interfaz
lanzar bot bot
for p in $(seq $PARTES); do lanzar "backend-$p" backend "$p"; done
for n in "${!trabajos[@]}"; do
  f="$salida/${nombres[$n]}"
  if wait "${trabajos[$n]}"; then
    echo "  ${nombres[$n]}: $(grep -hE '^Ran|(pass|fail) [0-9]+$| passed' "$f" | tr '\n' ' ')"
  else
    mal=1; echo "--- ${nombres[$n]}"; cat "$f"
  fi
done
[ $mal = 0 ] && echo && echo "Todo pasa." || { echo "[error] Hay pruebas que fallan." >&2; exit 1; }
