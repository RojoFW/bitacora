#!/bin/bash
# «admin USUARIO» crea otro administrador; «quitar-admin USUARIO» lo quita. Las reglas están en el portal.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/comun.sh
exigir_instalacion
orden python -m app.cli "$1" "$2"
