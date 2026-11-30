# schmitt: esquemático vs PEX

1. `PDK_ROOT=/foss/pdks python3 run_pex_vs_sch.py` (≈1–2 min) → `out/` con DC (`*_dcu/dcd.txt`) y escalón (`*_stp.txt`)
   para `sch` y `pex` en mos_tt/mos_ss × (−40, 27, 85 °C) × (1,08, 1,2, 1,32 V).
2. Netlists: `schmitt_sch.spice` (xschem) y `schmitt_pex.spice` (magic, R+C). Extracción: `extract/`.
Estímulos iguales a `pvt_tt_ss`: DC 0,5 mV en ambos sentidos; escalón 50 ps con 10 fF de carga.
3. `python3 analyze.py out resultados` → métricas por condición, resumen, curvas (CSV) y gráfico
   (`resultados/schmitt_pex_vs_sch.png`, copia en `graphs/schmitt/pex/`).

Resultado (29/11, 36/36): ΔVT = 0; t_pHL +8,0…+9,2 %, t_pLH +8,9…+9,8 %, t_f/t_r ≈ +10 %, energía ≈ +9 %.
