from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scripts.balance import gate_052


def fake() -> dict:
    chars = ["hero", "cleric", "mage", "thief"]
    def m9(enc, cls, ratio, n=4):
        return {"encounter": enc, "encounter_class": cls, "ratio": ratio,
                "characters": [{"character": c} for c in chars[:n]]}
    return {"difficulty": "normal", "measurement_scope": "052",
        "rows": [{"archetype": a, "character": c, "completion_rate": r} for a, r in (("P1", .2), ("P2", .6), ("P3", .9)) for c in chars],
        "metrics": [
            {"id": "M1", "value": [{"archetype": a, "character": c, "value": .02} for a in ("P0a", "P0b") for c in chars]},
            {"id": "M3", "value": [{"character": "hero", "encounter": "slime_king_battle", "companion": "none", "value": .3}]},
            {"id": "M4", "value": [
                {"archetype": "P2", "character": "hero", "encounter": "frost_wolf_battle", "policy": "heuristic_v3", "median": 10},
                {"archetype": "P2", "character": "hero", "encounter": "frost_wolf_battle", "policy": "attack_only", "median": 40},
                {"archetype": "P2", "character": "hero", "encounter": "draco_battle", "policy": "heuristic_v3", "median": 29}]},
            {"id": "M9", "value": [m9("forest_wolves", "elite", .2), m9("bone_field", "trash", .12),
                                   m9("xanxus_phantom_battle", "boss", .09, 1), m9("dark_forest_loc", "trash", .52)]},
        ]}


class Gate052Test(unittest.TestCase):
    def test_all_pass(self):
        code, lines = gate_052.run(fake())
        self.assertEqual(code, 0, "\n".join(lines))
        self.assertIn("总计检查 ", lines[-1])
        total = int(lines[-1].split("检查 ")[1].split(" ")[0])
        self.assertGreaterEqual(total, 8 + 1 + 2 + 4)  # nothing silently skipped

    def test_exceptions_covered(self):
        d = fake()
        d["metrics"][2]["value"] += [
            {"archetype": "checkpoint", "character": "thief", "encounter": "draco_battle", "policy": "heuristic_v3", "median": 31},
            {"archetype": "checkpoint", "character": "mage", "encounter": "merchant_battle", "policy": "heuristic_v3", "median": 38}]
        d["metrics"][3]["value"] += [{"encounter": "cave_crystal_corridor", "encounter_class": "elite", "ratio": .254,
                                      "characters": [{"character": c} for c in ("hero", "cleric", "mage", "thief")]},
                                     {"encounter": "mansion_corridor", "encounter_class": "elite", "ratio": .1095,
                                      "characters": [{"character": c} for c in ("hero", "cleric", "mage", "thief")]}]
        code, lines = gate_052.run(d)
        self.assertEqual(code, 0, "\n".join(lines))
        self.assertGreaterEqual(sum("exception" in l for l in lines), 4)

    def test_uncovered_failures(self):
        for mutate in (lambda d: d["metrics"][0]["value"][0].update(value=.2),
                       lambda d: d["metrics"][1]["value"][0].update(value=.6),
                       lambda d: d["metrics"][2]["value"][0].update(median=16),
                       lambda d: d["metrics"][2]["value"].append({"archetype": "P2", "character": "cleric", "encounter": "merchant_battle", "policy": "heuristic_v3", "median": 30}),
                       lambda d: d["metrics"][3]["value"].append({"encounter": "valley_ledge", "encounter_class": "elite", "ratio": .26,
                                                                 "characters": [{"character": c} for c in ("hero", "cleric", "mage", "thief")]})):
            d = fake()
            mutate(d)
            code, lines = gate_052.run(d)
            self.assertEqual(code, 1, "\n".join(lines))

    def test_missing_data_is_error_not_pass(self):
        d = fake()
        d["metrics"] = [m for m in d["metrics"] if m["id"] != "M3"]
        with self.assertRaises(gate_052.GateError):
            gate_052.run(d)
        gate_052.run(d, allow_empty=True)
        d = fake()
        del d["metrics"][0]["value"][0]["value"]
        with self.assertRaises(gate_052.GateError):
            gate_052.run(d)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.json"
            path.write_text(json.dumps(fake()), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(gate_052.main([str(path)]), 0)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(gate_052.main([str(Path(tmp) / "none.json")]), 2)


if __name__ == "__main__":
    unittest.main()
