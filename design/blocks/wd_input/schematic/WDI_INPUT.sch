v {xschem version=3.4.8RC file_version=1.3}
G {}
K {}
V {}
S {}
F {}
E {}
N 160 -50 160 -30 {lab=WDI_META}
N 160 -30 200 -30 {lab=WDI_META}
N 420 -30 430 -30 {lab=WDI_SYNC}
N 610 -30 630 -30 {lab=HIST_N}
N 420 -30 420 30 {lab=WDI_SYNC}
N 420 30 630 30 {lab=WDI_SYNC}
N 630 -10 630 30 {lab=WDI_SYNC}
N 750 -30 790 -30 {lab=WDI_EDGE}
N 150 -50 160 -50 {lab=WDI_META}
N -20 -140 -0 -140 {lab=CLK}
N -20 -170 -0 -170 {lab=POR_B}
N 380 -50 380 -30 {lab=WDI_SYNC}
N 630 -90 630 -30 {lab=HIST_N}
N 610 -130 610 -50 {lab=HIST}
N 630 30 630 50 {lab=WDI_SYNC}
N 380 -30 420 -30 {lab=WDI_SYNC}
N 410 -10 410 10 {lab=POR_B}
N 410 -10 430 -10 {lab=POR_B}
N 160 -80 160 -50 {lab=WDI_META}
N 200 -60 200 -50 {lab=CLK}
C {sg13g2_dfrbpq_1.sym} 60 -30 0 0 {name=x1 VDD=VDD VSS=VSS prefix=sg13g2_ }
C {sg13g2_dfrbpq_1.sym} 290 -30 0 0 {name=x2 VDD=VDD VSS=VSS prefix=sg13g2_ }
C {sg13g2_and2_1.sym} 690 -30 0 0 {name=x4 VDD=VDD VSS=VSS prefix=sg13g2_ }
C {sg13g2_dfrbp_1.sym} 520 -30 0 0 {name=x3 VDD=VDD VSS=VSS prefix=sg13g2_ }
C {opin.sym} 790 -30 0 0 {name=p1 lab=WDI_EDGE}
C {lab_pin.sym} 430 -50 0 0 {name=p3 sig_type=std_logic lab=CLK}
C {lab_pin.sym} 200 -60 0 0 {name=p4 sig_type=std_logic lab=CLK}
C {lab_pin.sym} -30 -50 0 0 {name=p5 sig_type=std_logic lab=CLK}
C {lab_pin.sym} -30 -10 0 0 {name=p6 sig_type=std_logic lab=POR_B}
C {lab_pin.sym} 200 -10 0 0 {name=p7 sig_type=std_logic lab=POR_B}
C {lab_pin.sym} 410 10 0 0 {name=p8 sig_type=std_logic lab=POR_B}
C {ipin.sym} -30 -30 0 0 {name=p9 lab=WDI_IN
}
C {ipin.sym} -20 -170 0 0 {name=p10 lab=POR_B}
C {lab_pin.sym} 0 -170 0 1 {name=p11 sig_type=std_logic lab=POR_B}
C {lab_pin.sym} 0 -140 0 1 {name=p12 sig_type=std_logic lab=CLK}
C {ipin.sym} -20 -140 0 0 {name=p13 lab=CLK}
C {lab_pin.sym} 160 -80 0 0 {name=lbl_wdi_meta sig_type=std_logic lab=WDI_META}
C {lab_pin.sym} 630 50 0 0 {name=lbl_wdi_sync sig_type=std_logic lab=WDI_SYNC}
C {lab_pin.sym} 630 -90 0 1 {name=lbl_hist_n sig_type=std_logic lab=HIST_N}
C {lab_pin.sym} 610 -130 0 1 {name=lbl_hist sig_type=std_logic lab=HIST}
