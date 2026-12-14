from __future__ import annotations

import json
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from host import free_actions, state
from host.difficulty import apply_difficulty, numeric_snapshot
from host.scenario_context import current_actions_for_session, select_hybrid_prepared_turn
from scripts.balance import checkpoints
from scripts.scenario import normal_tuning_052, story_polish_058 as story

ROOT = Path(__file__).resolve().parents[1]
PACK_ROOT = ROOT / "host/prompt/processed"
T = story.TEXTS
S1_IDS = [row[0] for row in story.S1_ROUTES]
HOLY = story.HOLY_WATER_ID
OTHER_ACTION_IDS = ["ask_king_allies", "inspect_ransacked_room", "ask_general_valley", "ask_festival_guard",
                    "ask_refugee_miner"]
OBJECT_IDS = ["royal_guards", "oak_sun_crest", "drifted_pack", "charred_shields", "nest_frost_streak",
              "watch_log_board", "triumph_petals", "waving_general", "mansion_hill"]
RESCUE_UNAVAILABLE = {"any": [{"not_flag": "warlock_rescue_available"}, {"flag": "npc_gone_warlock"},
                              {"flag": "npc_gone_blue_robed_mage"}]}


def actions(pack):
    def walk(rows, location_id):
        for row in rows or []:
            yield location_id, row
            yield from walk(row.get("children"), location_id)
    return {row["id"]: (location_id, row) for location in pack["locations"]
            for location_id, row in walk(location.get("actions"), location["id"])}


def objects(pack):
    return {row["id"]: (location["id"], row) for location in pack["locations"] for row in location.get("objects", [])}


class StoryPolish058Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = {name: json.loads((PACK_ROOT / name).read_text(encoding="utf-8")) for name in story.PACKS}
        cls.pack = state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO)

    def session(self, location, flags=None, companion=None, character="hero"):
        value = checkpoints.fresh_session(deepcopy(self.pack), character)
        value["world_state"] = {"scene_id": next(l for l in value["scenario_pack"]["locations"]
                                                 if l["id"] == location)["scene_id"], "location_id": location}
        value["flags"].update(flags or {})
        if companion:
            state._set_companion(value, companion)
        return value

    def visible(self, session):
        executable, _ = state._intent_action_surfaces(session, current_actions_for_session(session))
        return {row["id"] for row in executable if state.action_requirement_status(row, session)[0]}

    def run_action(self, session, action_id):
        action = state.resolve_action(session, action_id=action_id)
        self.assertIsNotNone(action, action_id)
        self.assertTrue(state.action_requirement_status(action, session)[0], action_id)
        return state.apply_action_result(session, action, {})

    def observe(self, session, target):
        plan = dict(kind="interact", operation="observe", target_id=target, item_id="", action_id="",
                    advance=False, approach="観察する", reply="")
        with patch.object(state.random, "randint", return_value=20):
            return free_actions.adjudicate(session, plan)

    # Migration contract -------------------------------------------------------------
    def test_migration_is_idempotent_and_last_in_chain(self):
        for name, pack in self.raw.items():
            with self.subTest(pack=name):
                self.assertEqual(story.migrate(pack), pack)
                self.assertEqual(normal_tuning_052.migrate(pack), pack)

    def test_both_packs_carry_identical_058_content(self):
        first, second = (self.raw[name] for name in story.PACKS)
        for ids, index in ((S1_IDS + [HOLY] + OTHER_ACTION_IDS + ["postgame_chat_robin"], actions), (OBJECT_IDS, objects)):
            self.assertEqual({k: v for k, v in index(first).items() if k in ids},
                             {k: v for k, v in index(second).items() if k in ids})
        self.assertEqual(first["epilogues"], second["epilogues"])
        for section, identifier in (("status_defs", "mana_veil"), ("items", "grey_dragon_scale")):
            pick = lambda pack: next(r for r in pack[section] if r["id"] == identifier)
            self.assertEqual(pick(first), pick(second))

    def test_migration_did_something(self):
        for name, pack in self.raw.items():
            with self.subTest(pack=name):
                present = actions(pack)
                self.assertGreaterEqual(len([i for i in S1_IDS + [HOLY] + OTHER_ACTION_IDS if i in present]), 10)
                self.assertEqual(len([i for i in OBJECT_IDS if i in objects(pack)]), 9)
                ids = [entry["id"] for entry in pack["epilogues"]]
                self.assertEqual(len([i for i in story.NEW_EPILOGUE_IDS if i in ids]), 20)
                self.assertEqual(len(ids), 41)
                self.assertEqual(len(ids), len(set(ids)))

    def test_simulator_constraints(self):
        for name, pack in self.raw.items():
            index = actions(pack)
            self.assertEqual(index["refuse_xanxus_without_rescue"][1], {
                "id": "refuse_xanxus_without_rescue", "text": "死んでも従わない", "preview": "ザンザスの要求を拒絶します",
                "risk": "判定不要", "intent_keywords": ["死んでも従わない"],
                "effects": [{"game_over": {"reason": "ザンザスの要求を拒み、その炎に焼き尽くされました。",
                                           "ending": "defied_xanxus"}}],
                "portrait_image": "/static/images/npc_xanxus.png", "risk_source": "action",
                "visible_requirements": RESCUE_UNAVAILABLE})
            for identifier in S1_IDS + [HOLY] + OTHER_ACTION_IDS:
                self.assertNotIn("hazard", index[identifier][1], identifier)
            # Same requirement/cost shape as cleanse_fire_seed, so only registered numeric paths are used.
            cleanse, holy = index["cleanse_fire_seed"][1], index[HOLY][1]
            self.assertEqual(holy["requirements"], cleanse["requirements"])
            self.assertEqual(holy["effects"][0]["branch"]["requirements"], cleanse["effects"][0]["branch"]["requirements"])
            self.assertEqual(holy["effects"][0]["branch"]["else"], cleanse["effects"][0]["branch"]["else"])
            self.assertEqual(holy["effects"][0]["branch"]["then"][0], cleanse["effects"][0]["branch"]["then"][0])
            self.assertNotIn("2", holy["text"] + holy["preview"].replace("MP6", ""))

    def test_baby_freeze_gained_only_058_leaves(self):
        frozen = json.loads(story.FREEZE.read_text(encoding="utf-8"))
        for name, pack in self.raw.items():
            snapshot = numeric_snapshot(apply_difficulty(pack, "baby"))
            self.assertEqual(snapshot, frozen[name])
            self.assertEqual(story.update_baby_freeze({name: pack}, frozen)[name], frozen[name])
            self.assertEqual(frozen[name]["locations"]["xanxus_ultimatum"][
                "actions.@id=refuse_xanxus_with_gald.effects.@shape="
                "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a.gold_change"], -30)
            self.assertEqual(frozen[name]["locations"]["cave_waterway"]["objects.@id=oak_sun_crest.observe_reveals.roll.dc"], 10)

    # S1 ------------------------------------------------------------------------------
    def test_s1_routes_appear_only_when_the_warlock_cannot_rescue(self):
        cases = {
            "refuse_xanxus_with_robin": ({}, "robin"),
            "refuse_xanxus_with_liese": ({"recruited_liese": True}, "paladin_liese"),
            "refuse_xanxus_with_elio": ({"recruited_elio": True}, "hydromancer_elio"),
            "refuse_xanxus_with_gald": ({"saved_gald": True}, None),
        }
        for identifier, (flags, companion) in cases.items():
            with self.subTest(route=identifier):
                session = self.session("xanxus_ultimatum", flags, companion)
                shown = self.visible(session)
                self.assertIn(identifier, shown)
                self.assertIn("refuse_xanxus_without_rescue", shown)
                self.assertNotIn("refuse_xanxus_with_rescue", shown)
                session["flags"]["warlock_rescue_available"] = True
                shown = self.visible(session)
                self.assertNotIn(identifier, shown)
                self.assertIn("refuse_xanxus_with_rescue", shown)
                session["flags"]["npc_gone_blue_robed_mage"] = True
                self.assertIn(identifier, self.visible(session))
                bare = self.session("xanxus_ultimatum")
                self.assertNotIn(identifier, self.visible(bare))
        gald = self.session("xanxus_ultimatum", {"saved_gald": True, "npc_gone_gald": True})
        self.assertNotIn("refuse_xanxus_with_gald", self.visible(gald))
        # With nothing to call on, only the bad ending (and obedience) remain.
        self.assertEqual(self.visible(self.session("xanxus_ultimatum")),
                         {"accept_xanxus_fire_seed", "refuse_xanxus_without_rescue"})

    def test_s1_route_effects_and_escape_to_the_nest(self):
        cases = {
            "refuse_xanxus_with_robin": ({}, "robin", "xanxus_escape_robin"),
            "refuse_xanxus_with_liese": ({"recruited_liese": True}, "paladin_liese", "xanxus_escape_liese"),
            "refuse_xanxus_with_elio": ({"recruited_elio": True}, "hydromancer_elio", "xanxus_escape_elio"),
            "refuse_xanxus_with_gald": ({"saved_gald": True}, None, "xanxus_escape_gald"),
        }
        for identifier, (flags, companion, flag) in cases.items():
            with self.subTest(route=identifier):
                session = self.session("xanxus_confrontation", flags, companion)
                session["character"]["gold"] = 50
                checkpoints.replay_step(session, "ambush_xanxus:failure")
                checkpoints.replay_step(session, "@defeat")
                self.assertEqual(state.current_location_id(session), "xanxus_ultimatum")
                result = self.run_action(session, identifier)
                key = identifier.rsplit("_", 1)[1]
                self.assertEqual(result["result_text"], T[f"{key}.result"])
                self.assertEqual(state.current_location_id(session), "village_frozen_clue")
                self.assertTrue(session["flags"][flag] and session["flags"]["escaped_xanxus"])
                self.assertIsNone(session.get("companion"))
                self.assertEqual(session["character"]["gold"], 20 if key == "gald" else 50)
                for step in ("skip_frozen_clue_after_xanxus", "@victory", "cross_lava_bridge:success"):
                    checkpoints.replay_step(session, step)
                self.assertEqual(state.current_location_id(session), "valley_nest_gate")
                self.assertTrue(session["flags"]["nest_event_seen"])
                for unset in ("accepted_fire_seed", "warlock_rescue_triggered", "warlock_defeated_xanxus", "defeated_xanxus"):
                    self.assertFalse(session["flags"].get(unset), unset)
                self.assertNotIn("火種", [item.get("name") for item in session["character"]["inventory"]])
                if key != "gald":
                    recruit = {"robin": "invite_robin", "liese": "recruit_liese_letter", "elio": "recruit_elio_gold"}[key]
                    self.assertIn(recruit, actions(self.raw["dragon_rpg.json"]))

    def test_s1_holy_water_route(self):
        water = lambda count: {"id": "holy_water", "name": "聖水", "quantity": count}
        cases = (("hero", [water(1)], 0, "holy_water.item"),
                 ("cleric", [water(2)], 0, "holy_water.item"),
                 ("cleric", [], 6, "holy_water.result"))
        for character, inventory, mp_cost, key in cases:
            with self.subTest(character=character, water=bool(inventory)):
                session = self.session("xanxus_confrontation", character=character)
                session["character"]["inventory"] = [i for i in session["character"]["inventory"]
                                                     if i.get("name") != "聖水"] + deepcopy(inventory)
                checkpoints.replay_step(session, "ambush_xanxus:failure")
                checkpoints.replay_step(session, "@defeat")
                self.assertIn(HOLY, self.visible(session))
                session["flags"]["warlock_rescue_available"] = True
                self.assertNotIn(HOLY, self.visible(session))
                session["flags"]["npc_gone_warlock"] = True
                mp = session["character"]["mp"] = max(session["character"].get("mp", 0), 6)
                before = sum(i.get("quantity", 1) for i in session["character"]["inventory"] if i.get("name") == "聖水")
                result = self.run_action(session, HOLY)
                self.assertEqual(result["result_text"], T[key])
                after = sum(i.get("quantity", 1) for i in session["character"]["inventory"] if i.get("name") == "聖水")
                self.assertEqual(before - after, 0 if mp_cost else 1)
                self.assertEqual(session["character"]["mp"], mp - mp_cost)
                self.assertEqual(state.current_location_id(session), "village_frozen_clue")
                self.assertTrue(session["flags"]["xanxus_escape_holy_water"] and session["flags"]["escaped_xanxus"])
                self.assertEqual(bool(session["flags"].get(story.HOLY_WATER_USED)), not mp_cost)
                for step in ("skip_frozen_clue_after_xanxus", "@victory", "cross_lava_bridge:success"):
                    checkpoints.replay_step(session, step)
                self.assertEqual(state.current_location_id(session), "valley_nest_gate")
                self.assertFalse(session["flags"].get("accepted_fire_seed"))
        hero = self.session("xanxus_ultimatum")
        hero["character"]["inventory"] = [i for i in hero["character"]["inventory"] if i.get("name") != "聖水"]
        self.assertNotIn(HOLY, self.visible(hero))
        cleric = self.session("xanxus_ultimatum", character="cleric")
        cleric["character"]["inventory"] = [i for i in cleric["character"]["inventory"] if i.get("name") != "聖水"]
        cleric["character"]["mp"] = 5
        action = state.resolve_action(cleric, action_id=HOLY)
        self.assertFalse(state.action_requirement_status(action, cleric)[0])
        # Semi mode picks its text after the water is gone, so it follows the branch marker.
        for used, key in ((True, "holy_water.item"), (False, "holy_water.result")):
            session = self.session("village_frozen_clue", {story.HOLY_WATER_USED: used})
            session["scenario_pack"] = deepcopy(state.load_scenario_pack(PACK_ROOT / "dragon_rpg_hybrid.json"))
            session["gm_mode"] = "semi"
            session["last_action_result"] = {"action_id": HOLY, "outcome": "neutral",
                                             "source_location_id": "xanxus_ultimatum", "state_delta": {}}
            self.assertEqual(select_hybrid_prepared_turn(session)["draft"]["gm_text"], T[key])

    def test_s1_hybrid_prepared_turns_match_result_text(self):
        for identifier in S1_IDS:
            session = self.session("village_frozen_clue")
            session["scenario_pack"] = deepcopy(state.load_scenario_pack(PACK_ROOT / "dragon_rpg_hybrid.json"))
            session["gm_mode"] = "semi"
            session["last_action_result"] = {"action_id": identifier, "outcome": "neutral",
                                             "source_location_id": "xanxus_ultimatum", "state_delta": {}}
            key = identifier.rsplit("_", 1)[1]
            self.assertEqual(select_hybrid_prepared_turn(session)["draft"]["gm_text"], T[f"{key}.result"])

    # S2 ------------------------------------------------------------------------------
    def test_s2_king_names_the_first_missing_ally(self):
        session = self.session("king_private_room")
        self.assertNotIn("ask_king_allies", self.visible(session))
        session["flags"]["king_trust"] = True
        self.assertIn("ask_king_allies", self.visible(session))
        session["flags"].update(mina_rescued=True, cleared_goblin_fort=True, noticed_general_frost=True)
        session["character"]["inventory"].append({"name": "刻印のハンマー", "quantity": 1})
        expected = [("mina_quest_done", "king_allies.mina"), ("robert_hammer_returned", "king_allies.robert"),
                    ("invited_robin", "king_allies.robin"), ("opened_scale_box", "king_allies.charm")]
        for flag, key in expected:
            self.assertEqual(self.run_action(session, "ask_king_allies")["result_text"], T[key])
            session["flags"][flag] = True
        self.assertEqual(self.run_action(session, "ask_king_allies")["result_text"], T["king_allies.result"])
        self.assertEqual(session["flags"].get("noticed_general_frost"), True)

    # S3 ------------------------------------------------------------------------------
    def lines(self, flags, ending="draco_defeated_with_ignis"):
        session = self.session("castle")
        session["flags"].update(flags)
        return state._epilogue_lines(session, {"ending": ending})

    def test_s3_epilogues_follow_flags(self):
        ep = lambda key: T[f"ep.{key}"]
        self.assertIn(ep("liese"), self.lines({"recruited_liese": True}))
        scorched = self.lines({"recruited_liese": True, "xanxus_escape_liese": True})
        self.assertIn(ep("liese_scorched"), scorched)
        self.assertNotIn(ep("liese"), scorched)
        self.assertNotIn(ep("liese_scorched"), self.lines({"xanxus_escape_liese": True, "npc_gone_liese": True}))
        self.assertIn(ep("elio_spent"), self.lines({"recruited_elio": True, "xanxus_escape_elio": True}))
        self.assertIn(ep("gareth_withdrawn"), self.lines({"dragon_knight_defeated": True}))
        self.assertNotIn(ep("gareth_watch"), self.lines({"visited_oaksdawn": True, "dragon_knight_defeated": True}))
        self.assertIn(ep("gareth_watch"), self.lines({"visited_oaksdawn": True}))
        both = self.lines({"laid_battlefield_to_rest": True, "completed_nameless_soldiers": True})
        self.assertEqual([line for line in both if line in (ep("battlefield_both"), ep("battlefield_bell"),
                                                            ep("nameless_soldiers"))], [ep("battlefield_both")])
        self.assertIn(ep("ian_avenged"), self.lines({"accepted_ian_request": True}))
        self.assertIn(ep("ian_unresolved"), self.lines({"accepted_ian_request": True}, "ignis_defeated"))
        self.assertNotIn(ep("ian_avenged"), self.lines({"accepted_ian_request": True}, "ignis_defeated"))
        self.assertIn(ep("xanxus_escaped"), self.lines({"escaped_xanxus": True}))
        self.assertNotIn(ep("xanxus_escaped"), self.lines({"escaped_xanxus": True, "npc_gone_xanxus": True}))
        self.assertIn(ep("xanxus_denied"), self.lines({"xanxus_denied_core": True}))
        self.assertNotIn(ep("xanxus_denied"), self.lines({"xanxus_denied_core": True, "fire_seed_removed": True}))
        self.assertNotIn(ep("zebok_paid"), self.lines({"curse_price_paid": True, "npc_gone_suspicious_merchant": True}))
        self.assertIn(ep("zebok_escaped"), self.lines({"zebok_escaped": True}))
        both = self.lines({"curse_price_paid": True, "zebok_escaped": True})
        self.assertIn(ep("zebok_escaped"), both)
        self.assertNotIn(ep("zebok_paid"), both)
        self.assertIn(ep("zebok_paid"), self.lines({"curse_price_paid": True}))
        self.assertIn(ep("fire_bat_prism"), self.lines({"borrowed_fire_bat_dragon": True, "fire_bat_empowered": True}))
        for key in ("workshop_hearth", "refuge_hearth", "sarah_scarf"):
            flag = {"workshop_hearth": "rewarded_workshop_hearth", "refuge_hearth": "completed_refuge_hearth",
                    "sarah_scarf": "completed_sarah_scarf"}[key]
            self.assertIn(ep(key), self.lines({flag: True}))

    def test_s3_epilogue_order_follows_plan_a(self):
        ids = [entry["id"] for entry in self.raw["dragon_rpg.json"]["epilogues"]]
        for anchor, group in story.EPILOGUE_ORDER:
            start = len(ids) - len(group) if anchor is None else ids.index(anchor) + 1
            self.assertEqual(ids[start:start + len(group)], list(group))

    # S4 ------------------------------------------------------------------------------
    def test_s4_ransacked_room(self):
        session = self.session("inn")
        self.assertNotIn("inspect_ransacked_room", self.visible(session))
        session["flags"]["scale_stolen"] = True
        self.assertEqual(self.run_action(session, "inspect_ransacked_room")["result_text"], T["ransacked.result"])
        self.assertTrue(session["flags"]["noticed_general_frost"])
        self.assertNotIn("inspect_ransacked_room", self.visible(session))
        session = self.session("inn", {"scale_stolen": True, "accepted_ian_request": True})
        self.assertEqual(self.run_action(session, "inspect_ransacked_room")["result_text"], T["ransacked.ian"])
        # robin_refused chat variants are not installed (test_spring_postgame pins that action).
        chat = actions(self.raw["dragon_rpg.json"])["postgame_chat_robin"][1]
        self.assertEqual([row["requirements"] for row in chat["result_variants"]], [{"flag": "ignis_purified"}])

    # S5 ------------------------------------------------------------------------------
    def test_s5_general_foreshadowing(self):
        session = self.session("castle")
        self.assertEqual(self.run_action(session, "ask_general_valley")["result_text"], T["general_valley.result"])
        session = self.session("castle", {"heard_human_caused_dragon_return": True})
        self.assertEqual(self.run_action(session, "ask_general_valley")["result_text"], T["general_valley.ten_years"])
        self.assertNotIn("ask_general_valley", self.visible(self.session("castle", {"defeated_ignis": True})))
        result = self.observe(self.session("castle"), "royal_guards")
        self.assertEqual(result["outcome"], "success")
        session = self.session("festival_town", {"returned_to_capital": True})
        self.assertEqual(self.run_action(session, "ask_festival_guard")["result_text"], T["festival_guard.result"])
        session = self.session("festival_town", {"returned_to_capital": True, "assassins_attacked": True})
        self.assertEqual(self.run_action(session, "ask_festival_guard")["result_text"], T["festival_guard.after"])

    # S6 ------------------------------------------------------------------------------
    def test_s6_observations_and_second_clue_sources(self):
        flags = {"charred_shields": "heard_human_caused_dragon_return", "nest_frost_streak": "frost_trace_seen",
                 "watch_log_board": "heard_pass_rumor", "mansion_hill": "heard_gald_rumor"}
        for identifier, (location, record) in objects(self.raw["dragon_rpg.json"]).items():
            if identifier not in OBJECT_IDS:
                continue
            with self.subTest(object=identifier):
                session = self.session(location)
                result = self.observe(session, identifier)
                self.assertEqual(result["outcome"], "success")
                if identifier in flags:
                    self.assertTrue(session["flags"].get(flags[identifier]))
        session = self.session("cave_waterway")
        self.observe(session, "drifted_pack")
        self.assertIn("薬草", [item.get("name") for item in session["character"]["inventory"]])
        crest = objects(self.raw["dragon_rpg.json"])["oak_sun_crest"][1]
        self.assertIn("「この水、城塞を守る」", crest["observe_reveals"]["success_text"])
        self.assertEqual(crest["observe_reveals"]["success_effects"], [])
        session = self.session("village")
        self.assertIn("ask_refugee_miner", self.visible(session))
        self.run_action(session, "ask_refugee_miner")
        self.assertTrue(session["flags"]["read_miner_diary"])
        self.assertNotIn("ask_refugee_miner", self.visible(session))
        self.assertNotIn("ask_refugee_miner", self.visible(self.session("village", {"read_miner_diary": True})))

    # S7 and shared plumbing --------------------------------------------------------
    def test_s7_small_fixes(self):
        pack = self.raw["dragon_rpg.json"]
        self.assertEqual(next(s for s in pack["status_defs"] if s["id"] == "mana_veil")["icon"], "凝")
        self.assertEqual(next(i for i in pack["items"] if i["id"] == "grey_dragon_scale")["description"],
                         T["grey_dragon_scale.description"])

    def test_absence_placeholders_cover_new_named_prose(self):
        for name, pack in self.raw.items():
            entries = {entry["text"]: entry for entry in pack["npc_absence_texts"]}
            for key, npc in (("gald.result", "gald"), ("robin.result", "robin"), ("ransacked.result", "ian")):
                self.assertIn(npc, entries[T[key]]["npc_ids"], (name, key))
            self.assertEqual(sorted(entries, key=lambda t: (-len(t), t)), [e["text"] for e in pack["npc_absence_texts"]])


if __name__ == "__main__":
    unittest.main()
