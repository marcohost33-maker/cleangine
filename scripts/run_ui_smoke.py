"""Run the four delivered smoke tests of the Tk consoles with real widgets on a virtual screen (method CG-M29).

    sudo apt-get install xvfb python3-tk python3-pil python3-pil.imagetk
    /usr/bin/python3 -B scripts/run_ui_smoke.py

Each one runs in a copy of engine/, because it writes its pictures and results next to itself. Two of them export a page whose delivered
copy has the same name; the program refuses to overwrite it and shows a dialog that nobody answers, so that copy is taken away first.
File dialogs are answered by the tests, not by hand. Nothing here looks at contrast, keyboard or screen readers.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent / "engine"
TESTS = {"smoke_studio_a17.py": "A17_Companion_Ergebnis.html", "smoke_a17b.py": "A17b_Companion_Ergebnis.html", "smoke_a17c.py": None, "smoke_a17f.py": None}


def run(name: str) -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "engine"
        shutil.copytree(ENGINE, copy, ignore=shutil.ignore_patterns("__pycache__"))
        if TESTS[name]:
            (copy / TESTS[name]).unlink()
        try:
            p = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1280x900x24", sys.executable, "-B", name], cwd=copy, capture_output=True, text=True, timeout=180)
            good, lines = p.returncode == 0, (p.stdout + p.stderr).splitlines()
        except subprocess.TimeoutExpired:
            good, lines = False, ["no end after 180 s; perhaps a dialog is waiting"]
        print("ok    " if good else "FAILED", name, *(lines[-1:] if good else lines[-15:]), sep="\n  ", flush=True)
        return good


def main() -> int:
    with ThreadPoolExecutor(2) as pool:
        return 0 if all(list(pool.map(run, TESTS))) else 1


if __name__ == "__main__":
    sys.exit(main())
