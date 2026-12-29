# Lo que comparten instalar, copiar y restaurar. Se carga desde la carpeta de la instalación.
fallar() { echo "[error] $1" >&2; exit 1; }
docker compose version >/dev/null 2>&1 || fallar "Hace falta Docker con el complemento compose."

fijar() { # clave, valor: sustituye la línea o la añade
  if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$(sed 's/[&|\\]/\\&/g' <<< "$2")|" .env; else echo "$1=$2" >> .env; fi
}
valor() { grep "^$1=" .env | tail -1 | cut -d= -f2- | tr -d "\r\"'" || true; } # clave
iniciar() { docker compose up -d --no-build --pull never --remove-orphans --wait "$@"; }
exigir_instalacion() { [ -f .env ] || fallar "Aquí no hay ninguna instalación. Ejecuta antes ./portal.sh instalar."; }
# Orden del portal en un contenedor aparte: funciona igual con el portal en marcha o parado
orden_con_entrada() { docker compose --progress quiet run --rm --no-deps -T backend "$@"; }
orden() { orden_con_entrada "$@" < /dev/null; } # sin quedarse con lo que se escribe para las preguntas

preparar_copias() {
  local ruta anterior rc=0
  ruta=$(valor COPIAS_RUTA) anterior=$(valor COPIAS_PREPARADA)
  case "$ruta" in *:* | "~"*) fallar "COPIAS_RUTA debe ser una ruta completa, sin «~» ni «:»." ;; esac
  # Completa, para que siga siendo la misma al copiar .env a la carpeta de otra versión
  ruta=$(realpath -m -- "${ruta:-./copias}")
  fijar COPIAS_RUTA "$ruta"
  mkdir -p -- "$ruta" 2>/dev/null || true
  # Con la imagen del portal: quien instala puede no ser root, y la carpeta es solo del usuario del contenedor
  docker run --rm -i --network none -u 0 -v "$ruta:/copias" -e CONOCIDA="$([ "$anterior" != "$ruta" ] || echo si)" \
    --entrypoint bash "bitacora-backend:$(valor VERSION)" -c '
      portal() { setpriv --reuid=portal --regid=portal --clear-groups "$@"; }
      marca=/copias/.portal-copias
      if ! [ -e $marca ] && ! portal test -e $marca; then
        [ -z "$(ls -A /copias)" ] || exit 3
        [ -z "$CONOCIDA" ] || exit 4
      fi
      { chown -R portal:portal /copias && chmod 700 /copias; } 2>/dev/null
      portal bash -c "umask 077; touch $marca && cat > /copias/.configuracion && mv /copias/.configuracion /copias/configuracion.env" 2>/dev/null || exit 5
    ' < .env || rc=$?
  case $rc in
    0) fijar COPIAS_PREPARADA "$ruta" ;;
    3) fallar "$ruta tiene otros archivos. Indica en COPIAS_RUTA una carpeta solo para las copias, por ejemplo $ruta/copias-portal." ;;
    4) fallar "Las copias que había en $ruta no están. Si es un disco externo o de red, conéctalo y repite.
        Si quieres empezar de nuevo en esa carpeta, borra antes la línea COPIAS_PREPARADA de .env." ;;
    5) echo "[aviso] El portal no puede escribir en $ruta: no habrá copias de seguridad hasta que se corrija." >&2 ;;
    *) fallar "No se puede usar la carpeta de copias $ruta. Revisa COPIAS_RUTA en .env." ;;
  esac
  if [ -n "$anterior" ] && [ "$anterior" != "$ruta" ]; then
    echo "    Las copias anteriores siguen en $anterior."
  fi
}
