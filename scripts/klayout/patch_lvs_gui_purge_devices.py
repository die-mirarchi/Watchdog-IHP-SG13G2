#!/usr/bin/env python3
"""Agrega «Purge Devices» (--purge_devices) a la interfaz de LVS de IHP en KLayout SIN tocar el PDK.
El PDK del contenedor es de solo lectura: este script lee las dos macros originales y escribe copias modificadas
como macros de usuario (por defecto en ~/.klayout/macros). Aparecen en el menú «SG13G2 PDK» como
«Run Klayout LVS (+ Purge Devices)» y «SG13G2 LVS Options (+ Purge Devices)»; las originales quedan intactas.
Comparten el archivo de opciones ~/.ihp_pdk/ihp_sg13g2_lvs_options.yml.
Uso: python3 patch_lvs_gui_purge_devices.py [carpeta_destino]   (después, reabrir KLayout)
Quitar: borrar los dos .lym copiados."""
import os, sys
SRC = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2/libs.tech/klayout/tech/macros')
DST = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/.klayout/macros')
os.makedirs(DST, exist_ok=True)
TAG = ' (+ Purge Devices)'
def make(fn, out, edits):
    s = open(os.path.join(SRC, fn), encoding='utf-8').read()
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f'{fn}: no encontré (o hay más de uno) el ancla:\n{old}\nNo se escribió nada.')
        s = s.replace(old, new)
    p = os.path.join(DST, out); open(p, 'w', encoding='utf-8').write(s); print('escrito', p)
make('sg13g2_lvs.lym', 'sg13g2_lvs_purge_devices.lym', [
    ('<description>Run Klayout LVS</description>', f'<description>Run Klayout LVS{TAG}</description>'),
    ('<group-name>Run Klayout LVS</group-name>', f'<group-name>Run Klayout LVS{TAG}</group-name>'),
    ("macro_dir = File.dirname(File.expand_path(__FILE__))", f"macro_dir = '{SRC}'   # copia de usuario: apunta a las macros del PDK"),
    ("logo_path = File.join(File.dirname(__FILE__), 'ihp_logo.png')", f"logo_path = File.join('{SRC}', 'ihp_logo.png')"),
    ("  'purge_nets' => false,\n  'implicit_nets'", "  'purge_nets' => false,\n  'purge_devices' => false,\n  'implicit_nets'"),
    ("  purge_nets\n].each do |flag|", "  purge_nets\n  purge_devices\n].each do |flag|"),
])
make('sg13g2_lvs_options.lym', 'sg13g2_lvs_options_purge_devices.lym', [
    ('<description>SG13G2 LVS Options</description>', f'<description>SG13G2 LVS Options{TAG}</description>'),
    ('<group-name>SG13G2 LVS Options</group-name>', f'<group-name>SG13G2 LVS Options{TAG}</group-name>'),
    ('image_path = "#{__dir__}/ihp_logo.png"', f'image_path = "{SRC}/ihp_logo.png"'),
    ("    'purge_nets' => false,\n", "    'purge_nets' => false,\n    'purge_devices' => false,\n"),
    ("      'Purge floating nets.'\n    )\n", "      'Purge floating nets.'\n    )\n    @widgets[:purge_devices] = create_check_box(\n      'Purge Devices',\n      options['purge_devices'],\n      'Remove devices with all terminals on the same net (dummies).'\n    )\n"),
    ("    simplification_layout.addRow('', @widgets[:purge_nets])\n", "    simplification_layout.addRow('', @widgets[:purge_nets])\n    simplification_layout.addRow('', @widgets[:purge_devices])\n"),
    ("    options['purge_nets'] = @widgets[:purge_nets].checked\n", "    options['purge_nets'] = @widgets[:purge_nets].checked\n    options['purge_devices'] = @widgets[:purge_devices].checked\n"),
])
