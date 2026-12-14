# 061 战斗文本文稿（第一阶段）

起草：Claude Opus 子代理，2026-12-14。依据 `docs/specs/061-combat-text.md` 第一阶段。只是文稿，剧本和代码都没改。

数据来源：`host/prompt/processed/dragon_rpg.json` 的基础层（= baby）加 `difficulty_overlays.normal`；机制按 `host/combat.py` 的实际结算读（只读）。

## 写法约定（本稿统一用的说法）

- **百分比招**（`damage_max_hp_ratio`）：写「最大HPの割合を削る」。精英招（0.15–0.25）只写「削る」，Boss 预告大招（0.3–0.4）写「大きく削る」，用这个区分轻重。引擎里百分比伤害无视防御力，但「防御」行动照样减伤，所以说明里不写「防御無視」，免得玩家以为防御没用。
- **蓄力**（`telegraph`）：用界面上的说法「溜め」，写成「〜を溜めてから〜」。
- **附带状态**：概率 100 写成断定（「弱体にする」），不足 100 写「〜ことがある」。状态名都取自 `status_defs.name`。
- **属性**：用界面 `ELEMENT_LABELS` 的写法（`host/item_mechanics.py`）：炎属性、氷属性、闇属性、風属性、聖属性、物理。
- **两档共用**：参照 `docs/design/skills-texts-052-update.md` 的先例（说明文字两档共用，只写两档都成立的效果）。带 `difficulty_only: ["normal"]` 的招式只在 normal 出现，照 normal 写全。被 normal 覆盖层改了机制的 8 个基础招式，"日语说明"一栏是两档都成立的版本，另在 A 表后给出 normal 版备选，由设计负责人选（见文末问题 1）。
- 不写「必中」：`accuracy: 100` 仍要经过 `attack_chance`，没核实是否真的必中。

## A. 59 条招式说明

字数为日语说明的全角字符数（含标点）。

| # | 敌人 | 招式 id | 招式名 | 机制（从数据读到的） | 日语说明 |
|---|---|---|---|---|---|
| 1 | 邪竜イグニス `ignis` | `raging_inferno` | 狂乱の劫火 | normal 限定；炎属性单体，固定骰伤害；无蓄力；自身 HP ≤40% 才会选 | 深手を負うと使い出す。紅蓮の炎で辺りを薙ぎ払う炎属性攻撃。 |
| 2 | 大ゴブリン `hobgoblin` | `skull_crush` | 脳天砕き | normal 限定；物理，百分比 0.2；无蓄力；50% 気絶 | 大棍棒を脳天へ振り下ろし、最大HPの割合を削る。気絶することがある。 |
| 3 | 猛犬 `war_hound` | `raging_bite` | 猛り噛み砕き | normal 限定；物理，百分比 0.18；无蓄力；无状态 | 荒々しく飛びかかって噛み砕き、最大HPの割合を削る。 |
| 4 | 猛犬 `war_hound` | `intimidating_howl` | 威嚇の遠吠え | normal 限定；每 3 回合；`status_on_hit`，伤害 0；命中则 100% 弱体 | 遠吠えで威圧し、弱体にする。ダメージはない。 |
| 5 | 森狼 `forest_wolf` | `throat_bite` | 喉笛喰らい | normal 限定；物理，百分比 0.2；无蓄力；无状态 | 低く身を沈め、喉笛へ喰らいつく。最大HPの割合を削る。 |
| 6 | スライム王 `slime_king` | `royal_crush` | 大王の巨体潰し | normal 限定；物理，百分比 0.3；蓄力 1 回合；`every_n_rounds: 0` 不生效，靠 `use_below_hp_ratio: 0.99`（受过伤就可能用） | 巨体で跳び上がって溜めてから、押し潰す。最大HPの割合を大きく削る。 |
| 7 | スライム王 `slime_king` | `corrosive_slime` | 腐食の粘液 | normal 限定；每 3 回合；物理，骰伤害×0.6；100% 毒 2 层 | 酸の粘液を吐きかける物理攻撃。毒を一度に重ねて与える。 |
| 8 | ゴブリン王 `goblin_king` | `royal_cleave` | 王の大断ち | normal 限定；物理，百分比 0.35；蓄力 1 回合；每 3 回合 | 大剣を振りかぶって力を溜め、床ごと叩き割る。最大HPの割合を大きく削る。 |
| 9 | 亡霊主宰ゼボク `zebok` | `zebok_bone_dragon` | 亡霊召喚 | 闇属性单体，骰伤害；无状态（id 叫 bone_dragon，但只是普通攻击） | 亡霊を呼び出して襲わせる。闇属性の攻撃。 |
| 10 | 亡霊主宰ゼボク `zebok` | `zebok_conversion` | 亡霊転換 | `kind: status`，`undead_conversion`：不掷命中，玩家身体一个部位（左腕→右腕→左脚→右脚→胴体）**永久**亡灵化；五处都化后再中一次即 game over；`skip_if_mage_undead`：玩家是魔法使且已有亡灵化部位时不再选这一招 | 呪いをかけ、体の一部を永久に亡霊へと変える。 |
| 11 | 亡霊主宰ゼボク `zebok` | `dark_feast` | 暗黒の宴 | 闇属性单体，骰伤害；无状态。机制和 #9 完全相同，只能靠意象区分 | 暗い瘴気の渦で包み込む闇属性攻撃。 |
| 12 | 亡霊主宰ゼボク `zebok` | `nether_curse` | 冥府の呪言 | normal 限定；闇属性，百分比 0.35；蓄力 1 回合；每 3 回合 | 瘴気を溜めてから死の呪言を放つ。闇属性で最大HPの割合を大きく削る。 |
| 13 | 火の精霊 `fire_elemental` | `flame_torrent` | 爆炎の奔流 | normal 限定；炎属性，百分比 0.2；无蓄力；40% 火傷 | 炎の奔流を噴き出し、最大HPの割合を削る。火傷を負わせることがある。 |
| 14 | 氷の精霊 `ice_elemental` | `freezing_breath` | 凍てつく息 | normal 限定；氷属性，百分比 0.2；无蓄力；30% 麻痺 | 凍てつく息を吹きつけ、最大HPの割合を削る。麻痺することがある。 |
| 15 | 氷霜の巨狼 `frost_dire_wolf` | `blizzard_howl` | 吹雪の遠吠え | normal 限定；氷属性，百分比 0.35；蓄力 1 回合；每 3 回合；无状态 | 冷気を溜めてから吠え、吹雪を呼ぶ。氷属性で最大HPの割合を大きく削る。 |
| 16 | 赤炎骸骨ザンザス `xanxus` | `flame_vortex` | 火炎旋渦 | `kind: field`：展开后每回合开始造成炎属性伤害（int/4），持续到施放者倒下；场上已有时不重复施放 | 炎の渦を張る。倒すまで毎ラウンド炎属性のダメージが続く。 |
| 17 | 赤炎骸骨ザンザス `xanxus` | `summon_meteor` | 隕石召喚 | 炎属性单体，伤害 = int；无状态 | 天から隕石を呼び落とす炎属性攻撃。 |
| 18 | 赤炎骸骨ザンザス `xanxus` | `rebirth_in_fire` | 浴火重生 | `kind: heal`：HP ≤80% 才会选；HP ≤50% 时回复量翻倍；HP 第一次被打到 ≤20% 时自动发动一次 | 炎の中で傷を癒す。追い詰めるほど回復量が増え、瀕死の際は自ら発動する。 |
| 19 | 剣聖ドラコ `draco_human` | `sword_flash` | 剣聖の一閃 | 物理单体，骰伤害；无状态 | 目にも留まらぬ一閃で斬りつける物理攻撃。 |
| 20 | 剣聖ドラコ `draco_human` | `ice_blade` | 氷刃 | 氷属性单体，骰伤害；无状态 | 冷気をまとった刃で斬りつける氷属性攻撃。 |
| 21 | 剣聖ドラコ `draco_human` | `guard_stance` | 護衛の構え | `kind: defend`：自身受伤 ×0.6，持续约 2 回合 | 剣を構えて守りを固め、しばらく受けるダメージを減らす。 |
| 22 | 剣聖ドラコ `draco_human` | `silver_secret_blade` | 白銀の秘太刀 | normal 限定；**物理**，百分比 0.35；蓄力 1 回合；每 3 回合（发动文写「凍てつく斬撃」，但属性是物理） | 剣を鞘に納めて溜め、抜き放つ。物理で最大HPの割合を大きく削る。 |
| 23 | 白竜ヴァイス `draco_dragon` | `frozen_breath` | 凍てつく吐息 | baby：氷属性单体，骰伤害。normal：改为百分比 0.4、蓄力 1 回合、每 3 回合 | 万物を凍らせる白い吐息を浴びせる氷属性攻撃。 |
| 24 | 白竜ヴァイス `draco_dragon` | `white_wings` | 白翼の薙ぎ払い | 物理单体，骰伤害；无状态 | 白い翼を大きく振るって薙ぎ払う物理攻撃。 |
| 25 | 白竜ヴァイス `draco_dragon` | `snow_roar` | 雪嵐の咆哮 | `kind: status`，`break_guard`：本回合剩余和下一回合玩家的「防御」减伤无效；无伤害 | 咆哮で構えを崩し、次のラウンドの防御を無効にする。 |
| 26 | 熱岩トカゲ `heat_lizard` | `fire_spit` | 火炎吐き | normal 限定；炎属性，百分比 0.18；无蓄力；50% 火傷 | 喉から火の玉を吐き、最大HPの割合を削る。火傷を負わせることがある。 |
| 27 | 紅晶ゴーレム `ruby_golem` | `ruby_fist` | 紅晶の拳 | baby：物理单体，骰伤害。normal：改为百分比 0.22 | 赤い水晶の拳で殴りつける物理攻撃。 |
| 28 | 紅晶ゴーレム `ruby_golem` | `ruby_ray` | 熱線 | 炎属性单体，骰伤害 | 赤い水晶から熱線を放つ炎属性攻撃。 |
| 29 | 虹晶樹 `prism_tree` | `root_absorb` | 根の吸収 | `kind: heal`，每 3 回合（排在技能表最前，到回合必用） | 根から魔力を吸い上げ、一定の間隔でHPを回復する。 |
| 30 | 虹晶樹 `prism_tree` | `prism_branch` | 虹の枝打ち | 物理单体，骰伤害 | 水晶の枝で打ち据える物理攻撃。 |
| 31 | 虹晶樹 `prism_tree` | `crystal_rain` | 結晶の雨 | 骰伤害；`element: current` = 当时的辉色属性（紅=炎、蒼=氷、翠=土，每 2 回合轮换）；`target: all` 引擎不读，实际只打玩家 | 結晶の雨を降らせる。属性はその時の輝きの色で変わる。 |
| 32 | 虹晶樹 `prism_tree` | `aurora_torrent` | 極光の奔流 | normal 限定；百分比 0.35；蓄力 1 回合；每 4 回合；属性 = 发动时的辉色 | 虹色の光を溜めてから極光を放つ。最大HPの割合を大きく削る。 |
| 33 | 煤の亡霊 `ash_wraith` | `ash_embrace` | 煤の抱擁 | 炎属性单体；命中有伤害时附 窒息（两档都有；normal 伤害改为 1） | 煤の体で抱きすくめる炎属性攻撃。窒息させる。 |
| 34 | 煤の亡霊 `ash_wraith` | `resentment` | 怨嗟 | baby：闇属性单体，无状态。normal：加 50% 弱体 | 積もった怨みをぶつける闇属性攻撃。 |
| 35 | 煤の亡霊 `ash_wraith` | `soot_wave` | 黒煤の窒息波 | normal 限定；闇属性，百分比 0.15；无蓄力；**无状态**（名字有「窒息」，但不附 窒息） | 黒い煤の波で押し包む。闇属性で最大HPの割合を削る。 |
| 36 | 溶岩ドレイク `lava_drake` | `lava_breath` | 溶岩の吐息 | baby：炎属性单体，骰伤害。normal：改为百分比 0.2，80% 火傷 | 溶岩混じりの吐息を浴びせる炎属性攻撃。 |
| 37 | 溶岩ドレイク `lava_drake` | `hook_claw` | 鉤爪 | 物理单体，骰伤害 | 鉤爪で引き裂く物理攻撃。 |
| 38 | ザンザスの分身 `xanxus_phantom` | `flame_vortex` | 火炎旋渦 | 同 #16，场地伤害固定值（较弱），持续到分身倒下 | 炎の渦を張る。分身を倒すまで毎ラウンド炎属性のダメージが続く。 |
| 39 | ザンザスの分身 `xanxus_phantom` | `summon_meteor` | 隕石召喚 | 炎属性单体，骰伤害 | 隕石を呼び落とす炎属性攻撃。 |
| 40 | ザンザスの分身 `xanxus_phantom` | `inferno_focus` | 劫火の収束 | normal 限定；炎属性，百分比 0.35；蓄力 1 回合；每 3 回合；100% 火傷 | 火球を溜めてから放つ。最大HPの割合を大きく削り、火傷を負わせる。 |
| 41 | 氷の番兵 `ice_sentinel` | `ice_hammer` | 氷槌 | baby：物理单体，骰伤害。normal：改为百分比 0.2，50% 気絶 | 凍りついた大槌を振り下ろす物理攻撃。 |
| 42 | 氷の番兵 `ice_sentinel` | `frozen_stance` | 凍結の構え | `kind: defend`：自身受伤 ×0.6，约 2 回合 | 氷の鎧を固め、しばらく受けるダメージを減らす。 |
| 43 | 氷の刺客 `ice_assassin` | `ice_blade_combo` | 氷刃の連撃 | baby：氷属性，**2 段**。normal：改为 1 段、百分比 0.2 | 氷の刃で素早く斬りつける氷属性攻撃。 |
| 44 | 氷の刺客 `ice_assassin` | `frozen_poison` | 凍てつく毒 | baby：氷属性 + 旧式内联状态「凍てつく毒」（不在 `status_defs`）。normal：改为 100% 毒 2 层 | 凍てつく毒を刃に乗せて斬りつける氷属性攻撃。 |
| 45 | 屍鬼 `ghoul` | `rotting_claw` | 腐肉の爪 | normal 限定；物理，百分比 0.2；无蓄力；25% 麻痺 | 腐った爪で掻きむしり、最大HPの割合を削る。麻痺することがある。 |
| 46 | 墓守の骸骨騎士 `grave_knight` | `grave_cleave` | 墓守の大断ち | normal 限定；物理，百分比 0.35；蓄力 1 回合；靠 `use_below_hp_ratio: 0.99` | 大剣を上段に構えて溜め、断ち割る。最大HPの割合を大きく削る。 |
| 47 | 墓守の骸骨騎士 `grave_knight` | `binding_sword` | 呪縛の剣 | normal 限定；每 3 回合；物理，骰伤害×0.8；100% 弱体 | 黒い靄をまとう剣で斬りつける物理攻撃。弱体にする。 |
| 48 | 岩の巨人 `rock_giant` | `rock_crusher` | 岩砕きの剛腕 | normal 限定；物理，百分比 0.25；无蓄力；50% 気絶 | 岩の剛腕で叩き潰し、最大HPの割合を削る。気絶することがある。 |
| 49 | 土喰らいの大ワーム `earth_worm` | `earth_collapse` | 地砕きの崩落 | normal 限定；物理，百分比 0.35；蓄力 1 回合；靠 `use_below_hp_ratio: 0.99` | 巨体を反らして溜め、叩きつける。最大HPの割合を大きく削る。 |
| 50 | 土喰らいの大ワーム `earth_worm` | `gravel_spray` | 砂礫の噴射 | normal 限定；每 3 回合；物理，骰伤害×0.5；100% 目潰し | 砂礫を噴き上げる物理攻撃。目潰しにする。 |
| 51 | 聖騎士リーゼ `npc_liese` | `attack` | 攻撃 | 聖属性单体，骰伤害 | 聖なる力を込めて斬りつける聖属性攻撃。 |
| 52 | 聖騎士リーゼ `npc_liese` | `healing_prayer` | 癒しの祈り | `kind: heal`：自身 HP ≤50% 才会选 | 傷が深くなると、祈りを捧げてHPを回復する。 |
| 53 | 竜騎士ガレスと飛竜ノクス `dragon_knight_mounted` | `dragon_charge` | 竜槍の突撃 | 物理单体，骰伤害 | 飛竜ごと突っ込み、竜槍で突く物理攻撃。 |
| 54 | 竜騎士ガレスと飛竜ノクス `dragon_knight_mounted` | `grey_wind` | 灰風の息吹 | 風属性单体，骰伤害 | 飛竜が灰色の風を吐きつける風属性攻撃。 |
| 55 | 竜騎士ガレスと飛竜ノクス `dragon_knight_mounted` | `dive` | 急降下 | baby：物理单体，骰伤害。normal：改为百分比 0.35、蓄力 1 回合、每 3 回合 | 空から急降下して襲いかかる物理攻撃。 |
| 56 | 竜騎士ガレス `dragon_knight_human` | `dragon_blood_spear` | 竜血の槍 | 物理单体，骰伤害 | 竜血の槍で鋭く突く物理攻撃。 |
| 57 | 竜騎士ガレス `dragon_knight_human` | `piercing_spear` | 穿竜突き | 物理单体，骰伤害；`ignores_defense`（无视防御力） | 鎧ごと貫く突き。防御力を無視する物理攻撃。 |
| 58 | 竜騎士ガレス `dragon_knight_human` | `dragon_stance` | 竜騎士の構え | `kind: defend`，无 `guard_multiplier`，用默认 ×0.5，约 2 回合 | 槍を構えて守りを固め、しばらく受けるダメージを減らす。 |
| 59 | 竜騎士ガレス `dragon_knight_human` | `guardian_sentence` | 守護者の処断 | normal 限定；物理，百分比 0.35；蓄力 1 回合；每 3 回合 | 槍を引き絞って溜め、突き出す。最大HPの割合を大きく削る。 |


### A 补：normal 覆盖层改了机制的 8 条，normal 版备选

上表是两档都成立的版本。若设计负责人决定按 normal 写，用下面这一列。

| # | 招式 id | normal 版备选 |
|---|---|---|
| 23 | `frozen_breath` | 冷気を溜めてから吐息を浴びせる。氷属性で最大HPの割合を大きく削る。 |
| 27 | `ruby_fist` | 赤い水晶の拳を叩きつけ、最大HPの割合を削る物理攻撃。 |
| 34 | `resentment` | 積もった怨みをぶつける闇属性攻撃。弱体にすることがある。 |
| 36 | `lava_breath` | 溶岩の吐息で最大HPの割合を削る。火傷を負わせることがある。 |
| 41 | `ice_hammer` | 凍りついた大槌で最大HPの割合を削る。気絶することがある。 |
| 43 | `ice_blade_combo` | 氷の刃で斬りつけ、最大HPの割合を削る氷属性攻撃。 |
| 44 | `frozen_poison` | 凍てつく毒を刃に乗せて斬りつける氷属性攻撃。毒を一度に重ねる。 |
| 55 | `dive` | 舞い上がって溜めてから急降下する。最大HPの割合を大きく削る。 |

## B. 40 处「【仮】」文本

路径写法：`enemies/<敌人 id>/skills/<招式 id>/<字段>`；覆盖层写 `difficulty_overlays.normal` 中 `entity=enemies, id=<敌人>, path=<路径>` 那一条的 `set`（或 `set.warning`）。

处理结果：保留 29，改 11。所有改稿都保留「【仮】」前缀和 1 个 `{enemy}`。

| # | 位置 | 现文 | 处理 | 理由 |
|---|---|---|---|---|
| 1 | `enemies/ignis/skills/raging_inferno/release_text` | 【仮】{enemy}は凍てつく古傷の痛みに狂乱し、周囲一帯を紅蓮の炎で薙ぎ払った！ | 保留 | 「凍てついた古傷」在第 4 章净化剧情里已有，和 HP ≤40% 解锁吻合。 |
| 2 | `enemies/hobgoblin/skills/skull_crush/release_text` | 【仮】{enemy}は大棍棒を大きく振りかぶり、渾身の力で叩きつけた。 | 保留 | 棍棒有出处（description、砦内文本）。 |
| 3 | `enemies/war_hound/skills/raging_bite/release_text` | 【仮】{enemy}は荒々しく唸り、顎を大きく開いて飛びかかった！ | 保留 | |
| 4 | `enemies/forest_wolf/skills/throat_bite/release_text` | 【仮】{enemy}は低く身を沈め、鋭い牙で急所へ飛びかかった！ | 保留 | |
| 5 | `enemies/slime_king/skills/royal_crush/release_text` | 【仮】{enemy}が全体重を乗せて落下し、地面ごと押し潰した！ | 保留 | 和预告的"跳起"接得上。 |
| 6 | `enemies/slime_king/skills/royal_crush/telegraph/warning` | 【仮】{enemy}の巨体が大きく膨れ上がり、天井すれすれまで跳び上がった……！ | 改为：【仮】{enemy}の巨体が大きく膨れ上がり、泉の水を跳ね上げて高々と跳び上がった……！ | 战场是「精霊の泉」（黒い森，户外），没有天井。 |
| 7 | `enemies/goblin_king/skills/royal_cleave/release_text` | 【仮】{enemy}が大剣を両手で振りかぶり、床ごと叩き割った。 | 改为：【仮】{enemy}が渾身の力で大剣を振り下ろし、床ごと叩き割った。 | 预告已经是"双手高举"，发动文又写一遍「両手で振りかぶり」，改成动作的完成（振り下ろし）。 |
| 8 | `enemies/goblin_king/skills/royal_cleave/telegraph/warning` | 【仮】{enemy}が錆びた大剣を両手で高く振りかぶり、全身に力を込めた……！ | 保留（待确认） | 句子本身合格。但「錆びた大剣」在剧本别处找不到出处（ゴブリン王的 description 和砦内文本都没写武器），见文末问题。 |
| 9 | `enemies/zebok/skills/nether_curse/release_text` | 【仮】{enemy}が呪言を放ち、凝縮された死の奔流が襲いかかった！ | 保留 | 和预告的"瘴气收束"接得上。 |
| 10 | `enemies/zebok/skills/nether_curse/telegraph/warning` | 【仮】{enemy}が骨の杖を高く掲げると、黒い瘴気が渦を巻いて収束していく……！ | 改为：【仮】{enemy}が両腕を高く掲げると、黒い瘴気が渦を巻いて収束していく……！ | 「骨の杖」没有出处；ゼボク在剧本里是"黑袍矮小商人、毛茸茸的手指"，没有杖。 |
| 11 | `enemies/fire_elemental/skills/flame_torrent/release_text` | 【仮】{enemy}の核が激しく脈打ち、灼熱の炎が渦を巻いて噴き出した！ | 改为：【仮】{enemy}が燃える腕を突き出し、灼熱の炎が渦を巻いて噴き出した！ | 「核」是新设定；description 是"人形的火焰"，村庄文本有「燃える腕を広げて」，改用有出处的意象。 |
| 12 | `enemies/ice_elemental/skills/freezing_breath/release_text` | 【仮】{enemy}が冷たい息を吐き出し、周囲の空気を凍らせた。 | 保留 | |
| 13 | `enemies/frost_dire_wolf/skills/blizzard_howl/release_text` | 【仮】{enemy}が天を仰いで吠えると、凍てつく吹雪が吹き荒れた。 | 保留 | 预告吸气→发动咆哮，接得上。 |
| 14 | `enemies/frost_dire_wolf/skills/blizzard_howl/telegraph/warning` | 【仮】{enemy}が深く息を吸い込むと、周囲の空気が白く凍りつき始めた……！ | 保留 | |
| 15 | `enemies/draco_human/skills/silver_secret_blade/release_text` | 【仮】{enemy}の剣が白く閃き、凍てつく斬撃が走った！ | 保留（待确认） | 句子合格；但招式属性是物理，「凍てつく斬撃」可能让玩家以为是氷属性，见文末问题。 |
| 16 | `enemies/draco_human/skills/silver_secret_blade/telegraph/warning` | 【仮】{enemy}が白銀の剣を鞘に納め、足元から凍てつく冷気が立ちのぼる……！ | 改为：【仮】{enemy}が青白い刃を鞘に納め、足元から凍てつく冷気が立ちのぼる……！ | 「王の間・剣聖ドラコ」写的是「その刃は氷のように青白く」；「白銀の剣」在剧本里是工房正在锻造的那把剑（049 圣剑线），容易混淆。招式名「白銀の秘太刀」不在本批范围，见文末问题。 |
| 17 | `enemies/heat_lizard/skills/fire_spit/release_text` | 【仮】{enemy}が喉を膨らませ、火の玉を吐き出した。 | 保留 | |
| 18 | `enemies/prism_tree/skills/aurora_torrent/release_text` | 【仮】{enemy}の枝先から、七色の極光が奔流となって放たれた！ | 保留 | |
| 19 | `enemies/prism_tree/skills/aurora_torrent/telegraph/warning` | 【仮】{enemy}の幹の結晶が一斉に脈打ち、まばゆい七色の光が集まっていく……！ | 保留 | |
| 20 | `enemies/ash_wraith/skills/soot_wave/release_text` | 【仮】{enemy}が煤の腕を広げ、視界ごと包み込むように迫った。 | 改为：【仮】{enemy}が煤の腕を広げ、黒い煤の波で押し包むように迫った。 | 「視界ごと」暗示目潰し，但这一招不附任何状态，会误导。 |
| 21 | `enemies/xanxus_phantom/skills/inferno_focus/release_text` | 【仮】{enemy}が凝縮した劫火の球を解き放ち、爆炎が襲いかかった！ | 保留 | 和预告的"掌中火球"接得上。 |
| 22 | `enemies/xanxus_phantom/skills/inferno_focus/telegraph/warning` | 【仮】{enemy}の炎の輪郭が激しく燃え上がり、掌に巨大な火球が渦巻く……！ | 保留 | |
| 23 | `enemies/ghoul/skills/rotting_claw/release_text` | 【仮】{enemy}が黒ずんだ爪を振り回し、腐臭とともに飛びかかった。 | 保留 | |
| 24 | `enemies/grave_knight/skills/grave_cleave/release_text` | 【仮】{enemy}が両手で大剣を振り上げ、石床ごと断ち割った。 | 改为：【仮】{enemy}が上段から大剣を振り下ろし、石床ごと断ち割った。 | 预告已是"上段に構え直した"，发动文再「振り上げ」是倒退一步；改成从上段劈下。 |
| 25 | `enemies/grave_knight/skills/grave_cleave/telegraph/warning` | 【仮】{enemy}の兜に蒼い冥火が灯り、大剣を上段に大きく構え直した……！ | 保留 | 大剣、兜都有出处。 |
| 26 | `enemies/rock_giant/skills/rock_crusher/release_text` | 【仮】{enemy}は岩の剛腕を振り上げ、大地ごと叩き潰した。 | 保留 | |
| 27 | `enemies/earth_worm/skills/earth_collapse/release_text` | 【仮】{enemy}が巨体をくねらせ、峡谷の底ごと叩き潰した。 | 保留 | |
| 28 | `enemies/earth_worm/skills/earth_collapse/telegraph/warning` | 【仮】{enemy}が巨体を大きく反らし、峡谷の岩盤が激しく軋み始めた……！ | 保留 | |
| 29 | `enemies/dragon_knight_human/skills/guardian_sentence/release_text` | 【仮】{enemy}が大地を蹴って踏み込み、渾身の力で槍を突き出した！ | 保留 | |
| 30 | `enemies/dragon_knight_human/skills/guardian_sentence/telegraph/warning` | 【仮】{enemy}は槍を深く引き絞り、鋭い眼差しでただ一点を見据えた……！ | 保留 | |
| 31 | `difficulty_overlays.normal`：`draco_dragon` / `skills.@id=frozen_breath.release_text` | 【仮】{enemy}は白い冷気を吸い込み、すべてを凍らせる吐息を放った！ | 改为：【仮】{enemy}は溜め込んだ白銀の冷気を解き放ち、すべてを凍らせる吐息を浴びせた！ | 预告已是"深く息を吸い込み"，发动文又"吸い込み"，动作倒退；改成释放。 |
| 32 | `difficulty_overlays.normal`：`draco_dragon` / `skills.@id=frozen_breath.telegraph` → `warning` | 【仮】{enemy}が深く息を吸い込み、喉の奥で白銀の冷気が渦巻いている……！ | 保留 | |
| 33 | `difficulty_overlays.normal`：`dragon_knight_mounted` / `skills.@id=dive.release_text` | 【仮】{enemy}は空高く舞い上がり、槍先を揃えて急降下した！ | 改为：【仮】{enemy}は上空から一直線に急降下し、槍ごと突っ込んできた！ | 预告已经"空高く舞い上がり"，发动文重复；「槍先を揃えて」像是多支枪（只有ガレス一人持枪）。 |
| 34 | `difficulty_overlays.normal`：`dragon_knight_mounted` / `skills.@id=dive.telegraph` → `warning` | 【仮】{enemy}は翼を大きく広げて空高く舞い上がり、槍先をこちらへ向けた……！ | 保留 | |
| 35 | `difficulty_overlays.normal`：`ice_assassin` / `skills.@id=ice_blade_combo.release_text` | 【仮】{enemy}は白い息とともに踏み込み、凍る刃を続けざまに振るった！ | 保留（待确认） | 句子合格，和招式名「連撃」一致；但 normal 下这一招只有 1 段（`hits: 1`），见文末问题。 |
| 36 | `difficulty_overlays.normal`：`ice_sentinel` / `skills.@id=ice_hammer.release_text` | 【仮】{enemy}は凍りついた大槌を高く掲げ、床ごと叩き潰した！ | 保留（待确认） | 和招式名「氷槌」一致；但地点文本写番兵「槍を構え」，剧本自身有矛盾，见文末问题。 |
| 37 | `difficulty_overlays.normal`：`ignis` / `skills.@id=fire_breath.release_text` | 【仮】{enemy}は深く息を吸い込み、灼熱の炎を吐き出した！ | 改为：【仮】{enemy}は喉の奥に溜めた灼熱の炎を、一気に吐き出した！ | 预告已是"張开大口、喉中炎火翻涌"，发动文再"深く息を吸い込み"是倒退；改成接预告的释放。 |
| 38 | `difficulty_overlays.normal`：`ignis` / `skills.@id=fire_breath.telegraph` → `warning` | 【仮】{enemy}が大きく顎を開き、喉の奥に灼熱の炎が渦巻いている……！ | 保留 | |
| 39 | `difficulty_overlays.normal`：`lava_drake` / `skills.@id=lava_breath.release_text` | 【仮】{enemy}の牙から赤黒い溶岩が滴り、噛み砕くように迫った。 | 改为：【仮】{enemy}が喉を鳴らし、赤黒い溶岩の吐息を浴びせかけた。 | 招式是「溶岩の吐息」（吐息），现文写的是牙咬，动作对不上。 |
| 40 | `difficulty_overlays.normal`：`ruby_golem` / `skills.@id=ruby_fist.release_text` | 【仮】{enemy}が結晶の拳を振り上げ、床ごと叩き潰した。 | 保留 | |


## 核对清单

### 自查结果

- **59 条齐全**：按敌人数：ignis 1、hobgoblin 1、war_hound 2、forest_wolf 1、slime_king 2、goblin_king 1、zebok 4、fire_elemental 1、ice_elemental 1、frost_dire_wolf 1、xanxus 3、draco_human 4、draco_dragon 3、heat_lizard 1、ruby_golem 2、prism_tree 4、ash_wraith 3、lava_drake 2、xanxus_phantom 3、ice_sentinel 2、ice_assassin 2、ghoul 1、grave_knight 2、rock_giant 1、earth_worm 2、npc_liese 2、dragon_knight_mounted 3、dragon_knight_human 4 = 59。有 `skills` 的另两个敌人 npc_warlock（3 条）、tutorial_slime（1 条）已有说明，ignis 的 fire_breath、tail_sweep 也已有，合计 6 条，与 spec 一致。
- **40 处齐全**：敌人条目 30（release_text 20 + warning 10），`difficulty_overlays.normal` 10（release_text 7 + warning 3）。
- **字数**：A 表 59 条和 8 条 normal 备选都用脚本数过，最长 36 字，没有超过 40 字的。
- **数字**：A 表说明和 B 改稿里没有阿拉伯数字或汉数字计数（「一閃」「一気に」「一直線」「一定」「一度に」是词汇，不是数值；#32 原拟「七色」已改为「虹色」）。
- **状态名**：用到的 火傷、毒、弱体、麻痺、気絶、目潰し、窒息 都在 `status_defs.name` 里。#44 的旧式内联状态「凍てつく毒」不在 `status_defs`，所以说明里只把它当招式意象用，没当状态名写。
- **占位符**：B 的 11 条改稿各含 1 个 `{enemy}`，与现文一致；全部保留「【仮】」前缀。
- **未读懂／留空**：0 条。读得懂但拿不准的列在下面。

### 最没把握的 5 条

1. `zebok_conversion`（#10）：后果很重（永久亡灵化，五处满了会 game over），说明只写了"永久亡灵化"，没写 game over；另外 `skip_if_mage_undead` 让魔法使只会被转化一处，所以"全身化就结束"对魔法使不成立，没敢写。
2. `crystal_rain`（#31）：`target: all` 引擎不读；属性随辉色变化，"輝きの色"这个说法依赖玩家看过 `resistance_cycle` 的日志（「虹晶樹の輝きが<色>に変わった。」）。
3. `ice_blade_combo` / `frozen_poison`（#43、#44）：两档机制差别最大（段数、状态都不同），共用说明只能写得很虚。
4. `soot_wave`（#35）：招式名叫「窒息波」但不附 窒息，说明故意不提窒息；名字和机制不符。
5. `silver_secret_blade`（#22）：属性是物理，但招式名、预告和发动文都是冰的意象；说明里写了"物理"来纠正，可能和氛围冲突。

### 需要设计负责人定的问题

1. **两档共用还是按 normal 写**：被 normal 覆盖层改了机制的 8 条（#23、27、34、36、41、43、44、55），选共用版还是 A 补表的 normal 版。没有 baby 的 normal 限定招式本来就只按 normal 写。
2. **百分比招的写法**：「最大HPの割合を削る」／「大きく削る」是否可以；要不要加"防御力では軽減できない"（引擎里百分比伤害无视防御力，但防御行动仍减伤）。
3. **属性写法**：本稿用界面的「炎属性」；`status_defs` 里 火傷 的说明用的是「火属性」，两者不统一。
4. **ゴブリン王的武器**：「錆びた大剣」无出处，需要按立绘确认；如果不是大剑，B#7、#8 和 A#8 都要改。
5. **氷の番兵的武器**：招式「氷槌」和覆盖层发动文是大槌，地点 `castle_return` 的文本是「槍を構え」，剧本自相矛盾，需要定一个。
6. **剣聖ドラコ的剑**：招式名「白銀の秘太刀」和预告的「白銀の剣」与 049 圣剑线的「白銀の剣」撞名；B#16 已改成「青白い刃」，招式名要不要改不在本批范围。另外这一招和 #15 的「凍てつく斬撃」是物理属性，是否应改为氷属性（数值改动，不归本批）。
7. **soot_wave 名不副实**：改名，或者给它挂 窒息（机制改动，不归本批）。
8. **ice_blade_combo 在 normal 只有 1 段**：发动文「続けざまに」和名字「連撃」是否保留。
9. **亡霊召喚与暗黒の宴机制完全相同**（#9、#11），只能靠意象区分；是否需要机制上拉开。
10. **防御类三招**：#21、#42 是 ×0.6，#58 是默认 ×0.5，说明都写「減らす」没区分；是否要给 #58 写「大きく減らす」。
11. **范围外的发现**：tutorial_slime 的现有说明「酸を吐きかける。防御を無視して8ダメージ。」带数字，不符合本批"不写数字"的标准；本批不动。
