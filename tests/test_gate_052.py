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
    return {"difficulty": "normal", "measurement_scope": "052", "n": 500, "probe_n": 500,
        "rows": [{"archetype": a, "character": c, "completion_rate": r} for a, r in (("P1", .2), ("P2", .6), ("P3", .9)) for c in chars],
        "metrics": [
            {"id": "M1", "value": [{"archetype": a, "character": c, "value": .02} for a in ("P0a", "P0b") for c in chars]},
            {"id": "M3", "value": [{"character": "hero", "encounter": "slime_king_battle", "companion": "none", "value": .3}]},
            {"id": "M4", "value": [
                {"archetype": "P2", "character": "hero", "encounter": "frost_wolf_battle", "policy": "heuristic_v3", "median": 10},
                {"archetype": "P2", "character": "hero", "encounter": "frost_wolf_battle", "policy": "attack_only", "median": 40},
                {"archetype": "checkpoint", "character": "hero", "encounter": "draco_battle", "policy": "heuristic_v3", "median": 29}]
                + [{"archetype": a, "character": c, "encounter": "slime_king_battle", "policy": "heuristic_v3", "median": 8, "n": 5}
                   for a in ("P1", "P2", "P2s", "P3") for c in chars]},
            {"id": "M9", "value": [m9("forest_wolves", "elite", .2), m9("bone_field", "trash", .12),
                                   m9("xanxus_phantom_battle", "boss", .09, 1), m9("dark_forest_loc", "trash", .52)]},
        ]}


def cov_of(d: dict) -> dict:
    groups, _ = gate_052.collect(d)
    return {"M1": list(gate_052.M1_REQUIRED), **gate_052.coverage_keys(groups)}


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
        m(d, "M4").pop(2)
        with self.assertRaises(gate_052.GateError):
            gate_052_run(d)
        d = fake()
        m(d, "M9").append({"encounter": "brand_new", "encounter_class": "trash", "ratio": .12, "characters": []})
        code, lines = gate_052_run(d)          # unseen keys are judged and counted, not required
        self.assertEqual(code, 3 - 3)
        self.assertIn("keys not in coverage list 1", "\n".join(lines))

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


CHARS4 = ("hero", "cleric", "mage", "thief")
FULL = [{"character": c} for c in CHARS4]


def judge(gate: str, row: dict) -> str:
    """Status of a single row, using literal document numbers (never the script's constants)."""
    d = {"difficulty": "normal", "measurement_scope": "052", "metrics": [{"id": gate, "value": [row]}]}
    groups, _ = gate_052.collect(d)
    return groups[gate][0]["status"] if groups[gate] else "none"


def m1(a, c, v): return ("M1", {"archetype": a, "character": c, "value": v})
def m3(v): return ("M3", {"character": "hero", "encounter": "frost_wolf_battle", "companion": "none", "value": v})
def m4(a, c, e, v, policy="heuristic_v3"): return ("M4", {"archetype": a, "character": c, "encounter": e, "policy": policy, "median": v})
def m9(e, cls, v, chars=FULL): return ("M9", {"encounter": e, "encounter_class": cls, "ratio": v, "characters": chars})


# (case, expected status). Values are the numbers written in docs/specs/052-normal-numbers.md.
BOUNDARIES = [
    # M1 (L51): 5%, mage 15%
    (m1("P0a", "hero", .05), "pass"), (m1("P0a", "hero", .051), "FAIL"),
    (m1("P0b", "thief", .05), "pass"), (m1("P0b", "cleric", .051), "FAIL"),
    (m1("P0b", "mage", .15), "pass"), (m1("P0a", "mage", .151), "FAIL"),
    # M3 (L52): S < 0.5
    (m3(.499), "pass"), (m3(.5), "FAIL"), (m3(None), "FAIL"),
    # M4 base: Boss <= 14; probes ignored
    (m4("P2", "hero", "frost_wolf_battle", 14), "pass"), (m4("P2", "hero", "frost_wolf_battle", 14.5), "FAIL"),
    (m4("P2", "hero", "frost_wolf_battle", 99, "attack_only"), "none"),
    # Draco <= 30 (L430); checkpoint boundary 31 (L444/L457) only for archetype checkpoint
    (m4("P2", "hero", "draco_battle", 30), "pass"), (m4("P2", "hero", "draco_battle", 30.5), "FAIL"),
    (m4("P2", "hero", "draco_battle", 31), "FAIL"), (m4("P3", "thief", "draco_battle", 31), "FAIL"),
    (m4("checkpoint", "thief", "draco_battle", 30), "pass"), (m4("checkpoint", "thief", "draco_battle", 31), "exception"),
    (m4("checkpoint", "hero", "draco_battle", 31.5), "FAIL"),
    # optional content soft <= 18 (L414), cave_ / goblin_fort prefix, goblin_fort_fourth excluded
    (m4("P3", "cleric", "cave_heat_corridor", 14), "pass"), (m4("P3", "cleric", "cave_heat_corridor", 15), "exception"),
    (m4("P3", "cleric", "cave_heat_corridor", 18), "exception"), (m4("P3", "cleric", "cave_heat_corridor", 18.5), "FAIL"),
    (m4("P3", "cleric", "goblin_fort_second_left", 18), "exception"), (m4("P3", "cleric", "goblin_fort_second_left", 18.5), "FAIL"),
    (m4("P3", "cleric", "goblin_fort_fourth", 14), "pass"), (m4("P3", "hero", "goblin_fort_fourth", 14.5), "FAIL"),
    (m4("P3", "hero", "goblin_fort_fourth", 15), "FAIL"), (m4("P3", "hero", "goblin_fort_fourth", 18), "FAIL"),
    # goblin_fort_fourth mage <= 15 (L401)
    (m4("P2", "mage", "goblin_fort_fourth", 15), "exception"), (m4("P3", "mage", "goblin_fort_fourth", 15.5), "FAIL"),
    # dragon_valley_loc hero <= 15 (L416)
    (m4("P2", "hero", "dragon_valley_loc", 15), "exception"), (m4("P2", "hero", "dragon_valley_loc", 15.5), "FAIL"),
    (m4("P2", "cleric", "dragon_valley_loc", 15), "FAIL"),
    # cave_prism_tree P3 hero <= 22 (L455)
    (m4("P3", "hero", "cave_prism_tree", 22), "exception"), (m4("P3", "hero", "cave_prism_tree", 22.5), "FAIL"),
    (m4("P2", "hero", "cave_prism_tree", 22), "FAIL"), (m4("P3", "mage", "cave_prism_tree", 22), "FAIL"),
    # merchant_battle: hero 26, mage 38, thief 20 (L443/L456); others <= 18
    (m4("P3", "hero", "merchant_battle", 26), "exception"), (m4("P3", "hero", "merchant_battle", 26.5), "FAIL"),
    (m4("P3", "mage", "merchant_battle", 38), "exception"), (m4("P3", "mage", "merchant_battle", 38.5), "FAIL"),
    (m4("P3", "thief", "merchant_battle", 20), "exception"), (m4("P3", "thief", "merchant_battle", 20.5), "FAIL"),
    (m4("P3", "cleric", "merchant_battle", 18), "exception"), (m4("P3", "cleric", "merchant_battle", 18.5), "FAIL"),
    # M9 bands (L54) with +-0.01 tolerance (L431), every class
    (m9("e1", "trash", .10), "pass"), (m9("e1", "trash", .15), "pass"), (m9("e1", "trash", .16), "exception"),
    (m9("e1", "trash", .1601), "FAIL"), (m9("e1", "trash", .09), "exception"), (m9("e1", "trash", .0899), "FAIL"),
    (m9("e1", "elite", .18), "pass"), (m9("e1", "elite", .25), "pass"), (m9("e1", "elite", .26), "exception"),
    (m9("e1", "elite", .2601), "FAIL"), (m9("e1", "elite", .17), "exception"), (m9("e1", "elite", .1699), "FAIL"),
    (m9("e1", "boss", .28), "pass"), (m9("e1", "boss", .35), "pass"), (m9("e1", "boss", .36), "exception"),
    (m9("e1", "boss", .3601), "FAIL"), (m9("e1", "boss", .27), "exception"), (m9("e1", "boss", .2699), "FAIL"),
    # optional content +0.05 on top of the tolerance (Q5 L370): cave_/goblin_fort, not goblin_fort_fourth
    (m9("cave_lava_room", "elite", .25), "pass"), (m9("cave_lava_room", "elite", .31), "exception"),
    (m9("cave_lava_room", "elite", .3101), "FAIL"),
    (m9("goblin_fort", "trash", .21), "exception"), (m9("goblin_fort", "trash", .2101), "FAIL"),
    (m9("cave_prism_tree", "boss", .41), "exception"), (m9("cave_prism_tree", "boss", .4101), "FAIL"),
    (m9("goblin_fort_fourth", "boss", .36), "exception"), (m9("goblin_fort_fourth", "boss", .3601), "FAIL"),
    # valley_ledge (L442): strict elite band, no tolerance
    (m9("valley_ledge", "elite", .18), "pass"), (m9("valley_ledge", "elite", .25), "pass"),
    (m9("valley_ledge", "elite", .2501), "FAIL"), (m9("valley_ledge", "elite", .1799), "FAIL"),
    # mansion_corridor easy exception (L458), floor 0.0995; no other easy exceptions
    (m9("mansion_corridor", "elite", .0995), "exception"), (m9("mansion_corridor", "elite", .0994), "FAIL"),
    (m9("mansion_corridor", "elite", .1699), "exception"),
    (m9("bone_field", "trash", .0899), "FAIL"), (m9("village_fire_slime", "trash", .05), "FAIL"),
    # tutorial exempt (L386); incomplete snapshots unverified (L397)
    (m9("dark_forest_loc", "trash", .52), "report"), (m9("slime_king_battle", "boss", .05, FULL[:3]), "unverified"),
]


class BoundaryTest(unittest.TestCase):
    def test_boundaries(self):
        for (gate, row), want in BOUNDARIES:
            with self.subTest(gate=gate, row=row):
                self.assertEqual(judge(gate, row), want)


class SampleSizeAndRoutesTest(unittest.TestCase):
    def test_low_or_unreadable_n_is_inconclusive_exit_3(self):
        for patch in ({"n": 499}, {"probe_n": 499}, {"n": None}, {"probe_n": "500"}, {"n": True}, {"n": 10, "probe_n": 30}):
            d = fake()
            d.update(patch)
            code, lines = gate_052_run(d)
            self.assertEqual(code, 3, patch)
            self.assertIn("INCONCLUSIVE", lines[-1])
            self.assertTrue(any(l.endswith("(low-n)") for l in lines))
        d = fake()
        del d["n"]
        self.assertEqual(gate_052_run(d)[0], 3)
        d = fake()
        d["n"] = 499
        m(d, "M1")[0]["value"] = .5            # failure still listed, but exit 3
        code, lines = gate_052_run(d)
        self.assertEqual(code, 3)
        self.assertTrue(any("FAIL" in l and "(low-n)" in l for l in lines))
        d["n"] = 500
        self.assertEqual(gate_052_run(d)[0], 1)
        for ok in ({"n": 500, "probe_n": 500}, {"n": 501, "probe_n": 5000}):
            d = fake()
            d.update(ok)
            self.assertEqual(gate_052_run(d)[0], 0)
        self.assertNotIn("INCONCLUSIVE", gate_052_run(fake())[1][-1])

    def test_input_error_beats_inconclusive(self):
        d = fake()
        d["n"] = 10
        m(d, "M1").pop()
        with self.assertRaises(gate_052.GateError):
            gate_052_run(d)

    def test_route_cell_coverage(self):
        for arch in ("P1", "P2", "P2s", "P3"):
            for char in CHARS4:
                d = fake()
                rows = m(d, "M4")
                rows[:] = [r for r in rows if not (r["archetype"] == arch and r["character"] == char)]
                with self.subTest(cell=f"{arch}/{char}"):
                    with self.assertRaisesRegex(gate_052.GateError, f"route:{arch}/{char}"):
                        gate_052_run(d)
                    code, lines = gate_052_run(d, allow_empty=True)
                    self.assertEqual(code, 3)
                    self.assertIn("PARTIAL", lines[-1])
        d = fake()   # probe-policy rows do not count as a route cell
        for r in m(d, "M4"):
            if r["archetype"] == "P1" and r["character"] == "hero":
                r["policy"] = "attack_only"
        with self.assertRaises(gate_052.GateError):
            gate_052_run(d)

    def test_help_lists_exit_codes(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            gate_052.main(["--help"])
        self.assertIn("INCONCLUSIVE", out.getvalue())
        self.assertIn("priority", out.getvalue())


if __name__ == "__main__":
    unittest.main()
