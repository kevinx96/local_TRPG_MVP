"""Install the reviewed 063 follow-up scenes for companions who left after the Xanxus escape.

Run after absence_texts_062 (chain_tail.TAIL). Text only: no effects, no numbers.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from host.difficulty import validate_difficulty

ROOT = Path(__file__).resolve().parents[2]
PACKS = ("dragon_rpg.json", "dragon_rpg_hybrid.json")

# --- All Japanese text for 063 lives below (design-owned). -------------------

TEXTS: dict[str, str] = {
    "liese.text": "療養中のリーゼを見舞う",
    "liese.preview": "あなたを庇って負った傷の具合を尋ねます",
    "liese.result": (
        "祭壇の脇の長椅子に、リーゼは腰を下ろしていた。傍らには、半分が黒く焼け焦げた銀の鎧が立てかけられている。"
        "「来てくださったのですね。……ご覧のとおり、剣を握れるのはもう少し先になりそうです」彼女は静かに微笑んだ。"
        "「あの炎の前で、あなたは火種を拒みました。私は、それを誇りに思います。どうか、ご無事で」"),
    "liese.postgame": (
        "リーゼは新しい鎧の留め金を確かめているところだった。あなたの話を聞き終えると、彼女は胸に手を当て、深く頭を下げた。"
        "「紅竜の炎は鎮まったのですね。……あの日、あなたの前に立ったことを、私は一度も悔やんでいません。"
        "光のご加護が、これからもあなたとともにありますように」"),
    "elio.text": "養生中のエリオを見舞う",
    "elio.preview": "水を使い果たした彼の具合を尋ねます",
    "elio.result": (
        "樫の葉亭の隅の卓で、エリオは水を張った椀をじっと見つめていた。水面は、さざ波ひとつ立たない。"
        "「やあ、来てくれたのか。見てのとおりさ。術が組めるようになるまで、もう少しかかりそうだ」"
        "彼は椀を脇へ押しやり、あなたを見上げて笑った。"
        "「でも、あの炎を二人でくぐり抜けたんだ。それだけで、水術士冥利に尽きるよ。……行っておいで。土産話を楽しみにしてる」"),
    "elio.postgame": (
        "エリオは椀の水面に、指先で小さな渦を立ててみせた。「見てくれ、やっと戻ってきた」"
        "あなたの話を聞くと、彼は目を丸くし、それから声を立てて笑った。"
        "「紅竜の件に片をつけてきたって？　まいったな、君には驚かされてばかりだ。"
        "……もう少し養生したら、僕はまた流れの旅さ。君と歩いた道のことは、どこへ行っても話の種にするよ」"),
    "robin.text": "弓の具合を尋ねる",
    "robin.preview": "焼け焦げた弓が直ったかどうかを尋ねます",
    "robin.result": (
        "ロビンは卓の上で、焼け焦げた弓に新しい弦を張っているところだった。「見てのとおり、まだ半人前の弓よ」"
        "彼女は弦を軽く弾き、音に顔をしかめた。"
        "「あの骸骨、次に会ったら眼窩にもう一本お見舞いしてやるわ。……先へ行って。戻ってきたら、一杯おごらせてもらうから」"),
    "robin_quest.escaped": (
        "「引き受けてくれるのね」ロビンは焼け焦げた弓に目をやり、肩をすくめた。"
        "「この弓じゃ、まだついていけない。でも、近道なら教えられるわ」"
        "彼女が卓の上に描いてくれた獣道をたどって森を抜けると、木々の間にゴブリンの砦が黒くそびえていた。"),
}

# Hybrid prepared turn id -> (gone npc id, replacement). Free input can hit their keywords in semi mode.
INN_ABSENCE: dict[str, tuple[str, str]] = {
    "ask_ian_advice": ("ian", "宿屋を見回しても、イアンの姿はもうどこにもない。尋ねられる相手は、ここにはいないようだ。"),
    "ask_ian_legend_fail": ("ian", "宿屋を見回しても、イアンの姿はもうどこにもない。尋ねられる相手は、ここにはいないようだ。"),
    "invite_robin_success": ("robin", "宿屋を見回しても、ロビンの姿はもうどこにもない。"),
    "invite_robin_fail": ("robin", "宿屋を見回しても、ロビンの姿はもうどこにもない。"),
}

# --- End of Japanese text. ----------------------------------------------------

CLEARED = {"any": [{"flag": "defeated_ignis"}, {"flag": "ignis_purified"}]}
NOT_CLEARED = [{"not_flag": "defeated_ignis"}, {"not_flag": "ignis_purified"}]
# key, location, action id, npc id, portrait, extra visibility, postgame variant
VISITS = (
    ("liese", "oaksdawn_chapel", "visit_liese_after_escape", "liese", "/static/images/npc_liese.png", [], True),
    ("elio", "oaksdawn_inn", "visit_elio_after_escape", "elio", "/static/images/npc_elio.png", [], True),
    ("robin", "inn", "visit_robin_after_escape", "robin", "/static/images/npc_robin.png", NOT_CLEARED, False),
)
# Ruling A′: after leaving at the Xanxus escape she is back in her old place.
PRESENCE = (("oaksdawn_chapel", "liese"), ("oaksdawn_inn", "elio"))


def _presence(key: str) -> dict[str, Any]:
    return {"any": [{"not_flag": f"recruited_{key}"}, {"flag": f"xanxus_escape_{key}"}]}


ROBIN_QUEST_VARIANT ={"requirements": {"flag": "xanxus_escape_robin"}, "text": TEXTS["robin_quest.escaped"]}


def _visit(key: str, location_id: str, action_id: str, npc_id: str, portrait: str,
           extra: list[dict[str, Any]], postgame: bool) -> dict[str, Any]:
    action = {"id": action_id, "text": TEXTS[f"{key}.text"], "preview": TEXTS[f"{key}.preview"], "risk": "判定不要",
              "intent_keywords": [TEXTS[f"{key}.text"]], "effects": [], "result_text": TEXTS[f"{key}.result"],
              "risk_source": "action", "npc_id": npc_id, "portrait_image": portrait, "once": f"{location_id}:{action_id}",
              "visible_requirements": {"all": [{"flag": f"recruited_{key}"}, {"flag": f"xanxus_escape_{key}"}, *extra]}}
    if postgame:
        action["result_variants"] = [{"requirements": deepcopy(CLEARED), "text": TEXTS[f"{key}.postgame"]}]
    return action


def _upsert(records: list[dict[str, Any]], record: dict[str, Any]) -> None:
    index = next((i for i, entry in enumerate(records) if entry.get("id") == record["id"]), None)
    if index is None:
        records.append(deepcopy(record))
    else:
        records[index] = deepcopy(record)


def _upsert_before_checks(records: list[dict[str, Any]], record: dict[str, Any]) -> None:
    """Earlier migrations keep the checks_e actions last in every location; stay ahead of them."""
    from scripts.scenario.checks_e import CHECKS

    check_ids = {entry[0] for entry in CHECKS}
    records[:] = [entry for entry in records if entry.get("id") != record["id"]]
    index = next((i for i, entry in enumerate(records) if entry.get("id") in check_ids), len(records))
    records.insert(index, deepcopy(record))


def _before_058_turns(location: dict[str, Any], action_id: str) -> None:
    """058 re-appends its own prepared turns on every run; keep ours ahead so both stay idempotent."""
    from scripts.scenario.story_polish_058 import _location_actions

    turns = location.get("hybrid", {}).get("prepared_turns")
    if not turns:
        return
    owned = {action["id"] for _, action in _location_actions().get(location["id"], [])}
    ours = [turn for turn in turns if turn.get("action_id") == action_id]
    rest = [turn for turn in turns if turn.get("action_id") != action_id]
    index = next((i for i, turn in enumerate(rest) if turn.get("action_id") in owned), len(rest))
    turns[:] = rest[:index] + ours + rest[index:]


def _refresh_absence(pack: dict[str, Any]) -> None:
    """Add scanner placeholder rows for the new prose only; every other row is kept as is."""
    from scripts.scenario.npc_combat import _absence_inventory

    fresh = deepcopy(pack)
    _absence_inventory(fresh)
    strings = set(TEXTS.values())
    additions = [entry for entry in fresh["npc_absence_texts"] if entry["text"] in strings]
    entries = pack.setdefault("npc_absence_texts", [])
    known = {entry["text"] for entry in entries}
    entries.extend(entry for entry in additions if entry["text"] not in known)
    entries.sort(key=lambda entry: (-len(str(entry.get("text") or "")), str(entry.get("text") or "")))


def migrate(pack: dict[str, Any]) -> dict[str, Any]:
    from scripts.scenario.story_polish_058 import _prepared_turns

    result = deepcopy(pack)
    locations = {entry["id"]: entry for entry in result["locations"]}
    for visit in VISITS:
        location = locations[visit[1]]
        action = _visit(*visit)
        if visit[0] == "robin":
            parent = next(entry for entry in location["actions"] if entry["id"] == "ask_robin")
            _upsert(parent["children"], action)
        else:
            _upsert_before_checks(location["actions"], action)
        _prepared_turns(location, action)
        _before_058_turns(location, action["id"])

    quest = next(entry for entry in locations["inn"]["actions"] if entry["id"] == "accept_robin_goblin_quest")
    variants = quest.setdefault("result_variants", [])
    variants[:] = [entry for entry in variants if entry.get("requirements") != ROBIN_QUEST_VARIANT["requirements"]]
    variants.append(deepcopy(ROBIN_QUEST_VARIANT))
    if any(turn.get("action_id") == quest["id"] for turn in locations["inn"].get("hybrid", {}).get("prepared_turns", [])):
        raise ValueError("063 expects no prepared turn for accept_robin_goblin_quest")

    for location_id, key in PRESENCE:
        requirements = locations[location_id]["npc_requirements"]
        if requirements.get(key) not in ({"not_flag": f"recruited_{key}"}, _presence(key)):
            raise ValueError(f"063 unexpected presence condition: {location_id}/{key}")
        requirements[key] = _presence(key)

    _refresh_absence(result)

    turns = {turn["id"]: turn for turn in locations["inn"].get("hybrid", {}).get("prepared_turns", [])}
    if all(turns.get(identifier, {}).get("trigger_keywords") for identifier in INN_ABSENCE):
        rows = {entry["text"]: entry for entry in result["npc_absence_texts"]}
        for identifier, (npc_id, replacement) in INN_ABSENCE.items():
            row = rows[turns[identifier]["draft"]["gm_text"]]
            if npc_id not in row["npc_ids"]:
                raise ValueError(f"063 replacement key not in row npc_ids: {identifier}")
            row.update(replacement=replacement, replacements={npc_id: replacement}, status="draft")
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
        print(f"{name}: 063 companion follow-ups ready")


if __name__ == "__main__":
    main()
