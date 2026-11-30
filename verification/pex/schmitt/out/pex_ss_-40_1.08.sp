* schmitt pex -- mos_ss, -40 C, VDD=1.08
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib mos_ss
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib /foss/pdks/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include /workspace/verification/pex/schmitt/schmitt_pex.spice
.temp -40
.option method=gear maxord=2 reltol=1e-3
XA INA OUTA VDDA VSS schmitt
XB INB OUTB VDDB VSS schmitt
CLB OUTB 0 10f
VDDA VDDA 0 1.08
VDDB VDDB 0 1.08
VSS VSS 0 0
VINA INA 0 0
VINB INB 0 PWL(0 0 1n 0 1.05n 1.08 6n 1.08 6.05n 0)
.control
set wr_singlescale
set wr_vecnames
dc VINA 0 1.08 0.5m
wrdata /workspace/verification/pex/schmitt/out/pex_ss_-40_1.08_dcu.txt v(outa) i(vdda)
dc VINA 1.08 0 -0.5m
wrdata /workspace/verification/pex/schmitt/out/pex_ss_-40_1.08_dcd.txt v(outa) i(vdda)
tran 1p 12n 0 1p
wrdata /workspace/verification/pex/schmitt/out/pex_ss_-40_1.08_stp.txt v(inb) v(outb) i(vddb)
.endc
.end
