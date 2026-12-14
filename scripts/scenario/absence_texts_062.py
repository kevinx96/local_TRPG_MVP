"""Install the reviewed 062 absence texts, visible exit texts and two NPC visibility fixes.

Run after combat_text_061 (chain_tail.TAIL). Only the four visible absence rows are
filled in; the other TODO(design) rows stay as they are (spec 062 adoption list).
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from host.difficulty import validate_difficulty

ROOT = Path(__file__).resolve().parents[2]
PACKS = ("dragon_rpg.json", "dragon_rpg_hybrid.json")

# --- All Japanese text for 062 lives below (design-owned). -------------------

# Absence row path -> (gone npc ids keyed in replacements, replacement). Empty keys mean one
# neutral sentence for every combination (the engine falls back to "replacement").
ABSENCE: dict[str, tuple[tuple[str, ...], str]] = {
    "/locations/forge/hybrid/prepared_turns/forge_opening/draft/gm_text": (
        ("blacksmith",),
        "鍛冶屋の前に立っても、熱気も槌の音も伝わってこない。閉ざされた扉の奥で、炉は冷えきっている。"),
    "/locations/inn/hybrid/prepared_turns/ask_ian_legend_success/draft/gm_text": (
        ("elder",),
        "イアンは遠い目をして、かつて麓の村で語られていた伝説の「氷の太刀」の話をしてくれた。詳しく聞ける相手は、もういない。"),
    "/locations/inn/hybrid/prepared_turns/inn_opening/draft/gm_text": (
        (),
        "宿屋の扉を開け、店の中を見回す。見慣れた顔が、欠けている。"),
    "/locations/village/actions/go_dragon_valley/result_text": (
        ("elder",),
        "長老の姿のない村を後にする。山道を登るにつれて空気は熱を帯び、やがて硫黄の霧が谷の入口を覆っていた。"),
}
# Rows that exist only in the hybrid pack.
HYBRID_ONLY = {"/locations/forge/hybrid/prepared_turns/forge_opening/draft/gm_text",
               "/locations/inn/hybrid/prepared_turns/inn_opening/draft/gm_text"}

# (location, action) -> result_text. These exits appear only while the person is gone; the
# texts avoid every name alias so the absence scanner never inventories them.
EXIT_TEXTS: dict[tuple[str, str], str] = {
    ("ian_ice_katana_aftermath", "leave_without_ian"):
        "砕けた氷の太刀の破片には、まだ凍てつく力が残っている。制止する声は、もうない。あなたは破片に触れず、谷の入口へ向かった。",
    ("goblin_fort_chest_choice", "leave_without_goblin"):
        "箱を抱き寄せる者は、もういない。あなたは静まり返った砦を後にし、森の出口へ向かった。",
}

# --- End of Japanese text. ----------------------------------------------------

# (location, action) -> visibility requirement added (display condition only, no npc_id).
VISIBILITY: dict[tuple[str, str], dict[str, Any]] = {
    ("mansion_garden", "robin_picks_lock"): {"not_flag": "npc_gone_robin"},
    ("oaksdawn_hq", "request_guardian_letter"): {"not_flag": "npc_gone_liese"},
}


def _action(location: dict[str, Any], identifier: str) -> dict[str, Any]:
    found = next((entry for entry in location.get("actions", []) if entry["id"] == identifier), None)
    if found is None:
        raise ValueError(f"062 target action is missing: {location['id']}/{identifier}")
    return found


def _with_requirement(current: Any, added: dict[str, Any]) -> dict[str, Any]:
    if not current or current == added:
        return deepcopy(added)
    parts = current["all"] if isinstance(current, dict) and set(current) == {"all"} else [current]
    return current if added in parts else {"all": [*deepcopy(parts), deepcopy(added)]}


def migrate(pack: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(pack)
    locations = {entry["id"]: entry for entry in result["locations"]}
    for (location_id, action_id), text in EXIT_TEXTS.items():
        _action(locations[location_id], action_id)["result_text"] = text
    for (location_id, action_id), requirement in VISIBILITY.items():
        action = _action(locations[location_id], action_id)
        action["visible_requirements"] = _with_requirement(action.get("visible_requirements"), requirement)

    hybrid = any(location.get("hybrid", {}).get("prepared_turns") and any(
        turn.get("id") == "inn_opening" for turn in location["hybrid"]["prepared_turns"]) for location in result["locations"])
    rows = {entry["path"]: entry for entry in result.get("npc_absence_texts", [])}
    for path, (keys, replacement) in ABSENCE.items():
        if path in HYBRID_ONLY and not hybrid:
            continue
        entry = rows.get(path)
        if entry is None:
            raise ValueError(f"062 absence row is missing: {path}")
        if any(key not in entry["npc_ids"] for key in keys):
            raise ValueError(f"062 replacement key not in row npc_ids: {path}")
        entry.update(replacement=replacement, replacements={key: replacement for key in keys}, status="draft")
    exit_texts = set(EXIT_TEXTS.values())
    if any(entry["text"] in exit_texts for entry in result.get("npc_absence_texts", [])):
        raise ValueError("062 exit texts must not be inventoried as absence passages")
    validate_difficulty(result)
    return result


def main() -> None:
    for name in PACKS:
        path = ROOT / "host/prompt/processed" / name
        original = json.loads(path.read_text(encoding="utf-8"))
        updated = migrate(original)
        if updated != original:
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(updated, ensure_ascii=False, indent=2) + "\n")
        print(f"{name}: 062 absence texts ready")


if __name__ == "__main__":
    main()
