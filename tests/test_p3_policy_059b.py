from __future__ import annotations

import unittest
from copy import deepcopy

from host import state
from host.difficulty import apply_difficulty
from scripts.balance import archetypes, checkpoints, route_v2


class P3Policy059bTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = apply_difficulty(state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO), "normal")
        cls.items = {item["name"]: item for item in cls.pack["items"]}

    def run_for(self, prototype: str, location: str = "castle_town", **kwargs) -> route_v2.MeasurementRun:
        run = route_v2.MeasurementRun(deepcopy(self.pack), "hero", 1, archetypes.ARCHETYPES[prototype],
                                     difficulty="normal", effective=True, measure=False, **kwargs)
        run.session["world_state"] = {"scene_id": location, "location_id": location}
        return run

    def give(self, run: route_v2.MeasurementRun, name: str) -> None:
        run.session["character"]["inventory"].append({**deepcopy(self.items[name]), "quantity": 1})
        run.equip_acquired()

    def worn(self, run: route_v2.MeasurementRun) -> list[str]:
        return list(run.session["character"]["equipment"])

    def test_p3_keeps_higher_defense_armor_and_p1_p2_still_swap(self):
        for prototype, kept in (("P3", True), ("P2", False), ("P1", False)):
            with self.subTest(prototype=prototype):
                run = self.run_for(prototype)
                self.give(run, "アダマンタイトの鎧")
                self.give(run, "守護団の鎖帷子")
                self.assertEqual("アダマンタイトの鎧" in self.worn(run), kept)
                self.assertEqual("守護団の鎖帷子" in self.worn(run), not kept)

    def test_p3_does_not_drop_resistance_accessory(self):
        for replacement in ("清めの鈴", "守護団の小盾"):
            for prototype, kept in (("P3", True), ("P2", False)):
                with self.subTest(replacement=replacement, prototype=prototype):
                    run = self.run_for(prototype)
                    self.give(run, "紅玉の護符")
                    self.give(run, replacement)
                    self.assertEqual("紅玉の護符" in self.worn(run), kept)

    def test_p3_still_takes_strictly_better_or_empty_slot_equipment(self):
        run = self.run_for("P3")
        self.give(run, "守護団の鎖帷子")
        self.give(run, "アダマンタイトの鎧")
        self.assertIn("アダマンタイトの鎧", self.worn(run))
        self.give(run, "清めの鈴")
        self.assertIn("清めの鈴", self.worn(run))

    def at_frozen_clue(self, prototype: str, gold: int) -> route_v2.MeasurementRun:
        run = self.run_for(prototype, "village_frozen_clue")
        actor = run.session["character"]
        actor.update(hp=1, gold=gold)
        run.rest_detour("visit_village", "return_frozen_clue", "village")
        return run

    def test_p3_rests_after_scripted_loss_when_affordable(self):
        run = self.at_frozen_clue("P3", 20)
        actor = run.session["character"]
        self.assertEqual(actor["hp"], actor["max_hp"])
        self.assertEqual(actor["gold"], 15)
        self.assertEqual(run.location, "village_frozen_clue")
        self.assertEqual(run.rests[-1]["action"], "rest_at_refuge")

    def test_p3_does_not_rest_when_broke_and_p1_p2_never_detour(self):
        for prototype, gold in (("P3", 4), ("P2", 20), ("P1", 20)):
            with self.subTest(prototype=prototype):
                run = self.at_frozen_clue(prototype, gold)
                self.assertEqual(run.session["character"]["hp"], 1)
                self.assertEqual(run.session["character"]["gold"], gold)
                self.assertEqual(run.steps, [])

    def test_p3_paid_rest_only_below_threshold(self):
        run = self.run_for("P3", "village")
        actor = run.session["character"]
        actor.update(gold=20, hp=actor["max_hp"])
        run.paid_rest()
        self.assertEqual(actor["gold"], 20)
        actor["hp"] = 1
        run.paid_rest()
        self.assertEqual((actor["hp"], actor["gold"]), (actor["max_hp"], 15))
        p2 = self.run_for("P2", "village")
        p2.session["character"].update(gold=20, hp=1)
        p2.paid_rest()
        self.assertEqual(p2.session["character"]["gold"], 20)

    def test_p3_shopping_leaves_one_rest(self):
        run = self.run_for("P3", "forge")
        run.session["character"]["gold"] = 65
        run.shop_here()
        self.assertGreaterEqual(run.session["character"]["gold"], route_v2.REST_RESERVE_GOLD)
        self.assertEqual(route_v2.REST_RESERVE_GOLD, 10)

    def test_p2_shopping_unchanged(self):
        run = self.run_for("P2", "forge")
        run.session["character"]["attributes"]["end"] = 10
        run.session["character"]["gold"] = 65
        run.shop_here()
        self.assertIn("adamantite_armor", {p["item"] for p in run.purchases})
        self.assertEqual(run.session["character"]["gold"], 5)

    def test_robin_rule_and_scope(self):
        companions = {c["id"]: c for c in self.pack["companions"]}
        run = self.run_for("P3")
        for identifier, healing in (("fire_bat_dragon", True), ("paladin_liese", True), ("robin", False), ("mina", False)):
            run.session["companion"] = deepcopy(companions[identifier])
            self.assertEqual(run.has_healing_companion(), healing, identifier)
        self.assertTrue(run.prepared)
        for prototype in ("P0a", "P0b", "P1", "P2", "P2s", "P0g"):
            self.assertFalse(self.run_for(prototype).prepared, prototype)
        for variant in route_v2.PREPARED_VARIANTS:
            self.assertTrue(self.run_for("P2", branches={"coverage_variant": variant}).prepared, variant)


if __name__ == "__main__":
    unittest.main()
