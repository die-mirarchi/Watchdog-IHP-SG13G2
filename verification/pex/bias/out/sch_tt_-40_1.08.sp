* bias sch -- mos_tt, -40 C, VDD=1.08
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_tt
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include /workspace/verification/pex/bias/bias_sch.spice
.temp -40
.option method=gear maxord=2 reltol=1e-3
XB VBP VBN VDD VSS bias
VDD VDD 0 PWL(0 0 10u 1.08)
VSS VSS 0 0
.control
set wr_singlescale
set wr_vecnames
tran 10n 60u 0 50n
wrdata /workspace/verification/pex/bias/out/sch_tt_-40_1.08_tran.txt v(vdd) v(vbn) v(vbp) i(vdd)
dc VDD 0 1.08 5m
wrdata /workspace/verification/pex/bias/out/sch_tt_-40_1.08_dc.txt v(vbn) v(vbp) i(vdd)
.endc
.end
