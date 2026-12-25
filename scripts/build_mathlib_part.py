"""Compile from source the part of Mathlib that the proofs of this project need (about 1300 of 8800 modules).

    python -B scripts/build_mathlib_part.py /nix/store/...-lean4-4.37.1 /nix/store/...-lean4-mathlib-4.37.1 OUT [--jobs N]

The two store paths are in formal/README.md; they come signed from cache.nixos.org. Mathlib is compiled there already, but packed in
a form that the leantar of the same Lean refuses ("Unknown frame descriptor", tried 2026-12-25). So the sources in that path are
compiled again, each module by the kernel. The packages Mathlib builds on (batteries, aesop and others) are used as they come. The
compiled tactics (.ir) are taken from the store path as well: they search for proofs, and the kernel checks what they find.

Prints the LEAN_PATH for scripts/check_lean.py. An interrupted run goes on where it stopped if it is started again.
"""
from __future__ import annotations

import argparse
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

PART = Path(__file__).resolve().parent.parent / "formal" / "part" / "Mathlib.lean"
IMPORT = re.compile(r"(?:public\s+)?(?:meta\s+)?import\s+(?:all\s+)?(\S+)")
OPTIONS = ("-DautoImplicit=false", "-Dpp.unicode.fun=true", "-DmaxSynthPendingDepth=3")  # as in Mathlib's lakefile


def imports(source: Path) -> list[str]:
    """The modules of Mathlib in the head of a file."""
    found = []
    for line in re.sub(r"/-.*?-/", "", source.read_text(encoding="utf-8"), flags=re.S).splitlines():
        line = line.split("--")[0].strip()
        if not line or line in ("module", "prelude"):
            continue
        match = IMPORT.match(line)
        if not match:
            break
        found.append(match[1])
    return [m for m in found if m.startswith("Mathlib.")]


def needed(mathlib: Path) -> dict[str, set[str]]:
    todo, found = imports(PART), {}
    while todo:
        module = todo.pop()
        if module not in found:
            found[module] = set(imports(mathlib / (module.replace(".", "/") + ".lean")))
            todo += found[module]
    return found


def packages(path: Path) -> list[Path]:
    """What a package builds on, and what that builds on, as nixpkgs records it in the package."""
    found: list[Path] = []
    todo = [path]
    while todo:
        note = todo.pop() / "nix-support" / "propagated-build-inputs"
        for other in map(Path, note.read_text(encoding="utf-8").split() if note.exists() else ()):
            if other not in found and (other / ".lake" / "build" / "lib" / "lean").is_dir():
                found.append(other)
                todo.append(other)
    return sorted(found)


class Build:
    def __init__(self, lean: Path, mathlib: Path, out: Path):
        self.lean, self.mathlib, self.out = lean / "bin" / "lean", mathlib, out
        self.path = os.pathsep.join([str(out)] + [str(p / ".lake" / "build" / "lib" / "lean") for p in packages(mathlib)])

    def compile(self, root: Path, name: str) -> None:
        target = self.out / (name + ".olean")
        if target.exists():
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        ready = self.mathlib / ".lake" / "build" / "lib" / "lean"
        for suffix in (".ir", ".ir.sig"):
            link = self.out / (name + suffix)
            if root == self.mathlib and (ready / (name + suffix)).exists() and not link.is_symlink():
                link.symlink_to(ready / (name + suffix))
        # In a folder of its own and moved at the end, so an interrupted run leaves no half-written module behind.
        work = target.with_name(target.name + ".work")
        work.mkdir(exist_ok=True)
        run = subprocess.run([str(self.lean), "-j1", *OPTIONS, "-R", str(root), "-o", str(work / target.name), str(root / (name + ".lean"))],
                             env={**os.environ, "LEAN_PATH": self.path}, cwd=root, capture_output=True, text=True)
        if run.returncode:
            raise RuntimeError(f"{name}: {(run.stdout + run.stderr)[-3000:]}")
        for part in sorted(work.iterdir(), key=lambda p: p.name == target.name):  # the .olean itself last
            part.replace(target.with_name(part.name))
        work.rmdir()

    def all(self, modules: dict[str, set[str]], jobs: int) -> None:
        waiting = {m: set(d) for m, d in modules.items()}
        ready: queue.Queue = queue.Queue()
        lock, errors, done, begin = threading.Lock(), [], [0], time.monotonic()
        users: dict[str, list[str]] = {}
        for m, d in modules.items():
            for x in d:
                users.setdefault(x, []).append(m)

        def stop():
            for _ in range(jobs):
                ready.put(None)

        def work():
            while (module := ready.get()) is not None:
                try:
                    self.compile(self.mathlib, module.replace(".", "/"))
                except Exception as e:  # noqa: BLE001 -- one failure ends the build
                    with lock:
                        errors.append(e)
                        stop()
                    return
                with lock:
                    done[0] += 1
                    if done[0] % 100 == 0:
                        print(f"{done[0]}/{len(modules)} modules, {time.monotonic() - begin:.0f} s", file=sys.stderr, flush=True)
                    for user in users.get(module, ()):
                        waiting[user].discard(module)
                        if not waiting[user]:
                            ready.put(user)
                    if done[0] == len(modules):
                        stop()

        for m in modules:
            if not waiting[m]:
                ready.put(m)
        threads = [threading.Thread(target=work) for _ in range(jobs)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if errors:
            raise errors[0]
        self.compile(PART.parent, "Mathlib")


def main() -> int:
    parser = argparse.ArgumentParser()
    for name in ("lean", "mathlib", "out"):
        parser.add_argument(name, type=lambda x: Path(x).resolve())
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args()
    build = Build(args.lean, args.mathlib, args.out)
    build.all(needed(args.mathlib), args.jobs)
    print(build.path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
