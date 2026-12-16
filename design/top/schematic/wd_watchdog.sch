v {xschem version=3.4.8RC file_version=1.3}
G {}
K {}
V {}
S {}
F {}
E {}
N -130 -60 -80 -60 {lab=CLK}
N -80 -60 -30 -60 {lab=CLK}
N -80 -60 -80 -40 {lab=CLK}
N 270 -60 280 -60 {lab=CLK_LOST}
N -50 70 -30 70 {lab=CLK}
N -90 50 -40 50 {lab=POR_RAW_N}
N -40 50 -30 50 {lab=POR_RAW_N}
N -40 20 -40 50 {lab=POR_RAW_N}
N -370 50 -240 50 {lab=POR_DET_N}
N -240 30 -240 50 {lab=POR_DET_N}
N -240 30 -210 30 {lab=POR_DET_N}
N -250 100 -230 100 {lab=CLK_OK}
N -230 70 -230 100 {lab=CLK_OK}
N -230 70 -210 70 {lab=CLK_OK}
N -350 100 -330 100 {lab=CLK_LOST}
N -400 210 -390 210 {lab=CLK}
N -400 190 -390 190 {lab=POR_B}
N -90 190 -30 190 {lab=#net1}
N -40 170 -30 170 {lab=CLK}
N -40 210 -30 210 {lab=POR_B}
N 270 190 280 190 {lab=BOOT}
N 270 210 280 210 {lab=ACTIVE}
N 270 50 290 50 {lab=POR_B}
N -400 230 -390 230 {lab=WDI_IN}
N -40 230 -30 230 {lab=SET1}
N -40 250 -30 250 {lab=SET0}
N 490 110 510 110 {lab=SET1}
N 490 140 510 140 {lab=SET0}
N 490 80 510 80 {lab=WDI_IN}
N 480 50 500 50 {lab=RESET_OUT}
N 490 170 510 170 {lab=VDD}
N 490 200 510 200 {lab=VSS}
N 270 170 280 170 {lab=RESET_OUT}
C {wd_oscillater.sym} -280 -60 0 0 {name=x1 VDD=VDD VSS=VSS}
C {wd_reset_sync.sym} 120 60 0 0 {name=x2 VDD=VDD VSS=VSS}
C {wd_por.sym} -520 50 0 0 {name=x3 VDD=VDD VSS=VSS}
C {WDI_INPUT.sym} -240 210 0 0 {name=x4 VDD=VDD VSS=VSS}
C {wd_digital.sym} 120 210 0 0 {name=x5 VDD=VDD VSS=VSS}
C {lab_pin.sym} -50 70 0 0 {name=l2 sig_type=std_logic lab=CLK}
C {lab_pin.sym} 290 50 0 1 {name=l3 sig_type=std_logic lab=POR_B}
C {lab_pin.sym} -40 20 0 1 {name=l4 sig_type=std_logic lab=POR_RAW_N}
C {lab_pin.sym} -400 210 0 0 {name=l5 sig_type=std_logic lab=CLK}
C {lab_pin.sym} -400 190 0 0 {name=l6 sig_type=std_logic lab=POR_B}
C {lab_pin.sym} -40 170 0 0 {name=l7 sig_type=std_logic lab=CLK}
C {lab_pin.sym} -40 210 0 0 {name=l8 sig_type=std_logic lab=POR_B}
C {lab_pin.sym} 280 190 0 1 {name=l10 sig_type=std_logic lab=BOOT}
C {lab_pin.sym} 280 210 0 1 {name=l11 sig_type=std_logic lab=ACTIVE}
C {lab_pin.sym} -400 230 0 0 {name=l13 sig_type=std_logic lab=WDI_IN}
C {lab_pin.sym} -40 230 0 0 {name=l16 sig_type=std_logic lab=SET1}
C {lab_pin.sym} -40 250 0 0 {name=l17 sig_type=std_logic lab=SET0}
C {lab_pin.sym} 510 110 0 1 {name=p12 sig_type=std_logic lab=SET1
}
C {ipin.sym} 490 110 0 0 {name=p13 lab=SET1}
C {lab_pin.sym} 510 140 0 1 {name=p1 sig_type=std_logic lab=SET0
}
C {ipin.sym} 490 140 0 0 {name=p2 lab=SET0}
C {lab_pin.sym} 510 80 0 1 {name=p92 sig_type=std_logic lab=WDI_IN
}
C {ipin.sym} 490 80 0 0 {name=p93 lab=WDI_IN}
C {opin.sym} 500 50 0 0 {name=p102 lab=RESET_OUT}
C {iopin.sym} 490 170 0 1 {name=p3 lab=VDD}
C {lab_pin.sym} 510 170 0 1 {name=p4 sig_type=std_logic lab=VDD}
C {iopin.sym} 490 200 0 1 {name=p5 lab=VSS}
C {lab_pin.sym} 510 200 0 1 {name=p6 sig_type=std_logic lab=VSS}
C {lab_pin.sym} 480 50 0 0 {name=p103 sig_type=std_logic lab=RESET_OUT
}
C {lab_pin.sym} -80 -40 0 1 {name=l1 sig_type=std_logic lab=CLK}
C {wd_clkmon.sym} 120 -60 0 0 {name=x6 VDD=VDD VSS=VSS}
C {lab_pin.sym} 280 -60 0 1 {name=l18 sig_type=std_logic lab=CLK_LOST}
C {lab_pin.sym} 280 170 0 1 {name=l9 sig_type=std_logic lab=RESET_OUT}
C {sg13g2_inv_1.sym} -290 100 0 0 {name=x8 VDD=VDD VSS=VSS prefix=sg13g2_ }
C {sg13g2_and2_1.sym} -150 50 0 0 {name=x9 VDD=VDD VSS=VSS prefix=sg13g2_ }
C {lab_pin.sym} -350 100 0 0 {name=l20 sig_type=std_logic lab=CLK_LOST}
C {lab_pin.sym} -240 30 0 0 {name=l21 sig_type=std_logic lab=POR_DET_N}
C {lab_pin.sym} -230 100 0 1 {name=l22 sig_type=std_logic lab=CLK_OK}
