#!/bin/bash
# Deja en paquete/ todo lo necesario para instalar sin descargar nada.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${VERSION:-$(cat VERSION)}"
paso() { printf '\n[%s] %s\n' "$(date +%H:%M)" "$1"; }

paso "Paquete"
nombre="bitacora-$VERSION"
mkdir -p paquete
tmp=$(mktemp -d paquete/.preparando-XXXX); trap 'rm -rf "$tmp"' EXIT
d="$tmp/$nombre"
mkdir -p "$d/certs" "$d/docker" "$d/docs" "$d/scripts"
cp docker-compose.yml .env.example portal.sh VERSION "$d/"
cp docs/{INSTALACION,GUIA}.md "$d/docs/"
cp scripts/{comun,docker,instalar,copiar,restaurar,admin}.sh "$d/scripts/"
cp descargas/{docker.tgz,docker-compose} "$d/docker/"
docker save "bitacora-portal:$VERSION" "bitacora-backend:$VERSION" "bitacora-bot:$VERSION" | gzip -6 > "$d/imagenes.tar.gz"
(cd "$d" && sha256sum imagenes.tar.gz docker/* docker-compose.yml portal.sh scripts/*.sh > SUMAS)
tar cf "$tmp/$nombre.tar" -C "$tmp" "$nombre"
mv "$tmp/$nombre.tar" paquete/ # solo aparece cuando está completo
echo "Listo: paquete/$nombre.tar ($(du -h "paquete/$nombre.tar" | cut -f1)). Cómo instalarlo: docs/INSTALACION.md"
