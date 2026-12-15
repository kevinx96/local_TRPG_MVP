from __future__ import annotations

import json
import unittest
from copy import deepcopy
from pathlib import Path

from host import state
from host.scenario_context import current_action_choices, select_hybrid_prepared_turn
from scripts.balance.checkpoints import fresh_session
from scripts.scenario import absence_texts_062 as m062
from scripts.scenario.npc_combat import _absence_inventory

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "host/prompt/processed"
FORGE, LEGEND, INN, VALLEY = (m062.ABSENCE[path][1] for path in m062.ABSENCE)


def ids(choices):
    result = []
    for choice in choices:
        result.append(choice.get("id") or choice.get("action_id"))
        result += ids(choice.get("children", []))
    return result


class AbsenceTexts062Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = {name: state.load_scenario_pack(PROCESSED / name) for name in m062.PACKS}

    def session(self, name, location, gone=(), mode="full", **flags):
        session = fresh_session(deepcopy(self.packs[name]), "hero")
        # The hybrid pack restricts scene jumps; place the session directly.
        scene = next(entry["scene_id"] for entry in session["scenario_pack"]["locations"] if entry["id"] == location)
        session["world_state"].update(scene_id=scene, location_id=location)
        session["needs_opening"] = False
        session["gm_mode"] = mode
        session["flags"].update({f"npc_gone_{identifier}": True for identifier in gone}, **flags)
        return session

    def act(self, session, action_id):
        action = state.resolve_action(session, action_id=action_id)
        self.assertTrue(state.action_requirement_status(action, session)[0], action_id)
        return state.apply_action_result(session, action, {"rolls": []})

    def test_legend_turn_when_only_the_elder_is_gone(self):
        for name in m062.PACKS:
            session = self.session(name, "inn", ["elder"], mode="semi")
            self.assertIn("ask_ian_legend", ids(current_action_choices(session)))
            session["last_action_result"] = {"action_id": "ask_ian_legend", "outcome": "success", "source_location_id": "inn"}
            self.assertEqual(select_hybrid_prepared_turn(session, "")["draft"]["gm_text"], LEGEND)
            for gone in (["ian"], ["ian", "elder"]):
                self.assertNotIn("ask_ian_legend", ids(current_action_choices(self.session(name, "inn", gone))))

    def test_opening_turns_in_semi_mode(self):
        name = "dragon_rpg_hybrid.json"
        for location, gone, text, expected in (("forge", ["blacksmith"], "鍛冶屋へ向かう", FORGE),
                                               ("inn", ["ian"], "宿屋へ向かう", INN), ("inn", ["robin"], "宿屋へ向かう", INN),
                                               ("inn", ["ian", "robin"], "宿屋へ向かう", INN)):
            with self.subTest(location=location, gone=gone):
                session = self.session(name, location, gone, mode="semi")
                session["last_action_result"] = {"action_id": "go_" + location, "outcome": "neutral",
                                                 "source_location_id": "castle_town"}
                turn = select_hybrid_prepared_turn(session, text)
                self.assertEqual(turn["id"], location + "_opening")
                self.assertEqual(turn["draft"]["gm_text"], expected)

    def test_leaving_the_village_without_the_elder(self):
        for name in m062.PACKS:
            session = self.session(name, "village", ["elder", "riku"])
            self.assertEqual(self.act(session, "go_dragon_valley")["result_text"].split("\n")[0], VALLEY)

    def test_exits_shown_only_while_absent_use_the_new_texts(self):
        for name in m062.PACKS:
            for location, identifier, action_id in (("ian_ice_katana_aftermath", "ian", "leave_without_ian"),
                                                    ("goblin_fort_chest_choice", "lost_goblin", "leave_without_goblin")):
                with self.subTest(name=name, action=action_id):
                    session = self.session(name, location, [identifier])
                    text = self.act(session, action_id)["result_text"]
                    self.assertTrue(text.startswith(m062.EXIT_TEXTS[(location, action_id)]))
                    self.assertNotIn("もうここにはいない", text)

    def test_scanner_does_not_inventory_the_exit_texts(self):
        for name in m062.PACKS:
            pack = json.loads((PROCESSED / name).read_text(encoding="utf-8"))
            _absence_inventory(pack)
            self.assertFalse({entry["text"] for entry in pack["npc_absence_texts"]} & set(m062.EXIT_TEXTS.values()))

    def test_robin_lock_needs_robin(self):
        for name in m062.PACKS:
            self.assertNotIn("robin_picks_lock", ids(current_action_choices(
                self.session(name, "mansion_garden", ["robin"], recruited_robin=True))))
            session = self.session(name, "mansion_garden", recruited_robin=True, mansion_alert=True)
            self.assertIn("robin_picks_lock", ids(current_action_choices(session)))
            self.act(session, "robin_picks_lock")
            self.assertEqual(state.current_location_id(session), "mansion_corridor")
            self.assertFalse(session["flags"].get("mansion_alert"))

    def test_guardian_letter_needs_liese(self):
        for name in m062.PACKS:
            self.assertNotIn("request_guardian_letter", ids(current_action_choices(
                self.session(name, "oaksdawn_hq", ["liese"], heard_guardian_refusal=True))))
            session = self.session(name, "oaksdawn_hq", heard_guardian_refusal=True)
            self.assertIn("request_guardian_letter", ids(current_action_choices(session)))
            self.act(session, "request_guardian_letter")
            self.assertIn("守護団の推薦状", [item["name"] for item in session["character"]["inventory"]])

    def test_rows_are_drafts_and_migration_is_idempotent(self):
        for name in m062.PACKS:
            pack = json.loads((PROCESSED / name).read_text(encoding="utf-8"))
            self.assertEqual(m062.migrate(pack), pack)
            rows = {entry["path"]: entry for entry in pack["npc_absence_texts"]}
            for path, (_keys, text) in m062.ABSENCE.items():
                if path in m062.HYBRID_ONLY and name == "dragon_rpg.json":
                    self.assertNotIn(path, rows)
                    continue
                self.assertEqual((rows[path]["status"], rows[path]["replacement"]), ("draft", text))


if __name__ == "__main__":
    unittest.main()
