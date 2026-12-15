"""Migrations that follow status_content_054 -> normal_tuning_052, in order.

Chain-replay tests call replay_after_052 so a new migration is appended here only.
"""
from __future__ import annotations

from typing import Any

from . import (absence_texts_062, art_wiring_060, combat_text_061, companion_followups_063, merchant_bargain_064,
               story_polish_058)

TAIL = (story_polish_058, art_wiring_060, combat_text_061, absence_texts_062,
        companion_followups_063, merchant_bargain_064)


def replay_after_052(pack: dict[str, Any]) -> dict[str, Any]:
    for module in TAIL:
        pack = module.migrate(pack)
    return pack
