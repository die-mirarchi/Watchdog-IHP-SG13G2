# SPDX-License-Identifier: GPL-3.0-or-later
# Port of KLayout Penguin to IHP SG13G2, part of the Watchdog-IHP-SG13G2 repository, 2026-12-29.
"""Each function of Penguin with SG13G2, by mouse and keyboard events on the real canvas. See correr.sh.

The way to send the events comes from penguin/tests/test_stock_gui.py of KLayout Penguin.
"""
import ctypes
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import unittest
import unittest.mock

import pya
from penguin import blocks_sg13g2, editor, keys, link, physical, reports, schematic, staging, stock_preview, ui, verify

app, qt = pya.QApplication, pya.Qt
window, panel, hooks = pya.MainWindow.instance(), ui.panel, stock_preview.hooks
P, B, R = pya.Point, pya.Box, pya.Region
REPO = Path(__file__).resolve().parents[3]
OUT = Path(os.environ.get("PENGUIN_TEST_OUT") or tempfile.mkdtemp())


def settle(n=4):
    for _ in range(n):
        app.processEvents()


def wait(done, seconds):
    end = time.monotonic() + seconds
    while not done():
        if time.monotonic() > end:
            raise AssertionError("Timeout · " + panel.status.text)
        settle()
        time.sleep(.02)


def official(top, folder):
    """Rule → number of items of the official DRC, without the density rules."""
    gds = Path(folder) / "t.gds"
    verify.write_snapshot(top, gds)
    tech = editor.PROCESS
    from penguin import programs, system
    runner = Path(verify.__file__).resolve().parents[2] / tech.runner
    report = Path(folder) / "t.lyrdb"
    done = system.run(["python3", str(runner), "drc", f"input={gds}", f"top_cell={top.name}", f"report={report}"],
                      cwd=folder, env=verify.verifier_env(), timeout=200, stdout=-1, stderr=-2, encoding="utf-8")
    assert done.returncode == 0, done.stdout[-800:]
    db = pya.ReportDatabase("")
    db.load(str(report))
    return {c.name(): c.num_items() for c in db.each_category() if c.num_items()}


class Dialog:
    """Answers the next dialog of KLayout as a person does, with OK or with Cancel."""
    def __init__(self, file=None, ok=True):
        self.file, self.ok, self.seen = file, ok, ""
        self.timer = pya.QTimer()
        self.timer.timeout = self.answer
        self.timer.start(200)

    def answer(self):
        box = app.activeModalWidget()
        if box is None:
            return
        self.timer.stop()
        self.seen = box.windowTitle
        if self.file and self.ok:
            box.selectFile(str(self.file))
        box.accept() if self.ok else box.reject()


def por(test, sheet="design/blocks/por/schematic/wd_por.sch", **pieces):
    """A copy of the schematic wd_por, or another, with these resistors in pieces."""
    text = (REPO / sheet).read_text(encoding="utf-8")
    text = "".join(row for row in text.splitlines(True) if not row.startswith("tramos="))
    for name, count in pieces.items():
        assert text.count(f"{{name={name}\n") == 1
        text = text.replace(f"{{name={name}\n", f"{{name={name}\ntramos={count}\n")
    copy = Path(test.enterContext(tempfile.TemporaryDirectory())) / Path(sheet).name
    copy.write_text(text, encoding="utf-8")
    return copy


def kit(test):
    """The devices of wd_por side by side, with their names in property 1, as the scripts of the project write them."""
    ly = pya.Layout()
    ly.dbu, ly.technology_name = .001, "sg13g2"
    top, x = ly.create_cell("wd_por"), 0
    unit = lambda length: ly.create_cell("rhigh", "SG13_dev", {"Calculate": "R", "w": "0.5u", "l": f"{length}u", "b": 0})
    items = [(unit(length), 1400, f"{name}.{i}") for name, count, length in (("R1", 10, 32), ("R2", 11, 35), ("R4", 27, 25))
             for i in ("D", *range(1, count + 1), "D")]
    items += [(unit(65), 4000, "R3"), (ly.create_cell("cmim", "SG13_dev", {"Calculate": "C", "w": "64u", "l": "64u"}), 69000, "C1"),
              (ly.create_cell("nmos", "SG13_dev", {"w": "0.3u", "l": "9.9u"}), 13000, "M1"),
              (ly.create_cell("pmos", "SG13_dev", {"w": "2u", "l": "0.13u"}), 4000, "M3")]
    source = pya.Layout()
    source.read(str(REPO / "design/blocks/schmitt/layout/schmitt.gds"))
    schmitt = ly.create_cell("schmitt")
    schmitt.copy_tree(source.top_cell())
    items += [(schmitt, 7500, "x1")] + [(ly.create_cell(name, "sg13g2_stdcell"), 5000, x) for name, x in
                                        (("sg13g2_and2_1", "x2"), ("sg13g2_buf_1", "x3"))]
    for cell, step, name in items:
        top.insert(pya.CellInstArray(cell.cell_index(), pya.Trans(x, 0))).set_property(1, name)
        x += step
    path = Path(test.enterContext(tempfile.TemporaryDirectory())) / "wd_por.gds"
    ly.write(str(path))
    return path


class Keyboard:
    """Real key strokes of the X server, which go through the shortcuts of the window."""
    def __init__(self):
        self.x, self.test = ctypes.CDLL("libX11.so.6"), ctypes.CDLL("libXtst.so.6")
        self.x.XOpenDisplay.restype = ctypes.c_void_p
        self.x.XStringToKeysym.restype = ctypes.c_ulong
        self.display = ctypes.c_void_p(self.x.XOpenDisplay(None))

    def press(self, *names):
        self.x.XSetInputFocus(self.display, ctypes.c_ulong(int(window.winId())), 1, 0)
        codes = [self.x.XKeysymToKeycode(self.display, ctypes.c_ulong(self.x.XStringToKeysym(n.encode()))) for n in names]
        for code, down in [(c, 1) for c in codes] + [(c, 0) for c in reversed(codes)]:
            self.test.XTestFakeKeyEvent(self.display, code, down, 0)
        self.x.XSync(self.display, 0)
        for _ in range(10):
            settle()
            time.sleep(.01)


class Canvas(unittest.TestCase):
    held = qt.NoModifier

    @classmethod
    def setUpClass(cls):
        window.resize(1500, 950)
        window.show()
        settle()

    def fresh(self, shapes=(), zoom=(-3, -2, 3, 2), name="TEST"):
        """A new layout with these nets: (net, layer, box in nm)."""
        cv = window.create_layout("sg13g2", 1)
        self.addCleanup(window.close_current_view)
        cv.technology = "sg13g2"
        self.top = cv.layout().create_cell(name)
        cv.cell = self.top
        for net, layer, box in shapes:
            editor.put(self.top, net, {layer: R(B(*box))})
        self.use(panel.add_editor(window.current_view(), self.top), zoom)

    def use(self, ed, zoom):
        self.ed, self.view, self.top = ed, ed.view, ed.top
        self.addCleanup(self.view.cancel)
        self.view.add_missing_layers()
        self.view.zoom_box(pya.DBox(*zoom))
        for key, value in (("edit-grid", "0.005"), ("edit-snap-to-objects", "false"), ("combine-mode", "add"),
                           ("edit-path-ext-type", "flush"), ("edit-connect-angle-mode", "ortho"),
                           ("edit-move-angle-mode", "any")):
            self.view.set_config(key, value)
        settle()
        self.canvas = next(w for w in app.allWidgets() if w.isVisible() and w.objectName == "canvas")
        self.canvas.setFocus()
        settle()

    def layer(self, name):
        pair = editor.LAYERS[name]
        it = self.view.begin_layers()
        while not it.at_end():
            node = it.current()
            if (node.source_layer, node.source_datatype) == pair:
                self.view.current_layer = it
                settle()
                return
            it.next()
        node = pya.LayerPropertiesNode()
        node.source = "%d/%d@1" % pair
        self.view.insert_layer(self.view.end_layers(), node)
        self.layer(name)

    def width(self, um):
        pya.Dispatcher.instance().set_config("edit-path-width", str(um))
        settle()

    def shapes(self, layer):
        index = self.top.layout().find_layer(*editor.LAYERS[layer])
        return [] if index is None else list(self.top.shapes(index).each())

    def region(self, layer):
        index = self.top.layout().find_layer(*editor.LAYERS[layer])
        return R() if index is None else R(self.top.begin_shapes_rec(index)).merged()

    def mode(self, name):
        self.view.switch_mode(name)
        settle()

    def mouse(self, x, y, click=True, double=False):
        pixel = self.view.viewport_trans() * pya.DPoint(x, y)
        scale = self.view.viewport_width() / self.canvas.width
        pos = pya.QPointF(round(pixel.x / scale), self.canvas.height - 1 - round(pixel.y / scale))
        ev, left = pya.QEvent, qt.LeftButton
        events = [(ev.MouseMove, qt.NoButton, qt.NoButton)]
        if click or double:
            events += [(ev.MouseButtonPress, left, left), (ev.MouseButtonRelease, left, qt.NoButton)]
        if double:
            events += [(ev.MouseButtonDblClick, left, left), (ev.MouseButtonRelease, left, qt.NoButton)]
        for kind, button, down in events:
            app.sendEvent(self.canvas, pya.QMouseEvent(kind, pos, button, down, self.held))
            settle()

    def key(self, key, mods=qt.NoModifier):
        for kind in (pya.QEvent.KeyPress, pya.QEvent.KeyRelease):
            app.sendEvent(self.canvas, pya.QKeyEvent(kind, int(key), mods))
            settle()

    def ctrl(self, down):
        self.held = qt.ControlModifier if down else qt.NoModifier
        kind = pya.QEvent.KeyPress if down else pya.QEvent.KeyRelease
        app.sendEvent(self.canvas, pya.QKeyEvent(kind, int(qt.Key_Control), self.held))
        settle()

    def rest(self):
        """What the timer of the window does after an edit."""
        settle()
        time.sleep(.15)
        settle()
        panel.tick()
        settle()

    def rules(self):
        self.rest()
        return sorted({i.rule for i in self.ed.issues})

    def picture(self, name):
        settle()
        window.grab().save(str(OUT / f"{name}.png"))


class Drawing(Canvas):
    def pads(self):
        self.fresh([("A", "M1", (-2000, -500, -1000, 500)), ("B", "M1", (1000, -500, 2000, 500))])
        self.layer("M1")

    def test_box_stops_at_the_minimum_space(self):
        self.pads()
        self.mode("box")
        self.mouse(-1.5, -.1)
        self.mouse(.85, .1, click=False)  # 0.15 µm from B. M1.b asks for 0.18.
        self.picture("espacio")
        self.mouse(.85, .1)
        drawn = [s.bbox() for s in self.shapes("M1") if not editor.tag(s, editor.NET)]
        self.assertEqual([b.right for b in drawn], [820], panel.status.text)
        self.assertEqual(self.region("M1").space_check(180).count(), 0)

    def test_click_without_snap_is_refused(self):
        self.pads()
        self.mode("box")
        self.mouse(-1.5, -.1)
        before = len(self.shapes("M1"))
        self.ctrl(True)
        self.mouse(.85, .1)
        said = panel.status.text  # With the release of Ctrl, the box snaps again.
        self.ctrl(False)
        self.assertEqual(len(self.shapes("M1")), before)
        self.assertIn("M1.b", said)
        self.view.cancel()
        self.mouse(-1.5, -.1)
        self.ctrl(True)
        self.mouse(1.2, .1)
        self.ctrl(False)
        self.assertEqual(len(self.shapes("M1")), before, "A short is refused")

    def test_path_stops_before_a_wall(self):
        self.fresh([("A", "M2", (-2500, 1000, 2500, 1500))])
        self.layer("M2")
        self.mode("path")
        self.width(.2)
        self.mouse(0, -1)
        self.mouse(0, .9, double=True)  # 0.10 µm from A. M2.b asks for 0.21.
        drawn = [s for s in self.shapes("M2") if not editor.tag(s, editor.NET)]
        self.assertEqual([d.bbox().top for d in drawn], [790], panel.status.text)

    def test_path_with_45_degrees(self):
        self.fresh([("A", "M1", (-200, -200, 200, 200))])
        self.layer("M1")
        self.mode("path")
        self.width(.21)  # M1.g asks for 0.20 µm in a long part with 45°. On the grid, 0.20 would become 0.198.
        self.view.set_config("edit-connect-angle-mode", "diagonal")
        settle()
        self.mouse(-1.5, 1.5)
        self.mouse(-.6, 1.5)
        self.mouse(1.5, -.6)
        self.mouse(2.4, -.6, double=True)
        drawn = R([s.polygon for s in self.shapes("M1") if not editor.tag(s, editor.NET)])
        self.assertEqual(drawn.count(), 1, panel.status.text)
        self.picture("45")
        slants = [e for e in drawn.edges().each() if e.dx() and e.dy()]
        self.assertTrue(slants)
        self.assertTrue(all(abs(e.dx()) == abs(e.dy()) for e in slants), slants)
        self.assertTrue(all(v % 5 == 0 for e in drawn.edges().each() for v in (e.x1, e.y1)))
        self.assertEqual([r for r in self.rules() if r != "OPEN"], [])
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(official(self.top, folder), {})

    def test_via_and_layer_change(self):
        """V while a path is drawn goes one metal up, Shift+V goes down."""
        used = keys.shortcuts()
        self.assertEqual((used["V"], used["Shift+V"]), (["@secrets.via_up"], ["@secrets.via_down"]))
        board = Keyboard()
        self.fresh([("A", "M1", (-2500, -200, -2000, 200))], zoom=(-4, -3, 4, 3))
        self.layer("M1")
        self.layer("M2")
        self.layer("M1")
        self.mode("path")
        self.width(.2)
        self.mouse(-2.2, 0)
        self.mouse(-1, 0, click=False)
        board.press("v")
        self.mouse(-1, 0)
        self.assertEqual(hooks.layer, "M2", panel.status.text)
        self.mouse(-1, 1.5)
        self.mouse(1, 1.5, click=False)
        board.press("Shift_L", "v")
        self.mouse(1, 1.5)
        self.assertEqual(hooks.layer, "M1", panel.status.text)
        self.mouse(1, 0, double=True)
        self.assertEqual(self.region("V1").count(), 2)
        self.assertEqual(self.rules(), [])
        self.assertEqual(self.ed.base.probe("M1", P(1000, 200)), {"A"})
        self.picture("via")
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(official(self.top, folder), {})

    def test_the_keys_of_the_tools(self):
        """The shortcuts of the project, by real key strokes."""
        self.pads()  # Without any layer, KLayout opens a message instead.
        board = Keyboard()
        found = {}
        for key, item in (("p", "path"), ("b", "box"), ("s", "partial"), ("g", "polygon"), ("m", "Move")):
            window.menu().action("edit_menu.mode_menu.select").trigger()
            settle()
            board.press(key)
            found[item] = window.menu().action("edit_menu.mode_menu." + item).checked
        self.assertTrue(all(found.values()), found)

    def test_the_longest_channel(self):
        """The rule of the project for every MOS, which no official deck checks."""
        self.fresh()
        shapes = lambda name: self.top.shapes(self.top.layout().layer(*editor.LAYERS[name]))
        self.view.transaction("MOS")
        for y, length in ((0, 10000), (5000, 10005)):
            shapes("Activ").insert(B(0, y, length + 1000, y + 1000))
            shapes("GatPoly").insert(B(500, y - 300, 500 + length, y + 1300))
        self.view.commit()
        self.rest()
        found = [i for i in self.ed.issues if i.rule == "L.max"]
        self.assertEqual([i.box.bottom for i in found], [5000], [str(i) for i in self.ed.issues][:3])

    def test_move_and_delete_are_never_blocked(self):
        self.fresh([("A", "M1", (-2000, -500, -1000, 500)), ("B", "M1", (1000, -500, 2000, 500)),
                    ("C", "M1", (-300, -500, 300, 500))])
        shape = next(s for s in self.shapes("M1") if editor.tag(s, editor.NET) == "C")
        self.view.object_selection = [pya.ObjectInstPath(self._iterator(shape), 0)]
        settle()
        self.mode("move")
        self.ctrl(True)
        self.mouse(0, 0)
        self.mouse(.6, 0)
        self.ctrl(False)
        self.assertEqual(self.region("M1").count(), 3)
        self.assertIn("M1.b", self.rules(), panel.status.text)
        self.picture("marca")
        window.cm_undo()
        self.assertEqual(self.rules(), [])
        window.cm_redo()
        self.assertIn("M1.b", self.rules())
        self.mode("select")
        self.mouse(.6, 0)
        window.call_menu("cm_delete")
        self.assertEqual(self.region("M1").count(), 2)
        self.assertEqual(self.rules(), [])

    def _iterator(self, shape):
        index = self.top.layout().find_layer(*editor.LAYERS["M1"])
        it = self.top.begin_shapes_rec(index)
        while not it.at_end():
            if it.shape() == shape:
                return it
            it.next()
        raise LookupError(shape)


class FromSchematic(Canvas):
    def open(self, path):
        ed = panel.generate(path)
        self.addCleanup(window.close_current_view)
        self.addCleanup(panel.placement.pickup.stop)
        box = ed.top.bbox().to_dtype(ed.dbu)
        self.use(ed, (box.left - 2, box.bottom - 2, box.right + 14, box.top + 8))
        self.rest()

    def unit(self, name):
        ids = {label: uid for uid, _, label in schematic._devices(self.ed.project)}
        return schematic._instances(self.ed.top, self.ed.project)[ids[name]]

    def pick(self, *names):
        place = panel.placement
        panel.buttons["Place"].click() if hasattr(panel.buttons["Place"], "click") else place.open()
        settle()
        for name in names:
            row = next(i for i, r in enumerate(place.rows) if r[1] == name)
            place.units.item(row).setSelected(True)
        place.together.checked = False
        place.pick.click()
        settle()
        self.assertTrue(place.pickup.active, panel.status.text)

    def drop(self, name, left, bottom, snap=False):
        """Bring the lower left corner of the held unit here and click."""
        box = self.unit(name).bbox().to_dtype(self.ed.dbu)
        p = panel.tracking.pointer
        x, y = min(max(p.x, box.left), box.right), min(max(p.y, box.bottom), box.top)
        if not snap:
            self.ctrl(True)
        self.mouse(x + left - box.left, y + bottom - box.bottom)
        self.ctrl(False)

    def test_open_from_the_menu(self):
        """Open .sch… by its dialog. Cancel changes nothing."""
        views, before = window.views(), panel.status.text
        no = Dialog(ok=False)
        panel.buttons["Open .sch"].action.trigger()
        settle()
        self.assertEqual((window.views(), bool(no.seen)), (views, True), panel.status.text)
        self.assertEqual(panel.status.text, before)
        yes = Dialog(REPO / "design/blocks/schmitt/schematic/schmitt.sch")
        panel.buttons["Open .sch"].action.trigger()
        settle()
        self.addCleanup(window.close_current_view)
        self.assertEqual((window.views(), bool(yes.seen)), (views + 1, True), panel.status.text)
        self.assertEqual(panel.require().project["cell"], "schmitt")
        # Export has the same kind of dialog.
        file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "schmitt.gds"
        before = panel.status.text
        no = Dialog(ok=False)
        panel.buttons["Export"].action.trigger()
        settle()
        self.assertEqual((no.seen, panel.status.text), ("Export layout", before))
        yes = Dialog(file)
        panel.buttons["Export"].action.trigger()
        settle()
        self.assertEqual(yes.seen, "Export layout")
        self.assertTrue(file.is_file() and Path(str(file) + ".penguin.json").is_file(), panel.status.text)

    def test_a_resistor_in_pieces(self):
        """tramos=10 gives ten short resistors in series instead of a long bar."""
        self.open(por(self, R1=10, R2=11, R4=27))
        spec = {label: d for _, d, label in schematic._devices(self.ed.project)}
        chain = [spec[f"R1[{i}]"] for i in range(1, 11)]
        self.assertEqual({d["l"] for d in chain}, {32})
        self.assertEqual((chain[0]["pins"]["P"], chain[-1]["pins"]["M"]), ("VDD", "VD"))
        self.assertTrue(all(a["pins"]["M"] == b["pins"]["P"] for a, b in zip(chain, chain[1:])))
        self.assertEqual(self.unit("R1[1]").bbox().height(), 33220)
        rows = [r for r in self.ed.project["spice"].splitlines() if "R1[" in r]
        self.assertEqual(len(rows), 10, rows)
        print(rows[0], end=" ")
        self.view.zoom_fit()
        self.picture("tramos")
        for wrong, text in (("0", "number of pieces"), ("7", "off the grid"), ("dos", "number of pieces")):
            with self.assertRaisesRegex(ValueError, text):
                schematic.read(por(self, R1=wrong))

    def test_pick_up_the_devices_of_a_block(self):
        self.open(REPO / "design/blocks/schmitt/schematic/schmitt.sch")
        self.assertEqual(len(self.ed.project["devices"]), 6)
        self.assertTrue(panel.flights, "flight lines")
        base = self.ed.top.bbox().right * .001 + 1
        self.mouse(base, 0, click=False)
        self.pick("M4", "M5")
        self.drop("M4", base + 1, 1)
        self.drop("M5", base + 4, 1)
        self.assertFalse(panel.placement.pickup.active)
        self.assertFalse(staging.staged(self.unit("M4")) or staging.staged(self.unit("M5")))
        self.rest()
        self.picture("colocar")

    def test_shared_diffusion(self):
        """P_MID joins the drain of M4 with the source of M5. Both contacts then lie on each other."""
        self.open(REPO / "design/blocks/schmitt/schematic/schmitt.sch")
        base = self.ed.top.bbox().right * .001 + 1
        self.mouse(base, 0, click=False)
        self.pick("M4", "M5")
        self.drop("M4", base + 1, 1)
        still = self.unit("M4").bbox()
        self.view.zoom_box(still.to_dtype(.001).enlarged(3))
        settle()
        # The pitch of two MOS with L = 0.13 µm that share a contact row is 0.51 µm. Click a little beside it.
        self.drop("M5", still.left * .001 + .54, still.bottom * .001 + .02, snap=True)
        self.rest()
        self.picture("difusion")
        self.assertEqual((self.unit("M5").bbox().left - still.left, self.unit("M5").bbox().bottom - still.bottom), (510, 0),
                         panel.status.text)
        self.assertEqual([r for r in self.rules() if r not in ("OPEN", "M1.d")], [])
        self.assertEqual(R(self.top.begin_shapes_rec(self.top.layout().layer(*editor.LAYERS["Activ"])))
                         .merged().interacting(R(self.unit("M5").bbox())).count(), 1)


    def copy(self):
        """A schematic that the test may change."""
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "schmitt.sch"
        shutil.copyfile(REPO / "design/blocks/schmitt/schematic/schmitt.sch", path)
        return path

    def test_update_after_a_change_in_the_schematic(self):
        """M4 gets twice the width in two fingers. It stays where it is, and one Undo brings the old one back."""
        path = self.copy()
        self.open(path)
        unit, others = self.unit("M4"), {n: str(self.unit(n).trans) for n in ("M5", "M6", "M7", "M8", "M9")}
        place, width = str(unit.trans), unit.bbox().width()
        text = path.read_text()
        old = "{name=M4\nl=0.13u\nw=1.04u\nng=1"
        self.assertEqual(text.count(old), 1)
        path.write_text(text.replace(old, "{name=M4\nl=0.13u\nw=2.08u\nng=2"))
        panel.buttons["Update"].action.trigger()
        settle()
        eco = panel.eco
        self.addCleanup(eco.dialog.hide)
        self.assertEqual([(c.name, c.kind) for c in eco.changes], [("M4", "parameters")], [str(c) for c in eco.changes])
        eco.all.click()
        eco.button.click()
        self.rest()
        self.assertEqual(eco.hint.text, "Review the selection before applying changes.")
        m4 = next(d for d in self.ed.project["devices"] if d["name"] == "M4")
        self.assertEqual((round(m4["w"], 3), m4["nf"]), (2.08, 2))
        self.assertEqual(str(self.unit("M4").trans), place)
        self.assertGreater(self.unit("M4").bbox().width(), width)
        self.assertEqual({n: str(self.unit(n).trans) for n in others}, others)
        window.menu().action("edit_menu.undo").trigger()
        self.rest()
        self.assertEqual(self.unit("M4").bbox().width(), width)

    def test_save_and_open_again(self):
        """The link with the schematic comes back with the file, without Attach."""
        self.open(self.copy())
        base = self.ed.top.bbox().right * .001 + 1
        self.mouse(base, 0, click=False)
        self.pick("M4")
        self.drop("M4", base + 1, 1)
        self.rest()
        place = str(self.unit("M4").trans)
        file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "schmitt.gds"
        panel.save(file)
        window.load_layout(str(file), 1)
        self.addCleanup(window.close_current_view)
        settle()
        panel.tick()
        settle()
        self.ed = panel.require()
        self.assertEqual(len((self.ed.project or {"devices": ()})["devices"]), 6, panel.status.text)
        self.top = self.ed.top
        self.assertEqual(str(self.unit("M4").trans), place)

    def test_a_finished_block_is_one_cell(self):
        """comp_inf takes the closed schmitt. The cell comes back with the file, and follows a new layout of schmitt."""
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        copy, (symbol, closed) = folder / "schmitt.gds", blocks_sg13g2.FILES["SCHMITT"]
        shutil.copyfile(closed, copy)
        self.enterContext(unittest.mock.patch.dict(blocks_sg13g2.FILES, SCHMITT=(symbol, copy)))
        self.addCleanup(blocks_sg13g2._loaded.pop, "SCHMITT", None)
        blocks_sg13g2._loaded.pop("SCHMITT", None)
        self.open(REPO / "design/blocks/comparator/schematic/comp_inf.sch")
        self.assertEqual((self.ed.project["blocks"], len(self.ed.project["devices"])), ([], 8))
        self.assertIn(".subckt schmitt IN OUT VDD VSS", verify.reference_netlist(self.ed.project))
        base = self.ed.top.bbox().right * .001 + 1
        self.mouse(base, 0, click=False)
        self.pick("x1")
        self.drop("x1", base + 1, 1)
        self.rest()
        self.assertEqual(sorted(set(self.rules())), ["OPEN"], [str(i) for i in self.ed.issues][:3])
        place, box = str(self.unit("x1").trans), self.unit("x1").bbox()
        self.picture("bloque")
        panel.save(folder / "comp_inf.gds")

        def again():
            window.load_layout(str(folder / "comp_inf.gds"), 1)
            self.addCleanup(window.close_current_view)
            settle()
            panel.tick()
            settle()
            self.ed = panel.require()
            self.top = self.ed.top
            self.assertEqual(len((self.ed.project or {"devices": ()})["devices"]), 8, panel.status.text)
            self.assertEqual(str(self.unit("x1").trans), place)
            self.rest()

        again()
        self.assertEqual(self.unit("x1").bbox(), box)
        # Another layout of schmitt, larger by a piece of M5.
        layout = pya.Layout()
        layout.read(str(copy))
        cell = layout.cell("schmitt")
        cell.shapes(layout.layer(*editor.LAYERS["M5"])).insert(B(cell.bbox().left - 2000, 0, cell.bbox().left - 1000, 1000))
        layout.write(str(copy))
        panel.buttons["Update"].action.trigger()
        settle()
        self.addCleanup(panel.eco.dialog.hide)
        self.rest()
        print("eco:", panel.eco.changes, panel.eco.hint.text, "|", panel.status.text, end=" ")
        self.assertEqual(self.unit("x1").bbox().width(), box.width() + 2000)
        self.assertEqual(sorted(set(self.rules())), ["OPEN"], [str(i) for i in self.ed.issues][:3])
        again()
        self.assertEqual(self.unit("x1").bbox().width(), box.width() + 2000)
        self.assertEqual(sorted(set(self.rules())), ["OPEN"], [str(i) for i in self.ed.issues][:3])

    def test_net_in_xschem_and_back(self):
        """Xschem opens beside the layout. A net picked in the layout is highlighted there, and the other way round."""
        self.open(self.copy())
        panel.launch()
        bridge = self.ed.bridge
        self.addCleanup(lambda: bridge._child.poll() is None and bridge._child.terminate())
        wait(lambda: (bridge._dir / "modified").exists(), 25)
        self.assertFalse(bridge.modified or bridge.disconnected)
        bridge.highlight("P_MID")
        wait(lambda: not (bridge._dir / "to-xschem").exists(), 10)
        # What a click on a wire in Xschem sends.
        (bridge._dir / "to-klayout").write_text("NN_MID")
        self.assertEqual(bridge.poll(), "N_MID")


class Existing(Canvas):
    """Layouts that were not started from Penguin."""
    def load(self, path, cell):
        copy = Path(self.enterContext(tempfile.TemporaryDirectory())) / Path(path).name
        shutil.copyfile(REPO / path, copy)
        window.load_layout(str(copy), 1)
        self.addCleanup(window.close_current_view)
        view = window.current_view()
        cv = view.active_cellview()
        cv.cell = cv.layout().cell(cell)
        settle()
        panel.tick()
        settle()
        ed = panel.require()
        box = ed.top.bbox().to_dtype(ed.dbu)
        self.use(ed, (box.left - 1, box.bottom - 1, box.right + 1, box.top + 1))
        self.view.max_hier()
        return copy

    def test_closed_block_is_clean_and_stays_the_same(self):
        path = self.load("design/blocks/schmitt/layout/schmitt.gds", "schmitt")
        self.assertEqual(editor.current(self.top).name, "sg13g2")
        self.assertEqual([r for r in self.rules() if r != "OPEN"], [], panel.status.text)
        before = path.read_bytes()
        self.picture("existente")
        self.assertEqual(path.read_bytes(), before)

    def unit_box(self, name):
        uid = next(uid for uid, _, label in schematic._devices(self.ed.project) if label == name)
        return schematic._instances(self.top, self.ed.project)[uid].bbox().to_dtype(self.ed.dbu)

    def test_a_row_of_resistors_has_no_polarity(self):
        """The pieces of R1 are wired by Path at alternate sides, once from the top and once from the bottom."""
        sheet = por(self, R1=10, R2=11, R4=27)
        for first in (0, 1):
            self.load(kit(self), "wd_por")
            link.link(panel, sheet)
            settle()
            self.ed = panel.require()
            self.rest()
            boxes = [self.unit_box(f"R1[{i}]") for i in range(1, 11)]
            low, high = boxes[0].bottom + .4, boxes[0].top - .4
            self.view.zoom_box(pya.DBox(boxes[0].left - 6, low - 3, boxes[-1].right + 6, high + 3))
            settle()
            self.layer("M1")
            self.mode("path")
            self.width(.3)
            for i, (a, b) in enumerate(zip(boxes, boxes[1:])):
                y = (low, high)[(i + first) % 2]
                self.mouse(a.center().x, y)
                self.mouse(b.center().x, y, double=True)
            self.view.cancel()
            self.view.switch_mode("select")
            self.rest()
            self.assertEqual(set(self.rules()) - {"M1.d", "OPEN"}, set(), [str(i)[:300] for i in self.ed.issues][:3])
            self.assertEqual({net for net, _, _ in panel.flights if net.startswith("R1_")}, set(), panel.status.text)
            ends = [self.ed.base.probe("M1", P(*(round(v * 1000) for v in (box.center().x, y))))
                    for box, y in ((boxes[0], (high, low)[first]), (boxes[-1], (low, high)[(9 + first) % 2]))]
            self.assertEqual(ends, [{"VDD"}, {"VD"}])
            self.picture(f"cableado{first}")

    def test_link_the_floorplan_of_wd_por(self):
        """The real layout, while its devices keep their names."""
        ly = pya.Layout()
        ly.read(str(REPO / "design/blocks/por/layout/wd_por.gds"))
        names = [str(i.property(1)) for i in ly.cell("wd_por").each_inst()]
        pieces = {name: sum(bool(re.fullmatch(name + r"\.\d+", n)) for n in names) for name in ("R1", "R2", "R3", "R4")}
        self.load("design/blocks/por/layout/wd_por.gds", "wd_por")
        link.link(panel, por(self, **{name: n for name, n in pieces.items() if n > 1}))
        settle()
        self.ed = panel.require()
        self.assertEqual([i for i in self.top.each_inst() if staging.staged(i)], [], panel.status.text)
        self.rest()
        print(pieces, panel.status.text, self.rules(), end=" ")
        self.view.zoom_box(pya.DBox(-2, -2, 69, 67))
        self.picture("wd_por")

    def test_link_the_kit_of_a_block(self):
        """The devices that a script has placed get their schematic by the names in property 1, where they are."""
        sheet = por(self, R1=10, R2=11, R4=27)
        path = self.load(kit(self), "wd_por")
        places = sorted((str(i.property(1)), str(i.trans)) for i in self.top.each_inst())
        with self.assertRaisesRegex(ValueError, "tramos=10 to R1, tramos=11 to R2, tramos=27 to R4"):
            link.link(panel, por(self))
        self.assertIsNone(panel.require().project)
        no = Dialog(ok=False)
        panel.buttons["Link"].action.trigger()
        settle()
        self.assertEqual((no.seen, panel.require().project), ("Schematic of this layout", None), panel.status.text)
        self.assertNotIn("rror", panel.status.text)
        self.assertEqual(places, sorted((str(i.property(1)), str(i.trans)) for i in self.top.each_inst()))
        yes = Dialog(sheet)
        panel.buttons["Link"].action.trigger()
        settle()
        self.assertEqual(yes.seen, "Schematic of this layout")
        self.ed = panel.require()
        self.assertIn("55 devices linked. ", panel.status.text)
        self.assertEqual(places, sorted((str(i.property(1)), str(i.trans)) for i in self.top.each_inst() if i.property(1)))
        self.assertEqual([i for i in self.top.each_inst() if staging.staged(i)], [])
        names = {label for _, _, label in schematic._devices(self.ed.project)}
        self.assertTrue({"R1[1]", "R1[10]", "R2[11]", "R4[27]", "R3", "M1", "C1", "x1"} <= names, names)
        self.rest()
        print(sorted(set(self.rules())), end=" ")
        # Neighbours in a row are joined at the same side, whatever the schematic calls P and M.
        longest = {name: max(edge.length() * self.ed.dbu for net, edge, _ in panel.flights if net.startswith(name + "_"))
                   for name in ("R1", "R2", "R4")}
        self.assertLess(max(longest.values()), 2, longest)
        self.view.zoom_fit()
        self.picture("vinculado")
        box = self.unit_box("R1[5]")
        self.view.zoom_box(pya.DBox(box.left - 8, box.bottom - 3, box.right + 9, box.top + 3))
        self.picture("serpentina")
        with self.assertRaisesRegex(ValueError, "already linked"):
            link.link(panel, sheet)
        # R1 gets one piece more and R2 longer ones. All that was there stays.
        text = sheet.read_text(encoding="utf-8")
        for old, new in (("tramos=10\nw=0.5e-6\nl=320e-6", "tramos=11\nw=0.5e-6\nl=352e-6"), ("l=385e-6", "l=396e-6")):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        sheet.write_text(text, encoding="utf-8")
        panel.buttons["Update"].action.trigger()
        settle()
        self.addCleanup(panel.eco.dialog.hide)
        panel.eco.all.click()
        panel.eco.button.click()
        self.rest()
        self.assertEqual(places, sorted((str(i.property(1)), str(i.trans)) for i in self.top.each_inst() if i.property(1)))
        units = schematic._instances(self.top, self.ed.project)
        self.assertEqual([label for uid, _, label in schematic._devices(self.ed.project) if staging.staged(units[uid])], ["R1[11]"])
        height = {label: units[uid].bbox().height() for uid, _, label in schematic._devices(self.ed.project)}
        self.assertEqual((height["R2[1]"], height["R1[1]"]), (37220, 33220))
        options = pya.SaveLayoutOptions()
        options.set_format_from_filename(str(path))
        self.view.save_as(self.view.active_cellview().index(), str(path), options)
        self.rest()
        wait(lambda: panel.tick() or Path(str(path) + ".penguin.json").is_file(), 5)
        schematic.load(Path(str(path) + ".penguin.json"), self.top)

    def test_the_largest_blocks_stay_fluid(self):
        """The time from an edit to its red marks."""
        for path, cell in (("oscillator/layout/wd_oscillater.gds", "wd_oscillater"), ("clkmon/layout/wd_clkmon.gds", "wd_clkmon"),
                           ("counter_bit/layout/counter17.gds", "counter17")):
            with self.subTest(cell=cell):
                self.load("design/blocks/" + path, cell)
                self.rest()
                box = self.top.bbox()
                times = []
                for i in range(3):
                    start = time.monotonic()
                    self.view.transaction("Add")
                    # 0.10 µm apart, beside the block. M1.b asks for 0.18.
                    for n in range(2):
                        self.top.shapes(self.top.layout().layer(*editor.LAYERS["M1"])).insert(
                            B(0, 0, 500, 500).moved(box.right + 1000, box.bottom + 2000 * i + 600 * n))
                    self.view.commit()
                    wait(lambda: panel.tick() or len([v for v in self.ed.issues if v.rule == "M1.b"]) > i, 20)
                    times.append(time.monotonic() - start)
                print(f"{cell}: {max(times):.2f} s", end=" · ")
                self.assertLess(min(times), 3)

    def test_the_next_file_in_the_same_panel_is_checked_too(self):
        """File > Open replaces the layout of the current tab."""
        self.load("design/blocks/schmitt/layout/schmitt.gds", "schmitt")
        copy = Path(self.enterContext(tempfile.TemporaryDirectory())) / "one_bit.gds"
        shutil.copyfile(REPO / "design/blocks/counter_bit/layout/one_bit.gds", copy)
        for path in (copy, copy):  # And the same file once more, after a change on the disk.
            window.load_layout(str(path), 0)
            settle()
            panel.tick()
            settle()
            ed = panel.require()
            self.assertEqual(ed.top.name, "one_bit")
            self.assertFalse(ed.top._destroyed())
            self.assertEqual(ed.issues, [])

    def test_labels_inside_of_a_cell_are_no_shorts(self):
        for block, path in (("counter17", "counter_bit"), ("wd_reset_sync", "por"), ("comp_inf", "comparator")):
            self.load(f"design/blocks/{path}/layout/{block}.gds", block)
            self.rest()
            self.assertEqual([str(i) for i in self.ed.issues], [], block)

    def test_wire_between_two_placed_devices_without_a_schematic(self):
        """Two PCells of the library that nobody has named, as Instance places them."""
        self.fresh(zoom=(-1, -1, 5, 3))
        layout = self.top.layout()
        lib = schematic._library()
        index = layout.add_pcell_variant(lib, lib.layout().pcell_id("nmos"), {"w": "1u", "l": "0.13u"})
        for x in (0, 3000):
            self.top.insert(pya.CellInstArray(index, pya.Trans(x, 0)))
        self.view.max_hier()
        self.rest()
        self.layer("M1")
        self.mode("path")
        self.width(.16)
        self.mouse(.66, .5)
        self.mouse(3.15, .5, double=True)
        self.assertEqual(len(self.shapes("M1")), 1, panel.status.text)


class Official(Canvas):
    """DRC and LVS of the toolbar, on blocks from the schematic with the routing of the closed layout."""
    def setUp(self):
        super().setUp()
        self.reports = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def rebuild(self, sch, gds, order=None, finished=None):
        """``order`` tells devices of the same size apart: the place, among those left, that each one takes.
        ``finished`` gives {name: transformation} of the finished blocks."""
        project = schematic.read(REPO / sch)
        source = pya.Layout()
        source.read(str(REPO / gds))
        closed = source.cell(project["cell"])

        def prepare(top, project):
            layout, units = top.layout(), schematic._instances(top, project)
            known = {name for name, _ in blocks_sg13g2.CELLS.values()}
            kinds, rest = {}, []
            for inst in closed.each_inst():
                name = inst.cell.name.partition("$")[0]
                if name in known:
                    self.assertIsNotNone(finished)
                elif name in ("nmos", "pmos") or name.startswith("sg13g2_") and "_fill_" not in name:
                    box = inst.cell.bbox()
                    kinds.setdefault((name, box.width(), box.height()), []).append(inst.trans)
                else:
                    rest.append(inst)
            for uid, _, label in schematic._devices(project):
                unit = units[uid]
                if label in (finished or {}):
                    unit.trans = finished[label]
                    unit.delete_property(staging.STAGE)
                    continue
                name = unit.cell.basic_name().partition("$")[0] if "sg13g2_" in unit.cell.basic_name() else (
                    "nmos" if "NMOS" in next(d["model"] for d in project["devices"] if d["name"] == label) else "pmos")
                places = kinds[name, unit.cell.bbox().width(), unit.cell.bbox().height()]
                unit.trans = places.pop((order or {}).get(label, 0))
                unit.delete_property(staging.STAGE)
            labels = {}
            for index in source.layer_indexes():
                pair = source.get_info(index)
                for shape in closed.shapes(index).each():
                    if shape.is_text():
                        if pair.layer == 8:
                            labels[shape.text_string] = shape.text.trans.disp
                    else:
                        top.shapes(layout.layer(pair)).insert(shape.polygon)
                for inst in rest:
                    for shape in R(inst.cell.begin_shapes_rec(index)).each():
                        for t in inst.cell_inst.each_trans():
                            top.shapes(layout.layer(pair)).insert(shape.transformed(t))
            for uid, d, _ in schematic._devices(project):  # Pins above M1: take the wire at a device.
                for pin, (layer, point) in schematic.process.plain_points(d, layout.dbu).items():
                    if layer == "M1" and pin in d["pins"]:
                        labels.setdefault(d["pins"][pin], (units[uid].trans * point) - pya.Point())
            ids = {schematic._uid(p["name"], "port"): p["net"] for p in project["ports"]}
            for index in layout.layer_indexes():
                for shape in list(top.shapes(index).each()):
                    net = ids.get(shape.property(schematic._ID))
                    if net and shape.is_text():
                        shape.text = pya.Text(net, pya.Trans(labels[net]))
                    elif net:
                        at = pya.Point() + labels[net]
                        shape.box = B(at.x - 80, at.y - 80, at.x + 80, at.y + 80)

        ed = panel.open_project(project, prepare)
        self.addCleanup(window.close_current_view)
        box = ed.top.bbox().to_dtype(ed.dbu).enlarged(1)
        self.use(ed, (box.left, box.bottom, box.right, box.top))
        self.rest()

    def run_check(self, name, seconds=80):
        panel.verify_folders[self.ed] = self.reports
        panel.buttons[name].action.trigger()
        settle()
        self.assertIsNotNone(panel.job, panel.status.text)
        self.finish(seconds)
        return panel.report

    def finish(self, seconds=80):
        wait(lambda: panel.tick() or panel.job is None, seconds)

    def judge(self, name):
        self.assertEqual(self.rules(), [], [str(i) for i in self.ed.issues][:3])
        report = self.run_check("LVS")
        self.picture(name + "_lvs")
        self.assertTrue(report and report["lvs_match"], panel.status.text)
        report = self.run_check("DRC")
        self.picture(name + "_drc")
        self.assertEqual(report["drc_count"], 0, panel.status.text)

    def test_standard_cells(self):
        self.rebuild("design/blocks/counter_bit/schematic/one_bit.sch", "design/blocks/counter_bit/layout/one_bit.gds")
        self.judge("one_bit")

    def test_finished_blocks(self):
        """The 17 one_bit of counter17 are placed as finished cells, with the wires of the closed layout."""
        places = {}
        source = pya.Layout()
        source.read(str(REPO / "design/blocks/counter_bit/layout/counter17.gds"))
        bits = [i for i in source.cell("counter17").each_inst() if i.cell.name.partition("$")[0] == "one_bit"]
        self.assertEqual(len(bits), 17)
        rows = {y: r for r, y in enumerate(sorted({i.bbox().bottom for i in bits}))}
        middle = source.cell("counter17").bbox().center().x
        for i in bits:
            row, right = rows[i.bbox().bottom], i.bbox().center().x > middle
            number = 2 * row + (right if row % 2 else not right)  # Bit 0 is on the right, and each row turns back.
            places[f"x{number + 1}"] = i.trans
        self.rebuild("design/blocks/counter_bit/schematic/counter17.sch", "design/blocks/counter_bit/layout/counter17.gds",
                     finished=places)
        self.assertEqual(self.ed.project["blocks"], [])
        self.judge("counter17")

    def test_the_rules_are_recorded(self):
        """A result counts only for the rules that ran."""
        found = {p.name for p in verify.runner_files(editor.PROCESS)}
        self.assertLessEqual({"decks.py", "ihp-sg13g2.drc", "sg13g2.lvs", "sg13g2_tech_default.json"}, found)
        self.assertGreater(len(found), 60)

    def test_dummies(self):
        """The LVS of the button accepts dummy resistors and transistors in parts, as the closed blocks have them."""
        run = Path(verify.__file__).resolve().parents[2] / editor.PROCESS.runner
        jobs = []
        for block, folder in (("bias", "bias"), ("comp_sup", "comparator")):
            base = REPO / "design/blocks" / folder
            jobs.append((block, subprocess.Popen(
                ["python3", str(run), "lvs", f"input={base}/layout/{block}.gds", f"top_cell={block}",
                 f"circuit={base}/schematic/{block}_lvs.spice", f"extracted={self.reports}/{block}.cir",
                 f"report={self.reports}/{block}.lvsdb"], env=verify.verifier_env(), stdout=-1, stderr=-2, text=True)))
        for block, job in jobs:
            self.assertIn("Comparison mode: PASS", job.communicate(timeout=90)[0], block)

    def test_series(self):
        """A resistor with tramos matches its pieces in the layout. R1 of bias has 8. Another length is an error."""
        run = Path(verify.__file__).resolve().parents[2] / editor.PROCESS.runner
        base = REPO / "design/blocks/bias"
        for name, count, change in (("pieces", 8, None), ("wrong", 8, ("l=2.9625e-05", "l=2.5e-05"))):
            project = schematic.read(por(self, "design/blocks/bias/schematic/bias.sch", R1=count))
            text = project["spice"]
            if change:
                self.assertIn(change[0], text)
                text = text.replace(*change)
            circuit = self.reports / f"{name}.spice"
            circuit.write_text(text + schematic._hook("library_netlist", project), encoding="utf-8")
            done = subprocess.run(["python3", str(run), "lvs", f"input={base}/layout/bias.gds", "top_cell=bias",
                                   f"circuit={circuit}", f"extracted={self.reports}/{name}.cir",
                                   f"report={self.reports}/{name}.lvsdb"], env=verify.verifier_env(), stdout=-1, stderr=-2, text=True)
            self.assertEqual("Comparison mode: PASS" in done.stdout, not change, done.stdout[-1500:])

    def schmitt(self):
        self.rebuild("design/blocks/schmitt/schematic/schmitt.sch", "design/blocks/schmitt/layout/schmitt.gds",
                     {"M6": 1, "M4": 1})

    def test_transistors(self):
        """DRC and LVS in one run. The saved result can be opened again, but not for a layout that has changed."""
        self.schmitt()
        self.assertEqual(self.rules(), [], [str(i) for i in self.ed.issues][:3])
        panel.run_verify(str(self.reports))
        self.finish()
        self.assertEqual((panel.report["drc_count"], panel.report["lvs_match"]), (0, True), panel.status.text)
        saved = Path(panel.report["directory"]) / "result.json"
        file = self.reports / "schmitt.gds"
        panel.save(file)
        window.load_layout(str(file), 1)
        self.addCleanup(window.close_current_view)
        settle()
        panel.tick()
        self.ed = panel.require()
        self.view, self.top = self.ed.view, self.ed.top
        self.assertIsNone(panel.report)

        def restore():
            panel.restore.start(saved)
            wait(lambda: panel.tick() or panel.restore.worker is None, 60)

        restore()
        self.assertTrue(panel.report and panel.report["lvs_match"], panel.status.text)
        self.view.transaction("Add")
        self.top.shapes(self.top.layout().layer(*editor.LAYERS["M3"])).insert(B(0, 0, 2000, 2000))
        self.view.commit()
        self.rest()
        self.assertIsNone(panel.report)
        with self.assertRaises(ValueError):
            restore()

    def test_after_saving(self):
        """File > Save of KLayout keeps the link with the schematic, and DRC and LVS run in the background."""
        self.schmitt()
        file = self.reports / "schmitt.gds"
        options = pya.SaveLayoutOptions()
        options.set_format_from_filename(str(file))
        self.view.save_as(self.view.active_cellview().index(), str(file), options)
        start = time.monotonic()
        self.rest()
        wait(lambda: panel.tick() or Path(str(file) + ".penguin.json").is_file(), 5)
        wait(lambda: panel.tick() or not panel.on_save.runs, 60)
        print("verified after saving in %.0f s" % (time.monotonic() - start), end=" ")
        self.assertIn("DRC 0 · LVS match", panel.results.text, panel.on_save.notes)

    def test_stop(self):
        """The button that runs stops it, with all processes of the deck."""
        self.schmitt()
        panel.verify_folders[self.ed] = self.reports

        def decks():  # Of this run. Other groups of tests use the decks at the same time.
            lines = subprocess.run(["ps", "-eo", "pgid,args"], capture_output=True, text=True).stdout.splitlines()
            return [a for a in lines if a.split()[0] == str(group) and ("run_drc.py" in a or "/drc/" in a)]

        panel.buttons["DRC"].action.trigger()
        wait(lambda: panel.tick() or panel.job.processes, 10)
        group = panel.job.processes[0].pid
        wait(lambda: panel.tick() or len(decks()) > 3, 30)
        panel.buttons["DRC"].action.trigger()
        self.rest()
        self.assertIsNone(panel.job)
        wait(lambda: not decks(), 5)
        self.assertIsNone(panel.report)

    def test_a_broken_wire_and_a_narrow_space(self):
        """The findings name the net and the rule, at the place of the fault."""
        self.schmitt()
        m1 = self.top.shapes(self.top.layout().layer(*editor.LAYERS["M1"]))
        self.view.transaction("Cut")
        out = next(s for s in m1.each() if s.bbox().contains(pya.Point(2360, 1700)))
        whole = out.bbox()
        out.polygon = pya.Polygon(B(whole.left, whole.bottom, whole.right, 1860))
        m1.insert(B(whole.left, 1960, whole.right, whole.top))  # 0.10 µm. M1.b asks for 0.18.
        self.view.commit()
        settle()
        self.assertEqual(self.rules(), ["M1.b", "OPEN"])
        report = self.run_check("LVS")
        self.assertIs(report["lvs_match"], False)
        rows = list(reports.findings(self.ed, report))
        self.assertTrue(any("OUT" in str(r) for r in rows), [str(r) for r in rows])
        report = self.run_check("DRC")
        rows = list(reports.findings(self.ed, dict(report, lvs_match=None)))
        self.assertIn("M1.b", {r.code for r in rows}, [str(r) for r in rows])  # And the cut uncovers the pin (Pin.e).
        space = next(r for r in rows if r.code == "M1.b")
        self.assertAlmostEqual(space.measure, .1)
        self.assertTrue(space.box.touches(B(whole.left, 1860, whole.right, 1960)), str(space))
        self.picture("hallazgos")


@unittest.skipUnless("PENGUIN_TEST_LINKED" in os.environ, "needs two starts, see correr.sh")
class Session(unittest.TestCase):
    """The first thing that a new KLayout does. Run it alone: another test would have loaded the libraries."""
    def test_open_a_linked_layout_first(self):
        file = os.environ["PENGUIN_TEST_LINKED"]
        if not Path(file).exists():  # The first of two starts makes the file.
            layout = kit(self)
            window.load_layout(str(layout), 1)
            settle()
            link.link(panel, por(self, R1=10, R2=11, R4=27))
            panel.save(file)
            return
        window.load_layout(file, 1)
        settle()
        panel.tick()
        settle()
        self.assertTrue(panel.ed and panel.ed.project, panel.status.text)
        self.assertEqual(len(schematic._instances(panel.ed.top, panel.ed.project)), 55)


class Rings(Canvas):
    """The button Ring. See also the official decks on what it draws."""
    def around(self, kind, *insts, gap=.6):
        self.view.object_selection = [self.path(i) for i in insts]
        self.enterContext(unittest.mock.patch.object(pya.InputDialog, "ask_double_ex", lambda *_: gap))
        before = {i.trans for i in self.top.each_inst() if "ring" in i.cell.name}
        panel.buttons[kind].action.trigger()
        self.rest()
        return next(i for i in self.top.each_inst() if "ring" in i.cell.name and i.trans not in before)

    def path(self, inst):
        path = pya.ObjectInstPath()
        path.cv_index, path.top = self.view.active_cellview().index(), self.top.cell_index()
        path.append_path(pya.InstElement(inst))
        return path

    def device(self, name, x, **parameters):
        layout = self.top.layout()
        cell = layout.create_cell(name, "SG13_dev", parameters)
        return self.top.insert(pya.CellInstArray(cell.cell_index(), pya.Trans(x, 0)))

    def test_rings_are_clean_in_both_decks(self):
        """N well around two PMOS, a P+ ring around that and an NMOS, the same with 3.3 V, and a ring of odd size."""
        self.fresh()
        self.view.transaction("devices")
        pair = [self.device("pmos", x, w="4u", l="1u") for x in (0, 3000)]
        single = self.device("nmos", 9000, w="2u", l="0.13u")
        high, low = self.device("pmosHV", 30000, w="2u", l="0.5u"), self.device("nmosHV", 38000, w="1.3u", l="0.45u")
        self.view.commit()
        well = self.around("N well with N+ ring…", *pair)
        outer = self.around("P+ ring to the substrate…", well, single)
        self.assertTrue(well.bbox().inside(outer.bbox()))
        strong = self.around("N well with N+ ring…", high, gap=.65)
        inner = self.around("P+ ring to the substrate…", low, gap=.65)
        self.around("P+ ring to the substrate…", strong, inner, gap=.65)
        self.assertEqual(self.rules(), [], [str(i)[:300] for i in self.ed.issues][:4])
        self.view.zoom_fit()
        self.picture("anillos")
        found = official(self.top, self.enterContext(tempfile.TemporaryDirectory()))
        self.assertEqual(found, {})
        window.menu().action("edit_menu.undo").trigger()
        settle()
        self.assertEqual(sum("ring" in i.cell.name for i in self.top.each_inst()), 4)

    def test_well_ring_of_a_block_with_a_schematic(self):
        """The N well joins the bodies of the PMOS, and VDD is still open until somebody wires it."""
        ed = panel.generate(REPO / "design/blocks/schmitt/schematic/schmitt.sch")
        self.addCleanup(window.close_current_view)
        self.use(ed, (-10, -10, 30, 20))
        self.rest()
        ids = {label: uid for uid, _, label in schematic._devices(ed.project)}
        units = schematic._instances(self.top, ed.project)
        ring = self.around("N well with N+ ring…", *(units[ids[n]] for n in ("M4", "M5", "M8")))
        self.assertEqual(sorted(set(self.rules()) - {"M1.d"}), ["OPEN"], [str(i)[:300] for i in self.ed.issues][:4])
        self.assertEqual(self.ed.base.probe("M1", ring.trans * P(-150, -150)), {"VDD"})

    def test_the_distance_is_asked(self):
        """The real dialog. Cancel draws nothing and OK uses the 0.6 µm that it shows."""
        self.fresh()
        self.view.object_selection = [self.path(self.device("nmos", 0, w="1u", l="0.13u"))]
        for ok, rings in ((False, 0), (True, 1)):
            answer = Dialog(ok=ok)
            panel.buttons["P+ ring to the substrate…"].action.trigger()
            self.rest()
            self.assertEqual(answer.seen, "Guard ring")
            self.assertEqual(sum("ring" in i.cell.name for i in self.top.each_inst()), rings, panel.status.text)

    def test_nothing_selected(self):
        self.fresh()
        self.view.clear_object_selection()
        panel.buttons["N well with N+ ring…"].action.trigger()
        self.assertIn("Select", panel.status.text)


def main():
    only = globals().get("only", "")
    suite = unittest.TestSuite()
    for case in (Drawing, FromSchematic, Existing, Official, Rings, Session):
        for test in unittest.defaultTestLoader.loadTestsFromTestCase(case):
            if not only or any(word in test.id() for word in only.split(",")):
                suite.addTest(test)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    return 0 if result.wasSuccessful() and result.testsRun else 1


import faulthandler
faulthandler.dump_traceback_later(int(globals().get("limit", 45)), exit=True, file=sys.stdout)
code = 1
try:
    code = main()
except Exception:
    traceback.print_exc(file=sys.stdout)
sys.stdout.flush()
os._exit(code)
