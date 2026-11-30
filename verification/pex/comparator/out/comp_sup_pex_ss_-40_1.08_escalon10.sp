* comp_sup pex -- mos_ss, -40 C, VDD=1.08, prueba escalon10
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_ss
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_wcs
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include /workspace/verification/pex/comparator/bias_sch.spice
.include /workspace/verification/pex/comparator/comp_sup_pex.spice
.temp -40
.option method=gear maxord=2 reltol=1e-3
XB VBP VBN VDDB 0 bias
VDDB VDDB 0 1.08
VDDC VDDC 0 1.08
VREF VN 0 0.720000
VD VP VN DC -0.02 PWL(0 -0.02 2u -0.02 2.01u 0.02 6u 0.02 6.01u -0.02 10u -0.02)
XC VBN VP VN OUT VDDC 0 comp_sup
CL OUT 0 10f
.control
set wr_singlescale
set wr_vecnames
tran 5n 10u 0 5n
wrdata /workspace/verification/pex/comparator/out/comp_sup_pex_ss_-40_1.08_escalon10.txt v(vp) v(vn) v(out)
.endc
.end
