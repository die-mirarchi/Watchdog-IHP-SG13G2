# comp_sup / comp_inf: esquemático vs PEX

1. `PDK_ROOT=/foss/pdks python3 run_pex_vs_sch.py --jobs 4 --tres` → `out/` (12 corridas × DC, rampa, escalón).
   Casos: peor (mos_ss, res_wcs, −40 °C, 1,08 V), típico (tt, res_typ, 27 °C, 1,2 V), mejor (mos_ff, res_bcs, 85 °C, 1,32 V).
   Sin `--tres`: mos_tt × 3 T × 3 VDD (36 corridas). Si se corta, volver a correrlo: saltea lo ya simulado.
   Si un escalón aborta por «Timestep too small»: `--escalon10 <celda>_<mos>_<T>_<VDD>` lo repite (sch y pex) con flancos de 10 ns.
2. `python3 analyze_comp.py out resultados --tres` → `resultados/comp_pex_vs_sch_{metricas,resumen,curvas}.csv` y el PNG
   (copiado a `graphs/comparator/pex/`).
3. Netlists: `comp_*_sch.spice` (v1.0 con prefijo X) y `comp_*_pex.spice` (magic R+C, envoltura con los pines del
   esquemático). Ambos se polarizan con `bias_sch.spice` (la diferencia es solo el layout del comparador).
   Extracción: `extract/` (`klayout -zz -r flatten.py`; `magic -dnull -noconsole -rcfile .../ihp-sg13g2.magicrc pex_comp_sup.tcl`).

Resultado (30/11, `--tres`): 12/12; los dos comparadores funcionan en los 3 casos. PEX − esquemático: retardo +7…+20 %,
umbral ≤ +0,55 mV (comp_sup, mejor caso; comp_inf ≤ +0,10 mV), consumo sin cambio. En comp_sup peor caso el escalón se
repitió con flancos de 10 ns. Validado.
