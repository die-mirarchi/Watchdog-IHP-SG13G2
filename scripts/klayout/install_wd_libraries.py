#!/usr/bin/env python3
"""Registra las celdas del Watchdog como librerías de KLayout (sin tocar el PDK).
Escribe una macro de usuario con autorun (por defecto en ~/.klayout/macros/wd_libraries.lym) que, al abrir KLayout,
registra cada design/blocks/*/layout/*.gds del repo como librería «WD_<archivo>» (WD_schmitt, WD_bias, WD_comp_sup...).
Las celdas colocadas desde esas librerías (Library Browser, o los generadores verification/layout/*_build.py) quedan
como referencias: al abrir o recargar, KLayout las actualiza con el GDS actual de la librería.
La macro también aparece en el menú Macros → «Watchdog: recargar librerías» para refrescar sin reiniciar.
Uso: python3 install_wd_libraries.py [carpeta_destino]   (repo: variable WD_REPO, por defecto /workspace)"""
import os, sys
from xml.sax.saxutils import escape
DST = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/.klayout/macros')
os.makedirs(DST, exist_ok=True)
CODE = r'''
import os, glob, pya
REPO = os.environ.get('WD_REPO', '/workspace')
files = sorted(glob.glob(os.path.join(REPO, 'design', 'blocks', '*', 'layout', '*.gds')))
files.sort(key=lambda f: 0 if os.path.basename(f) == 'schmitt.gds' else 1)   # hojas primero
for _ in range(2):                                   # segunda pasada: resuelve referencias entre librerías
    for f in files:
        try:
            lib = pya.Library()
            lib.layout().read(f)
            lib.description = 'Watchdog: ' + os.path.relpath(f, REPO)
            lib.register('WD_' + os.path.splitext(os.path.basename(f))[0])
        except Exception as e:
            print('wd_libraries: no se pudo registrar', f, e)
print('wd_libraries: %d librerías WD_* registradas desde %s' % (len(files), REPO))
'''
LYM = f'''<?xml version="1.0" encoding="utf-8"?>
<klayout-macro>
 <description>Watchdog: recargar librerías</description>
 <version/>
 <category>pymacros</category>
 <prolog/>
 <epilog/>
 <doc/>
 <autorun>true</autorun>
 <autorun-early>false</autorun-early>
 <priority>0</priority>
 <shortcut/>
 <show-in-menu>true</show-in-menu>
 <group-name/>
 <menu-path>macros_menu.end</menu-path>
 <interpreter>python</interpreter>
 <dsl-interpreter-name/>
 <text>{escape(CODE)}</text>
</klayout-macro>
'''
p = os.path.join(DST, 'wd_libraries.lym')
open(p, 'w', encoding='utf-8').write(LYM)
print('escrito', p, '- reabrir KLayout')
