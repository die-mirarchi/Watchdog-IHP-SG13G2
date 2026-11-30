* comp_inf pex -- mos_tt, 27 C, VDD=1.2, prueba dc
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_tt
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include /workspace/verification/pex/comparator/bias_sch.spice
.include /workspace/verification/pex/comparator/comp_inf_pex.spice
.temp 27
.option method=gear maxord=2 reltol=1e-4
XB VBP VBN VDDB 0 bias
VDDB VDDB 0 1.2
VDDC VDDC 0 1.2
VREF VP 0 0.400000
VD VP VN DC -0.02
XC VBP VP VN OUT VDDC 0 comp_inf
CL OUT 0 10f
.control
set wr_singlescale
set wr_vecnames
dc VD -0.02 0.02 0.05m
wrdata /workspace/verification/pex/comparator/out/comp_inf_pex_tt_27_1.2_dc.txt v(out) i(vddc)
.endc
.end
