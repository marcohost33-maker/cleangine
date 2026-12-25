"""What scripts/check_lean.py makes of the messages of Lean, and that the recorded run belongs to the files here. Lean is not needed."""
import hashlib
import importlib.util
import json
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("check_lean", REPO / "scripts" / "check_lean.py")
L = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(L)
NAMES = ["Cleangine.one", "Cleangine.two", "Cleangine.three"]


def message(text, severity="information", kind="[anonymous]"):
    return json.dumps(dict(severity=severity, data=text, kind=kind, fileName="Cleangine.lean"))


def reports(**changed):
    used = {name: "propext, Classical.choice, Quot.sound" for name in ("one", "two", "three")} | changed
    return [message(f"'Cleangine.{n}' depends on axioms: [{a}]" if a else f"'Cleangine.{n}' does not depend on any axioms") for n, a in used.items() if a is not None]


class Judge(unittest.TestCase):
    def test_good(self):
        style = message("Variable name `hl` is not explicitly referenced.\n\nHint", "warning", "linter.unusedVariables")
        axioms, problems, remarks = L.judge(NAMES, 0, "\n".join(reports(one="", two="propext,\n Quot.sound") + [style]))
        self.assertEqual((problems, remarks), ([], ["linter.unusedVariables: Variable name `hl` is not explicitly referenced."]))
        self.assertEqual((axioms["Cleangine.one"], axioms["Cleangine.two"]), ([], ["Quot.sound", "propext"]))

    def test_bad(self):
        good = reports()
        for name, lines, code in (
            ("sorry", reports(one="propext, sorryAx"), 0),
            ("compiler", reports(one="Lean.ofReduceBool, Lean.trustCompiler"), 0),
            ("own axiom", reports(one="Cleangine.wish"), 0),
            ("no report", reports(one=None), 0),
            ("nothing", [], 0),
            ("one more", good + [message("'Cleangine.extra' does not depend on any axioms")], 0),
            ("twice", good + good[:1], 0),
            ("error", good + [message("unsolved goals", "error")], 1),
            ("return code", good, 1),
            ("warning", good + [message("declaration uses `sorry`", "warning", "hasSorry")], 0),
            ("error of a linter", good + [message("no", "error", "linter.unusedVariables")], 0),
            ("noise", good + ["Segmentation fault"], 0),
        ):
            with self.subTest(name):
                self.assertNotEqual(L.judge(NAMES, code, "\n".join(lines))[1], [])

    def test_constants(self):
        line = lambda **c: message(json.dumps(dict(kind="theorem", written=True, name="Cleangine.one", axioms=["propext"]) | c))
        rest = [line(name="Cleangine.one.match_1", written=False), line(kind="definition", name="Cleangine.d", axioms=[]), line(kind="type", name="Cleangine.T", axioms=[])]
        self.assertEqual(L.constants(0, "\n".join([line(), *rest])), (["Cleangine.one"], 4, []))
        for name, bad in (("axiom", line(kind="axiom", name="wish")), ("opaque", line(kind="opaque")), ("sorry", line(axioms=["sorryAx"])),
                          ("hidden sorry", line(written=False, axioms=["sorryAx"])), ("rests on it", line(axioms=["propext", "wish"])),
                          ("error", message("unknown module", "error")), ("noise", "Segmentation fault")):
            with self.subTest(name):
                self.assertNotEqual(L.constants(0, "\n".join([line(), bad]))[2], [])
        self.assertNotEqual(L.constants(1, line())[2], [])


class Record(unittest.TestCase):
    """The statements are the source files: whoever changes one has to run Lean again and record it."""

    def test_record_belongs_to_the_files(self):
        record = json.loads((REPO / "formal" / "LEAN_RUN.json").read_text(encoding="utf-8"))
        self.assertEqual(record["result"], "PASS_SCOPED_THESE_STATEMENTS")
        self.assertEqual([f["source"] for f in record["files"]], list(L.FILES))
        for f in record["files"]:
            raw = (REPO / f["source"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), f["sha256"])
            self.assertEqual(raw.decode("utf-8").count("\n#print axioms "), f["theorems"])
            self.assertGreaterEqual(f["constants"], f["theorems"])
            self.assertEqual((f["kernel_replay"], f["problems"]), ("PASS", []))
            self.assertLessEqual(set(f["axioms"]), L.STANDARD)

    def test_the_delivered_file(self):
        name = "engine/formal/Cleangine.lean"
        self.assertEqual(json.loads((REPO / "engine" / "A14_toolchain.json").read_text(encoding="utf-8"))["lean_source_sha256"], L.DELIVERED[name])


if __name__ == "__main__":
    unittest.main()
