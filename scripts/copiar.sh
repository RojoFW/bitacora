#!/bin/bash
# Hace una copia de seguridad ahora, sin detener el portal.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/comun.sh
exigir_instalacion

echo "[+] Copiando..."
copia=$(orden_con_entrada bash -c '
  umask 077
  if [ -e /copias/.portal-copias ]; then cat > /copias/.configuracion && mv /copias/.configuracion /copias/configuracion.env; fi 2>/dev/null
  exec python -m app.cli copiar' < .env) || fallar "No se hizo la copia."
[ -n "$copia" ] || fallar "El portal todavía no tiene datos."
echo "[+] Copia completa y comprobada en $(valor COPIAS_RUTA)"
echo "    ${copia#*$'\t'}"
