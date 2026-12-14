"""Install the reviewed 058 story polish (S1-S7) into both scenario packs.

All Japanese prose lives in TEXTS so design revisions touch one place.
Run after status_content_054 and normal_tuning_052; it adds no overlays.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Optional

from host.difficulty import apply_difficulty, numeric_snapshot, validate_difficulty

ROOT = Path(__file__).resolve().parents[2]
PACKS = ("dragon_rpg.json", "dragon_rpg_hybrid.json")
FREEZE = ROOT / "host/prompt/processed/difficulty/baby_numeric_freeze.json"
ENDINGS = ["ignis_defeated", "ignis_purified", "draco_defeated", "draco_defeated_with_ignis"]
XANXUS_PORTRAIT = "/static/images/npc_xanxus.png"

# ---------------------------------------------------------------------------
# Japanese prose (design-owned). Keys are stable; edit values only.
# ---------------------------------------------------------------------------
TEXTS: dict[str, str] = {
    # S1 refusing Xanxus
    "robin.text": "ロビンと共に拒む",
    "robin.preview": "ロビンの矢で隙を作り、炎の外へ逃れます",
    "robin.risk": "判定不要（ロビンが離脱）",
    "robin.result": (
        "「お断りだね」ロビンの矢がザンザスの眼窩に突き立ち、炎が一瞬揺らいだ。続けざまの矢が火の壁に穴を穿つ。"
        "あなたはロビンの肩を借り、その隙間から転がり出た。背後で骸骨の笑い声が響く。"
        "「小賢しい。……今は見逃してやろう。紅竜の心臓は、いずれ我が手に落ちる」\n"
        "煙の届かない路地まで来ると、ロビンは焼け焦げた弓を見下ろした。"
        "「弦をやられたよ。悪いけど、ここから先は付き合えない。……王都で待ってるからさ」"
    ),
    "liese.text": "リーゼと共に拒む",
    "liese.preview": "聖騎士の祈りで炎を退け、退路を開きます",
    "liese.risk": "判定不要（リーゼが離脱）",
    "liese.result": (
        "リーゼが剣を掲げ、あなたの前に立った。「光よ、この者を守りたまえ」"
        "白い光の壁がザンザスの炎を押し返し、骸骨の魔法使いが顔を背ける。リーゼに支えられ、あなたは炎の外へ逃れた。\n"
        "煙の届かない場所まで来ると、リーゼは膝をついた。銀の鎧の半分が黒く焼け焦げている。"
        "「……申し訳ありません。この傷では足手まといになります。私は城塞へ戻ります。あなたの旅路に、光のご加護を」"
    ),
    "elio.text": "エリオと共に拒む",
    "elio.preview": "水の帳で炎をしのぎ、退路を開きます",
    "elio.risk": "判定不要（エリオが離脱）",
    "elio.result": (
        "「今だ、息を止めて！」エリオが杖を掲げると、足元の地面を割って水が噴き上がり、二人を包む水の帳となった。"
        "ザンザスの炎が水の膜に触れ、白い蒸気に変わる。視界が蒸気に閉ざされた隙に、あなたたちは街道の外へ駆け抜けた。\n"
        "ようやく足を止めると、エリオは杖にすがって荒い息をついた。"
        "「……ごめん、水を使いすぎた。しばらくは術が組めそうにない。僕は城塞へ戻るよ。君は、行くんだろう？」"
    ),
    "gald.text": "街道の荷馬車に賭ける",
    "gald.preview": "近づいてくる車輪の音に気づきます。行商人ガルドかもしれません",
    "gald.risk": "判定不要（所持金を失う）",
    "gald.result": (
        "「どけどけえっ！」炎の街道に、荷馬車が突っ込んできた。手綱を握っているのは行商人ガルドだ。"
        "荷台から転がり落ちた油樽が燃え上がり、ザンザスの前に火柱が立つ。「乗れ、命の恩人！」"
        "あなたが荷台に転がり込むと、馬は煙の中を一直線に駆け抜けた。\n"
        "荷馬車が止まったのは、炎が凍りついた奇妙な一角だった。ガルドは焦げた荷台を振り返り、乾いた笑い声を上げた。"
        "「売り物は半分灰になっちまった。あんたの財布も少し焦げたみたいだが……ま、命あっての物種だ。これで貸し借りなしだぜ」"
    ),
    "holy_water.text": "聖水を浴びせて拒む",
    "holy_water.preview": "聖水（僧侶はMP6でも可）。骸骨の炎をひるませ、その隙に逃れます",
    "holy_water.risk": "判定不要",
    "holy_water.result": (
        "あなたは残る魔力のすべてを祈りに変えた。白い光が弾け、骸骨の魔法使いが顔を覆ってよろめく。"
        "「おのれ……忌々しい光め！」炎の壁が揺らいだ一瞬を逃さず、あなたは煙の中へ身を投げた。"
        "背後から、怒りに満ちた声が追ってくる。「覚えておけ。火種を拒んだこと、紅竜の巣で悔やむがいい」"
    ),
    "holy_water.item": (
        "あなたは懐の聖水を、残る力を振り絞ってザンザスへ浴びせた。白い蒸気が噴き上がり、骸骨の魔法使いが顔を覆ってよろめく。"
        "「おのれ……教会の水か！」炎の壁が揺らいだ一瞬を逃さず、あなたは煙の中へ身を投げた。"
        "背後から、怒りに満ちた声が追ってくる。「覚えておけ。火種を拒んだこと、紅竜の巣で悔やむがいい」"
    ),
    # S2 king hints
    "king_allies.text": "力を貸してくれる者について尋ねる",
    "king_allies.result": "王は静かに頷いた。「いま城下で打てる手は、もう打ってあるようだ。……あとは、わしが近衛を動かすだけだ」",
    "king_allies.mina": (
        "王は少し考えてから口を開いた。「宮廷の魔術師たちの話では、城下の魔法店には、冷気を退ける術に通じた者がいるそうだ。"
        "……あの店の力を借りられれば心強いのだが」"
    ),
    "king_allies.robert": (
        "王は窓の外の城下に目をやった。「城下の鍛冶屋は、かつて竜の鱗をも断つ剣を打った家だと聞く。"
        "……あの家の技が、今も絶えずに残っていればよいが」"
    ),
    "king_allies.robin": (
        "王は声を落とした。「近衛の報告では、城下の宿に、金持ちの屋敷ばかりを狙う女の弓使いが出入りしているそうだ。"
        "……捕らえよとは言わぬ。今は、そういう者の手も借りたい」"
    ),
    "king_allies.charm": "王は眉を寄せた。「ドラコは己の屋敷に、誰も近づけぬ部屋を持っている。長年仕えた侍従でさえ、中を見たことがないそうだ」",
    # S3 epilogues
    "ep.liese": "聖騎士リーゼは暁の守護団に戻り、今も古戦場の死者のために祈りを欠かさない。",
    "ep.liese_scorched": (
        "ザンザスの炎からあなたを庇ったリーゼの鎧は、焼け跡を残したまま礼拝堂に納められた。"
        "本人は新しい鎧をまとい、今日も城壁に立っている。"
    ),
    "ep.elio": "水術士エリオは峡谷の地鳴りを調べ終えると、また流れの旅に出た。",
    "ep.elio_spent": "炎の街道で水を使い果たしたエリオは、城塞でしばらく養生したのち、また流れの旅に戻ったという。",
    "ep.fire_bat": "旅から戻った火コウモリ竜は、毎晩サラの枕元で小さな炎を灯している。",
    "ep.fire_bat_prism": "虹晶を食べた火コウモリ竜の炎は、今も七色にきらめいている。サラの道具屋のちょっとした名物になった。",
    "ep.gareth_watch": "城塞の城壁では、今日も竜騎士ガレスと飛竜ノクスが峠を見張っている。何も起きない日が続いているそうだ。",
    "ep.gareth_withdrawn": (
        "竜騎士ガレスは二度と城壁に戻らなかった。灰色の飛竜が夜空を横切るのを見たという噂だけが、ときおり町に流れてくる。"
    ),
    "ep.zebok_paid": "夜の路地裏から、怪しい商人の姿はいつの間にか消えていた。手元に残った呪いの品だけが、ときおり笑い声のように軋む。",
    "ep.zebok_escaped": "亡霊主宰ゼボクは夜の路地から姿を消した。滅びたのか、別の町で店を開いたのか、知る者はいない。",
    "ep.ian_avenged": "イアンは砕けた氷の太刀の欠片を、宿の壁に飾った。「仇は取ってもらった」と、客に話すことがあるという。",
    "ep.ian_unresolved": "イアンは今も、氷の太刀を砕いた霜の正体を知らない。宿の客に、白い竜の噂を尋ねることがあるという。",
    "ep.battlefield_both": "古戦場の霧は年ごとに薄れていった。老司祭の知らせを受け取った家族たちが、花を携えてその街道を訪れるという。",
    "ep.battlefield_bell": "鐘が鳴って以来、古戦場の霧は年ごとに薄れ、旅人がその街道を使うようになった。",
    "ep.nameless_soldiers": "老司祭の知らせは、十年ぶりに兵士たちの家族のもとへ届いた。",
    "ep.workshop_hearth": "城塞工房の炉は新しい火床で燃え続け、ブリギッテは今日も白銀の剣に光の紋を刻んでいる。",
    "ep.refuge_hearth": "避難所の竈の火は、村が建て直されるまで一度も消えなかった。",
    "ep.sarah_scarf": "その冬、サラの母親の首元には、娘が編んだ襟巻きが巻かれていた。",
    "ep.xanxus_escaped": "火種を拒まれたザンザスは、燃える街道から姿を消した。骸骨の魔法使いが次に誰へ火種を差し出すのか、知る者はいない。",
    "ep.xanxus_denied": "紅竜の心臓を手に入れ損ねたザンザスの行方は知れない。あなたの胸の火種は、今も時おり思い出したように熱を帯びる。",
    # S4
    "ransacked.text": "荒らされた部屋を調べる",
    "ransacked.result": (
        "荒らされた部屋を、イアンと二人で見て回った。窓は外から凍らされ、内側へ砕けている。"
        "床に散ったガラスの縁には、真夏だというのに白い霜がこびりついていた。窓の下の足跡は、将軍の屋敷のある坂の方へ続いている。"
        "「……ただの物盗りじゃないな。こんな真似ができる奴は、そうはいない」"
    ),
    "ransacked.ian": (
        "荒らされた部屋を、イアンと二人で見て回った。窓は外から凍らされ、内側へ砕けている。"
        "床に散ったガラスの縁には、真夏だというのに白い霜がこびりついていた。窓の下の足跡は、将軍の屋敷のある坂の方へ続いている。"
        "イアンは霜を指でなぞり、顔をしかめた。「この霜……太刀を砕いたのと同じだ。鱗を持っていったのは、俺の太刀を駄目にした奴と同じ手だ」"
    ),
    # S5
    "general_valley.text": "将軍に竜の谷のことを尋ねる",
    "general_valley.result": (
        "ドラコは穏やかな笑みを崩さずに答えた。「あの邪竜は十年前、王国の兵を一人残らず焼いた獣だ。情けをかける必要はない。"
        "……凍てつかせ、確実に止めを刺すことだ」"
    ),
    "general_valley.ten_years": (
        "ドラコは穏やかな笑みを崩さずに答えた。「あの邪竜は十年前、王国の兵を一人残らず焼いた獣だ。情けをかける必要はない」"
        "あなたが十年前の遠征に触れると、その笑みがわずかに固まった。"
        "「……あの遠征か。陛下がご自身でお決めになったことだ。誰の進言でもない」将軍はそれだけ言うと、静かに目を逸らした。"
    ),
    "royal_guards.name": "近衛兵",
    "royal_guards.description": "玉座の左右に並ぶ近衛兵たち。",
    "royal_guards.success": "近衛兵たちは、国王よりも先に将軍の顔色をうかがっている。将軍が小さく頷くまで、誰一人として動かなかった。",
    "royal_guards.failure": "近衛兵たちは直立したまま、身じろぎもしない。",
    "festival_guard.text": "行き交う近衛兵に声をかける",
    "festival_guard.result": (
        "近衛兵は足を止めずに答えた。「将軍のご命令で、今夜から宿屋のあたりの見回りは、"
        "近衛ではなく将軍の手の者が受け持つそうです。……英雄殿の護衛、だとか」"
    ),
    "festival_guard.after": (
        "近衛兵は声をひそめた。「昨夜、宿屋で騒ぎがあったそうですね。……おかしいな。"
        "あの辺りは、将軍の手の者が固めていたはずなんですが」"
    ),
    # S6
    "oak_sun_crest.name": "騎士団の紋章",
    "oak_sun_crest.description": "壁に刻まれた、樫の葉と昇る太陽の紋章。",
    "oak_sun_crest.success": "紋章の下に、削れかけた文字が残っていた。「この水、城塞を守る」。水路は、どこかの城塞へ通じているらしい。",
    "oak_sun_crest.failure": "苔に覆われて、紋章の細部までは読み取れなかった。",
    "drifted_pack.name": "流れ着いた荷袋",
    "drifted_pack.description": "流れ着いた荷袋",
    "drifted_pack.success": "岩に引っかかった荷袋の中に、濡れずに残った薬草が一束あった。",
    "drifted_pack.failure": "水音が反響して、何も見つけられなかった。",
    "charred_shields.name": "焦げた盾",
    "charred_shields.description": "橋のたもとに積み重なった、焼け焦げた盾。",
    "charred_shields.success": (
        "盾の表には、煤の下に王国軍の紋章が残っていた。どれも同じ頃に焼かれたものらしい。"
        "……十年前、この谷へ送られた兵たちのものだろうか。"
    ),
    "charred_shields.failure": "盾は炭のように脆く、触れたそばから崩れていった。",
    "nest_frost_streak.name": "岩肌の霜",
    "nest_frost_streak.description": "巣穴の入口の岩肌。",
    "nest_frost_streak.success": "灼熱の風が吹きつける岩肌に、一筋だけ白い霜がこびりついていた。霜は、巣の奥へ向かって続いている。",
    "nest_frost_streak.failure": "熱気で目が霞み、よく見えなかった。",
    "watch_log_board.name": "見張り番の掲示板",
    "watch_log_board.description": "兵舎の前に掲げられた、見張り番の記録板。",
    "watch_log_board.success": "板には、峠が崩れた夜の記録が残っていた。「夜半、白く大きな影、谷の方角へ飛び去る。直後に峠崩落。要確認」",
    "watch_log_board.failure": "細かい字がびっしりと並び、読む気が失せた。",
    "triumph_petals.name": "舞い散る花びら",
    "triumph_petals.description": "凱旋を祝って撒かれる花びら。",
    "triumph_petals.success": "舞い落ちる花びらに、季節外れの雪片がひとひら混じっていた。手のひらに受けると、すぐに溶けて消えた。",
    "waving_general.name": "人混みの向こうの将軍",
    "waving_general.description": "歓声の向こうで手を振る将軍ドラコ。",
    "waving_general.success": "将軍は笑顔で手を振っている。だがその目は歓声ではなく、あなたの荷物を追っていた。",
    "waving_general.failure": "将軍は穏やかに手を振っている。",
    "mansion_hill.name": "屋敷へ続く坂",
    "mansion_hill.description": "大通りの奥、大きな屋敷が並ぶ坂道。",
    "mansion_hill.success": (
        "坂の上の将軍の屋敷から、風もないのに白い霧が流れ下ってくる。"
        "坂の途中の物売りが、気味悪そうに首をすくめた。「あのお屋敷、近頃ずっとああなんですよ。夜になると、もっとひどい」"
    ),
    "mansion_hill.failure": "坂の上の屋敷は、静まり返っている。",
    "refugee_miner.text": "煤けた鉱夫に話しかける",
    "refugee_miner.result": (
        "避難所の隅で、煤だらけの男が膝を抱えていた。峡谷の鉱夫だという。"
        "「……あの夜、峠の上を白いものが飛んでいったんだ。その直後に山が崩れた。あれは竜だ。白い竜だった。"
        "道具も何もかも置いて、この村まで逃げてきたよ」"
    ),
    # S7
    "mana_veil.icon": "凝",
    "grey_dragon_scale.description": "竜騎士の飛竜から剥がれ落ちた、くすんだ灰色の鱗。鉄のように硬い。",
}
# drifted_pack has no description in the draft; like gald_cart/bridge_ropes it repeats the name.

# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------
S1_ROUTES = (
    # id, text key, visible requirement, npc id, extra effects, flag
    ("refuse_xanxus_with_robin", "robin", {"companion_id": "robin"}, "robin",
     [{"clear_companion": True}], "xanxus_escape_robin"),
    ("refuse_xanxus_with_liese", "liese", {"companion_id": "paladin_liese"}, "liese",
     [{"clear_companion": True}], "xanxus_escape_liese"),
    ("refuse_xanxus_with_elio", "elio", {"companion_id": "hydromancer_elio"}, "elio",
     [{"clear_companion": True}], "xanxus_escape_elio"),
    ("refuse_xanxus_with_gald", "gald", {"all": [{"flag": "saved_gald"}, {"not_flag": "npc_gone_gald"}]}, "gald",
     [{"gold_change": -30}], "xanxus_escape_gald"),
)
# Not installed: postgame_chat_robin variants for robin_refused (S4); test_spring_postgame pins
# that action's result_variants to the single ignis_purified variant.
# Holy water route: requirement/cost shaped exactly like xanxus_at_nest.cleanse_fire_seed
# (聖水 ×1 or cleric MP 6) so it only uses registered numeric paths.
HOLY_WATER_ID = "refuse_xanxus_holy_water"
HOLY_WATER = {"has_item": "聖水"}
# Prepared turns are chosen after effects, when the water is already gone; this marker
# lets the semi-mode text follow the branch that actually ran.
HOLY_WATER_USED = "xanxus_escape_used_holy_water"

EPILOGUE_SPECS: tuple[tuple[str, Any, list[str], Optional[list[str]]], ...] = (
    ("liese", {"all": [{"flag": "recruited_liese"}, {"not_flag": "xanxus_escape_liese"}]}, ["liese"], None),
    ("liese_scorched", {"flag": "xanxus_escape_liese"}, ["liese"], None),
    ("elio", {"all": [{"flag": "recruited_elio"}, {"not_flag": "xanxus_escape_elio"}]}, ["elio"], None),
    ("elio_spent", {"flag": "xanxus_escape_elio"}, ["elio"], None),
    ("fire_bat", {"all": [{"flag": "borrowed_fire_bat_dragon"}, {"not_flag": "fire_bat_empowered"}]},
     ["sarah", "fire_bat_dragon"], None),
    ("fire_bat_prism", {"all": [{"flag": "borrowed_fire_bat_dragon"}, {"flag": "fire_bat_empowered"}]},
     ["sarah", "fire_bat_dragon"], None),
    ("gareth_watch", {"all": [{"flag": "visited_oaksdawn"}, {"not_flag": "town_blood"}]}, ["dragon_knight"], None),
    # gone(dragon_knight) is true once defeated, so this entry must not require him.
    ("gareth_withdrawn", {"flag": "dragon_knight_defeated"}, [], None),
    ("refuge_hearth", {"flag": "completed_refuge_hearth"}, [], None),
    ("sarah_scarf", {"flag": "completed_sarah_scarf"}, ["sarah"], None),
    ("xanxus_denied", {"all": [{"flag": "xanxus_denied_core"}, {"not_flag": "fire_seed_removed"}]}, ["xanxus"], None),
    ("xanxus_escaped", {"flag": "escaped_xanxus"}, ["xanxus"], None),
    ("battlefield_both", {"all": [{"flag": "laid_battlefield_to_rest"}, {"flag": "completed_nameless_soldiers"}]},
     ["oaksdawn_priest"], None),
    ("battlefield_bell", {"all": [{"flag": "laid_battlefield_to_rest"}, {"not_flag": "completed_nameless_soldiers"}]},
     [], None),
    ("nameless_soldiers", {"all": [{"flag": "completed_nameless_soldiers"}, {"not_flag": "laid_battlefield_to_rest"}]},
     ["oaksdawn_priest"], None),
    ("workshop_hearth", {"flag": "rewarded_workshop_hearth"}, ["brigitte"], None),
    ("zebok_paid", {"all": [{"flag": "curse_price_paid"}, {"not_flag": "zebok_escaped"}]}, [], None),
    ("zebok_escaped", {"flag": "zebok_escaped"}, [], None),
    ("ian_avenged", {"flag": "accepted_ian_request"}, ["ian"], ["draco_defeated", "draco_defeated_with_ignis"]),
    ("ian_unresolved", {"flag": "accepted_ian_request"}, ["ian"], ["ignis_defeated", "ignis_purified"]),
)
# Placement (design plan A): anchor id -> new ids inserted right after it; None = list end.
EPILOGUE_ORDER: tuple[tuple[Optional[str], tuple[str, ...]], ...] = (
    ("robin", ("liese", "liese_scorched", "elio", "elio_spent", "fire_bat", "fire_bat_prism",
               "gareth_watch", "gareth_withdrawn")),
    ("riku_returned", ("refuge_hearth", "sarah_scarf")),
    ("xanxus_core", ("xanxus_denied", "xanxus_escaped")),
    # holy_sword_049 re-appends its two epilogues last, so the "end" group sits before them.
    ("defeated_xanxus", ("battlefield_both", "battlefield_bell", "nameless_soldiers", "workshop_hearth",
            "zebok_paid", "zebok_escaped", "ian_avenged", "ian_unresolved")),
)
NEW_EPILOGUE_IDS = tuple(spec[0] for spec in EPILOGUE_SPECS)


def _observe(key: str, roll: dict[str, Any], once: str, effects: list[dict[str, Any]],
             failure: bool = True) -> dict[str, Any]:
    reveal: dict[str, Any] = {"roll": roll, "success_text": TEXTS[f"{key}.success"],
                              "failure_text": TEXTS[f"{key}.failure"] if failure else "",
                              "success_effects": effects, "failure_effects": [], "once": once}
    return {"id": key, "name": TEXTS[f"{key}.name"], "description": TEXTS[f"{key}.description"],
            "traits": [], "observe_reveals": reveal}


def _check(attribute: str, skill: str, dc: int) -> dict[str, Any]:
    return {"dice_type": f"1d20+{attribute}", "dc": dc, "skill": skill}


# Location id -> objects appended to that location.
OBJECTS: dict[str, tuple[dict[str, Any], ...]] = {
    "castle": (_observe("royal_guards", _check("wis", "洞察", 10), "observed_royal_guards", []),),
    "cave_waterway": (
        _observe("oak_sun_crest", _check("int", "調査", 10), "observed_oak_sun_crest", []),
        _observe("drifted_pack", _check("wis", "知覚", 8), "observed_drifted_pack",
                 [{"add_item": {"id": "herb", "name": "薬草", "quantity": 1}}]),
    ),
    "valley_lava_bridge": (_observe("charred_shields", _check("int", "調査", 12), "observed_charred_shields",
                                    [{"set_flag": "heard_human_caused_dragon_return"}]),),
    "valley_nest_gate": (_observe("nest_frost_streak", _check("wis", "知覚", 12), "observed_nest_frost_streak",
                                  [{"set_flag": "frost_trace_seen"}]),),
    "oaksdawn_square": (_observe("watch_log_board", _check("wis", "知覚", 10), "observed_watch_log_board",
                                 [{"set_flag": "heard_pass_rumor"}]),),
    "royal_gate": (
        _observe("triumph_petals", {"dice_type": "none", "dc": 0}, "observed_triumph_petals", [], failure=False),
        _observe("waving_general", _check("wis", "洞察", 12), "observed_waving_general", []),
    ),
    "castle_town": (_observe("mansion_hill", _check("wis", "知覚", 12), "observed_mansion_hill",
                             [{"set_flag": "heard_gald_rumor"}]),),
}


def _action(identifier: str, text: str, result: str, **fields: Any) -> dict[str, Any]:
    record = {"id": identifier, "text": text, "preview": fields.pop("preview", ""), "risk": fields.pop("risk", "判定不要"),
              "intent_keywords": [text], "effects": fields.pop("effects", []), "result_text": result,
              "risk_source": "action"}
    record.update(fields)
    return record


def _rescue_unavailable(pack: dict[str, Any], rescue: dict[str, Any]) -> dict[str, Any]:
    """Negate refuse_xanxus_with_rescue: visible_after plus npc_id availability."""
    if rescue.get("visible_requirements") or rescue.get("requirements") or rescue.get("hidden_after"):
        raise ValueError("058 expects the rescue to be gated only by visible_after and npc_id")
    npc = next(entry for entry in pack["npcs"] if entry["id"] == rescue["npc_id"])
    profile = npc.get("npc_combat", {})
    if profile.get("gone_flag"):
        raise ValueError("058 rescue negation does not handle gone_flag")
    shared = profile.get("shared_npc_ids", [rescue["npc_id"]])
    return {"any": [{"not_flag": rescue["visible_after"]}, *({"flag": f"npc_gone_{i}"} for i in shared)]}


def _s1_actions(pack: dict[str, Any], rescue: dict[str, Any]) -> list[dict[str, Any]]:
    unavailable = _rescue_unavailable(pack, rescue)
    actions = []
    for identifier, key, requirement, npc_id, extra, flag in S1_ROUTES:
        actions.append(_action(
            identifier, TEXTS[f"{key}.text"], TEXTS[f"{key}.result"], preview=TEXTS[f"{key}.preview"],
            risk=TEXTS[f"{key}.risk"], npc_id=npc_id, portrait_image=XANXUS_PORTRAIT, risk_source="destination",
            visible_requirements={"all": [deepcopy(unavailable), deepcopy(requirement)]},
            effects=[*deepcopy(extra), {"set_flag": flag}, {"set_flag": "escaped_xanxus"},
                     {"current_location": "village_frozen_clue"}]))
    actions.append(_action(
        HOLY_WATER_ID, TEXTS["holy_water.text"], TEXTS["holy_water.result"], preview=TEXTS["holy_water.preview"],
        risk=TEXTS["holy_water.risk"], portrait_image=XANXUS_PORTRAIT, risk_source="destination",
        visible_requirements={"all": [deepcopy(unavailable), {"any": [deepcopy(HOLY_WATER), {"character_id": "cleric"}]}]},
        requirements={"any": [deepcopy(HOLY_WATER), {"all": [{"character_id": "cleric"}, {"mp_gte": 6}]}]},
        effects=[{"branch": {"requirements": deepcopy(HOLY_WATER),
                             "then": [{"remove_item": {"name": "聖水", "quantity": 1}}, {"set_flag": HOLY_WATER_USED}],
                             "else": [{"mp_change": -6}]}},
                 {"set_flag": "xanxus_escape_holy_water"}, {"set_flag": "escaped_xanxus"},
                 {"current_location": "village_frozen_clue"}],
        result_variants=[{"requirements": deepcopy(HOLY_WATER), "text": TEXTS["holy_water.item"]}]))
    return actions


def _king_allies() -> dict[str, Any]:
    variants = [
        ({"all": [{"flag": "mina_rescued"}, {"not_flag": "mina_quest_done"}, {"not_flag": "npc_gone_warlock"},
                  {"not_flag": "npc_gone_blue_robed_mage"}, {"not_flag": "npc_gone_mina"}]}, "mina"),
        ({"all": [{"has_item": "刻印のハンマー"}, {"not_flag": "robert_hammer_returned"},
                  {"not_flag": "npc_gone_blacksmith"}]}, "robert"),
        ({"all": [{"flag": "cleared_goblin_fort"}, {"not_flag": "invited_robin"}, {"not_flag": "npc_gone_robin"}]}, "robin"),
        ({"all": [{"lacks_item": "霜封じの護符"}, {"not_flag": "opened_scale_box"},
                  {"any": [{"flag": "heard_gald_rumor"}, {"flag": "noticed_general_frost"},
                           {"flag": "heard_xanxus_betrayal"}, {"has_item": "白い竜鱗"}]}]}, "charm"),
    ]
    return _action("ask_king_allies", TEXTS["king_allies.text"], TEXTS["king_allies.result"],
                   visible_after="king_trust", npc_id="king",
                   result_variants=[{"requirements": req, "text": TEXTS[f"king_allies.{key}"]} for req, key in variants])


def _location_actions() -> dict[str, list[tuple[str, dict[str, Any]]]]:
    """Location id -> (anchor action id, new action) pairs; the action follows its anchor."""
    return {
        "king_private_room": [("gauge_king_resolve", _king_allies())],
        "inn": [("rest_at_inn", _action(
            "inspect_ransacked_room", TEXTS["ransacked.text"], TEXTS["ransacked.result"],
            visible_after="scale_stolen", once="inspected_ransacked_room", npc_id="ian",
            effects=[{"set_flag": "noticed_general_frost"}],
            result_variants=[{"requirements": {"any": [{"flag": "accepted_ian_request"}, {"flag": "read_ian_grief_done"}]},
                              "text": TEXTS["ransacked.ian"]}]))],
        "castle": [("ask_general_advice", _action(
            "ask_general_valley", TEXTS["general_valley.text"], TEXTS["general_valley.result"],
            once="asked_general_valley", npc_id="general",
            visible_requirements={"all": [{"not_flag": "defeated_ignis"}, {"not_flag": "ignis_purified"}]},
            result_variants=[{"requirements": {"flag": "heard_human_caused_dragon_return"},
                              "text": TEXTS["general_valley.ten_years"]}]))],
        "festival_town": [("read_crowd_rumor", _action(
            "ask_festival_guard", TEXTS["festival_guard.text"], TEXTS["festival_guard.result"],
            once="asked_festival_guard",
            result_variants=[{"requirements": {"flag": "assassins_attacked"}, "text": TEXTS["festival_guard.after"]}]))],
        "village": [("tend_refugees", _action(
            "ask_refugee_miner", TEXTS["refugee_miner.text"], TEXTS["refugee_miner.result"],
            once="asked_refugee_miner", hidden_after="read_miner_diary",
            effects=[{"set_flag": "read_miner_diary"}]))],
    }


def _place_after(records: list[dict[str, Any]], anchor: Optional[str], new: list[dict[str, Any]]) -> None:
    ids = {record["id"] for record in new}
    records[:] = [record for record in records if record.get("id") not in ids]
    index = len(records) if anchor is None else next(
        i for i, record in enumerate(records) if record.get("id") == anchor) + 1
    records[index:index] = deepcopy(new)


def _prepared_turns(location: dict[str, Any], action: dict[str, Any],
                    turn_requirements: Optional[list[Any]] = None) -> None:
    """Semi mode reads prepared text instead of result_text; mirror variants first."""
    turns = location.get("hybrid", {}).get("prepared_turns")
    if not isinstance(turns, list) or not turns:
        return
    rows = []
    for index, variant in enumerate(action.get("result_variants", [])):
        rows.append({"id": f"{action['id']}_variant_{index + 1}", "purpose": "choice_response",
                     "action_id": action["id"], "outcome": "neutral",
                     "requirements": deepcopy(turn_requirements[index] if turn_requirements else variant["requirements"]),
                     "draft": {"gm_text": variant["text"], "system_log": "", "state_delta": {}, "choices": []}})
    rows.append({"id": f"{action['id']}_neutral", "purpose": "choice_response", "action_id": action["id"],
                 "outcome": "neutral",
                 "draft": {"gm_text": action["result_text"], "system_log": "", "state_delta": {}, "choices": []}})
    ids = {row["id"] for row in rows}
    turns[:] = [turn for turn in turns if turn.get("id") not in ids] + rows


def _epilogues(pack: dict[str, Any]) -> None:
    texts = {identifier: TEXTS[f"ep.{identifier}"] for identifier in NEW_EPILOGUE_IDS}
    records = {}
    for identifier, requirement, npcs, endings in EPILOGUE_SPECS:
        record: dict[str, Any] = {"id": identifier, "endings": list(endings or ENDINGS),
                                  "requirements": deepcopy(requirement), "text": texts[identifier]}
        if npcs:
            record["npc_ids_required"] = list(npcs)
        records[identifier] = record
    entries = pack["epilogues"]
    entries[:] = [entry for entry in entries if entry.get("id") not in records]
    for anchor, identifiers in EPILOGUE_ORDER:
        _place_after(entries, anchor, [records[i] for i in identifiers])


def _absence(pack: dict[str, Any]) -> None:
    """Add the 041/045 absence inventory rows (TODO(design) placeholders) for new prose only."""
    from scripts.scenario.npc_combat import _absence_inventory

    fresh = deepcopy(pack)
    _absence_inventory(fresh)
    strings = set(TEXTS.values())
    additions = [entry for entry in fresh["npc_absence_texts"] if entry["text"] in strings]
    # Rows at the same path are replaced so a later prose revision leaves no stale row.
    paths = {entry["path"] for entry in additions}
    entries = pack.setdefault("npc_absence_texts", [])
    entries[:] = [entry for entry in entries if entry.get("path") not in paths and entry.get("text") not in strings]
    entries.extend(additions)
    entries.sort(key=lambda entry: (-len(str(entry.get("text") or "")), str(entry.get("text") or "")))
    scanned = {entry["id"]: entry for entry in fresh["epilogues"]}
    for entry in pack["epilogues"]:
        if entry["id"] in NEW_EPILOGUE_IDS and scanned[entry["id"]].get("npc_ids_required"):
            entry["npc_ids_required"] = scanned[entry["id"]]["npc_ids_required"]


def migrate(pack: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(pack)
    locations = {entry["id"]: entry for entry in result["locations"]}
    ultimatum = locations["xanxus_ultimatum"]
    rescue = next(entry for entry in ultimatum["actions"] if entry["id"] == "refuse_xanxus_with_rescue")
    s1 = _s1_actions(result, rescue)
    _place_after(ultimatum["actions"], "refuse_xanxus_with_rescue", s1)
    for action in s1:
        _prepared_turns(ultimatum, action, [{"flag": HOLY_WATER_USED}] if action["id"] == HOLY_WATER_ID else None)
    for location_id, rows in _location_actions().items():
        location = locations[location_id]
        for anchor, action in rows:
            _place_after(location["actions"], anchor, [action])
            _prepared_turns(location, action)
    for location_id, objects in OBJECTS.items():
        _place_after(locations[location_id].setdefault("objects", []), None, list(objects))
    _epilogues(result)
    status = next(entry for entry in result["status_defs"] if entry["id"] == "mana_veil")
    status["icon"] = TEXTS["mana_veil.icon"]
    for item in result["items"]:
        if item["id"] == "grey_dragon_scale":
            item["description"] = TEXTS["grey_dragon_scale.description"]
    _absence(result)
    validate_difficulty(result)
    return result


def _new_numeric_prefixes() -> dict[str, tuple[str, ...]]:
    prefixes: dict[str, list[str]] = {}
    for location_id, rows in _location_actions().items():
        prefixes.setdefault(location_id, []).extend(f"actions.@id={action['id']}." for _, action in rows)
    prefixes.setdefault("xanxus_ultimatum", []).extend(f"actions.@id={row[0]}." for row in (*S1_ROUTES, (HOLY_WATER_ID,)))
    for location_id, objects in OBJECTS.items():
        prefixes.setdefault(location_id, []).extend(f"objects.@id={entry['id']}." for entry in objects)
    return {key: tuple(value) for key, value in prefixes.items()}


def update_baby_freeze(packs: dict[str, dict[str, Any]], frozen: dict[str, Any]) -> dict[str, Any]:
    """Append only the new 058 numeric leaves; any other drift is an error."""
    updated = deepcopy(frozen)
    prefixes = _new_numeric_prefixes()
    for filename, pack in packs.items():
        actual = numeric_snapshot(apply_difficulty(pack, "baby"))
        expected = updated[filename]
        for group, records in actual.items():
            for identifier, values in records.items():
                known = expected.get(group, {}).get(identifier, {})
                for path, value in values.items():
                    if path in known:
                        if known[path] != value:
                            raise ValueError(f"{filename}: 058 changed frozen {group}/{identifier}/{path}")
                    elif group == "locations" and path.startswith(prefixes.get(identifier, ("\0",))):
                        expected.setdefault(group, {}).setdefault(identifier, {})[path] = value
                    else:
                        raise ValueError(f"{filename}: unexpected new numeric leaf {group}/{identifier}/{path}")
        for group, records in expected.items():
            for identifier, values in records.items():
                missing = set(values) - set(actual.get(group, {}).get(identifier, {}))
                if missing:
                    raise ValueError(f"{filename}: 058 removed frozen leaves {group}/{identifier}/{sorted(missing)}")
    return updated


def main() -> None:
    packs: dict[str, dict[str, Any]] = {}
    for filename in PACKS:
        path = ROOT / "host/prompt/processed" / filename
        original = json.loads(path.read_text(encoding="utf-8"))
        updated = migrate(original)
        if updated != original:
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(updated, ensure_ascii=False, indent=2) + "\n")
        packs[filename] = updated
        print(f"{filename}: 058 story polish ready")
    frozen = json.loads(FREEZE.read_text(encoding="utf-8"))
    updated_freeze = update_baby_freeze(packs, frozen)
    if updated_freeze != frozen:
        with FREEZE.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(updated_freeze, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
