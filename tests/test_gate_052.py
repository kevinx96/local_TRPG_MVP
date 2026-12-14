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


def cov_of(d: dict) -> dict:
    groups, _ = gate_052.collect(d)
    return {"M1": list(gate_052.M1_REQUIRED), **{g: sorted({e["cov"] for e in groups[g]}) for g in ("M3", "M4", "M9")}}


COV = cov_of(fake())
_run = gate_052.run
gate_052_run = lambda d, allow_empty=False, cov=None: _run(d, allow_empty, cov or COV)  # noqa: E731


def m(d, ident):
    return next(x for x in d["metrics"] if x["id"] == ident)["value"]


class Gate052Test(unittest.TestCase):
    def test_all_pass(self):
        code, lines = gate_052_run(fake())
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
        code, lines = gate_052_run(d)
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
            code, lines = gate_052_run(d)
            self.assertEqual(code, 1, "\n".join(lines))

    def test_missing_data_is_error_not_pass(self):
        d = fake()
        d["metrics"] = [m for m in d["metrics"] if m["id"] != "M3"]
        with self.assertRaises(gate_052.GateError):
            gate_052_run(d)
        with self.assertRaises(gate_052.GateError):
            gate_052_run(d)
        code, lines = gate_052_run(d, allow_empty=True)
        self.assertEqual(code, 3)
        d = fake()
        del d["metrics"][0]["value"][0]["value"]
        with self.assertRaises(gate_052.GateError):
            gate_052_run(d)

    def test_bad_input_is_exit_2(self):
        def at(ident, i, key, value):
            return lambda d: m(d, ident)[i].__setitem__(key, value)
        cases = [at("M1", 0, "value", None), at("M1", 0, "value", "0.1"), at("M1", 0, "value", True),
                 at("M1", 0, "value", 1.5), at("M1", 0, "value", float("nan")), at("M4", 0, "median", None),
                 at("M4", 0, "median", -1), at("M4", 0, "median", float("inf")), at("M9", 0, "ratio", None),
                 at("M9", 0, "ratio", "x"), at("M9", 0, "ratio", -0.1), at("M3", 0, "value", "0.3"),
                 at("M3", 0, "value", -1), at("M9", 0, "encounter_class", "boss "), at("M9", 0, "encounter_class", "Elite"),
                 at("M9", 0, "encounter_class", "tutorial"), at("M1", 0, "archetype", None),
                 lambda d: d.update(metrics={}), lambda d: d.update(metrics=3),
                 lambda d: d["metrics"][0].update(value={}), lambda d: d["metrics"][0]["value"].append(5)]
        for mutate in cases:
            d = fake()
            mutate(d)
            with self.subTest(case=cases.index(mutate)), contextlib.redirect_stderr(io.StringIO()):
                path = Path(tempfile.mkdtemp()) / "m.json"
                path.write_text(json.dumps(d), encoding="utf-8")
                cov = path.with_name("cov.json")
                cov.write_text(json.dumps(COV), encoding="utf-8")
                self.assertEqual(gate_052.main([str(path), "--coverage", str(cov)]), 2)
        for top in ([], None, 3, "x"):
            with self.assertRaises(gate_052.GateError):
                gate_052_run(top)

    def test_m3_null_is_failure_not_error(self):
        d = fake()
        m(d, "M3")[0]["value"] = None
        self.assertEqual(gate_052_run(d)[0], 1)

    def test_required_keys_and_partial(self):
        d = fake()
        m(d, "M1").pop()                       # M1 key missing
        with self.assertRaisesRegex(gate_052.GateError, "M1:P0b/thief"):
            gate_052_run(d)
        code, lines = gate_052_run(d, allow_empty=True)
        self.assertEqual(code, 3)
        self.assertIn("PARTIAL", lines[-1])
        self.assertIn("M1=1", lines[-1])
        m(d, "M1")[0]["value"] = .5            # failure plus partial: failure wins
        self.assertEqual(gate_052_run(d, allow_empty=True)[0], 1)
        d = fake()
        m(d, "M4").pop(0)
        with self.assertRaises(gate_052.GateError):
            gate_052_run(d)
        d = fake()
        m(d, "M9").append({"encounter": "brand_new", "encounter_class": "trash", "ratio": .12, "characters": []})
        code, lines = gate_052_run(d)          # unseen keys are judged and counted, not required
        self.assertEqual(code, 3 - 3)
        self.assertIn("new keys 1", "\n".join(lines))

    def test_all_gates_empty_is_error_even_if_allowed(self):
        d = {"difficulty": "normal", "measurement_scope": "052", "metrics": []}
        with self.assertRaises(gate_052.GateError):
            gate_052_run(d, allow_empty=True)

    def test_old_easy_exceptions_removed_and_mansion_floor(self):
        full = [{"character": c} for c in ("hero", "cleric", "mage", "thief")]
        for enc in ("bone_field", "gorge_rockfall_path", "gorge_worm_lair", "inn_night_ambush",
                    "lost_goblin_crossroads", "village_fire_slime"):
            d = fake()
            m(d, "M9").append({"encounter": enc, "encounter_class": "elite", "ratio": .05, "characters": full})
            self.assertEqual(gate_052_run(d, cov=cov_of(d))[0], 1, enc)
        def mansion(ratio):
            d = fake()
            m(d, "M9").append({"encounter": "mansion_corridor", "encounter_class": "elite", "ratio": ratio, "characters": full})
            return gate_052_run(d, cov=cov_of(d))[0]
        self.assertEqual(mansion(.1095), 0)
        self.assertEqual(mansion(.0996), 0)
        self.assertEqual(mansion(.0990), 1)

    def test_optional_soft_limit_marked_exception(self):
        d = fake()
        m(d, "M4").append({"archetype": "P3", "character": "thief", "encounter": "cave_prism_tree", "policy": "heuristic_v3", "median": 17})
        code, lines = gate_052_run(d, cov=cov_of(d))
        self.assertEqual(code, 0)
        self.assertTrue(any("exception" in l and "cave_prism_tree" in l for l in lines))

    def test_write_coverage_roundtrip(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "m.json").write_text(json.dumps(fake()), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(gate_052.main(["--write-coverage", str(tmp / "m.json"), "--coverage", str(tmp / "c.json")]), 0)
            self.assertEqual(gate_052.main([str(tmp / "m.json"), "--coverage", str(tmp / "c.json")]), 0)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.json"
            path.write_text(json.dumps(fake()), encoding="utf-8")
            cov = Path(tmp) / "cov.json"
            cov.write_text(json.dumps(COV), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(gate_052.main([str(path), "--coverage", str(cov)]), 0)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(gate_052.main([str(Path(tmp) / "none.json"), "--coverage", str(cov)]), 2)


if __name__ == "__main__":
    unittest.main()
