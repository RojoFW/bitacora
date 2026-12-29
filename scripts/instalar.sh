#!/bin/bash
# Instala o actualiza el portal en el servidor. Desde el paquete no descarga nada; desde el código, descarga y construye antes.
# Conserva los datos, los usuarios, las instituciones y el archivo .env.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f SUMAS ]; then
  echo "[+] Comprobando el paquete..."
  sha256sum --quiet -c SUMAS || { echo "[error] El paquete está dañado: vuelve a copiarlo." >&2; exit 1; }
fi
docker compose version >/dev/null 2>&1 || scripts/docker.sh
. scripts/comun.sh
docker info >/dev/null 2>&1 || fallar "No se puede usar Docker. Repite con sudo; si sigue igual, comprueba que está en marcha: systemctl status docker"

VERSION="$(cat VERSION)"
openssl_() { docker run --rm --network none -u 0 -v "$PWD/certs:/certs:ro" -w /certs --entrypoint openssl "bitacora-bot:$VERSION" "$@"; }

# La primera vez pregunta lo imprescindible. Lo demás tiene valores por defecto en .env
configurar() {
  local nombre='' token='' id='' hash=''
  echo "Pulsa Intro para dejar una respuesta vacía. Todo se puede cambiar después en .env."
  while read -rp "Nombre del portal, como logs.empresa.cu (vacío: solo desde este equipo): " nombre && [ -n "$nombre" ]; do
    [[ $nombre =~ ^([a-z0-9-]+\.)+[a-z]{2,}$ ]] && break
    echo "  Escríbelo en minúsculas, sin https:// ni barras."
  done
  if [ -n "$nombre" ]; then
    fijar PORTAL_NOMBRE "$nombre"
    local ip=0.0.0.0 # todas: solo se puede con certificado propio
    [ -f certs/portal.crt ] || ip=$(hostname -I | cut -d' ' -f1)
    fijar PORTAL_IP "${ip:-127.0.0.1}"
  fi
  read -rsp "Token del bot de Telegram (vacío: sin Telegram; no se ve al escribirlo): " token; echo
  if [ -n "$token" ]; then
    read -rp "API_ID de my.telegram.org (opcional): " id
    [ -z "$id" ] || { read -rsp "API_HASH (no se ve al escribirlo): " hash; echo; }
    fijar BOT_TOKEN "$token"; fijar API_ID "$id"; fijar API_HASH "$hash"
  fi
}

if [ ! -f imagenes.tar.gz ]; then
  [ -f scripts/construir.sh ] || fallar "Falta imagenes.tar.gz: el paquete está incompleto."
  echo "[+] Construyendo desde el código. Hace falta internet y tarda varios minutos..."
  scripts/dependencias.sh aqui; scripts/construir.sh
fi
umask 077
if [ ! -f .env ]; then
  cp .env.example .env
  if [ -t 0 ]; then trap 'rm -f .env' EXIT; configurar; trap - EXIT; fi # si se corta, la próxima vez vuelve a preguntar
fi
chmod 600 .env
fijar VERSION "$VERSION"
sed -i '/^MODO=/d;/^COOKIE_SEGURA=/d' .env   # versión 2.1: ahora el portal siempre usa HTTPS
if [ -f imagenes.tar.gz ]; then
  echo "[+] Cargando imágenes..."
  docker load -q -i imagenes.tar.gz
fi

if [ -f certs/portal.crt ] && [ -f certs/portal.key ]; then
  openssl_ x509 -in portal.crt -noout -checkend 0 >/dev/null || fallar "El certificado certs/portal.crt está vencido o no es válido."
  [ "$(openssl_ x509 -in portal.crt -noout -pubkey)" = "$(openssl_ pkey -in portal.key -pubout -passin pass: 2>/dev/null)" ] \
    || fallar "certs/portal.key no corresponde a certs/portal.crt, está dañada o tiene contraseña."
  nombre=$(valor PORTAL_NOMBRE)
  if [ "${nombre:-localhost}" != localhost ] && ! openssl_ x509 -in portal.crt -noout -checkhost "$nombre" | grep -q "does match"; then
    fallar "El certificado certs/portal.crt no sirve para $nombre. Revisa PORTAL_NOMBRE en .env o pide uno para ese nombre."
  fi
  [ "$(grep -c 'BEGIN CERTIFICATE' certs/portal.crt)" -gt 1 ] || echo "[aviso] certs/portal.crt trae un solo certificado. Si algún navegador no confía en él, falta la cadena de la autoridad." >&2
  echo "[+] Certificado de la empresa, válido hasta el $(date -d "$(openssl_ x509 -in portal.crt -noout -enddate | cut -d= -f2)" +%d/%m/%Y)"
elif [ "$(valor PORTAL_IP)" = 0.0.0.0 ]; then
  fallar "Pon en PORTAL_IP la dirección concreta del servidor: 0.0.0.0 solo sirve con certificado propio en certs/."
fi
[ -f certs/portal.crt ] || [ "$(valor PORTAL_NOMBRE)" = localhost ] || echo "[aviso] Sin certificado en certs/, los navegadores mostrarán un aviso. Cuando lo tengas, cópialo ahí y repite la instalación." >&2

if grep -q '^TELEGRAM_INFORMES=' .env && [[ ! $(valor TELEGRAM_INFORMES) =~ ^(si|no)$ ]]; then
  fallar "TELEGRAM_INFORMES debe ser «si» o «no», en minúsculas, sin tilde y sin nada detrás."
fi

bot() { docker compose --progress quiet run --rm --no-deps -T bot python -m bot "$1" < /dev/null; }
if [ -n "$(valor BOT_TOKEN)$(valor CORREO_SERVIDOR)" ]; then # el correo también lo envía el bot
  [ -n "$(valor BOT_SECRETO)" ] || fijar BOT_SECRETO "$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
  fijar COMPOSE_PROFILES telegram
else
  docker compose --profile telegram rm -sf bot >/dev/null 2>&1 || true
  fijar COMPOSE_PROFILES ""
fi
if [ -n "$(valor BOT_TOKEN)" ]; then
  echo "[+] Comprobando el bot de Telegram..."
  rc=0; nombre_bot=$(bot nombre) || rc=$?
  case $rc in
    0) fijar TELEGRAM_BOT "$nombre_bot"; echo "    @$nombre_bot" ;;
    2) fallar "Corrige los datos del bot en .env, o deja BOT_TOKEN vacío para no usar Telegram." ;;
    *) echo "[aviso] Sin conexión con Telegram ahora: el bot seguirá intentándolo." >&2 ;;
  esac
else
  fijar TELEGRAM_BOT ""
fi
if [ -n "$(valor CORREO_SERVIDOR)" ]; then
  echo "[+] Comprobando el servidor de correo..."
  rc=0; bot correo || rc=$?
  case $rc in
    0) echo "    $(valor CORREO_SERVIDOR) responde" ;;
    2) fallar "Corrige los datos del correo en .env, o deja CORREO_SERVIDOR vacío para no usarlo." ;;
    *) echo "[aviso] Los informes por correo esperarán. Si no se arregla solo, revisa los datos CORREO_ de .env." >&2 ;;
  esac
fi

echo "[+] Preparando la carpeta de copias..."
preparar_copias

echo "[+] Iniciando servicios ..."
iniciar --force-recreate || { # un disco conectado después de arrancar no se ve hasta crear de nuevo el contenedor
  docker compose ps -a; fallar "Algún servicio no arrancó. Revisa: docker compose logs"; }

echo "[+] Administrador:"
docker compose exec -T backend python -m app.cli primer-admin
nombre=$(valor PORTAL_NOMBRE); ip=$(valor PORTAL_IP); puerto=$(valor PUERTO_HTTPS)
[ "${ip:-127.0.0.1}" = 127.0.0.1 ] || [ "${nombre:-localhost}" != localhost ] || nombre=$ip
[ "${puerto:-443}" = 443 ] && puerto= || puerto=:$puerto
echo "[+] Copias de seguridad, cada madrugada: $(valor COPIAS_RUTA)"
echo "[+] Listo. Entra en https://${nombre:-localhost}$puerto"
