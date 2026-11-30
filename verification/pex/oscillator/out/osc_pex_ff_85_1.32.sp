* wd_oscillater pex -- mos_ff, res_bcs, cap_bcs, 85 C, VDD=1.32, tmax=0.1u
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_ff
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_bcs
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_bcs
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerDIO.lib dio_ff
.include /workspace/verification/pex/oscillator/wd_oscillater_pex.spice
.temp 85
.option method=gear maxord=2 reltol=1e-3
VDD VDD 0 PWL(0 0 10u 1.32)
VSS VSS 0 0
X1 CLK VDD VSS wd_oscillater
CCLK CLK 0 200f
.control
set wr_singlescale
set wr_vecnames
tran 10n 264u 0 0.1u
wrdata /workspace/verification/pex/oscillator/out/osc_pex_ff_85_1.32.txt v(x1.vc) v(x1.vh) v(x1.vl) v(x1.set) v(x1.rst) v(x1.chg) v(clk) i(vdd)
.endc
.end
