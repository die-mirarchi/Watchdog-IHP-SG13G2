#!/bin/bash
# Crea tech_nores/: copia de la tecnología magic de IHP (enlaces a los archivos del PDK) con una sola diferencia en
# ihp-sg13g2-extract.tech: las capacidades a sustrato/pozos de poly (área, perímetro, lateral) se aplican a
# «allpolynonres» en vez de «allpoly». Así magic no extrae la C de cuerpo de rppd/rhigh/rsil, que ya está en el modelo
# r3_cmc (ca·a + cp·p en cada extremo); si no, se cuenta dos veces (en RT: ≈ 1,3 pF repartidos entre VC y DRIVE).
# Uso: bash make_tech_nores.sh   (PDK_ROOT por defecto /foss/pdks)
set -e
cd "$(dirname "$0")"
P=${PDK_ROOT:-/foss/pdks}/ihp-sg13g2/libs.tech/magic
rm -rf tech_nores; mkdir tech_nores
for f in "$P"/*; do b=$(basename "$f"); [ "$b" = ihp-sg13g2-extract.tech ] || ln -s "$f" "tech_nores/$b"; done
awk '/^ default(sidewall|areacap|perimeter|overlap|sideoverlap) +allpoly active/ && !/allm/ {sub(/allpoly active/, "allpolynonres active")} {print}' \
    "$P/ihp-sg13g2-extract.tech" > tech_nores/ihp-sg13g2-extract.tech
echo "cambios en la tecnología de extracción:"; diff "$P/ihp-sg13g2-extract.tech" tech_nores/ihp-sg13g2-extract.tech || true
