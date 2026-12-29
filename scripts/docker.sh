#!/bin/bash
# Instala Docker y Compose desde el paquete si el servidor no los tiene. Sin internet. Lo llama instalar.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
fallar() { echo "[error] $1" >&2; exit 1; }
PLUGINS=/usr/local/lib/docker/cli-plugins

[ -f docker/docker.tgz ] || fallar "Hace falta Docker con el complemento compose. Cómo instalarlo: https://docs.docker.com/engine/install/"
[ "$(uname -m)" = x86_64 ] || fallar "El paquete es para procesadores x86-64, y este es $(uname -m)."
[ $EUID = 0 ] || fallar "Este servidor no tiene Docker con compose. Para instalarlo: sudo ./portal.sh instalar"

if ! command -v docker >/dev/null; then
  [ -d /run/systemd/system ] || fallar "Este sistema no usa systemd: instala Docker a mano."
  mkdir -p /etc/docker
  if ! command -v iptables >/dev/null; then
    command -v nft >/dev/null || fallar "Falta iptables o nftables: instala uno de los dos con el gestor de paquetes del sistema."
    [ -f /etc/docker/daemon.json ] || echo '{ "firewall-backend": "nftables" }' > /etc/docker/daemon.json
    echo 'net.ipv4.ip_forward = 1' > /etc/sysctl.d/90-docker.conf # con nftables, Docker no lo activa por su cuenta
    sysctl -q -p /etc/sysctl.d/90-docker.conf
  fi
  echo "[+] Instalando Docker..."
  tar xzf docker/docker.tgz -C /usr/bin --strip-components 1 --no-same-owner
  chmod 755 /usr/bin/{docker,dockerd,docker-init,docker-proxy,containerd,containerd-shim-runc-v2,ctr,runc}
  getent group docker >/dev/null || groupadd -r docker
  cat > /etc/systemd/system/docker.service <<'FIN'
[Unit]
Description=Docker, instalado con el portal de logs
After=network-online.target firewalld.service
Wants=network-online.target

[Service]
Type=notify
ExecStart=/usr/bin/dockerd
ExecReload=/bin/kill -s HUP $MAINPID
Restart=on-failure
LimitNOFILE=1048576
LimitNPROC=infinity
TasksMax=infinity
Delegate=yes
KillMode=process
OOMScoreAdjust=-500

[Install]
WantedBy=multi-user.target
FIN
  chmod 644 /etc/systemd/system/docker.service
  systemctl daemon-reload
  systemctl enable -q --now docker || fallar "Docker no arrancó. Revisa: journalctl -u docker"
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "[+] Instalando Compose..."
  mkdir -p "$PLUGINS"; chmod 755 /usr/local/lib/docker "$PLUGINS"
  install -m 755 docker/docker-compose "$PLUGINS/docker-compose"
fi
