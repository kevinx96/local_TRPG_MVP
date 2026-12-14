"""Install reviewed 061 enemy skill descriptions and provisional combat texts.

Run last in the migration chain. Targets are addressed only by enemy/skill IDs
and overlay destinations; every text keeps its leading 【仮】 marker.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from host.difficulty import overlay_fingerprint, validate_difficulty

ROOT = Path(__file__).resolve().parents[2]
REVISION = "2026-12-14-combat-text-061"

# --- All Japanese text for 061 lives below. ---------------------------------

# (enemy id, skill id) -> description (shared by both difficulties).
DESCRIPTIONS: dict[tuple[str, str], str] = {
    ("ignis", "raging_inferno"): "深手を負うと使い出す。紅蓮の炎で辺りを薙ぎ払う炎属性攻撃。",
    ("hobgoblin", "skull_crush"): "大棍棒を脳天へ振り下ろし、最大HPに応じたダメージを与える。気絶することがある。",
    ("war_hound", "raging_bite"): "荒々しく飛びかかって噛み砕き、最大HPに応じたダメージを与える。",
    ("war_hound", "intimidating_howl"): "遠吠えで威圧し、弱体にする。ダメージはない。",
    ("forest_wolf", "throat_bite"): "低く身を沈め、喉笛へ喰らいつく。最大HPに応じたダメージを与える。",
    ("slime_king", "royal_crush"): "高く跳び上がって力を溜め、巨体で押し潰す。最大HPに応じた大ダメージを与える。",
    ("slime_king", "corrosive_slime"): "酸の粘液を吐きかける物理攻撃。毒を重ねて与える。",
    ("goblin_king", "royal_cleave"): "大剣を振りかぶって力を溜め、床ごと叩き割る。最大HPに応じた大ダメージを与える。",
    ("zebok", "zebok_bone_dragon"): "亡霊を呼び出して襲わせる。闇属性の攻撃。",
    ("zebok", "zebok_conversion"): "呪いをかけ、体の一部を永久に亡霊化させる。全身が亡霊になれば支配される。",
    ("zebok", "dark_feast"): "暗い瘴気の渦で包み込む闇属性攻撃。",
    ("zebok", "nether_curse"): "瘴気を溜めてから死の呪言を放つ。闇属性で、最大HPに応じた大ダメージを与える。",
    ("fire_elemental", "flame_torrent"): "炎の奔流を噴き出し、最大HPに応じたダメージを与える。火傷を負わせることがある。",
    ("ice_elemental", "freezing_breath"): "凍てつく息を吹きつけ、最大HPに応じたダメージを与える。麻痺することがある。",
    ("frost_dire_wolf", "blizzard_howl"): "冷気を溜めてから吠え、吹雪を呼ぶ。氷属性で、最大HPに応じた大ダメージを与える。",
    ("xanxus", "flame_vortex"): "炎の渦を張る。倒すまで毎ラウンド炎属性のダメージが続く。",
    ("xanxus", "summon_meteor"): "天から隕石を呼び落とす炎属性攻撃。",
    ("xanxus", "rebirth_in_fire"): "炎の中で傷を癒す。追い詰めるほど回復量が増え、瀕死の際は自ら発動する。",
    ("draco_human", "sword_flash"): "目にも留まらぬ一閃で斬りつける物理攻撃。",
    ("draco_human", "ice_blade"): "冷気をまとった刃で斬りつける氷属性攻撃。",
    ("draco_human", "guard_stance"): "剣を構えて守りを固め、しばらく受けるダメージを減らす。",
    ("draco_human", "silver_secret_blade"): "剣を鞘に納めて力を溜め、抜き放つ。最大HPに応じた物理の大ダメージを与える。",
    ("draco_dragon", "frozen_breath"): "万物を凍らせる白い吐息を浴びせる氷属性攻撃。",
    ("draco_dragon", "white_wings"): "白い翼を大きく振るって薙ぎ払う物理攻撃。",
    ("draco_dragon", "snow_roar"): "咆哮で構えを崩し、次のラウンドの防御を無効にする。",
    ("heat_lizard", "fire_spit"): "喉から火の玉を吐き、最大HPに応じたダメージを与える。火傷を負わせることがある。",
    ("ruby_golem", "ruby_fist"): "赤い水晶の拳で殴りつける物理攻撃。",
    ("ruby_golem", "ruby_ray"): "赤い水晶から熱線を放つ炎属性攻撃。",
    ("prism_tree", "root_absorb"): "根から魔力を吸い上げ、一定の間隔でHPを回復する。",
    ("prism_tree", "prism_branch"): "水晶の枝で打ち据える物理攻撃。",
    ("prism_tree", "crystal_rain"): "結晶の雨を降らせる。属性はその時の輝きの色で変わる。",
    ("prism_tree", "aurora_torrent"): "虹色の光を溜めてから極光を放つ。最大HPに応じた大ダメージを与える。",
    ("ash_wraith", "ash_embrace"): "煤の体で抱きすくめる炎属性攻撃。窒息させる。",
    ("ash_wraith", "resentment"): "積もった怨みをぶつける闇属性攻撃。",
    ("ash_wraith", "soot_wave"): "黒い煤の波で押し包む。闇属性で、最大HPに応じたダメージを与える。",
    ("lava_drake", "lava_breath"): "溶岩混じりの吐息を浴びせる炎属性攻撃。",
    ("lava_drake", "hook_claw"): "鉤爪で引き裂く物理攻撃。",
    ("xanxus_phantom", "flame_vortex"): "炎の渦を張る。分身を倒すまで毎ラウンド炎属性のダメージが続く。",
    ("xanxus_phantom", "summon_meteor"): "隕石を呼び落とす炎属性攻撃。",
    ("xanxus_phantom", "inferno_focus"): "火球を溜めてから放つ。最大HPに応じた大ダメージを与え、火傷を負わせる。",
    ("ice_sentinel", "ice_hammer"): "凍りついた大槌を振り下ろす物理攻撃。",
    ("ice_sentinel", "frozen_stance"): "氷の鎧を固め、しばらく受けるダメージを減らす。",
    ("ice_assassin", "ice_blade_combo"): "氷の刃で素早く斬りつける氷属性攻撃。",
    ("ice_assassin", "frozen_poison"): "凍てつく毒を刃に乗せて斬りつける氷属性攻撃。",
    ("ghoul", "rotting_claw"): "腐った爪で掻きむしり、最大HPに応じたダメージを与える。麻痺することがある。",
    ("grave_knight", "grave_cleave"): "大剣を上段に構えて力を溜め、断ち割る。最大HPに応じた大ダメージを与える。",
    ("grave_knight", "binding_sword"): "黒い靄をまとう剣で斬りつける物理攻撃。弱体にする。",
    ("rock_giant", "rock_crusher"): "岩の剛腕で叩き潰し、最大HPに応じたダメージを与える。気絶することがある。",
    ("earth_worm", "earth_collapse"): "巨体を反らして力を溜め、叩きつける。最大HPに応じた大ダメージを与える。",
    ("earth_worm", "gravel_spray"): "砂礫を噴き上げる物理攻撃。目潰しにする。",
    ("npc_liese", "attack"): "聖なる力を込めて斬りつける聖属性攻撃。",
    ("npc_liese", "healing_prayer"): "傷が深くなると、祈りを捧げてHPを回復する。",
    ("dragon_knight_mounted", "dragon_charge"): "飛竜ごと突っ込み、竜槍で突く物理攻撃。",
    ("dragon_knight_mounted", "grey_wind"): "飛竜が灰色の風を吐きつける風属性攻撃。",
    ("dragon_knight_mounted", "dive"): "空から急降下して襲いかかる物理攻撃。",
    ("dragon_knight_human", "dragon_blood_spear"): "竜血の槍で鋭く突く物理攻撃。",
    ("dragon_knight_human", "piercing_spear"): "鎧ごと貫く突き。防御力を無視する物理攻撃。",
    ("dragon_knight_human", "dragon_stance"): "槍を構えて守りを固め、しばらく受けるダメージを減らす。",
    ("dragon_knight_human", "guardian_sentence"): "槍を引き絞って力を溜め、突き出す。最大HPに応じた大ダメージを与える。",
}

# The 40 provisional texts. Base targets: (enemy id, skill id, field) with field
# "release_text" or "warning" (= telegraph.warning). Overlay targets: ("overlay",
# enemy id, overlay path). Value: (text before 061, reviewed text or None = keep).
PROVISIONAL_TEXTS: dict[tuple[str, str, str], tuple[str, str | None]] = {
    ("ignis", "raging_inferno", "release_text"): (
        "【仮】{enemy}は凍てつく古傷の痛みに狂乱し、周囲一帯を紅蓮の炎で薙ぎ払った！", None),
    ("hobgoblin", "skull_crush", "release_text"): (
        "【仮】{enemy}は大棍棒を大きく振りかぶり、渾身の力で叩きつけた。", None),
    ("war_hound", "raging_bite", "release_text"): (
        "【仮】{enemy}は荒々しく唸り、顎を大きく開いて飛びかかった！", None),
    ("forest_wolf", "throat_bite", "release_text"): (
        "【仮】{enemy}は低く身を沈め、鋭い牙で急所へ飛びかかった！", None),
    ("slime_king", "royal_crush", "release_text"): (
        "【仮】{enemy}が全体重を乗せて落下し、地面ごと押し潰した！", None),
    ("slime_king", "royal_crush", "warning"): (
        "【仮】{enemy}の巨体が大きく膨れ上がり、天井すれすれまで跳び上がった……！",
        "【仮】{enemy}の巨体が大きく膨れ上がり、弾むように高々と跳び上がった……！"),
    ("goblin_king", "royal_cleave", "release_text"): (
        "【仮】{enemy}が大剣を両手で振りかぶり、床ごと叩き割った。",
        "【仮】{enemy}が渾身の力で大剣を振り下ろし、床ごと叩き割った。"),
    ("goblin_king", "royal_cleave", "warning"): (
        "【仮】{enemy}が錆びた大剣を両手で高く振りかぶり、全身に力を込めた……！", None),
    ("zebok", "nether_curse", "release_text"): (
        "【仮】{enemy}が呪言を放ち、凝縮された死の奔流が襲いかかった！", None),
    ("zebok", "nether_curse", "warning"): (
        "【仮】{enemy}が骨の杖を高く掲げると、黒い瘴気が渦を巻いて収束していく……！",
        "【仮】{enemy}が両腕を高く掲げると、黒い瘴気が渦を巻いて収束していく……！"),
    ("fire_elemental", "flame_torrent", "release_text"): (
        "【仮】{enemy}の核が激しく脈打ち、灼熱の炎が渦を巻いて噴き出した！",
        "【仮】{enemy}が燃える腕を突き出し、灼熱の炎が渦を巻いて噴き出した！"),
    ("ice_elemental", "freezing_breath", "release_text"): (
        "【仮】{enemy}が冷たい息を吐き出し、周囲の空気を凍らせた。", None),
    ("frost_dire_wolf", "blizzard_howl", "release_text"): (
        "【仮】{enemy}が天を仰いで吠えると、凍てつく吹雪が吹き荒れた。", None),
    ("frost_dire_wolf", "blizzard_howl", "warning"): (
        "【仮】{enemy}が深く息を吸い込むと、周囲の空気が白く凍りつき始めた……！", None),
    ("draco_human", "silver_secret_blade", "release_text"): (
        "【仮】{enemy}の剣が白く閃き、凍てつく斬撃が走った！",
        "【仮】{enemy}の剣が白く閃き、冷気を裂いて鋭い斬撃が走った！"),
    ("draco_human", "silver_secret_blade", "warning"): (
        "【仮】{enemy}が白銀の剣を鞘に納め、足元から凍てつく冷気が立ちのぼる……！",
        "【仮】{enemy}が青白い刃を鞘に納め、足元から凍てつく冷気が立ちのぼる……！"),
    ("heat_lizard", "fire_spit", "release_text"): (
        "【仮】{enemy}が喉を膨らませ、火の玉を吐き出した。", None),
    ("prism_tree", "aurora_torrent", "release_text"): (
        "【仮】{enemy}の枝先から、七色の極光が奔流となって放たれた！", None),
    ("prism_tree", "aurora_torrent", "warning"): (
        "【仮】{enemy}の幹の結晶が一斉に脈打ち、まばゆい七色の光が集まっていく……！", None),
    ("ash_wraith", "soot_wave", "release_text"): (
        "【仮】{enemy}が煤の腕を広げ、視界ごと包み込むように迫った。",
        "【仮】{enemy}が煤の腕を広げ、黒い煤の波で押し包むように迫った。"),
    ("xanxus_phantom", "inferno_focus", "release_text"): (
        "【仮】{enemy}が凝縮した劫火の球を解き放ち、爆炎が襲いかかった！", None),
    ("xanxus_phantom", "inferno_focus", "warning"): (
        "【仮】{enemy}の炎の輪郭が激しく燃え上がり、掌に巨大な火球が渦巻く……！", None),
    ("ghoul", "rotting_claw", "release_text"): (
        "【仮】{enemy}が黒ずんだ爪を振り回し、腐臭とともに飛びかかった。", None),
    ("grave_knight", "grave_cleave", "release_text"): (
        "【仮】{enemy}が両手で大剣を振り上げ、石床ごと断ち割った。",
        "【仮】{enemy}が上段から大剣を振り下ろし、石床ごと断ち割った。"),
    ("grave_knight", "grave_cleave", "warning"): (
        "【仮】{enemy}の兜に蒼い冥火が灯り、大剣を上段に大きく構え直した……！", None),
    ("rock_giant", "rock_crusher", "release_text"): (
        "【仮】{enemy}は岩の剛腕を振り上げ、大地ごと叩き潰した。", None),
    ("earth_worm", "earth_collapse", "release_text"): (
        "【仮】{enemy}が巨体をくねらせ、峡谷の底ごと叩き潰した。", None),
    ("earth_worm", "earth_collapse", "warning"): (
        "【仮】{enemy}が巨体を大きく反らし、峡谷の岩盤が激しく軋み始めた……！", None),
    ("dragon_knight_human", "guardian_sentence", "release_text"): (
        "【仮】{enemy}が大地を蹴って踏み込み、渾身の力で槍を突き出した！", None),
    ("dragon_knight_human", "guardian_sentence", "warning"): (
        "【仮】{enemy}は槍を深く引き絞り、鋭い眼差しでただ一点を見据えた……！", None),
    ("overlay", "draco_dragon", "skills.@id=frozen_breath.release_text"): (
        "【仮】{enemy}は白い冷気を吸い込み、すべてを凍らせる吐息を放った！",
        "【仮】{enemy}は溜め込んだ白銀の冷気を解き放ち、すべてを凍らせる吐息を浴びせた！"),
    ("overlay", "draco_dragon", "skills.@id=frozen_breath.telegraph"): (
        "【仮】{enemy}が深く息を吸い込み、喉の奥で白銀の冷気が渦巻いている……！", None),
    ("overlay", "dragon_knight_mounted", "skills.@id=dive.release_text"): (
        "【仮】{enemy}は空高く舞い上がり、槍先を揃えて急降下した！",
        "【仮】{enemy}は上空から一直線に急降下し、槍ごと突っ込んできた！"),
    ("overlay", "dragon_knight_mounted", "skills.@id=dive.telegraph"): (
        "【仮】{enemy}は翼を大きく広げて空高く舞い上がり、槍先をこちらへ向けた……！", None),
    ("overlay", "ice_assassin", "skills.@id=ice_blade_combo.release_text"): (
        "【仮】{enemy}は白い息とともに踏み込み、凍る刃を続けざまに振るった！", None),
    ("overlay", "ice_sentinel", "skills.@id=ice_hammer.release_text"): (
        "【仮】{enemy}は凍りついた大槌を高く掲げ、床ごと叩き潰した！", None),
    ("overlay", "ignis", "skills.@id=fire_breath.release_text"): (
        "【仮】{enemy}は深く息を吸い込み、灼熱の炎を吐き出した！",
        "【仮】{enemy}は喉の奥に溜めた灼熱の炎を、一気に吐き出した！"),
    ("overlay", "ignis", "skills.@id=fire_breath.telegraph"): (
        "【仮】{enemy}が大きく顎を開き、喉の奥に灼熱の炎が渦巻いている……！", None),
    ("overlay", "lava_drake", "skills.@id=lava_breath.release_text"): (
        "【仮】{enemy}の牙から赤黒い溶岩が滴り、噛み砕くように迫った。",
        "【仮】{enemy}が喉を鳴らし、赤黒い溶岩の吐息を浴びせかけた。"),
    ("overlay", "ruby_golem", "skills.@id=ruby_fist.release_text"): (
        "【仮】{enemy}が結晶の拳を振り上げ、床ごと叩き潰した。", None),
}

# The ice sentinels carry a hammer (portrait and skills), not a spear.
SENTINEL_SENTENCE = (
    "一歩近づくと、氷の番兵が軋む音を立てて槍を構え、扉の前を塞いだ。",
    "一歩近づくと、氷の番兵が軋む音を立てて氷槌を構え、扉の前を塞いだ。",
)

# --- End of Japanese text. ---------------------------------------------------


def _review(current: Any, where: str, original: str, final: str | None) -> str:
    target = original if final is None else final
    if current not in (original, target):
        raise ValueError(f"061 found unexpected text at {where}: {current!r}")
    return target


def _replace_sentence(value: Any, old: str, new: str) -> tuple[Any, int]:
    if isinstance(value, str):
        return value.replace(old, new), value.count(old)
    if isinstance(value, list):
        total = 0
        for index, child in enumerate(value):
            value[index], count = _replace_sentence(child, old, new)
            total += count
        return value, total
    if isinstance(value, dict):
        total = 0
        for key in value:
            value[key], count = _replace_sentence(value[key], old, new)
            total += count
        return value, total
    return value, 0


def migrate(pack: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(pack)
    enemies = {entry["id"]: entry for entry in result["enemies"]}

    def skill(enemy_id: str, skill_id: str) -> dict[str, Any]:
        found = next((entry for entry in enemies[enemy_id].get("skills", []) if entry["id"] == skill_id), None)
        if found is None:
            raise ValueError(f"061 target skill is missing: {enemy_id}/{skill_id}")
        return found

    for (enemy_id, skill_id), text in DESCRIPTIONS.items():
        skill(enemy_id, skill_id)["description"] = text

    overlays = result["difficulty_overlays"]["normal"]
    for (first, second, third), (original, final) in PROVISIONAL_TEXTS.items():
        where = f"{first}/{second}/{third}"
        if first == "overlay":
            matches = [entry for entry in overlays
                       if (entry["entity"], entry["id"], entry["path"]) == ("enemies", second, third)]
            if len(matches) != 1:
                raise ValueError(f"061 expects one overlay at {where}, found {len(matches)}")
            if third.endswith(".telegraph"):
                matches[0]["set"]["warning"] = _review(matches[0]["set"]["warning"], where, original, final)
            else:
                matches[0]["set"] = _review(matches[0]["set"], where, original, final)
        elif third == "warning":
            telegraph = skill(first, second)["telegraph"]
            telegraph["warning"] = _review(telegraph["warning"], where, original, final)
        else:
            record = skill(first, second)
            record[third] = _review(record[third], where, original, final)

    old, new = SENTINEL_SENTENCE
    _, replaced = _replace_sentence(result, old, new)
    if not replaced and new not in json.dumps(result, ensure_ascii=False):
        raise ValueError("061 could not find the ice sentinel sentence")

    # The reviewed overlay texts belong to this revision, also when replayed after older migrations.
    result["meta"]["content_revision"] = max(result["meta"]["content_revision"], REVISION)
    validate_difficulty(result)
    return result


def main() -> None:
    manifest = {}
    for name in ("dragon_rpg.json", "dragon_rpg_hybrid.json"):
        path = ROOT / "host/prompt/processed" / name
        original = json.loads(path.read_text(encoding="utf-8"))
        updated = migrate(original)
        if updated != original:
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(updated, ensure_ascii=False, indent=2) + "\n")
        manifest[name] = {"content_revision": updated["meta"]["content_revision"],
                          "overlay_sha256": overlay_fingerprint(updated)}
        print(f"{name}: {updated['meta']['content_revision']}")
    path = ROOT / "host/prompt/processed/difficulty/overlay_revision.json"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
