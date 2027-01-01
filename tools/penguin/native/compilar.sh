#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Compila las cinco bibliotecas de KLayout que Penguin modifica, contra el KLayout del contenedor.
# Se corre en Ubuntu/WSL (no dentro del contenedor):   bash tools/penguin/native/compilar.sh
# Resultado: .local/penguin/lib/libklayout_{db,laybasic,layui,edt,lay}.so.0. El KLayout del contenedor no se toca.
# Hace falta solo la primera vez o al cambiar la imagen o el parche. Necesita red (fuente de KLayout y paquetes -dev).
set -euo pipefail
AQUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
RAIZ=$(cd "$AQUI/../../.." && pwd)
source "$AQUI/version.sh"                                # KLAYOUT_VERSION y KLAYOUT_COMMIT
OBRA=${WD_PENGUIN_OBRA:-$HOME/.cache/wd-penguin}         # en el disco de Linux: /mnt/d es lento para compilar
DESTINO="$RAIZ/.local/penguin"
MODULOS="db laybasic layui edt lay"

if [[ ${1:-} != --dentro ]]; then
    [[ ! -d /foss/tools ]] || { echo 'Correr desde Ubuntu/WSL, fuera del contenedor.' >&2; exit 1; }
    source "$RAIZ/tools-config/toolchain.lock"
    mkdir -p "$OBRA" "$DESTINO/lib"
    if [[ ! -d "$OBRA/klayout/.git" ]]; then
        git init -q "$OBRA/klayout"
        git -C "$OBRA/klayout" remote add origin https://github.com/KLayout/klayout
    fi
    git -C "$OBRA/klayout" fetch -q --depth 1 origin "$KLAYOUT_COMMIT"
    git -C "$OBRA/klayout" checkout -q --force "$KLAYOUT_COMMIT"
    git -C "$OBRA/klayout" clean -qfd src
    git -C "$OBRA/klayout" apply --whitespace=nowarn "$AQUI/klayout-$KLAYOUT_VERSION-penguin.patch"
    # Contenedor descartable (--rm): los paquetes -dev no quedan en la imagen de trabajo.
    exec podman run --pull=never --rm --user 0 --security-opt=no-new-privileges \
        --volume "$AQUI:/native:ro" --volume "$OBRA:/obra:rw" --volume "$DESTINO:/destino:rw" \
        --env JOBS="${JOBS:-$(( $(nproc) * 3 / 4 ))}" --entrypoint /bin/bash "$OSIC_IMAGE" /native/compilar.sh --dentro
fi

# --- dentro del contenedor descartable ---
export DEBIAN_FRONTEND=noninteractive
STOCK=/foss/tools/klayout
[[ -f $STOCK/libklayout_db.so.0.$KLAYOUT_MENOR ]] || { echo "La imagen no trae KLayout $KLAYOUT_VERSION" >&2; exit 1; }
apt-get update -qq
apt-get install -y -qq --no-install-recommends qt6-base-dev qt6-tools-dev qt6-tools-dev-tools qt6-5compat-dev \
    qt6-multimedia-dev qt6-svg-dev libqt6svg6-dev libgit2-dev zlib1g-dev python3-dev ruby-dev ccache >/obra/apt.log
export CCACHE_DIR=/obra/ccache QMAKE_CCACHE=1 LC_ALL=C.UTF-8
cd /obra/klayout
CONSTRUIR=/obra/klayout/construir
mkdir -p "$CONSTRUIR"
# Los demás módulos se enlazan contra los que ya trae la imagen.
for f in "$STOCK"/libklayout_*.so*; do
    case "$f" in *_db.*|*_laybasic.*|*_layui.*|*_edt.*|*_lay.*) ;; *) ln -sf "$f" "$CONSTRUIR/" ;; esac
done
export PENGUIN_QMAKE=$(command -v qmake6) PENGUIN_TARGETS=$MODULOS
bash ./build.sh -qmake /native/qmake -build "$CONSTRUIR" -prefix "$CONSTRUIR/bin" -rpath "$STOCK" -with-qtbinding \
    -python "$(command -v python3)" -ruby "$(command -v ruby)" -dry-run >/obra/configurar.log 2>&1 || { tail -30 /obra/configurar.log; exit 1; }
for m in $MODULOS; do
    inicio=$SECONDS
    make -s -C "$CONSTRUIR/$m/$m" -j"$JOBS" >"/obra/$m.log" 2>&1 || { grep -n -m5 -i 'error' "/obra/$m.log"; tail -20 "/obra/$m.log"; exit 1; }
    echo "$m: $(( SECONDS - inicio )) s"
done
for m in $MODULOS; do
    install -m 755 "$CONSTRUIR/libklayout_$m.so.0.$KLAYOUT_MENOR" "/destino/lib/libklayout_$m.so.0"
    strip --strip-unneeded "/destino/lib/libklayout_$m.so.0"
done
sha256sum /native/klayout-"$KLAYOUT_VERSION"-penguin.patch | cut -d' ' -f1 >/destino/lib/parche.sha256
ls -la /destino/lib
