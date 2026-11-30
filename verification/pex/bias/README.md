# bias: esquemático vs PEX (mos_tt)

1. `PDK_ROOT=/foss/pdks python3 run_pex_vs_sch.py --jobs 4` → `out/` (18 corridas: arranque 60 µs y DC de VDD).
2. Netlists: `bias_sch.spice` (xschem) y `bias_pex.spice` (magic, R+C, con los 8 tramos de R1 y los dummies).
   Extracción: `extract/` (`klayout -zz -r flatten.py` y `magic -dnull -noconsole -rcfile .../ihp-sg13g2.magicrc pex.tcl`).
3. `python3 analyze_bias.py out resultados` → `resultados/bias_pex_vs_sch_{metricas,resumen,curvas}.csv` y el PNG (copiado a `graphs/bias/pex/`).

Resultado (29/11): 9/9 condiciones OK en esquemático y PEX; ΔVBN −0,16…−0,27 mV, ΔI_DD −0,27…−0,29 %, establecimiento igual.
