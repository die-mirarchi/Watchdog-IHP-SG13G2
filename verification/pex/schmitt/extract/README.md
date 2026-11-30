# Extracción PEX de schmitt_m1.gds (magic)

```bash
cd /workspace/verification/pex/schmitt/extract
klayout -zz -r flatten.py                      # -> schmitt_m1_flat.gds
mkdir -p ext && magic -dnull -noconsole -rcfile $PDK_ROOT/ihp-sg13g2/libs.tech/magic/ihp-sg13g2.magicrc pex.tcl
```
Salida: `schmitt_pex.spice` (R+C, `cthresh 0`). La copia usada en la comparación está en `../schmitt_pex.spice`
(subckt renombrado a `schmitt_pex` + envoltura `schmitt IN OUT VDD VSS`).
