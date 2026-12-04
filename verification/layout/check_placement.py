#!/usr/bin/env python3
# check_placement.py -- chequeo rápido de una ubicación (sin rutear o a medio rutear) con la API de KLayout en Python.
# No reemplaza la DRC oficial: cubre las reglas que se rompen ENTRE dispositivos al ordenarlos, más pozos y latch-up.
# Valores de sg13g2_tech_default.json (deck IHP). Uso: python3 check_placement.py <archivo.gds> [celda_top]
import sys
import klayout.db as db
f = sys.argv[1]
ly = db.Layout(); ly.read(f)
t = ly.cell(sys.argv[2]) if len(sys.argv) > 2 else ly.top_cell()
um = lambda v: int(round(v / ly.dbu))
def R(l, d=0):
    li = ly.find_layer(l, d)
    return db.Region() if li is None else db.Region(t.begin_shapes_rec(li)).merged()
NW, ACT, GAT, CNT, M1, M2, M3, M4, M5, TM1, PSD, SAL, EXTB, MIM, TGO = (R(31), R(1), R(5), R(6), R(8), R(10), R(30), R(50),
                                                                       R(67), R(126), R(14), R(28), R(111), R(36), R(44))
tot = 0
def rep(name, n, nota=''):
    global tot
    tot += n
    print(f'  {name:34s} {n:4d}  {nota}')
print(f'== {f} ({t.name}) bbox {t.dbbox()}')
print('Separaciones (misma capa):')
for n, r, v in (('Act.b 0,21', ACT, 0.21), ('Gat.b 0,18', GAT, 0.18), ('Cnt.b 0,18', CNT, 0.18), ('M1.b 0,18', M1, 0.18),
                ('Mn.b M2 0,21', M2, 0.21), ('Mn.b M3 0,21', M3, 0.21), ('Mn.b M4 0,21', M4, 0.21), ('Mn.b M5 0,21', M5, 0.21),
                ('TM1.b 1,64', TM1, 1.64), ('pSD.b 0,31', PSD, 0.31), ('Sal.b 0,42', SAL, 0.42), ('EXTB.b 0,31', EXTB, 0.31),
                ('MIM.b 0,60', MIM, 0.60), ('TGO.e 0,86', TGO, 0.86)):
    rep(n, r.space_check(um(v)).count())
w5 = M5.sized(-um(5.0)).sized(um(5.0))
rep('Mn.f M5 ancho (>10 µm) 0,60', w5.separation_check(M5 - w5, um(0.6)).count() + w5.space_check(um(0.6)).count())
rep('TGO.b Activ lv 0,27', TGO.separation_check(ACT - TGO, um(0.27)).count())
rep('TGO.d GatPoly lv 0,34', TGO.separation_check(GAT - TGO, um(0.34)).count())
print('Pozos:')
rep('NW.b 0,62 (misma red: tras unir a VDD)', NW.space_check(um(0.62)).count())
n = NW.space_check(um(1.80)).count(); print(f'  {"NW.b1 1,80 (redes distintas)":34s} {n:4d}  informativo: desaparece al unir los pozos a VDD')
out = ACT - NW
rep('Activ n+ fuera de pozo a < 0,31', (out - PSD).separation_check(NW, um(0.31)).count())
rep('Activ p+ fuera de pozo a < 0,31', (out & PSD).separation_check(NW, um(0.31)).count())
nbl = NW.sized(-um(1.495)).sized(um(0.495))
rep('nBuLay generado: NBL.b 1,5', nbl.space_check(um(1.5)).count())
rep('nBuLay generado: NBL.a 1,0', nbl.width_check(um(1.0)).count())
print('Latch-up (LU.a/LU.b, 20 µm):')
dev = ACT.interacting(GAT)
ntap = (ACT & NW) - PSD; ntap = ntap - ntap.interacting(GAT)
ptap = (ACT - NW) & PSD; ptap = ptap - ptap.interacting(GAT)
def far(devs, taps):
    k = 0
    for p in devs.each():
        c = p.bbox().center()
        if (taps & db.Region(db.Box(c.x - 1, c.y - 1, c.x + 1, c.y + 1)).sized(um(20))).is_empty(): k += 1
    return k
rep('pMOS sin ntap a ≤ 20 µm', far(dev & NW, ntap)); rep('nMOS sin ptap a ≤ 20 µm', far(dev - NW, ptap))
print('Instancias (propiedad 1 = nombre del esquemático):')
names = sorted(str(i.property(1)) for i in t.each_inst() if i.property(1))
print('  ', len(names), ', '.join(names))
print('TOTAL', tot)
