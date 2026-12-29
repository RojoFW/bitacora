#!/bin/bash
# Sustituye los datos del portal por los de una copia. Antes guarda el estado actual.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/comun.sh
exigir_instalacion

lista=$(orden python -m app.cli copias) || exit 1
[ -n "$lista" ] || fallar "No hay copias en $(valor COPIAS_RUTA)."
mapfile -t copias <<< "$lista"
echo "Copias en $(valor COPIAS_RUTA):"
for i in "${!copias[@]}"; do printf '  %2d) %s\n' $((i + 1)) "${copias[i]#*$'\t'}"; done
read -rp "Número de la copia (vacío para salir): " n || n=
[ -n "$n" ] || { echo "No se ha cambiado nada."; exit 0; }
[[ $n =~ ^[1-9][0-9]{0,3}$ ]] && ((n <= ${#copias[@]})) || fallar "Ese número no está en la lista."
elegida=${copias[n - 1]}; id=${elegida%%$'\t'*}

echo "[+] Comprobando la copia..."
orden python -m app.cli comprobar "$id" || fallar "No se ha cambiado nada. Elige otra copia."
echo
echo "El portal volverá a como estaba el ${elegida#*$'\t'}"
echo "Se sustituyen usuarios, contraseñas, instituciones y entregas. Mientras tanto, nadie podrá entrar."
read -rp "Escribe RESTAURAR para continuar: " si || si=
[ "$si" = RESTAURAR ] || { echo "No se ha cambiado nada."; exit 0; }

trap 'echo "[+] Iniciando el portal..."; iniciar || true' EXIT # pase lo que pase, no se queda parado
echo "[+] Deteniendo el portal..."
docker compose --progress quiet stop portal backend

echo "[+] Guardando el estado actual..."
if previa=$(orden python -m app.cli copiar antes); then
  [ -z "$previa" ] || echo "    ${previa#*$'\t'}"
else
  previa=
  echo "[aviso] No se pudo guardar el estado actual. Si continúas, se perderá." >&2
  read -rp "Escribe CONTINUAR para restaurar de todas formas: " si || si=
  [ "$si" = CONTINUAR ] || fallar "No se ha cambiado nada."
fi

echo "[+] Restaurando..."
orden python -m app.cli restaurar "$id" || fallar "No se restauró: se conserva el estado anterior."
trap - EXIT
echo "[+] Iniciando el portal..."
if ! iniciar; then
  [ -n "$previa" ] || fallar "El portal no arranca con esa copia. Revisa: docker compose logs"
  echo "[aviso] El portal no arranca con esa copia: se vuelve al estado anterior." >&2
  docker compose --progress quiet stop portal backend
  orden python -m app.cli restaurar "${previa%%$'\t'*}" && iniciar || fallar "Tampoco arranca con el anterior. Revisa: docker compose logs"
  fallar "No se restauró: se conserva el estado anterior."
fi
echo "[+] Listo. Las sesiones se han cerrado: hay que volver a entrar."
echo "    El archivo .env de esa copia está en $(valor COPIAS_RUTA)/dias/$id/configuracion.env. No se ha aplicado."
