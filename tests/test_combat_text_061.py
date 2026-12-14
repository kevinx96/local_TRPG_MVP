from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from host import difficulty
from scripts.scenario import combat_text_061 as text, normal_tuning_052, status_content_054

ROOT = Path.cwd()
PACKS = ("dragon_rpg.json", "dragon_rpg_hybrid.json")
DIGITS = re.compile(r"[0-9０-９]")

# Final wording from the 061 adoption list (spec), spelled out here independently of the script.
ADOPTED_DESCRIPTIONS = {
    "skull_crush": "大棍棒を脳天へ振り下ろし、最大HPに応じたダメージを与える。気絶することがある。",
    "raging_bite": "荒々しく飛びかかって噛み砕き、最大HPに応じたダメージを与える。",
    "throat_bite": "低く身を沈め、喉笛へ喰らいつく。最大HPに応じたダメージを与える。",
    "royal_crush": "高く跳び上がって力を溜め、巨体で押し潰す。最大HPに応じた大ダメージを与える。",
    "corrosive_slime": "酸の粘液を吐きかける物理攻撃。毒を重ねて与える。",
    "royal_cleave": "大剣を振りかぶって力を溜め、床ごと叩き割る。最大HPに応じた大ダメージを与える。",
    "zebok_conversion": "呪いをかけ、体の一部を永久に亡霊化させる。全身が亡霊になれば支配される。",
    "nether_curse": "瘴気を溜めてから死の呪言を放つ。闇属性で、最大HPに応じた大ダメージを与える。",
    "flame_torrent": "炎の奔流を噴き出し、最大HPに応じたダメージを与える。火傷を負わせることがある。",
    "freezing_breath": "凍てつく息を吹きつけ、最大HPに応じたダメージを与える。麻痺することがある。",
    "blizzard_howl": "冷気を溜めてから吠え、吹雪を呼ぶ。氷属性で、最大HPに応じた大ダメージを与える。",
    "silver_secret_blade": "剣を鞘に納めて力を溜め、抜き放つ。最大HPに応じた物理の大ダメージを与える。",
    "fire_spit": "喉から火の玉を吐き、最大HPに応じたダメージを与える。火傷を負わせることがある。",
    "aurora_torrent": "虹色の光を溜めてから極光を放つ。最大HPに応じた大ダメージを与える。",
    "soot_wave": "黒い煤の波で押し包む。闇属性で、最大HPに応じたダメージを与える。",
    "inferno_focus": "火球を溜めてから放つ。最大HPに応じた大ダメージを与え、火傷を負わせる。",
    "rotting_claw": "腐った爪で掻きむしり、最大HPに応じたダメージを与える。麻痺することがある。",
    "grave_cleave": "大剣を上段に構えて力を溜め、断ち割る。最大HPに応じた大ダメージを与える。",
    "rock_crusher": "岩の剛腕で叩き潰し、最大HPに応じたダメージを与える。気絶することがある。",
    "earth_collapse": "巨体を反らして力を溜め、叩きつける。最大HPに応じた大ダメージを与える。",
    "guardian_sentence": "槍を引き絞って力を溜め、突き出す。最大HPに応じた大ダメージを与える。",
}
ADOPTED_TEXTS = {
    ("slime_king", "royal_crush", "warning"):
        "【仮】{enemy}の巨体が大きく膨れ上がり、弾むように高々と跳び上がった……！",
    ("goblin_king", "royal_cleave", "release_text"):
        "【仮】{enemy}が渾身の力で大剣を振り下ろし、床ごと叩き割った。",
    ("zebok", "nether_curse", "warning"):
        "【仮】{enemy}が両腕を高く掲げると、黒い瘴気が渦を巻いて収束していく……！",
    ("fire_elemental", "flame_torrent", "release_text"):
        "【仮】{enemy}が燃える腕を突き出し、灼熱の炎が渦を巻いて噴き出した！",
    ("draco_human", "silver_secret_blade", "release_text"):
        "【仮】{enemy}の剣が白く閃き、冷気を裂いて鋭い斬撃が走った！",
    ("draco_human", "silver_secret_blade", "warning"):
        "【仮】{enemy}が青白い刃を鞘に納め、足元から凍てつく冷気が立ちのぼる……！",
    ("ash_wraith", "soot_wave", "release_text"):
        "【仮】{enemy}が煤の腕を広げ、黒い煤の波で押し包むように迫った。",
    ("grave_knight", "grave_cleave", "release_text"):
        "【仮】{enemy}が上段から大剣を振り下ろし、石床ごと断ち割った。",
    ("overlay", "draco_dragon", "skills.@id=frozen_breath.release_text"):
        "【仮】{enemy}は溜め込んだ白銀の冷気を解き放ち、すべてを凍らせる吐息を浴びせた！",
    ("overlay", "dragon_knight_mounted", "skills.@id=dive.release_text"):
        "【仮】{enemy}は上空から一直線に急降下し、槍ごと突っ込んできた！",
    ("overlay", "ignis", "skills.@id=fire_breath.release_text"):
        "【仮】{enemy}は喉の奥に溜めた灼熱の炎を、一気に吐き出した！",
    ("overlay", "lava_drake", "skills.@id=lava_breath.release_text"):
        "【仮】{enemy}が喉を鳴らし、赤黒い溶岩の吐息を浴びせかけた。",
}
SENTINEL_OLD = "一歩近づくと、氷の番兵が軋む音を立てて槍を構え、扉の前を塞いだ。"
SENTINEL_NEW = "一歩近づくと、氷の番兵が軋む音を立てて氷槌を構え、扉の前を塞いだ。"


def load(name: str) -> dict:
    return json.loads((ROOT / "host/prompt/processed" / name).read_text(encoding="utf-8"))


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)


def located(pack: dict, key: tuple[str, str, str]) -> str:
    first, second, third = key
    if first == "overlay":
        matches = [entry for entry in pack["difficulty_overlays"]["normal"]
                   if (entry["entity"], entry["id"], entry["path"]) == ("enemies", second, third)]
        assert len(matches) == 1, key
        value = matches[0]["set"]
        return value["warning"] if third.endswith(".telegraph") else value
    enemy = next(entry for entry in pack["enemies"] if entry["id"] == first)
    skill = next(entry for entry in enemy["skills"] if entry["id"] == second)
    return skill["telegraph"]["warning"] if third == "warning" else skill[third]


class CombatText061Tests(unittest.TestCase):
    def setUp(self):
        self.packs = {name: load(name) for name in PACKS}

    def test_every_enemy_skill_has_a_description(self):
        for name, pack in self.packs.items():
            missing = [(enemy["id"], skill["id"]) for enemy in pack["enemies"]
                       for skill in enemy.get("skills", []) if not str(skill.get("description", "")).strip()]
            self.assertEqual(missing, [], name)

    def test_descriptions_match_adoption_list(self):
        self.assertEqual(len(text.DESCRIPTIONS), 59)
        adopted = {skill_id: description for (_, skill_id), description in text.DESCRIPTIONS.items()
                   if skill_id in ADOPTED_DESCRIPTIONS}
        self.assertEqual(adopted, ADOPTED_DESCRIPTIONS)
        for description in text.DESCRIPTIONS.values():
            self.assertLessEqual(len(description), 45, description)
            self.assertIsNone(DIGITS.search(description), description)
            self.assertTrue(description.endswith("。"), description)
            self.assertNotIn("割合を削る", description)
        for name, pack in self.packs.items():
            enemies = {entry["id"]: entry for entry in pack["enemies"]}
            for (enemy_id, skill_id), description in text.DESCRIPTIONS.items():
                skill = next(entry for entry in enemies[enemy_id]["skills"] if entry["id"] == skill_id)
                self.assertEqual(skill["description"], description, (name, enemy_id, skill_id))

    def test_provisional_texts(self):
        self.assertEqual(len(text.PROVISIONAL_TEXTS), 40)
        changed = {key: final for key, (_, final) in text.PROVISIONAL_TEXTS.items() if final is not None}
        self.assertEqual(changed, ADOPTED_TEXTS)
        for name, pack in self.packs.items():
            for key, (original, final) in text.PROVISIONAL_TEXTS.items():
                value = located(pack, key)
                self.assertEqual(value, final if final is not None else original, (name, key))
                self.assertTrue(value.startswith("【仮】"), (name, key))
                self.assertEqual(value.count("{enemy}"), original.count("{enemy}"), (name, key))
                self.assertEqual(len(re.findall(r"\{[^}]*\}", value)),
                                 len(re.findall(r"\{[^}]*\}", original)), (name, key))
            provisional = [value for value in strings(pack) if value.startswith("【仮】")]
            self.assertEqual(len(provisional), 40, name)

    def test_sentinel_sentence_only(self):
        for name, pack in self.packs.items():
            values = list(strings(pack))
            self.assertFalse(any(SENTINEL_OLD in value for value in values), name)
            self.assertGreaterEqual(sum(SENTINEL_NEW in value for value in values), 1, name)
            others = [value for value in values if "槍を構え" in value]
            self.assertTrue(any("ゴブリンが槍を構え" in value for value in others), name)
            self.assertTrue(any("竜騎士が槍を構える" in value for value in others), name)

    def test_migration_idempotent_and_survives_tuning_rerun(self):
        for name, pack in self.packs.items():
            self.assertEqual(text.migrate(pack), pack, name)
            self.assertEqual(text.migrate(text.migrate(pack)), pack, name)
            self.assertEqual(normal_tuning_052.migrate(pack), pack, name)
            self.assertEqual(normal_tuning_052.migrate(status_content_054.migrate(pack)), pack, name)
        skills = [{entry["id"]: entry.get("skills") for entry in pack["enemies"]} for pack in self.packs.values()]
        self.assertEqual(skills[0], skills[1])
        self.assertEqual(self.packs[PACKS[0]]["difficulty_overlays"], self.packs[PACKS[1]]["difficulty_overlays"])

    def test_overlay_texts_pass_difficulty_validation(self):
        for name, pack in self.packs.items():
            difficulty.validate_difficulty(pack)
            normal = difficulty.apply_difficulty(pack, "normal")
            ignis = next(entry for entry in normal["enemies"] if entry["id"] == "ignis")
            breath = next(entry for entry in ignis["skills"] if entry["id"] == "fire_breath")
            self.assertEqual(breath["release_text"],
                             ADOPTED_TEXTS[("overlay", "ignis", "skills.@id=fire_breath.release_text")])


if __name__ == "__main__":
    unittest.main()
