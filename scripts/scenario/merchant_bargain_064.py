"""Close the 064 cursed-merchant loopholes: no leaving unpaid, no killing him as an ordinary NPC.

Run last in the migration chain (chain_tail.TAIL). Only the A/B/C paths of spec 064 change;
every earlier migration may rebuild these records, so this one writes them whole.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from host.difficulty import validate_difficulty

ROOT = Path(__file__).resolve().parents[2]
PACKS = ("dragon_rpg.json", "dragon_rpg_hybrid.json")
CHARACTERS = ("hero", "cleric", "mage", "thief")

# --- All Japanese text for 064 lives below (design-owned). -------------------

BLOCKED_REASON = "代価を払うか、取引を反故にするまで、商人が路地の出口を塞いでいる。"
ACCEPT_PREVIEW = "受け取った後に代価を求められる。決着がつくまで路地からは出られない"
MERCHANT_BLOCKED = "刃を向けた瞬間、商人の輪郭が夜の闇に溶けるように揺らいだ。斬りかかっても、手応えがあるとは思えない。"

# --- End of Japanese text. ----------------------------------------------------

SETTLED = {"any": [{"not_flag": "curse_bargain_pending"}, {"flag": "curse_price_paid"},
                   {"flag": "defeated_zebok"}, {"flag": "npc_gone_suspicious_merchant"}]}
UNSETTLED = {"all": [{"flag": "curse_bargain_pending"}, {"not_flag": "curse_price_paid"},
                     {"not_flag": "defeated_zebok"}, {"not_flag": "npc_gone_suspicious_merchant"}]}
HERO_PRICE = {"has_item": "鉄の剣"}
BLOCKED_ID = "leave_night_alley_blocked"


def _action(actions: list[dict[str, Any]], identifier: str) -> dict[str, Any]:
    found = next((entry for entry in actions if entry["id"] == identifier), None)
    if found is None:
        raise ValueError(f"064 target action is missing: alley_night/{identifier}")
    return found


def migrate(pack: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(pack)
    alley = next(entry for entry in result["locations"] if entry["id"] == "alley_night")
    actions = alley["actions"]

    # A. The exit stays hidden until the bargain is settled; a disabled button explains why.
    leave = _action(actions, "leave_night_alley")
    if leave.get("visible_requirements") not in (None, SETTLED) or leave.get("requirements"):
        raise ValueError("064 expects leave_night_alley to have no other conditions")
    leave["visible_requirements"] = deepcopy(SETTLED)
    # Start from an existing copy so loader defaults (an empty intent_keywords) survive a replay,
    # but drop the owner/guidance/keywords earlier migrations attach to every alley action.
    blocked = next((entry for entry in actions if entry["id"] == BLOCKED_ID), {"id": BLOCKED_ID})
    for key in ("npc_id", "guidance"):
        blocked.pop(key, None)
    if blocked.get("intent_keywords"):
        del blocked["intent_keywords"]
    blocked.update(text=leave["text"], preview=leave["preview"], risk=leave["risk"], effects=[], enabled=False,
                   requirements={}, disabled_reason=BLOCKED_REASON, visible_requirements=deepcopy(UNSETTLED),
                   risk_source="action", portrait_image=leave["portrait_image"])
    actions[:] = [entry for entry in actions if entry["id"] != BLOCKED_ID]
    actions.insert(actions.index(leave) + 1, blocked)
    for character in CHARACTERS:
        _action(actions, f"accept_curse_offer_{character}")["preview"] = ACCEPT_PREVIEW

    # C. The hero's price is the iron sword; without it only betrayal remains.
    pay = _action(actions, "pay_curse_price_hero")
    if pay.get("requirements") not in (None, {}, HERO_PRICE):
        raise ValueError("064 expects pay_curse_price_hero to have no other requirements")
    pay["requirements"] = deepcopy(HERO_PRICE)

    # B. The disguise of the ghost lord is not an ordinary killable NPC.
    merchant = next(entry for entry in result["npcs"] if entry["id"] == "suspicious_merchant")
    merchant["npc_combat"].update(category="protected", blocked_text=MERCHANT_BLOCKED)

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
        print(f"{name}: 064 merchant bargain ready")


if __name__ == "__main__":
    main()
