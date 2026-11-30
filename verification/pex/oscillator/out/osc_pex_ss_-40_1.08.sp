* wd_oscillater pex -- mos_ss, res_wcs, cap_wcs, -40 C, VDD=1.08, tmax=0.1u
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_ss
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_wcs
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_wcs
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerDIO.lib dio_ss
.include /workspace/verification/pex/oscillator/wd_oscillater_pex.spice
.temp -40
.option method=gear maxord=2 reltol=1e-3
VDD VDD 0 PWL(0 0 10u 1.08)
VSS VSS 0 0
X1 CLK VDD VSS wd_oscillater
CCLK CLK 0 200f
.control
set wr_singlescale
set wr_vecnames
tran 10n 422u 0 0.1u
wrdata /workspace/verification/pex/oscillator/out/osc_pex_ss_-40_1.08.txt v(x1.vc) v(x1.vh) v(x1.vl) v(x1.set) v(x1.rst) v(x1.chg) v(clk) i(vdd)
.endc
.end
