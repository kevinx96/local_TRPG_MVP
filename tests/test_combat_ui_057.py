from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from scripts.screenshot_057_combat_ui import charge_sequence

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("node"), "node is required for client helper checks")
class CombatUi057Tests(unittest.TestCase):
    def test_charge_wording_matches_engine_release_round(self):
        steps = []
        for rounds in (None, 2):
            sequence = charge_sequence(rounds)
            self.assertFalse(any(enemy.get("charging") for enemy in sequence["after"]["combat"]["enemies"]))
            steps += [{key: step[key] for key in ("round", "release_round", "released_round")} for step in sequence["steps"]]
        self.assertIn(2, {step["released_round"] - step["round"] + 1 for step in steps})
        result = subprocess.run(["node", "tests/combat_ui_057.test.js"], cwd=ROOT, input=json.dumps(steps),
                                capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
