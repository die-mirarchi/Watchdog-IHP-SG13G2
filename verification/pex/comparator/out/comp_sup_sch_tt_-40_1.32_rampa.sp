* comp_sup sch -- mos_tt, -40 C, VDD=1.32, prueba rampa
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_tt
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include /workspace/verification/pex/comparator/bias_sch.spice
.include /workspace/verification/pex/comparator/comp_sup_sch.spice
.temp -40
.option method=gear maxord=2 reltol=1e-3
XB VBP VBN VDDB 0 bias
VDDB VDDB 0 1.32
VDDC VDDC 0 1.32
VREF VN 0 0.880000
VD VP VN DC -0.01 PWL(0 -0.01 2u -0.01 5.636u 0.01 7.636u 0.01 11.273u -0.01 13.3u -0.01)
XC VBN VP VN OUT VDDC 0 comp_sup
CL OUT 0 10f
.control
set wr_singlescale
set wr_vecnames
tran 10n 13.3u 0 10n
wrdata /workspace/verification/pex/comparator/out/comp_sup_sch_tt_-40_1.32_rampa.txt v(vp) v(vn) v(out) i(vddc)
.endc
.end
