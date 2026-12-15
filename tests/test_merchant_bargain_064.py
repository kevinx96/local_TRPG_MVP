from __future__ import annotations

import json
import unittest
from copy import deepcopy
from pathlib import Path

from host import app, combat, free_actions, maps, state
from scripts.playtest.explore import flatten, offline_runtime
from scripts.scenario import merchant_bargain_064 as m064

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "host/prompt/processed"
CHARACTERS = m064.CHARACTERS
MODES = (("auto", "dragon_rpg.json"), ("semi", "dragon_rpg_hybrid.json"))
STATE_KEYS = ("flags", "world_state", "character")


def snapshot(session_id):
    session = state.load_session(session_id)
    return deepcopy({key: session.get(key) for key in STATE_KEYS})


def _paths(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for key in set(a) | set(b):
            yield from _paths(a.get(key), b.get(key), f"{path}/{key}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for index, (x, y) in enumerate(zip(a, b)):
            label = x.get("id", index) if isinstance(x, dict) else index
            yield from _paths(x, y, f"{path}/{label}")
    elif a != b:
        yield path


class MerchantBargain064Tests(unittest.TestCase):
    def new(self, character, mode, gold=100, **flags):
        session_id = app.api_create_session(app.CreateSessionRequest(
            character_id=character, character={"name": "テスト"}, gm_mode=mode))["id"]
        self.goto(session_id, "alley_night", gold=gold, **flags)
        return session_id

    @staticmethod
    def goto(session_id, location, gold=None, **flags):
        session = state.load_session(session_id)
        scene = next(entry["scene_id"] for entry in session["scenario_pack"]["locations"] if entry["id"] == location)
        session["world_state"] = {"scene_id": scene, "location_id": location}
        session["flags"].update(flags)
        if gold is not None:
            session["character"]["gold"] = gold
        session["choices"] = []
        session.pop("needs_opening", None)
        state.save_session(session)

    @staticmethod
    def turn(session_id, action_id):
        try:
            app.api_turn(session_id, app.TurnRequest(text=action_id, action_id=action_id))
            return True
        except Exception:
            return False

    @staticmethod
    def choices(session_id):
        public = state.public_session(state.load_session(session_id))
        return {choice.get("id") or choice.get("action_id"): choice for choice, _ in flatten(public["choices"])}

    def location(self, session_id):
        return state.current_location_id(state.load_session(session_id))

    def accepted(self, character, mode):
        session_id = self.new(character, mode)
        for action_id in (f"hear_curse_offer_{character}", f"accept_curse_offer_{character}"):
            self.assertTrue(self.turn(session_id, action_id), action_id)
        self.assertTrue(state.load_session(session_id)["flags"].get("curse_bargain_pending"))
        return session_id

    def map_moves(self, session_id):
        public = maps.public_maps(state.load_session(session_id))
        current = next(m for m in public["maps"] if m["id"] == public["current_map_id"])
        here = next(node["id"] for node in current["nodes"] if node["current"])
        return {edge["to"] if edge["from"] == here else edge["from"] for edge in current["edges"] if here in (edge["from"], edge["to"])}

    def test_g1_no_way_out_while_unsettled(self):
        for mode, _name in MODES:
            for character in CHARACTERS:
                with self.subTest(mode=mode, character=character), offline_runtime(1):
                    session_id = self.accepted(character, mode)
                    choices = self.choices(session_id)
                    self.assertIn(f"pay_curse_price_{character}", choices)
                    self.assertIn("betray_cursed_merchant", choices)
                    self.assertNotIn("leave_night_alley", choices)
                    blocked = choices[m064.BLOCKED_ID]
                    self.assertIs(blocked["enabled"], False)
                    self.assertEqual(blocked["disabled_reason"], m064.BLOCKED_REASON)
                    # A refused action leaves position and flags untouched (the API logs, it does not raise).
                    before = snapshot(session_id)
                    self.turn(session_id, "leave_night_alley")
                    self.turn(session_id, m064.BLOCKED_ID)
                    moves = self.map_moves(session_id)
                    self.assertTrue(moves)
                    for node in moves:
                        try:
                            app.api_map_move(session_id, app.MapMoveRequest(node_id=node))
                        except Exception:
                            pass
                    after = snapshot(session_id)
                    self.assertEqual(before["world_state"], after["world_state"])
                    self.assertEqual(before["flags"], after["flags"])
                    self.assertEqual(self.location(session_id), "alley_night")

    def settled_states(self, character, mode):
        yield "never_heard", self.new(character, mode), "castle_town"
        heard = self.new(character, mode)
        self.assertTrue(self.turn(heard, f"hear_curse_offer_{character}"))
        yield "heard_only", heard, "castle_town"
        paid = self.accepted(character, mode)
        self.assertTrue(self.turn(paid, f"pay_curse_price_{character}"))
        self.assertEqual(self.location(paid), "alley_after")
        self.goto(paid, "alley_night")
        yield "paid", paid, "castle_town"
        betrayed = self.accepted(character, mode)
        self.assertTrue(self.turn(betrayed, "betray_cursed_merchant"))
        session = state.load_session(betrayed)
        for enemy in session["combat"]["enemies"]:
            enemy["hp"] = 0
        state.save_session(session)
        app.api_combat_action(betrayed, app.CombatActionRequest(action_type="defend"))
        if combat.combat_needs_resolution(state.load_session(betrayed)):
            app.api_combat_resolve(betrayed)
        self.assertEqual(self.location(betrayed), "alley_after")
        self.goto(betrayed, "alley_night")
        yield "betrayed_and_won", betrayed, "castle_town"
        yield "returned_to_capital", self.new(character, mode, returned_to_capital=True), "festival_town"

    def test_g2_exit_unchanged_when_settled(self):
        for mode, _name in MODES:
            for character in CHARACTERS:
                with offline_runtime(1):
                    for label, session_id, destination in self.settled_states(character, mode):
                        with self.subTest(mode=mode, character=character, state=label):
                            choices = self.choices(session_id)
                            self.assertIn("leave_night_alley", choices)
                            self.assertIsNot(choices["leave_night_alley"].get("enabled"), False)
                            self.assertNotIn(m064.BLOCKED_ID, choices)
                            self.assertTrue(self.turn(session_id, "leave_night_alley"))
                            self.assertEqual(self.location(session_id), destination)

    def test_g3_both_ways_to_settle_work(self):
        for mode, _name in MODES:
            for character in CHARACTERS:
                with self.subTest(mode=mode, character=character), offline_runtime(1):
                    paying = self.accepted(character, mode)
                    self.assertTrue(self.turn(paying, f"pay_curse_price_{character}"))
                    self.assertTrue(state.load_session(paying)["flags"].get("curse_price_paid"))
                    self.assertEqual(self.location(paying), "alley_after")
                    betraying = self.accepted(character, mode)
                    self.assertTrue(self.turn(betraying, "betray_cursed_merchant"))
                    self.assertTrue(state.load_session(betraying).get("combat"))
            with self.subTest(mode=mode, hero_without_sword=True), offline_runtime(1):
                session_id = self.accepted("hero", mode)
                session = state.load_session(session_id)
                session["character"]["inventory"] = [item for item in session["character"]["inventory"]
                                                     if item.get("name") != "鉄の剣"]
                state.save_session(session)
                choices = self.choices(session_id)
                self.assertIs(choices["pay_curse_price_hero"]["enabled"], False)
                self.assertIsNot(choices["betray_cursed_merchant"].get("enabled"), False)
                before = snapshot(session_id)
                self.turn(session_id, "pay_curse_price_hero")
                after = snapshot(session_id)
                self.assertEqual((before["flags"], before["world_state"]), (after["flags"], after["world_state"]))
                self.assertFalse(after["flags"].get("curse_price_paid"))
                self.assertTrue(self.turn(session_id, "betray_cursed_merchant"))

    def test_g4_merchant_cannot_be_attacked(self):
        for mode, _name in MODES:
            for character in CHARACTERS:
                with self.subTest(mode=mode, character=character), offline_runtime(1):
                    session_id = self.new(character, mode)
                    self.assertTrue(self.turn(session_id, f"hear_curse_offer_{character}"))
                    session = state.load_session(session_id)
                    result = free_actions.adjudicate(session, dict(
                        kind="interact", action_id="", operation="attack", target_id="suspicious_merchant",
                        item_id="", advance=False, approach="攻撃する", reply=""))
                    self.assertEqual(result["text"], m064.MERCHANT_BLOCKED)
                    self.assertFalse(session.get("pending_npc_attack"))
                    self.assertFalse(session.get("combat"))
                    self.assertFalse(session["flags"].get("npc_gone_suspicious_merchant"))
                    state.save_session(session)
                    for action_id in (f"accept_curse_offer_{character}", "buy_white_scale", "see_through_merchant"):
                        self.assertTrue(self.turn(session_id, action_id), action_id)
                    self.assertIn("白い竜鱗", [item["name"] for item in state.load_session(session_id)["character"]["inventory"]])

    def test_g4_other_npc_categories_unchanged(self):
        from scripts.scenario import npc_combat as migration

        for _mode, name in MODES:
            pack = json.loads((PROCESSED / name).read_text(encoding="utf-8"))
            rebuilt = deepcopy(pack)
            migration.apply(rebuilt)
            current = {npc["id"]: npc["npc_combat"]["category"] for npc in pack["npcs"]}
            before = {npc["id"]: npc["npc_combat"]["category"] for npc in rebuilt["npcs"]}
            self.assertEqual(before.pop("suspicious_merchant"), "killable")
            self.assertEqual(current.pop("suspicious_merchant"), "protected")
            self.assertEqual(current, before)

    def test_g6_idempotent_identical_packs_and_only_spec_paths(self):
        packs = {name: json.loads((PROCESSED / name).read_text(encoding="utf-8")) for _mode, name in MODES}
        for name, pack in packs.items():
            self.assertEqual(m064.migrate(pack), pack, name)

        def touched(pack):
            alley = next(entry for entry in pack["locations"] if entry["id"] == "alley_night")
            ids = {"leave_night_alley", m064.BLOCKED_ID, "pay_curse_price_hero",
                   *(f"accept_curse_offer_{character}" for character in CHARACTERS)}
            return ([entry for entry in alley["actions"] if entry["id"] in ids],
                    next(npc for npc in pack["npcs"] if npc["id"] == "suspicious_merchant")["npc_combat"])
        first, second = packs.values()
        self.assertEqual(touched(first), touched(second))

        for name, pack in packs.items():
            alley = next(entry for entry in pack["locations"] if entry["id"] == "alley_night")
            actions = {entry["id"]: entry for entry in alley["actions"]}
            self.assertEqual(actions["leave_night_alley"]["visible_requirements"], m064.SETTLED)
            self.assertEqual(actions[m064.BLOCKED_ID]["visible_requirements"], m064.UNSETTLED)
            for key in ("npc_id", "intent_keywords", "guidance"):
                self.assertNotIn(key, actions[m064.BLOCKED_ID])
            for key in ("text", "preview", "risk", "portrait_image"):
                self.assertEqual(actions[m064.BLOCKED_ID][key], actions["leave_night_alley"][key])
            order = [entry["id"] for entry in alley["actions"]]
            self.assertEqual(order.index(m064.BLOCKED_ID), order.index("leave_night_alley") + 1)
            self.assertEqual(actions["pay_curse_price_hero"]["requirements"], {"has_item": "鉄の剣"})
            for character in CHARACTERS:
                self.assertEqual(actions[f"accept_curse_offer_{character}"]["preview"], m064.ACCEPT_PREVIEW)

    def test_g6_chain_replay_matches_the_stored_packs(self):
        from scripts.scenario import npc_combat as migration
        from scripts.scenario.chain_tail import TAIL, replay_after_052
        from scripts.scenario.holy_sword_049 import migrate as holy_sword
        from scripts.scenario.levels_skills_v2 import migrate as levels
        from scripts.scenario.mina_reborrow_055 import migrate as mina_reborrow
        from scripts.scenario.normal_tuning_052 import migrate as normal_tuning
        from scripts.scenario.spring_postgame import apply as apply_spring_postgame
        from scripts.scenario.status_content_054 import migrate as status_content

        self.assertIs(TAIL[-1], m064)
        for _mode, name in MODES:
            with self.subTest(pack=name):
                pack = json.loads((PROCESSED / name).read_text(encoding="utf-8"))
                before = deepcopy(pack)
                migration.apply(pack)
                apply_spring_postgame(pack)
                pack = normal_tuning(mina_reborrow(holy_sword(levels(pack))))
                pack = normal_tuning(status_content(pack))
                for module in TAIL[:-1]:
                    pack = module.migrate(pack)
                order = {(e["entity"], e["id"], e["path"]): i for i, e in enumerate(before["difficulty_overlays"]["normal"])}
                pack["difficulty_overlays"]["normal"].sort(key=lambda e: order.get((e["entity"], e["id"], e["path"]), len(order)))
                self.assertEqual(before, m064.migrate(pack))
                self.assertEqual(before, replay_after_052(m064.migrate(pack)))
                changed = set(_paths(pack, before))
                self.assertTrue(changed)
                allowed = {"/npcs/suspicious_merchant/npc_combat/category",
                           "/npcs/suspicious_merchant/npc_combat/blocked_text", "/locations/alley_night/actions"}
                # On replay npc_combat tags the new button with the merchant as owner; 064 removes it again.
                blocked_path = f"/locations/alley_night/actions/{m064.BLOCKED_ID}/"
                self.assertEqual({path for path in changed - allowed if not path.startswith(blocked_path)}, set())


if __name__ == "__main__":
    unittest.main()
