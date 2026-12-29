# Node y Rust para construir: los del equipo si valen; si no, dentro de Docker. Se carga desde la raíz del proyecto.
NODE=node:22-trixie-slim
RUST=rust:1.94-slim-trixie

paso() { printf '\n[%s] %s\n' "$(date +%H:%M)" "$1"; }
insistir() { for i in {1..15}; do "$@" && return 0; echo "  intento $i de 15 fallido"; sleep 5; done; return 1; }
tener() { docker image inspect "$1" >/dev/null 2>&1 && echo "  ya está $1" || insistir docker pull "$1"; }

vale() { # programa, versión mínima
  local v; v=$("$1" --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+' | head -1)
  [ -n "$v" ] && [ "$(printf '%s\n' "$2" "$v" | sort -V | head -1)" = "$2" ]
}
node_vale() { vale node 20.0 && command -v npm >/dev/null; }
rust_vale() { vale cargo 1.94 && vale rustc 1.94 && command -v cc >/dev/null; }

en_docker() { # imagen, carpeta, orden...  Lo descargado queda en descargas/ para la próxima vez
  local imagen=$1 carpeta=$2; shift 2
  mkdir -p descargas/npm descargas/cargo
  docker run --rm --network host -u "$(id -u):$(id -g)" -e HOME=/tmp -e npm_config_cache=/p/descargas/npm -e CARGO_HOME=/p/descargas/cargo \
    -v "$PWD:/p" -w "/p/$carpeta" "$imagen" "$@"
}
npm_() { if node_vale; then (cd frontend && npm "$@"); else en_docker "$NODE" frontend npm "$@"; fi; }
cargo_() { if rust_vale; then (cd lector && cargo "$@"); else en_docker "$RUST" lector cargo "$@"; fi; }
