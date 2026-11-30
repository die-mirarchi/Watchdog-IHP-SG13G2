* wd_oscillater sch -- mos_tt, res_typ, cap_typ, 27 C, VDD=1.2, tmax=0.07u
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_tt
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerDIO.lib dio_tt
.include /workspace/verification/pex/oscillator/wd_oscillater_sch.spice
.temp 27
.option method=gear maxord=2 reltol=1e-3
VDD VDD 0 PWL(0 0 10u 1.2)
VSS VSS 0 0
X1 CLK VDD VSS wd_oscillater
CCLK CLK 0 200f
.control
set wr_singlescale
set wr_vecnames
tran 10n 337u 0 0.07u
wrdata /workspace/verification/pex/oscillator/out/osc_sch_tt_27_1.2_t007.txt v(x1.vc) v(x1.vh) v(x1.vl) v(x1.set) v(x1.rst) v(x1.chg) v(clk) i(vdd)
.endc
.end
