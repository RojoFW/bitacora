#!/bin/bash
# Entrada única: cada orden ejecuta su script de scripts/. En el paquete para el servidor van «instalar», «copiar», «restaurar», «admin» y «quitar-admin».
set -euo pipefail
cd "$(dirname "$0")"

ayuda() {
  echo "Uso: ./portal.sh ORDEN"
  if [ -f scripts/construir.sh ]; then
    echo "  preparar       con internet: descarga, construye y empaqueta"
    echo "  dependencias   solo descarga; si se corta, repítelo y continúa"
    echo "  construir      solo construye las imágenes"
    echo "  empaquetar     solo genera el paquete"
    echo "  probar         todas las pruebas, después de construir"
  fi
  echo "  instalar       en el servidor: instala o actualiza y conserva los datos"
  echo "  copiar         hace una copia de seguridad ahora"
  echo "  restaurar      vuelve a una copia: se elige de la lista"
  echo "  admin USUARIO  crea otro administrador y muestra su contraseña temporal"
  echo "  quitar-admin USUARIO  quita un administrador; nunca el último"
}

case "${1:-}" in
  preparar) for s in dependencias construir empaquetar; do "scripts/$s.sh"; done ;;
  dependencias | construir | empaquetar | probar | instalar | copiar | restaurar)
    [ -f "scripts/$1.sh" ] || { echo "[error] «$1» no está en este paquete." >&2; exit 1; }
    exec "scripts/$1.sh" ;;
  admin | quitar-admin)
    [ $# = 2 ] || { echo "Uso: ./portal.sh $1 USUARIO" >&2; exit 1; }
    exec scripts/admin.sh "$1" "$2" ;;
  "" | ayuda) ayuda ;;
  *) ayuda >&2; exit 1 ;;
esac
