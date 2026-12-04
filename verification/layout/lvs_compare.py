# Comparación de netlists para LVS cuando el deck de IHP no lee el esquemático (KLayout 0.28: referencia vacía).
# Compara el netlist extraído por el deck oficial (<run_dir>/<celda>_extracted.cir) con el netlist del esquemático
# (xschem; resistores plegados con l_lvs/ps_lvs) usando klayout.db (pip, ≥ 0.30). MOS: W y L ±1 nm; resistores: L ±10 nm,
# W ±1 nm; MIM: área. Subcircuitos (celdas estándar, schmitt) por topología.
# Uso: python3 verification/layout/lvs_compare.py extraido.cir esquematico.cir <celda_top>
import sys, klayout.db as db
MOS = {'sg13_lv_pmos', 'sg13_lv_nmos', 'sg13_hv_nmos', 'sg13_hv_pmos'}
RES = {'rhigh', 'rppd', 'rsil'}; CAP = {'cap_cmim'}
def um(v): return v * 1e6 if v < 1e-3 else v
class D(db.NetlistSpiceReaderDelegate):
    def wants_subcircuit(self, name): return name.lower() in MOS | RES | CAP
    def _cls(self, circuit, name, kind):
        nl = circuit.netlist(); c = nl.device_class_by_name(name)
        if c is None:
            c = {'M': db.DeviceClassMOS4Transistor, 'R': db.DeviceClassResistorWithBulk, 'C': db.DeviceClassCapacitor}[kind]()
            c.name = name; nl.add(c)
        return c
    def element(self, circuit, el, name, model, value, nets, params):
        m = (model or '').lower(); p = {k.upper(): v for k, v in params.items()}
        if m in MOS:
            d = circuit.create_device(self._cls(circuit, m, 'M'), name)
            for t, n in zip(('D', 'G', 'S', 'B'), nets): d.connect_terminal(t, n)
            d.set_parameter('L', um(p['L'])); d.set_parameter('W', um(p['W']) * p.get('M', 1) * p.get('NG', 1) / p.get('NG', 1)); return True
        if m in RES:
            d = circuit.create_device(self._cls(circuit, m, 'R'), name)
            for t, n in zip(('A', 'B', 'W'), nets): d.connect_terminal(t, n)
            d.set_parameter('L', um(p['L'])); d.set_parameter('W', um(p['W'])); return True
        if m in CAP:
            d = circuit.create_device(self._cls(circuit, m, 'C'), name)
            for t, n in zip(('A', 'B'), nets): d.connect_terminal(t, n)
            d.set_parameter('A', um(p['W']) * um(p['L'])); return True
        return super().element(circuit, el, name, model, value, nets, params)
def load(f):
    import re, tempfile
    txt = open(f).read().replace('\n+', ' ')                 # une continuaciones
    txt = re.sub(r'(?m)^([RCM])(\$?\S*)', lambda m: 'X' + m.group(1) + m.group(2).replace('$', '_'), txt)
    tf = tempfile.NamedTemporaryFile('w', suffix='.cir', delete=False); tf.write(txt); tf.close()
    nl = db.Netlist(); nl.read(tf.name, db.NetlistSpiceReader(D())); return nl
a, b = load(sys.argv[1]), load(sys.argv[2])
for nl in (a, b): nl.combine_devices(); nl.simplify() if hasattr(nl, 'simplify') else None
for nl, nm in ((a, 'layout'), (b, 'esquemático')):
    t = nl.circuit_by_name(sys.argv[3])
    print(nm, ': dispositivos', sum(1 for _ in t.each_device()), '| subcircuitos', sum(1 for _ in t.each_subcircuit()), '| redes', sum(1 for _ in t.each_net()))
c = db.NetlistComparer()
for nl in (a, b):
    for dc in nl.each_device_class():
        n = dc.name.lower()
        if n in MOS: dc.equal_parameters = db.EqualDeviceParameters(dc.parameter_id('L'), 0.001, 0.0) + db.EqualDeviceParameters(dc.parameter_id('W'), 0.001, 0.0)
        if n in RES: dc.equal_parameters = db.EqualDeviceParameters(dc.parameter_id('L'), 0.01, 0.0) + db.EqualDeviceParameters(dc.parameter_id('W'), 0.001, 0.0)
        if n in CAP: dc.equal_parameters = db.EqualDeviceParameters(dc.parameter_id('A'), 0.01, 0.0)
ok = c.compare(a, b)
print('RESULTADO:', 'COINCIDEN' if ok else 'NO COINCIDEN')
