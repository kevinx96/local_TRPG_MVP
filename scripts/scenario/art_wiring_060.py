"""Wire the selected 060 art (12 normal-only item icons, old priest portrait) into both packs.

Idempotent and located by id only. The earlier migrations that rebuild these records
(levels_skills_v2, holy_sword_049, status_content_054, oaksdawn) write the same values,
so replaying the chain keeps them; this step runs last as a guard.
"""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

from .story_polish_058 import PACKS, ROOT

ICON_ITEM_IDS = (
    "antidote_herb", "burn_salve", "smelling_salts", "panacea", "blinding_powder",
    "oil_flask", "haze_ball", "purifying_bell", "trap_probe",
    "hero_holy_sword", "spellbook_lightning", "spellbook_arcane_lance",
)
PRIEST_NPC_ID = "oaksdawn_priest"
PRIEST_ENEMY_ID = "npc_oaksdawn_priest"
PRIEST_IMAGE = "/static/images/npc_oaksdawn_priest.png"
TASK = "060"
BATCH = f"assets/candidates/{TASK}"
# Design lead picks, 2026-12-14 (spec 060b).
SELECTED = {
    "icon_antidote_herb": 1, "icon_burn_salve": 1, "icon_smelling_salts": 2, "icon_panacea": 1,
    "icon_blinding_powder": 1, "icon_oil_flask": 2, "icon_haze_ball": 1, "icon_purifying_bell": 1,
    "icon_trap_probe": 1, "icon_hero_holy_sword": 1, "icon_spellbook_lightning": 1,
    "icon_spellbook_arcane_lance": 2, "npc_oaksdawn_priest": 5,
}
SELECTION_REASON = "设计负责人选定（2026-12-14，spec 060b）"
SELECTION_NOTE = "按 spec 060b 原样安装设计负责人选定的候选；最终批准由用户决定。"


def item_icon(identifier: str) -> str:
    return f"/static/images/icon_{identifier}.png"


def migrate(pack: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(pack)
    items = {item["id"]: item for item in result["items"]}
    for identifier in ICON_ITEM_IDS:
        items[identifier]["icon"] = item_icon(identifier)
    next(npc for npc in result["npcs"] if npc["id"] == PRIEST_NPC_ID)["image"] = PRIEST_IMAGE
    next(enemy for enemy in result["enemies"] if enemy["id"] == PRIEST_ENEMY_ID)["image"] = PRIEST_IMAGE
    return result


def install() -> None:
    """Copy the selected candidates byte for byte and register them in assets/manifest.json."""
    import shutil

    manifest_path = ROOT / "assets/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidates = {entry["file"]: entry for entry in manifest["images"]
                  if entry.get("task") == TASK and entry["file"].startswith(f"{BATCH}/")}
    targets = {target for _, target, _ in selections()}
    images = [entry for entry in manifest["images"] if not (entry.get("task") == TASK and entry["file"] in targets)]
    chosen = []
    for asset_id, target, source in selections():
        shutil.copyfile(ROOT / source, ROOT / target)
        origin = candidates[source]
        images.append({**{key: origin[key] for key in ("task", "id", "generator", "generation_date", "prompt",
                                                       "reference_images", "use_case")},
                       "file": target, "approved": False, "transparent_background": True,
                       "source_candidate": source, "selection_reason": SELECTION_REASON})
        chosen.append({"task": TASK, "id": asset_id, "file": target,
                       "candidates": sorted(f for f in candidates if f.startswith(f"{BATCH}/{asset_id}/")),
                       "selected_candidate": source, "approved": False, "note": SELECTION_NOTE})
    manifest["images"] = images
    manifest["selections"] = [entry for entry in manifest["selections"] if entry.get("task") != TASK] + chosen
    with manifest_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")


def selections() -> list[tuple[str, str, str]]:
    """(asset id, client file, selected candidate) for every 060 pick."""
    return [(asset_id, f"client/images/{asset_id}.png", f"{BATCH}/{asset_id}/candidate_{number:02d}.png")
            for asset_id, number in SELECTED.items()]


def main() -> None:
    import sys

    if sys.argv[1:] == ["install"]:
        install()
        return
    for filename in PACKS:
        path = ROOT / "host/prompt/processed" / filename
        original = json.loads(path.read_text(encoding="utf-8"))
        updated = migrate(original)
        if updated != original:
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(updated, ensure_ascii=False, indent=2) + "\n")
        print(f"{filename}: 060 art wiring {'applied' if updated != original else 'unchanged'}")


if __name__ == "__main__":
    main()
