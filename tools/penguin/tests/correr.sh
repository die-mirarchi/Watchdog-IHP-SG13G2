#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Pruebas de Penguin para SG13G2, dentro del contenedor:
#   bash tools/penguin/tests/correr.sh            todas, unos 5 minutos
#   bash tools/penguin/tests/correr.sh dibujo     solo los grupos que contienen esa palabra
# Cada grupo abre el KLayout de siempre en una pantalla virtual, con una copia de las preferencias: no toca las del
# usuario. Corren de a 3. Sale con 0 solo si pasan todos. Registros y capturas en .local/penguin/pruebas.
set -uo pipefail
aqui=$(cd "$(dirname "$0")" && pwd)
sal=$(cd "$aqui/../../.." && pwd)/.local/penguin/pruebas; mkdir -p "$sal"
casas=$(mktemp -d); trap 'rm -rf "$casas"' EXIT
base=${KLAYOUT_HOME:-$HOME/.klayout}

grupos=(
    "dibujo          test_sg13g2.py -rd only=Drawing -rd limit=110"
    "esquematico     test_sg13g2.py -rd only=FromSchematic -rd limit=110"
    "anillos         test_sg13g2.py -rd only=Rings -rd limit=110"
    "vincular        test_sg13g2.py -rd only=test_link,test_a_ro,test_a_resistor,test_open_from -rd limit=110"
    "existente       test_sg13g2.py -rd only=Existing -rd limit=110"
    "drc_lvs_celdas  test_sg13g2.py -rd only=test_standard_cells -rd limit=170"
    "drc_lvs_mos     test_sg13g2.py -rd only=test_transistors -rd limit=170"
    "drc_lvs_falla   test_sg13g2.py -rd only=test_a_broken -rd limit=170"
    "drc_lvs_bloques test_sg13g2.py -rd only=test_finished_blocks -rd limit=170"
    "drc_lvs_partes  test_sg13g2.py -rd only=test_dummies,test_series,test_the_rules -rd limit=110"
    "guardar_parar   test_sg13g2.py -rd only=test_after_saving,test_stop -rd limit=110"
    "reglas_bloques  test_rules.py"
    "reglas_cambios1 test_rules.py -rd seed=5 -rd count=40 -rd blocks=schmitt,one_bit,comp_inf,WDI_INPUT,bias"
    "reglas_cambios2 test_rules.py -rd seed=6 -rd count=16 -rd blocks=wd_clkmon,wd_reset_sync"
)

uno() {
    local nombre=$1 guion=$2; shift 2
    local casa="$casas/$nombre" registro="$sal/$nombre"
    mkdir -p "$casa" "$registro"; rm -f "$registro"/*.png
    [[ ! -d $base ]] || cp -r "$base" "$casa/.klayout"
    KLAYOUT_PATH="${KLAYOUT_PATH//$base/$casa/.klayout}" KLAYOUT_HOME="$casa/.klayout" PENGUIN_TEST_OUT="$registro" \
        PENGUIN_REPORTS="$casa/informes" PYTHONDONTWRITEBYTECODE=1 timeout 200 \
        xvfb-run -a -s "-screen 0 1600x1000x24" bash "$aqui/../klayout" -e -r "$aqui/$guion" "$@" >"$registro.log" 2>&1
    local codigo=$?
    echo "$codigo" >"$casa.codigo"
    if [[ $codigo == 0 ]]; then echo "bien  $nombre"; else echo "MAL   $nombre (código $codigo, $registro.log)"; fi
}

# Sin -e el lanzador deja el KLayout original, de solo lectura.
lanzador() {
    local fin; fin=$(mktemp -d)
    printf '#!/bin/sh\n[ "$1" = -v ] && exec %s -v\necho "$WD_PENGUIN|$*"\n' "$(command -v klayout)" >"$fin/klayout"; chmod +x "$fin/klayout"
    local sin con
    sin=$(PATH="$fin:$PATH" TMPDIR="$fin" WD_PENGUIN= KLAYOUT_HOME="$fin/k" bash "$aqui/../klayout" a.gds)
    con=$(PATH="$fin:$PATH" TMPDIR="$fin" WD_PENGUIN= KLAYOUT_HOME="$fin/k" bash "$aqui/../klayout" -e a.gds)
    rm -rf "$fin"
    if [[ $sin == "|a.gds" && $con == 1\|*start.py*"-e a.gds" ]]; then echo 0 >"$casas/lanzador.codigo"; echo "bien  lanzador"
    else echo 1 >"$casas/lanzador.codigo"; echo "MAL   lanzador: «$sin» «$con»"; fi
}

# Un layout vinculado se guarda en una sesión y se abre en otra recién iniciada.
reabrir() {
    export PENGUIN_TEST_LINKED="$casas/vinculado/wd_por.gds"; mkdir -p "$casas/vinculado"
    uno reabrir1 test_sg13g2.py -rd only=Session -rd limit=60 && uno reabrir2 test_sg13g2.py -rd only=Session -rd limit=60
}

inicio=$SECONDS
[[ lanzador != *"${1:-}"* ]] || lanzador
[[ reabrir != *"${1:-}"* ]] || reabrir &
for g in "${grupos[@]}"; do
    [[ $g == *"${1:-}"* ]] || continue
    while (( $(jobs -rp | wc -l) >= 3 )); do wait -n; done
    # shellcheck disable=SC2086
    uno $g &
done
wait
bien=$(cat "$casas"/*.codigo | grep -cx 0); total=$(cat "$casas"/*.codigo | wc -l)
echo "$bien de $total grupos bien, $((SECONDS - inicio)) s"
[[ $total -gt 0 && $bien == "$total" ]]
