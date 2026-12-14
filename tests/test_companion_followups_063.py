from __future__ import annotations

import json
import subprocess
import unittest
from copy import deepcopy
from pathlib import Path

from host import free_actions, state
from host.scenario_context import current_action_choices, select_hybrid_prepared_turn, select_scenario_context
from scripts.balance.checkpoints import fresh_session
from scripts.scenario import absence_texts_062 as m062
from scripts.scenario import companion_followups_063 as m063

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "host/prompt/processed"
HYBRID = "dragon_rpg_hybrid.json"
T = m063.TEXTS
# key, location, action id, companion id
VISITS = (("liese", "oaksdawn_chapel", "visit_liese_after_escape", "paladin_liese"),
          ("elio", "oaksdawn_inn", "visit_elio_after_escape", "hydromancer_elio"),
          ("robin", "inn", "visit_robin_after_escape", "robin"))
QUEST_DEFAULT = ("「決まりね」ロビンは弓を背負い直して立ち上がった。「近道を知ってるの。ついてきて」"
                 "彼女の案内で森の獣道を抜けると、木々の間にゴブリンの砦が黒くそびえていた。")


def ids(choices):
    result = []
    for choice in choices:
        result.append(choice.get("id") or choice.get("action_id"))
        result += ids(choice.get("children", []))
    return result


class CompanionFollowups063Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = {name: state.load_scenario_pack(PROCESSED / name) for name in m063.PACKS}

    def session(self, name, location, mode="full", **flags):
        session = fresh_session(deepcopy(self.packs[name]), "hero")
        self.move(session, location)
        session["needs_opening"] = False
        session["gm_mode"] = mode
        session["flags"].update(flags)
        return session

    @staticmethod
    def move(session, location):
        # The hybrid pack restricts scene jumps; place the session directly.
        scene = next(entry["scene_id"] for entry in session["scenario_pack"]["locations"] if entry["id"] == location)
        session["world_state"].update(scene_id=scene, location_id=location)

    def act(self, session, action_id):
        action = state.resolve_action(session, action_id=action_id)
        self.assertTrue(state.action_requirement_status(action, session)[0], action_id)
        return state.apply_action_result(session, action, {"rolls": []})

    def escaped(self, name, key, companion, location, **flags):
        session = self.session(name, "xanxus_ultimatum", **{f"recruited_{key}": True})
        state._set_companion(session, companion)
        self.act(session, f"refuse_xanxus_with_{key}")
        self.assertTrue(session["flags"][f"xanxus_escape_{key}"])
        self.assertFalse(session.get("companion"))
        self.move(session, location)
        session["flags"].update(flags)
        return session

    def visible(self, session, action_id):
        return action_id in ids(current_action_choices(session))

    def test_hidden_unless_she_left_after_the_escape(self):
        for name in m063.PACKS:
            for key, location, action_id, companion in VISITS:
                with self.subTest(name=name, action=action_id):
                    self.assertFalse(self.visible(self.session(name, location), action_id))
                    in_party = self.session(name, location, **{f"recruited_{key}": True})
                    state._set_companion(in_party, companion)
                    self.assertFalse(self.visible(in_party, action_id))
                    gone = self.escaped(name, key, companion, location, **{f"npc_gone_{key}": True})
                    self.assertFalse(self.visible(gone, action_id))

    def test_visit_once_with_default_text_and_no_effects(self):
        for name in m063.PACKS:
            for key, location, action_id, companion in VISITS:
                with self.subTest(name=name, action=action_id):
                    session = self.escaped(name, key, companion, location)
                    self.assertTrue(self.visible(session, action_id))
                    before = deepcopy((session["character"], state.current_location_id(session)))
                    result = self.act(session, action_id)
                    self.assertEqual(result["result_text"], T[f"{key}.result"])
                    self.assertEqual(before, (session["character"], state.current_location_id(session)))
                    action = state.resolve_action(session, action_id=action_id)
                    self.assertEqual(action["effects"], [])
                    # once: the engine keeps the button but marks it done (完了済み) and refuses it.
                    self.assertFalse(state.action_requirement_status(action, session)[0])

    def test_after_the_red_dragon(self):
        for name in m063.PACKS:
            for flag in ("defeated_ignis", "ignis_purified"):
                for key, location, action_id, companion in VISITS:
                    with self.subTest(name=name, flag=flag, action=action_id):
                        session = self.escaped(name, key, companion, location, **{flag: True})
                        if key == "robin":
                            self.assertFalse(self.visible(session, action_id))
                            continue
                        self.assertTrue(self.visible(session, action_id))
                        self.assertEqual(self.act(session, action_id)["result_text"], T[f"{key}.postgame"])

    def test_robin_visit_is_a_child_of_robin_talk(self):
        for name in m063.PACKS:
            inn = next(entry for entry in self.packs[name]["locations"] if entry["id"] == "inn")
            parent = next(entry for entry in inn["actions"] if entry["id"] == "ask_robin")
            self.assertIn("visit_robin_after_escape", [child["id"] for child in parent["children"]])

    def test_robin_quest_text_after_she_left(self):
        for name in m063.PACKS:
            for escaped, expected in ((False, QUEST_DEFAULT), (True, T["robin_quest.escaped"])):
                with self.subTest(name=name, escaped=escaped):
                    session = self.session(name, "inn", recruited_robin=True, xanxus_escape_robin=escaped)
                    result = self.act(session, "accept_robin_goblin_quest")
                    self.assertEqual(result["result_text"].split("\n")[0], expected)
                    self.assertEqual(state.current_location_id(session), "goblin_fort")

    def test_inn_turns_reached_by_free_input(self):
        for turn_id, words, outcome in (("ask_ian_advice", "邪竜を倒すアドバイスを求める", None),
                                        ("ask_ian_legend_fail", "強力な氷属性武器の伝説について聞く", False),
                                        ("invite_robin_success", "パーティに勧誘する", True),
                                        ("invite_robin_fail", "パーティに勧誘する", False)):
            npc_id, replacement = m063.INN_ABSENCE[turn_id]
            turn = next(entry for entry in next(location for location in self.packs[HYBRID]["locations"]
                                                if location["id"] == "inn")["hybrid"]["prepared_turns"]
                        if entry["id"] == turn_id)
            for gone, expected in ((False, turn["draft"]["gm_text"]), (True, replacement)):
                with self.subTest(turn=turn_id, gone=gone):
                    session = self.session(HYBRID, "inn", mode="semi", **{f"npc_gone_{npc_id}": gone})
                    if outcome is not None:
                        session["dice_log"] = [{"dc": 10, "total": 15 if outcome else 3}]
                    selected = select_hybrid_prepared_turn(session, words)
                    self.assertEqual(selected["id"], turn_id)
                    self.assertEqual(selected["draft"]["gm_text"], expected)

    def test_rows_and_idempotence(self):
        for name in m063.PACKS:
            pack = json.loads((PROCESSED / name).read_text(encoding="utf-8"))
            self.assertEqual(m063.migrate(pack), pack)
            self.assertEqual(m062.migrate(pack), pack)
            self.assertEqual(m063.migrate(m062.migrate(pack)), pack)
            texts = {entry["text"] for entry in pack["npc_absence_texts"]}
            self.assertTrue({T["liese.result"], T["elio.result"], T["robin.result"]} <= texts)
            drafts = {entry["replacement"] for entry in pack["npc_absence_texts"] if entry["status"] == "draft"}
            for path, (_keys, text) in m062.ABSENCE.items():
                if name == HYBRID or path not in m062.HYBRID_ONLY:
                    self.assertIn(text, drafts)
            inn_rows = set(drafts) & {value[1] for value in m063.INN_ABSENCE.values()}
            self.assertEqual(len(inn_rows), 2 if name == HYBRID else 0)

    def present(self, session, npc_id):
        """Present per the free-action planner (location npc_ids + npc_requirements + not gone).

        The GM context applies the same filter but also caps matched NPCs per scene, so it may only
        ever show a subset of the planner's list."""
        in_context = npc_id in [record["id"] for record in select_scenario_context(session)["matched"]["npcs"]]
        plan = json.loads(free_actions.build_plan_messages(session, "見回す")[1]["content"])
        in_plan = npc_id in [record["id"] for record in plan["npcs"]]
        self.assertFalse(in_context and not in_plan)
        if npc_id != "robin":
            self.assertEqual(in_context, in_plan)
        return in_plan

    def test_presence_after_the_escape(self):
        for name in m063.PACKS:
            for key, location, _action_id, companion in VISITS:
                with self.subTest(name=name, npc=key):
                    self.assertTrue(self.present(self.session(name, location), key))
                    in_party = self.session(name, location, **{f"recruited_{key}": True})
                    state._set_companion(in_party, companion)
                    self.assertEqual(self.present(in_party, key), key == "robin")
                    self.assertTrue(self.present(self.escaped(name, key, companion, location), key))
                    gone = self.escaped(name, key, companion, location, **{f"npc_gone_{key}": True})
                    self.assertFalse(self.present(gone, key))

    def test_presence_does_not_reopen_other_actions(self):
        for name in m063.PACKS:
            for key, location, action_id, companion in VISITS[:2]:
                with self.subTest(name=name, npc=key):
                    session = self.escaped(name, key, companion, location, laid_battlefield_to_rest=True)
                    before = deepcopy(session)
                    record = next(entry for entry in before["scenario_pack"]["locations"] if entry["id"] == location)
                    record["npc_requirements"][key] = {"not_flag": f"recruited_{key}"}
                    self.assertEqual(ids(current_action_choices(session)), ids(current_action_choices(before)))
                    self.assertIn(action_id, ids(current_action_choices(session)))

    def test_balance_scripts_do_not_name_the_new_actions(self):
        found = subprocess.run(["git", "grep", "-l", "-e", "visit_liese_after_escape", "-e", "visit_elio_after_escape",
                                "-e", "visit_robin_after_escape", "--", "scripts/balance"],
                               cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(found.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
