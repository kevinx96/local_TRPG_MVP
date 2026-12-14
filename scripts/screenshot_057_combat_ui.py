"""Offline spec 057 combat UI acceptance: engine-driven fixtures, static client, installed Chromium."""
from __future__ import annotations

import argparse
import random
import subprocess
import threading
import time
from copy import deepcopy
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from host import combat, progression, state, status_effects
from scripts.balance import checkpoints, sim
from scripts import screenshot_choices
from scripts.screenshot_choices import Handler as StaticHandler, ROOT

CHARGE_LOCATION = "goblin_fort_fourth"
HAZARD_LOCATION = "goblin_fort_second_choice"


def _battle(location: str, character: str = "hero", pack: dict[str, Any] | None = None, level: int = 1) -> dict[str, Any]:
    pack = pack or state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO)
    session = sim.prepare_session(pack, location, character, None, companion=False, difficulty="normal")
    if level > 1:
        # Same leveling path the progression tests use; gives the skill tab enough buttons for two rows.
        session["character"]["level"] = level
        progression.initialize(session)
    # Durable player so the scripted fight reaches the enemy's telegraphed move; enemy data is untouched.
    session["character"].update(hp=999, max_hp=999)
    combat.ensure_combat_started(session)
    return session


def _release_round(session: dict[str, Any], skill_id: str, after_sequence: int) -> int | None:
    return next((entry["round"] for entry in session["combat"]["log"]
                 if entry["sequence"] > after_sequence and entry["kind"] != "warning"
                 and (entry.get("data") or {}).get("skill_id") == skill_id), None)


def charge_sequence(charge_rounds: int | None = None) -> dict[str, Any]:
    """Attack until an enemy is charging, then keep acting until it releases; every step is engine output."""
    pack = state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO)
    variant = None
    if charge_rounds is not None:
        # In-memory variant only: lengthen every telegraph to exercise the multi-turn wording.
        pack = deepcopy(pack)
        for enemy in pack["enemies"]:
            for skill in enemy.get("skills", []):
                if skill.get("telegraph"):
                    skill["telegraph"]["charge_rounds"] = charge_rounds
        variant = f"telegraph.charge_rounds={charge_rounds} (in-memory)"
    session = _battle(CHARGE_LOCATION, pack=pack)
    rng = random.Random(57)
    steps: list[dict[str, Any]] = []
    charging_seen = False
    for _ in range(30):
        charging = [enemy for enemy in session["combat"]["enemies"] if enemy.get("charging")]
        if charging:
            charging_seen = True
            enemy = charging[0]
            steps.append({"session": state.public_session(session), "enemy_id": enemy["id"],
                          "skill_id": enemy["charging"]["ability"]["id"],
                          "round": session["combat"]["round"], "release_round": enemy["charging"]["release_round"]})
        elif charging_seen:
            break
        if not charging_seen:
            start_sequence = session["combat"].get("event_sequence", 0)
        target = next(e["id"] for e in session["combat"]["enemies"] if e["hp"] > 0)
        combat.perform_combat_action(session, "defend" if charging_seen else "attack", "", target, rng=rng)
        assert combat.combat_is_active(session), "fight ended before the charge resolved"
    assert steps, "no enemy entered a charging state"
    released = _release_round(session, steps[0]["skill_id"], start_sequence)
    assert released is not None, "charged move never released"
    for step in steps:
        step["released_round"] = released
    return {"variant": variant, "steps": steps, "after": state.public_session(session)}


def cooldown_session() -> dict[str, Any]:
    session = _battle(CHARGE_LOCATION, level=5)
    skill = next(a for a in combat.combat_actions(session) if a["type"] == "skill" and int(a.get("cooldown") or 0) > 0)
    combat.perform_combat_action(session, "skill", skill["id"], rng=random.Random(57))
    public = state.public_session(session)
    action = next(a for a in public["combat"]["actions"] if a["id"] == skill["id"])
    assert action.get("cooldown_remaining"), "cooldown did not register"
    return {"session": public, "action_id": skill["id"], "cooldown_remaining": action["cooldown_remaining"]}


def many_tags(cooldown: dict[str, Any]) -> dict[str, Any]:
    """Constructed (allowed by spec 057): the cooled-down skill gains extra tag fields so CT falls past six."""
    public = deepcopy(cooldown["session"])
    action = next(a for a in public["combat"]["actions"] if a["id"] == cooldown["action_id"])
    action.update(damage="2d6+str/2", healing="1d4", accuracy=90, element="fire", all_targets=True,
                  hits_per_element=2, multi_elements=["fire", "ice"], check={"dc": 12},
                  followups=[{"damage": "1d4", "element": "holy"}])
    return public


def status_session() -> dict[str, Any]:
    session = _battle(CHARGE_LOCATION, level=5)
    definitions = session["scenario_pack"]["status_defs"]
    buff = next(d for d in definitions if "buff" in d.get("tags", []) and d.get("duration"))
    debuff = next(d for d in definitions if "debuff" in d.get("tags", []) and d.get("kind") == "modifier")
    dot = next(d for d in definitions if "debuff" in d.get("tags", []) and d.get("kind") == "dot" and d.get("stackable"))
    rng = random.Random(57)
    enemy = session["combat"]["enemies"][0]
    for actor in (enemy, session["character"]):
        for definition in (buff, debuff, dot, dot):
            assert status_effects.apply(session, actor, definition["id"], session["character"], rng)
    public = state.public_session(session)
    return {"session": public, "ids": {"buff": buff["id"], "debuff": debuff["id"], "dot": dot["id"]}}


def hazard_session() -> dict[str, Any]:
    session = checkpoints.fresh_session(state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO), "hero", "normal")
    session["world_state"]["location_id"] = HAZARD_LOCATION
    session["messages"] = [{"role": "assistant", "speaker": "GM", "text": state._current_location_record(session)["description"]}]
    session["choices"] = state.fallback_choices_for_session(session)
    public = state.public_session(session)
    location = state._current_location_record(session)
    hazards = {a["id"]: a["hazard"] for a in location.get("actions", []) if a.get("hazard")}
    delivered = any("hazard" in choice for choice in public["choices"])
    # Constructed: state.player_choices_for_session does not forward `hazard`; copy it from the location data.
    for choice in public["choices"]:
        if choice.get("action_id") in hazards:
            choice["hazard"] = deepcopy(hazards[choice["action_id"]])
    assert any("hazard" in choice for choice in public["choices"])
    return {"session": public, "hazard_delivered_by_engine": delivered}


def passive_session() -> dict[str, Any]:
    session = checkpoints.fresh_session(state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO), "hero", "normal")
    level = min(g["level"] for g in progression.definition(session).get("passive_groups", []))
    session["character"]["level"] = level
    progression.initialize(session)
    session["messages"] = [{"role": "assistant", "speaker": "GM", "text": state._current_location_record(session)["description"]}]
    session["choices"] = state.fallback_choices_for_session(session)
    public = state.public_session(session)
    assert public["progression"]["pending"], "no pending passive choice"
    return public


CROWD_LOCATIONS = {3: "cave_lava_room", 4: "cave_crystal_corridor"}
# In-memory only: these fights have no telegraphed move, so the goblin king's charged cleave is lent to one enemy type.
CROWD_CHARGER = {3: "fire_wisp", 4: "ruby_golem"}
CROWD_STATUSES = ("poison", "weaken", "haste")
CROWD_EXTRA_STATUSES = ("burn", "suffocation", "paralysis", "blind", "gospel", "arcane_shield", "magic_focus")


def crowd_sessions(count: int) -> dict[str, Any]:
    """3- and 4-enemy fights from the scenario: plain, and charging with three statuses on every combatant."""
    plain = state.public_session(_battle(CROWD_LOCATIONS[count], level=5))
    pack = deepcopy(state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO))
    enemies = {enemy["id"]: enemy for enemy in pack["enemies"]}
    lent = deepcopy(next(skill for skill in enemies["goblin_king"]["skills"] if skill.get("telegraph")))
    enemies[CROWD_CHARGER[count]]["skills"] = [*enemies[CROWD_CHARGER[count]].get("skills", []), lent]
    session = _battle(CROWD_LOCATIONS[count], pack=pack, level=5)
    rng = random.Random(57)
    for _ in range(12):
        if any(enemy.get("charging") for enemy in session["combat"]["enemies"]):
            break
        combat.perform_combat_action(session, "defend", "", session["combat"]["enemies"][0]["id"], rng=rng)
    assert any(enemy.get("charging") for enemy in session["combat"]["enemies"]), "crowd fight never charged"
    for actor in (session["character"], *session["combat"]["enemies"]):
        for status_id in CROWD_STATUSES:
            assert status_effects.apply(session, actor, status_id, session["character"], rng)
    busy = state.public_session(session)
    # 057c extreme: ten statuses on every combatant.
    for actor in (session["character"], *session["combat"]["enemies"]):
        for status_id in CROWD_EXTRA_STATUSES:
            assert status_effects.apply(session, actor, status_id, session["character"], rng)
    return {"plain": plain, "busy": busy, "heavy": state.public_session(session),
            "variant": f"{CROWD_CHARGER[count]} lent goblin_king's telegraphed skill (in-memory)"}


def skill_row_session() -> dict[str, Any]:
    """F4: a real 1-skill enemy (goblin king) beside constructed 3- and 6-skill enemies built from scenario skills."""
    session = _battle(CHARGE_LOCATION)
    pack = session["scenario_pack"]
    pool = [deepcopy(skill) for enemy in pack["enemies"] for skill in enemy.get("skills", []) if skill.get("name")]
    public = state.public_session(session)
    enemies = public["combat"]["enemies"]
    second = enemies[1]
    second["skills"] = pool[:3]
    third = deepcopy(second)
    third.update(id=f"{second['id']}x", skills=pool[3:9])
    enemies.append(third)
    return public


def fixtures() -> dict[str, Any]:
    cooldown = cooldown_session()
    return {"plain": state.public_session(_battle(CHARGE_LOCATION, level=5)), "charge": charge_sequence(), "charge_long": charge_sequence(2), "cooldown": cooldown,
            "many_tags": many_tags(cooldown), "statuses": status_session(), "hazard": hazard_session(),
            "passive": passive_session(), "crowd3": crowd_sessions(3), "crowd4": crowd_sessions(4), "skill_row": skill_row_session(),
            "lone_skill": lone_skill(), "real_enemies": real_enemies()}


def real_enemies() -> dict[str, Any]:
    """057d: enemy records straight from the scenario pack (skills keep damage / damage_max_hp_ratio / description)."""
    pack = state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO)
    return {enemy["id"]: deepcopy({key: enemy.get(key) for key in ("id", "name", "description", "skills")})
            for enemy in pack["enemies"] if enemy["id"] in ("ghoul", "war_hound", "ruby_golem")}


def lone_skill() -> dict[str, Any]:
    """057c: the tutorial slime's single skill (real data with a description), lent in memory for detail and C2 checks."""
    pack = state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO)
    return deepcopy(next(enemy for enemy in pack["enemies"] if enemy["id"] == "tutorial_slime")["skills"][0])


class Handler(StaticHandler):
    snapshots: dict[str, Any] = {}

    def send_body(self, body: bytes, content_type: str) -> None:
        try:
            super().send_body(body, content_type)
        except (ConnectionAbortedError, BrokenPipeError):
            pass

    def do_GET(self) -> None:
        if urlparse(self.path).path == "/057-fixtures":
            self.send_json(self.snapshots)
        else:
            super().do_GET()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "eval/reports/screens/057")
    parser.add_argument("--browser", type=Path)
    parser.add_argument("--baseline-client", type=Path,
                        help="serve this client directory (e.g. an export of 60cdc92:client) and only take the 057b baseline captures")
    parser.add_argument("--only-057b", action="store_true", help="iteration aid: run only the 057b checks and report every failure")
    args = parser.parse_args()
    if args.baseline_client:
        screenshot_choices.CLIENT = args.baseline_client.resolve()
    browser = args.browser or next((p for p in (
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")) if p.is_file()), None)
    if not browser:
        parser.error("Installed Chromium required")
    Handler.snapshots = fixtures()
    args.output.mkdir(parents=True, exist_ok=True)
    profile = ROOT / ".codex-runs/057" / f"browser-{time.time_ns()}"
    profile.mkdir(parents=True)
    server = None
    for port in range(18860, 18960):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if server is None:
        raise RuntimeError("No free local capture port in 18860..18959")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    process = subprocess.Popen([str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--disable-background-networking",
        "--no-default-browser-check", "--remote-debugging-port=0", f"--user-data-dir={profile}",
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        deadline = time.monotonic() + 20
        port_file = profile / "DevToolsActivePort"
        port = ""
        while time.monotonic() < deadline and process.poll() is None:
            try:
                lines = port_file.read_text(encoding="utf-8").splitlines()
                if lines and lines[0].isdigit():
                    port = lines[0]
                    break
            except OSError:
                pass
            time.sleep(.1)
        if not port:
            raise RuntimeError("Chromium did not expose its local debugging port")
        result = subprocess.run(["node", str(ROOT / "scripts/screenshot_057_combat_ui.mjs"), port,
            f"http://127.0.0.1:{server.server_port}", str(args.output.resolve()), "baseline" if args.baseline_client else "057b" if args.only_057b else "full"],
            capture_output=True, text=True, encoding="utf-8", timeout=240,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        print(result.stdout, end="")
        print(result.stderr, end="")
        return result.returncode
    finally:
        try:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
