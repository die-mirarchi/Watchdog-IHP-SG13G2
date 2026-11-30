# wd_oscillater: esquemático vs PEX

## Correr (en el contenedor)

1. Caso típico primero, para medir cuánto tarda:
   `PDK_ROOT=/foss/pdks python3 run_osc_pex_vs_sch.py --solo tt` → `out/` (sch, pex y control de ruido: 3 corridas).
2. Resto: `PDK_ROOT=/foss/pdks python3 run_osc_pex_vs_sch.py --jobs 4` (saltea lo ya simulado; 7 corridas en total).
   Si cambió el netlist PEX: `--rehacer pex`. Cada intento tiene un límite de 1200 s; los logs (`out/<corrida>_<tmax>.log`)
   se escriben mientras corre.
3. `python3 analyze_osc.py out resultados --graphs ../../../graphs/wd_oscillater/pex` →
   `resultados/osc_pex_vs_sch_{metricas,resumen}.csv` y `osc_pex_vs_sch.png`; imprime la tabla de Δ.

## Casos y estímulo

| Caso | MOS | R | C | Diodos | T | VDD | Duración |
|---|---|---|---|---|---|---|---|
| peor | mos_ss | res_wcs | cap_wcs | dio_ss | −40 °C | 1,08 V | 422 µs |
| típico | mos_tt | res_typ | cap_typ | dio_tt | 27 °C | 1,2 V | 337 µs |
| mejor | mos_ff | res_bcs | cap_bcs | dio_ff | 85 °C | 1,32 V | 264 µs |

- Rampa de VDD de 10 µs, CLK con 200 fF. Duración = 10 µs + 3,3·T_est (arranque ≈ 0,8·T hasta VH + 2 períodos
  medidos entre bajadas de VC + margen); antes eran 700 µs fijos.
- Paso máximo 0,1 µs, `reltol=1e-3`, gear; si aborta se repite con 0,07 y 0,13 µs (como el banco v4).
- Control de ruido numérico: esquemático típico con paso máximo 0,07 µs. |ΔT| entre los dos pasos = piso de ruido.

## Criterios (resumen.csv)

PEX − esquemático: |ΔT| ≤ 1 %, |Δduty| ≤ 1 punto, |ΔI_DD| ≤ 2 %, |ΔVH|, |ΔVL| ≤ 1 mV, |Δsobrepaso| ≤ 5 mV,
Δarranque ≤ 5 %. PEX contra el banco v4: T = 100 µs −22/+26 %, duty 45–55 %, arranque ≤ 150 µs, sobrepaso ≤ 20 mV,
pulsos SET/RST ≥ 20 ns, T(CLK) = T(VC).

## Netlists

- `wd_oscillater_sch.spice`: `make_sch.py` sobre `wd_oscillater_xschem_lvs.spice` (netlist LVS de xschem del
  .sch actual) con prefijo X para ngspice y RR4 con l = 104,70 µm (el valor físico; el netlist LVS trae `l_lvs`).
- `wd_oscillater_pex.spice`: magic (R+C, `extresist`) del GDS del repo, post-procesado por `prep_pex.py`:
  - RT: magic lo extrae como tira recta (`l` = 10,69 mm, sin `b`: R ≈ +0,9 %); se reemplaza por la PCell
    (l = 104,7 µm, b = 99, ps = 0,18 µm).
  - Limpieza numérica: borra C nulas y las C hacia las 2 islas flotantes de las celdas de relleno (matriz singular en el
    punto de operación) y, por defecto, une todos los nodos de VDD en VDD y los de VSS en VSS. Todas las R que vuelca
    `extresist` (210) son de la red de alimentación y sustrato (decenas de Ω entre nodos de fF): con ella el PEX ff se
    detenía en 9,3 µs y el PEX ss abortaba con «Timestep too small» en el diodo de antena (ánodo en un nodo de sustrato
    a 71 Ω de VSS). Con 7,6 µA medios esa red mueve VDD/VSS menos de 1 mV; con modelos sustitutos cambia T en 0,02 %.
    Queda un PEX de C de señales (las R de pistas de señal están bajo el umbral de `extresist`); `--rails-rc` conserva
    la red de alimentación.
  - Verifica que los dispositivos coincidan con el esquemático (W por modelo y L, largo de rhigh sin dummies, MIM, diodos).
- Extracción (`extract/`):
  1. `bash make_tech_nores.sh`: copia de la tecnología magic sin la C de cuerpo de los resistores de poly a
     sustrato. El modelo r3_cmc ya la incluye (ca·a + cp·p por extremo); si magic también la extrae se cuenta dos
     veces: en RT eran ≈ 1,3 pF (VC–VSS 680 fF, DRIVE–VSS 614 fF), ≈ +3 % de período falso. Con la corrección,
     VC–VSS queda en 111 fF (pistas y tomas de CT, compuertas): 0,45 % de CT.
  2. `python3 flatten_osc.py <wd_oscillater.gds> wd_oscillater_flat.gds`: borra las etiquetas de las subceldas
     (al aplanar se mezclan VP/VN/OUT/A/B/Y), aplana y agrega etiquetas de sondeo (VC, VH, VL, SET, RST, CHG, NCHG,
     DRIVE) sobre pistas del nivel superior, solo en el GDS temporal.
  3. `magic -dnull -noconsole -rcfile tech_nores/ihp-sg13g2.magicrc pex_wd_oscillater.tcl` (magic ≥ 8.3.573).
  4. `python3 prep_pex.py extract/wd_oscillater_pex_magic.spice wd_oscillater_sch.spice wd_oscillater_pex.spice`.
- Las 4 advertencias de magic («device missing 1 terminal; connecting remainder to node VSS») son los resistores
  dummy (divisor y bias) con los dos extremos a VSS.
