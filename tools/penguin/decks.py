#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the official IHP decks for Penguin, with the policy of scripts/drc/verificar_bloque.sh.

    decks.py drc input=<gds> top_cell=<cell> report=<.lyrdb>
    decks.py lvs input=<gds> top_cell=<cell> circuit=<netlist> extracted=<.cir> report=<.lvsdb>

run_drc.py uses every core for each table. With several threads, the table sg13g2_maximal sometimes crashes or
hangs while the script still ends with code 0. So each table gets one thread, and the log has to show that this
table has ended. The LVS joins the parts of a split transistor and leaves out dummies with all terminals on one net. Exit code 0 means that the reports are complete, not that the layout is clean.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ONE_THREAD = """
import os, multiprocessing, runpy, sys
os.cpu_count = multiprocessing.cpu_count = lambda: 1
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
"""


def run(command, folder):
    """The whole output, which also goes to our own log."""
    result = subprocess.run(command, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    print(result.stdout, flush=True)
    return result.stdout


def only(folder, pattern):
    found = list(Path(folder).glob(pattern))
    if len(found) != 1:
        sys.exit(f"Expected one {pattern}, found {len(found)}")
    return found[0]


def sweep():
    """Penguin stops a run with SIGKILL, which leaves its folder. Remove those whose process is gone."""
    for folder in Path(tempfile.gettempdir()).glob("wd-deck-*-*"):
        owner = folder.name.split("-")[2]
        if owner.isdigit() and not Path("/proc", owner).exists():
            shutil.rmtree(folder, ignore_errors=True)


def one_name(layout, netlist, folder):
    """The layout, with one cell for each circuit of the netlist that comes as X, X$1, ..."""
    names = re.findall(rb"\x06\x06([\w$]+)", Path(layout).read_bytes())  # The STRNAME records of GDS.
    circuits = {n.lower().encode() for n in re.findall(r"(?im)^\.subckt\s+(\S+)", Path(netlist).read_text(encoding="utf-8"))}
    if not any(b"$" in n and n.partition(b"$")[0].lower() in circuits for n in names):
        return layout
    result = Path(folder, Path(layout).name)
    run(["klayout", "-b", "-r", str(Path(__file__).resolve().with_name("same_cells.py")), "-rd", f"input={layout}",
         "-rd", f"output={result}"], folder)
    if not result.is_file():
        sys.exit("The repeated cells could not be joined")
    return result


def main(kind, *pairs):
    given = dict(pair.split("=", 1) for pair in pairs)
    tech = Path(os.environ["PDK_ROOT"], os.environ.get("PDK", "ihp-sg13g2"), "libs.tech/klayout/tech")
    jobs = str(max(1, min(8, (os.cpu_count() or 2) // 2)))
    sweep()
    with tempfile.TemporaryDirectory(prefix=f"wd-deck-{os.getpid()}-") as folder:
        out = Path(folder, "run")
        if kind == "drc":
            log = run([sys.executable, "-c", ONE_THREAD, str(tech / "drc/run_drc.py"), "--path=" + given["input"],
                       "--topcell=" + given["top_cell"], "--antenna", "--no_density", "--run_mode=deep", "--mp=" + jobs,
                       f"--run_dir={out}"], folder)
            if "maximum ruleSet completed" not in log or "Signal number" in log:
                sys.exit("The official DRC did not finish")
            shutil.copyfile(only(out, "*_full.lyrdb"), given["report"])
        elif kind == "lvs":
            layout = one_name(given["input"], given["circuit"], folder)
            log = run([sys.executable, str(tech / "lvs/run_lvs.py"), f"--layout={layout}", "--netlist=" + given["circuit"],
                       "--topcell=" + given["top_cell"], "--run_mode=deep", "--disable_tap_extraction",
                       "--combine_devices", "--purge_devices", f"--run_dir={out}"], folder)
            if "Comparison mode:" not in log:
                sys.exit("The official LVS did not reach the comparison")
            shutil.copyfile(only(out, "*.lvsdb"), given["report"])
            shutil.copyfile(only(out, "*_extracted.cir"), given["extracted"])
        else:
            sys.exit(__doc__)


if __name__ == "__main__":
    main(*sys.argv[1:])
