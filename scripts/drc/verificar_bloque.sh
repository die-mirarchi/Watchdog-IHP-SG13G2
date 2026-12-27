#!/usr/bin/env bash
# DRC oficial (con antena, sin densidad) y LVS oficial de un bloque. Dentro del contenedor, desde la raíz del repo:
#   bash scripts/drc/verificar_bloque.sh <gds> <celda top> <netlist LVS> [opciones extra de run_lvs.py]
# Sale con 0 solo si la DRC terminó con 0 errores y la LVS da match. Informes en /tmp/verificar_<celda>.
#
# run_drc.py usa todos los núcleos en cada tabla y no tiene opción para cambiarlo. Con varios hilos, sg13g2_maximal a
# veces se cae o se cuelga, y el script puede terminar igual con código 0. Acá se fuerza un hilo por tabla y se
# comprueba que esa tabla haya terminado.
[ $# -ge 3 ] || { sed -n '2,4p' "$0"; exit 2; }
gds=$1 top=$2 net=$3; shift 3
tech=${PDK_ROOT:-/foss/pdks}/ihp-sg13g2/libs.tech/klayout/tech out=/tmp/verificar_$top
rm -rf "$out"; mkdir -p "$out"

python3 -c "
import os, multiprocessing, runpy, sys
os.cpu_count = multiprocessing.cpu_count = lambda: 1
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')" "$tech/drc/run_drc.py" --path="$gds" --topcell="$top" --antenna \
  --no_density --run_mode=deep --mp=8 --run_dir="$out/drc" > "$out/drc.log" 2>&1 &
python3 "$tech/lvs/run_lvs.py" --layout="$gds" --netlist="$net" --topcell="$top" --run_mode=deep \
  --disable_tap_extraction "$@" --run_dir="$out/lvs" > "$out/lvs.log" 2>&1 &
wait

drc=1 lvs=1
if grep -q 'maximum ruleSet completed' "$out/drc.log" && ! grep -q 'Signal number' "$out/drc.log"; then
  python3 - "$out" <<'PY' && drc=0
import collections, glob, sys, xml.etree.ElementTree as E
files = glob.glob(sys.argv[1] + '/drc/*.lyrdb')
n = collections.Counter(i.findtext('category') for f in files for i in E.parse(f).getroot().iter('item'))
print(f'DRC: {sum(n.values())} errores', dict(n) or '')
sys.exit(not files or bool(n))
PY
else
  echo "DRC: no terminó, ver $out/drc.log"
fi
grep -q 'Comparison mode: PASS' "$out/lvs.log" && lvs=0
echo "LVS: $([ $lvs = 0 ] && echo match || echo "sin match, ver $out/lvs.log")"
exit $((drc | lvs))
