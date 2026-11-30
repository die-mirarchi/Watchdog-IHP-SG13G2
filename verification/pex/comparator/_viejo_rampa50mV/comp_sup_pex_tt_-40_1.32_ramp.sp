* comp_sup pex -- mos_tt, -40 C, VDD=1.32, prueba ramp
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_tt
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include /workspace/verification/pex/comparator/bias_sch.spice
.include /workspace/verification/pex/comparator/comp_sup_pex.spice
.temp -40
.option method=gear maxord=2 reltol=1e-4
XB VBP VBN VDDB 0 bias
VDDB VDDB 0 1.32
VDDC VDDC 0 1.32
VREF VN 0 0.880000
VD VP VN DC -0.05 PWL(0 -0.05 5u -0.05 23.18u 0.05 30u 0.05 48.18u -0.05 55u -0.05)
XC VBN VP VN OUT VDDC 0 comp_sup
CL OUT 0 10f
.control
set wr_singlescale
set wr_vecnames
tran 5n 55u 0 5n
wrdata /workspace/verification/pex/comparator/out/comp_sup_pex_tt_-40_1.32_ramp.txt v(vp) v(vn) v(out) i(vddc)
.endc
.end
