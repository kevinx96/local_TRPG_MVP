# 062 NPC 不在时的文本：第一阶段文稿

日期：2026-12-14。工程负责人起草，待设计负责人审定。数据基于分支 `polish/1214-abs`（HEAD `737b467`）的 `dragon_rpg.json` 与 `dragon_rpg_hybrid.json`。说明用中文，替换文用日语。

## 1. 机制说明

**什么时候替换、换成什么。** `host/npc_combat.py` 的 `absence_text(session, text)`：只要 session 里有任何一个以 `npc_gone_` 开头的 flag 为真，就遍历剧本的 `npc_absence_texts`；某条的 `text` 是待显示文本的**子串**、且该条 `npc_ids` 里**至少一人** `gone()`，就把这段子串换掉。换成的内容是：按 `npc_ids` 的顺序，把每个不在者在 `replacements` 里的句子用半角空格拼起来；如果拼出来是空串（`replacements` 里没有不在者的键），退回到 `replacement` 字段。调用点：GM 消息入库（`add_assistant_message`，含 semi 模式的 prepared turn 原样输出）、行动结果 `result_text`（`apply_action_result`，在效果结算之后）、`location_hint` 事件、战斗后的 prepared 文本、地图节点描述（`maps.py`）、自由行动规划的地点描述和上下文（`free_actions.py`）、给 LLM 的场景上下文和 hybrid 上下文（`absence_context` 递归处理整棵 dict/list）。剧本里其他字段（角色简介、物品、任务、后日谈等）不经过替换；后日谈改用 `npc_ids_required` 直接过滤。

**"不在"包括哪些情况。** `gone(session, npc_id)` 为真的条件：
- `npc_gone_<id>`（或该 NPC `shared_npc_ids` 里任一别名，如 `warlock` / `blue_robed_mage` 两个 flag 同时写入）。由 `aftermath()` 在战斗中**击倒**该 NPC 时写入，包括：玩家确认攻击后的战斗、作为护卫被卷入的战斗（イアン↔ロビン互护、火コウモリ竜护サラ、長老护リク、ワーロック在魔法店护ミーナ、未入队的リーゼ护老司祭）、以及三场剧本战斗（`lost_goblin_crossroads`、`goblin_fort_chest_fight`、`merchant_battle`）。击倒即记账，之后逃跑或战败也不撤销。
- **逃走**：サラ、リク属于 `child` 类，自身不会被打，只会作为 `flee_dependents` 在火コウモリ竜 / 長老被击倒时一并写入 `npc_gone_sarah` / `npc_gone_riku`。
- 另外两种也让 `gone()` 为真，但与本清单无关：ザンザス的 `gone_flag=defeated_xanxus`、竜騎士的 `dragon_knight_defeated`。它们不写 `npc_gone_*`，单独出现时不会触发 `absence_text`，名字也不在清单的别名表里。
- 所以按现在的引擎，清单涉及的 18 个 NPC 每人只有一种不在的方式：サラ、リク是"逃走"，其余全是"被击倒"。替换文仍按规格写成不点明原因的中性句。

**058 里离队的同伴不算"不在"。** `refuse_xanxus_with_robin / _liese / _elio` 的效果是 `clear_companion` + `xanxus_escape_<名>` + `escaped_xanxus`，不写 `npc_gone_*`，`gone()` 为假；提到他们的文本原样显示，按钮也不会因此隐藏。（他们之后在哪里由各地点的 `npc_ids` / `npc_requirements` 决定，见问题 P1、P7。）

**NPC 不在时哪些东西会消失。** `filter_actions` / `action_requirement_status` 用 `related_available` 检查行动的 `npc_id` 与 `npc_ids_required`，任一人不在就隐藏并拒绝执行（子行动一并过滤）；任务（`quests.py`）、后日谈、自由行动的对象也走同一检查。迁移脚本按 `ACTION_NPCS`、商店店主、"鍛冶屋全部归ローベルト"、"夜の路地全部归怪しい商人"等规则给行动标 `npc_id`。prepared turn 本身没有 NPC 检查：它要么由 `last_action_result.action_id` 选中（行动隐藏了就选不中），要么在 semi 模式下按玩家输入或行动文字对 `trigger_keywords` / `source_choice` 打分选中——后一条路不看 NPC 在不在。

**现有机制的限制。**
1. 多 NPC 条目整段替换：只要一人不在，整段原文就换掉，在场者的台词和动作一并消失；拼接是固定顺序、半角空格，各句必须单独成立又能前后相接，很多场面做不到（见 P5）。
2. 只按原文子串精确匹配：LLM 自己写的转述、已经存进消息记录的旧文本、行动按钮的标签（如「ロビンに錠を開けてもらう」）都不会被替换。
3. 清单是按名字别名扫描出来的，同一句里出现「長老たち」也会挂到長老名下；`もうここにはいない` 字样的句子被排除在外（见 P6）。

## 2. 统计

规格写 76 条，指主剧本里状态为 `TODO(design)` 的条目。`dragon_rpg_hybrid.json` 另有 2 条主剧本没有的（`forge_opening`、`inn_opening`，也是 `TODO(design)`），按规格一并覆盖，表里共 **78 行**（主剧本 76 + 仅 hybrid 2）。

| 判断 | 条数 | 编号 |
|---|---|---|
| 看得到（写了替换文） | 6 | 24、38、39、55、63、69 |
| 看不到（不写替换文） | 72 | 其余 |
| 拿不准 | 0 | — |

看得到的 6 条里，24、38、39 只在 semi 模式下出现（prepared turn）；55、63 是逻辑漏洞，替换文只写场面；38、39、63 是多 NPC 条目。

判断方式：逐条查所在行动的 `npc_id` / `npc_ids_required` / 显示条件，或 prepared turn 的触发方式；看得到的 6 条和几条有代表性的看不到的条目（`inspect_ransacked_room`、`accept_robin_goblin_quest`、`read_magic_tomes`、`activate_ice_charm`、`refuse_xanxus_with_rescue`、`call_warlock`），用真实引擎（`fresh_session` + 设 `npc_gone_*` + `current_action_choices` / `apply_action_result` / `select_hybrid_prepared_turn`）构造了 NPC 不在的会话确认过。

## 3. 逐条表

路径缩写：省略 `/locations/` 前缀；`/actions/` 省略；`#success` 表示 `result_texts/success`；`pt:` 表示 `hybrid/prepared_turns/…/draft/gm_text`；`>` 表示子行动。

| # | 路径 | NPC | 判断及依据 | 原文开头 | 替换文 | 备注 |
|---|---|---|---|---|---|---|
| 1 | `characters/warlock/description` | warlock | **看不到**：这是可操作角色（战斗时以ワーロック身份作战用）的简介，不经过任何 absence_text 调用点（只替换 GM 消息、行动结果、location_hint、地图描述、LLM 上下文）；会用到它的 warlock_rescue_battle 只能经 refuse_xanxus_with_rescue（npc_id=warlock）进入。 | 元素魔法を極めた青いローブの魔法使い。… | — |  |
| 2 | `alley_night/pt:curse_bargain_betrayal` | suspicious_merchant | **看不到**：只由行动 `betray_cursed_merchant` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=suspicious_merchant，NPC 不在时被 filter_actions 隐藏。 | 差し出しかけた代価を引き戻し、取引を拒絶… | — |  |
| 3 | `alley_night/pt:curse_paid_thief` | suspicious_merchant | **看不到**：只由行动 `pay_curse_price_thief` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=suspicious_merchant，NPC 不在时被 filter_actions 隐藏。 | 代価が渡されると、怪しい商人は満足そうに… | — |  |
| 4 | `burning_house/break_burning_beam#success` | riku | **看不到**：行动 `break_burning_beam` 带 npc_id=riku，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 梁を蹴り砕いて飛び込むと、煙の中で小さな… | — |  |
| 5 | `burning_house/call_to_child#success` | riku | **看不到**：行动本身无 npc_id，但リク只会作为长老的 flee_dependents 变成不在；燃える民家只在初次进村时由 village_fire_slime / village_fire_elemental 胜利后进入，地图上没有从 V3/V8 回到 V2 的边，区域重试会连 flags 一起还原。长老出场前リク不可能不在。 | 「窓のところまで来られるか！」 泣き声が… | — |  |
| 6 | `burning_house/climb_to_window#success` | riku | **看不到**：行动 `climb_to_window` 带 npc_id=riku，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 壁をよじ登って窓から入り込み、男の子を抱… | — |  |
| 7 | `burning_house/douse_with_ice` | riku | **看不到**：行动 `douse_with_ice` 带 npc_id=riku，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 冷気を放つと炎が一瞬で退き、その隙に男の… | — |  |
| 8 | `burning_house/leave_burning_house` | riku | **看不到**：同上：燃える民家在リク可能不在之前就已无法再进入。 | 泣き声を背に、燃える通りを駆け抜けた。… | — |  |
| 9 | `castle_town/ask_gald_extra#success` | gald | **看不到**：行动 `ask_gald_extra` 带 npc_id=gald，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「参ったね、あんたには敵わない」 ガルド… | — |  |
| 10 | `castle_town/postgame_chat_gald` | gald | **看不到**：行动 `postgame_chat_gald` 带 npc_id=gald，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ガルドは相好を崩して肩を叩いてきた。「よ… | — |  |
| 11 | `cave_hot_spring/calm_mina#failure` | mina | **看不到**：行动 `calm_mina` 带 npc_id=mina，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ミーナは膝に顔を埋めたまま、泣き止まなか… | — |  |
| 12 | `cave_hot_spring/calm_mina#success` | mina | **看不到**：行动 `calm_mina` 带 npc_id=mina，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ミーナは深呼吸して、ぽつりぽつりと話し始… | — |  |
| 13 | `cave_hot_spring/escort_mina` | mina | **看不到**：行动 `escort_mina` 带 npc_id=mina，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「一緒に帰ろう」と手を差し出すと、ミーナ… | — |  |
| 14 | `cave_hot_spring/leave_mina_wait` | mina | **看不到**：行动 `leave_mina_wait` 带 npc_id=mina，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「すぐ戻る。ここで待っていてくれ」と告げ… | — |  |
| 15 | `festival_town/postgame_chat_gald` | gald | **看不到**：行动 `postgame_chat_gald` 带 npc_id=gald，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ガルドは賑わう大通りを見渡して笑った。「… | — |  |
| 16 | `forge/accept_sword_fusion` | blacksmith | **看不到**：行动 `accept_sword_fusion` 带 npc_id=blacksmith，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「よし、少し待っていろ」ローベルトは鉄の… | — |  |
| 17 | `forge/ask_blacksmith_weakness` | blacksmith | **看不到**：行动 `ask_blacksmith_weakness` 带 npc_id=blacksmith，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 鍛冶師ローベルトは手を止め、低い声で語り… | — |  |
| 18 | `forge/dig_forge_scrap#success` | blacksmith | **看不到**：行动 `dig_forge_scrap` 带 npc_id=blacksmith，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 鉄くずの底から、まだ使えそうな毒矢が一本… | — |  |
| 19 | `forge/forge_ice_charm` | blacksmith | **看不到**：行动 `forge_ice_charm` 带 npc_id=blacksmith，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ローベルトは氷の結晶を炉の脇で慎重に削り… | — |  |
| 20 | `forge/postgame_chat_blacksmith` | blacksmith | **看不到**：行动 `postgame_chat_blacksmith` 带 npc_id=blacksmith，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ローベルトは黙って得物の刃筋を検め、短く… | — |  |
| 21 | `forge/return_robert_hammer` | blacksmith | **看不到**：行动 `return_robert_hammer` 带 npc_id=blacksmith，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「……それは。どこでこれを」ローベルトは… | — |  |
| 22 | `forge/show_sword_to_blacksmith` | blacksmith | **看不到**：行动 `show_sword_to_blacksmith` 带 npc_id=blacksmith，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ローベルトは君の鉄の剣をじっと見つめ、少… | — |  |
| 23 | `forge/pt:activate_ice_charm_at_forge` | blacksmith | **看不到**：只由行动 `activate_ice_charm` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=blacksmith，NPC 不在时被 filter_actions 隐藏。 | ローベルトは武器の柄へ氷の護符を嵌め込み… | — |  |
| 24 | `forge/pt:forge_opening` | blacksmith | **看得到（仅 semi 模式，仅 hybrid 剧本）**：trigger_keywords 含「鍛冶屋」；从城下町/祭りの町执行 go_forge「鍛冶屋へ向かう」后，按关键词打分选中此 turn，移动不再被跳过叙述（真实引擎已确认）。 | 城下町の小さな鍛冶屋に足を踏み入れると、… | 鍛冶屋の前に立っても、熱気も槌の音も伝わってこない。閉ざされた扉の奥で、炉は冷えきっている。 | 与已定稿的鍛冶屋地点描述（炉の火は消え、扉は閉ざされたまま）对齐，不再写"踏进店里"。 仅在 dragon_rpg_hybrid.json。 |
| 25 | `gorge_worm_lair/elio_flood_worm` | elio | **看不到**：行动 `elio_flood_worm` 带 npc_id=elio，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | エリオが杖を掲げると、峡谷の湧き水が渦を… | — |  |
| 26 | `ian_ice_katana_aftermath/read_ian_grief#failure` | ian | **看不到**：行动 `read_ian_grief` 带 npc_id=ian，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | イアンは砕けた刃を見つめたまま、何も言わ… | — |  |
| 27 | `ian_ice_katana_aftermath/pt:ian_request_accepted` | ian | **看不到**：只由行动 `accept_ian_request` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=ian，NPC 不在时被 filter_actions 隐藏。 | イアンは、幼い頃に自分の故郷も同じように… | — |  |
| 28 | `ian_ice_katana_aftermath/pt:ian_request_refused_after` | ian | **看不到**：只由行动 `refuse_ian_after_xanxus` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=ian，NPC 不在时被 filter_actions 隐藏。 | イアンの頼みを断り、燃える村を後にして竜… | — |  |
| 29 | `ian_ice_katana_aftermath/pt:ian_request_refused_before` | ian | **看不到**：只由行动 `refuse_ian_before_xanxus` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=ian，NPC 不在时被 filter_actions 隐藏。 | イアンの頼みを断って村を離れる。その先の… | — |  |
| 30 | `inn/accept_robin_goblin_quest` | robin | **看不到**：行动 `accept_robin_goblin_quest` 带 npc_id=robin，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「決まりね」ロビンは弓を背負い直して立ち… | — |  |
| 31 | `inn/ask_robin>ask_robin_rumor` | robin | **看不到**：行动 `ask_robin_rumor` 带 npc_id=robin，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ロビンは声を落とした。「王城の路地裏には… | — |  |
| 32 | `inn/postgame_chat_ian` | ian | **看不到**：行动 `postgame_chat_ian` 带 npc_id=ian，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | イアンは杯を磨く手を止め、懐かしそうに目… | — |  |
| 33 | `inn/postgame_chat_robin` | robin | **看不到**：行动 `postgame_chat_robin` 带 npc_id=robin，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ロビンは肩をすくめ、不敵に口の端を上げた… | — |  |
| 34 | `inn/robin_archery#failure` | robin | **看不到**：行动 `robin_archery` 带 npc_id=robin，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 弦が跳ねて頬を打った。ロビンが肩を震わせ… | — |  |
| 35 | `inn/robin_archery#success` | robin | **看不到**：行动 `robin_archery` 带 npc_id=robin，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「筋は悪くないね」 ロビンは笑って、矢筒… | — |  |
| 36 | `inn/pt:ask_ian_advice` | ian | **看不到**：只由行动 `ask_ian_advice` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=ian，NPC 不在时被 filter_actions 隐藏。 | イアンはため息をついた。「邪竜は過去に何… | — |  |
| 37 | `inn/pt:ask_ian_legend_fail` | ian | **看不到**：只由行动 `ask_ian_legend` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=ian，NPC 不在时被 filter_actions 隐藏。 | イアンは辛い記憶に触れたのか、顔をしかめ… | — |  |
| 38 | `inn/pt:ask_ian_legend_success` | ian, elder | **看得到（仅 elder 不在、イアン在；仅 semi 模式）**：ask_ian_legend 只带 npc_id=ian，不检查长老；semi 模式下由 last_action_result=ask_ian_legend/success 选中此 prepared turn（真实引擎已确认）。イアン不在时行动隐藏，两人都不在的情况到不了。 | イアンは遠い目をして、かつて麓の村で語ら… | イアンは遠い目をして、麓の村に伝わる「氷の太刀」の伝説を語った。詳しいことを尋ねられる相手は、もういない。 | 录入为 replacements={"elder": …}；ian 键不需要（看不到）。保留イアン在场的那半句不算替他说话（他在场）。线索断了只点到为止。见问题 P4。 |
| 39 | `inn/pt:inn_opening` | ian, robin | **看得到（仅 semi 模式，仅 hybrid 剧本；三种情况都到得了）**：trigger_keywords 含「宿屋」；go_inn「宿屋へ向かう」后按关键词选中（真实引擎已确认 ian/robin/两人 三种情况都会显示）。 | 宿屋の扉を開けると、温かい食事の匂いと和… | 宿屋の扉を開けると、温かい食事の匂いが漂ってきた。店の中を見回すと、見慣れた顔が欠けている。 | 多 NPC 条目。按机制拼法（ian 句 + 空格 + robin 句）无法让三种情况都通顺，改用一条中性句：录入为 replacement=本句、replacements 留空（或只给一个键）。"见惯的面孔少了"不写几个、是谁，三种情况都成立。代价：只有一人不在时，在场者的招呼也一并消失（问题 P5）。 仅在 dragon_rpg_hybrid.json。 |
| 40 | `inn/pt:inspect_ransacked_room_neutral` | ian | **看不到**：只由行动 `inspect_ransacked_room` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=ian，NPC 不在时被 filter_actions 隐藏。 | 荒らされた部屋を、イアンと二人で見て回っ… | — |  |
| 41 | `inn/pt:inspect_ransacked_room_variant_1` | ian | **看不到**：只由行动 `inspect_ransacked_room` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=ian，NPC 不在时被 filter_actions 隐藏。 | 荒らされた部屋を、イアンと二人で見て回っ… | — |  |
| 42 | `inn/pt:invite_robin_fail` | robin | **看不到**：只由行动 `invite_robin` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=robin，NPC 不在时被 filter_actions 隐藏。 | ロビンは肩をすくめた。「悪いけど、今は忙… | — |  |
| 43 | `inn/pt:invite_robin_success` | robin | **看不到**：只由行动 `invite_robin` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=robin，NPC 不在时被 filter_actions 隐藏。 | ロビンは笑って頷いた。「同行してもいいわ… | — |  |
| 44 | `item_shop/deliver_sarah_scarf` | sarah | **看不到**：行动 `deliver_sarah_scarf` 带 npc_id=sarah，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | サラは毛皮を抱きしめて、ぱっと笑った。「… | — |  |
| 45 | `item_shop/help_sarah_shelves#failure` | sarah | **看不到**：行动 `help_sarah_shelves` 带 npc_id=sarah，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 木箱を取り落としてしまった。サラは「大丈… | — |  |
| 46 | `item_shop/help_sarah_shelves#success` | sarah | **看不到**：行动 `help_sarah_shelves` 带 npc_id=sarah，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 重い木箱を棚の上まで運び終えると、サラが… | — |  |
| 47 | `item_shop/postgame_chat_sarah` | sarah | **看不到**：行动 `postgame_chat_sarah` 带 npc_id=sarah，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | サラは小竜の頭を撫でながら少し複雑な顔を… | — |  |
| 48 | `item_shop/pt:fire_bat_borrow_again_failure` | sarah, fire_bat_dragon | **看不到**：只由行动 `borrow_fire_bat_dragon_again` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=sarah、npc_ids_required=['fire_bat_dragon']，NPC 不在时被 filter_actions 隐藏。 | 火コウモリ竜は羽を逆立て、サラの背後へ隠… | — | 多 NPC 条目：任一人不在都隐藏。 |
| 49 | `item_shop/pt:fire_bat_borrow_again_success` | sarah, fire_bat_dragon | **看不到**：只由行动 `borrow_fire_bat_dragon_again` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=sarah、npc_ids_required=['fire_bat_dragon']，NPC 不在时被 filter_actions 隐藏。 | 火コウモリ竜はあなたの匂いを嗅ぐと肩へ飛… | — | 多 NPC 条目：任一人不在都隐藏。 |
| 50 | `magic_shop/ask_mina_missing` | mina | **看不到**：行动 `ask_mina_missing` 带 npc_id=mina、npc_ids_required=['warlock']，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「弟子のミーナが戻らない。泉の封印の話を… | — |  |
| 51 | `magic_shop/postgame_chat_mina` | mina | **看不到**：行动 `postgame_chat_mina` 带 npc_id=mina，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ミーナは杖を抱えてぴょんぴょん跳ねた。「… | — |  |
| 52 | `magic_shop/postgame_chat_warlock` | warlock | **看不到**：行动 `postgame_chat_warlock` 带 npc_id=warlock，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ワーロックは静かに茶を啜り、値踏みするよ… | — |  |
| 53 | `magic_shop/read_magic_tomes#success` | warlock | **看不到**：行动 `read_magic_tomes` 带 npc_id=blue_robed_mage，NPC 不在时被 filter_actions / action_requirement_status 隐藏。（blue_robed_mage 与 warlock 共用 shared_npc_ids，同时不在） | 魔導書の余白に書き込まれた術式を、白紙の… | — |  |
| 54 | `magic_shop/pt:blue_mage_rumor_success` | warlock | **看不到**：只由行动 `ask_blue_mage_rumor` 触发（无 trigger_keywords / source_choice），该行动带 npc_id=warlock，NPC 不在时被 filter_actions 隐藏。 | 青いローブの魔法使いは声を潜めた。「邪竜… | — |  |
| 55 | `mansion_garden/robin_picks_lock` | robin | **看得到（逻辑漏洞）**：行动无 npc_id，只要求 flag recruited_robin；ロビン被杀后 flag 仍在，按钮「ロビンに錠を開けてもらう」照样出现并可执行，执行后照样解除 mansion_alert 并进入 mansion_corridor（真实引擎已确认）。 | ロビンが細い針金を差し込むと、錠はあっさ… | 錠の前で、足が止まる。細い針金を差し込んでくれる者は、もういない。 | 只写场面；但执行后引擎仍把玩家送进走廊，文字与结果矛盾。应由工程给行动补 npc_id=robin（另见 P1：058 离队后同样的问题，且不受本机制覆盖）。 |
| 56 | `oaksdawn_chapel/deliver_nameless_soldiers` | oaksdawn_priest | **看不到**：行动 `deliver_nameless_soldiers` 带 npc_id=oaksdawn_priest，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 司祭は徽章の錆を指でぬぐい、刻まれた名前… | — |  |
| 57 | `oaksdawn_chapel/recruit_liese_letter` | liese | **看不到**：行动 `recruit_liese_letter` 带 npc_id=liese，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | リーゼは推薦状の封蝋を確かめ、静かに頷い… | — |  |
| 58 | `oaksdawn_chapel/recruit_liese_water` | liese | **看不到**：行动 `recruit_liese_water` 带 npc_id=liese，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 祭壇に聖水を注ぐと、リーゼは目を見開いた… | — |  |
| 59 | `oaksdawn_chapel/report_battlefield_bell_chapel` | liese | **看不到**：行动 `report_battlefield_bell_chapel` 带 npc_id=liese，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | リーゼは胸に手を当てて、深く頭を下げた。… | — |  |
| 60 | `oaksdawn_chapel/talk_liese` | liese | **看不到**：行动 `talk_liese` 带 npc_id=liese，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「私はリーゼ。暁の守護団の聖騎士です。…… | — |  |
| 61 | `oaksdawn_hq/greet_walter` | walter | **看不到**：行动 `greet_walter` 带 npc_id=walter，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「この砦まで辿り着くとは、物好きな冒険者… | — |  |
| 62 | `oaksdawn_hq/report_battlefield_bell_hq` | walter | **看不到**：行动 `report_battlefield_bell_hq` 带 npc_id=walter，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ヴァルターは長いこと黙っていた。「十年、… | — |  |
| 63 | `oaksdawn_hq/request_guardian_letter` | walter, liese | **看得到（仅 liese 不在、ヴァルター在；逻辑漏洞）**：行动 npc_id=walter，不检查リーゼ；リーゼ不在时照样可执行并给出「守護団の推薦状」（真实引擎已确认）。ヴァルター不在时行动隐藏。 | ヴァルターは羽根ペンを走らせ、封蝋を押し… | ヴァルターは羽根ペンを手にしたまま、長いこと黙っていた。礼拝堂の聖騎士の名を、彼は口にしなかった。 | 多 NPC 条目，录入为 replacements={"liese": …}。只写场面，不写"还是拿到了推荐信"；推荐信唯一用途 recruit_liese_letter 已随リーゼ隐藏，见 P2。 |
| 64 | `oaksdawn_inn/recruit_elio_water` | elio | **看不到**：行动 `recruit_elio_water` 带 npc_id=elio，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | エリオは水差しの水を光にかざし、目を輝か… | — |  |
| 65 | `oaksdawn_inn/talk_elio` | elio | **看不到**：行动 `talk_elio` 带 npc_id=elio，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「やあ。僕はエリオ、流れの水術士さ。東の… | — |  |
| 66 | `oaksdawn_workshop/deliver_baked_lava_stone` | brigitte | **看不到**：行动 `deliver_baked_lava_stone` 带 npc_id=brigitte，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ブリギッテは石を叩いて音を確かめ、にやり… | — |  |
| 67 | `oaksdawn_workshop/forge_dawn_weapon` | brigitte | **看不到**：行动 `forge_dawn_weapon` 带 npc_id=brigitte，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | ブリギッテは聖銀を炉にくべ、打ち延ばした… | — |  |
| 68 | `village/ask_elder_legend#failure` | elder | **看不到**：行动 `ask_elder_legend` 带 npc_id=elder，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 長老は咳き込み、話を途中でやめてしまった… | — |  |
| 69 | `village/go_dragon_valley` | elder | **看得到**：移动行动，无 npc_id；长老不在时照常显示（真实引擎已确认）。 | 長老たちに見送られて村を出る。山道を登る… | 長老のいない村を出る。山道を登るにつれて空気は熱を帯び、やがて硫黄の霧が谷の入口を覆っていた。 | 原文「長老たち」被别名「長老」匹配。纯移动，无漏洞。 |
| 70 | `village/postgame_chat_elder` | elder | **看不到**：行动 `postgame_chat_elder` 带 npc_id=elder，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 長老は深い皺を刻んだ顔で静かに合掌した。… | — |  |
| 71 | `village/return_riku` | elder, riku | **看不到**：行动 `return_riku` 带 npc_id=riku、npc_ids_required=['elder']，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「リク！……よく無事で」長老は孫を抱きし… | — | 多 NPC 条目：任一人不在都隐藏。 |
| 72 | `warlock_rescue_battle/combat#victory` | warlock | **看不到**：该战斗只能由 refuse_xanxus_with_rescue（npc_id=warlock）进入，ワーロック不在时此行动隐藏（真实引擎已确认）。 | ザンザスは頭を抱えて炎の彼方へ逃げ去った… | — |  |
| 73 | `xanxus_at_nest/call_warlock` | warlock | **看不到**：行动 `call_warlock` 带 npc_id=warlock，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 青い光が走り、ワーロックがあなたの前に立… | — |  |
| 74 | `xanxus_ultimatum/refuse_xanxus_with_elio` | elio | **看不到**：行动 `refuse_xanxus_with_elio` 带 npc_id=elio，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「今だ、息を止めて！」エリオが杖を掲げる… | — |  |
| 75 | `xanxus_ultimatum/refuse_xanxus_with_gald` | gald | **看不到**：行动 `refuse_xanxus_with_gald` 带 npc_id=gald，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「どけどけえっ！」炎の街道に、荷馬車が突… | — |  |
| 76 | `xanxus_ultimatum/refuse_xanxus_with_liese` | liese | **看不到**：行动 `refuse_xanxus_with_liese` 带 npc_id=liese，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | リーゼが剣を掲げ、あなたの前に立った。「… | — |  |
| 77 | `xanxus_ultimatum/refuse_xanxus_with_robin` | robin | **看不到**：行动 `refuse_xanxus_with_robin` 带 npc_id=robin，NPC 不在时被 filter_actions / action_requirement_status 隐藏。 | 「お断りだね」ロビンの矢がザンザスの眼窩… | — |  |
| 78 | `xanxus_ultimatum/pt:warlock_rescue` | warlock | **看不到**：只由 refuse_xanxus_with_rescue（npc_id=warlock）触发，无 trigger_keywords / source_choice；该行动在ワーロック不在时隐藏。 | ザンザスがとどめの炎を放とうとした瞬間、… | — |  |

## 4. 发现的问题

**逻辑漏洞（行动在 NPC 不在时照样执行，照样给出依赖他的东西）**

- **P1 `mansion_garden/robin_picks_lock`（#55）**：行动没有 `npc_id`，只要求 `recruited_robin`。ロビン被击倒后 flag 还在，按钮「ロビンに錠を開けてもらう」照样出现，执行后照样解除 `mansion_alert`、进入 `mansion_corridor`。替换文只能写"没人帮你开锁"，但引擎随后把你送进了走廊，文字和结果矛盾。另外，058 里在ザンザス处让ロビン离队（`xanxus_escape_robin`）后，屋敷在其后的 `castle_return` 场景，这个行动同样可用，而且原文（ロビン亲手开锁）**原样显示**，不在本机制覆盖范围内。建议工程给该行动补 `npc_id: robin`，并加"ロビン在队"的条件（如 `companion_id: robin`，或至少 `not_flag: xanxus_escape_robin`）。补上之后 #55 就变成"看不到"，替换文作废。另一条路 `sneak_into_mansion` 不依赖ロビン，不会卡关。
- **P2 `oaksdawn_hq/request_guardian_letter`（#63）**：只带 `npc_id: walter`。リーゼ不在时照样可执行，照样给「守護団の推薦状」，而推荐信唯一的用途 `recruit_liese_letter` 已随リーゼ隐藏，变成死物品。建议加 `npc_ids_required: ["liese"]`（或在リーゼ不在时隐藏）。补上之后 #63 变成"看不到"。

**互相矛盾、别扭之处**

- **P3** 058 离队的同伴不算"不在"（见机制说明），所以 058 新增的离队文本和之后提到他们的文本都不会被替换。目前已知的具体后果就是 P1。
- **P4 `inn/pt:ask_ian_legend_success`（#38）**：長老不在时イアン照样能讲伝説，结尾的「詳しいことは村の長老に聞くといい」指向一个不在的人。替换文改成"能问的人已经不在了"。成功时写入的 `heard_ice_weapon_legend` 在剧本里没有任何地方读取，所以不算漏洞，只是这条线索到此断了。full 模式下 `ask_ian_legend` 没有 result_text，由 LLM 叙述，不会出现这段原文。
- **P5 多 NPC 整段替换**：`inn_opening`（#39）只有ロビン不在时，イアン的招呼也随整段消失；#38、#63 的替换文只能把在场者那一半手工重写进去（#38 保留了イアン讲伝説的半句；#63 只写ヴァルター的样子）。如果以后要两边都保留，机制需要支持"按不在的组合给替换文"，或者把原文拆成按人分开的句子。
- **P6 清单外的占位句**：迁移脚本新增的 `ian_ice_katana_aftermath/leave_without_ian`、`goblin_fort_chest_choice/leave_without_goblin` 的 result_text 本身就是「イアンはもうここにはいない。」「迷子のゴブリンはもうここにはいない。」。这两个行动只在对应 NPC 不在时出现，玩家一定看得到；因为含 `もうここにはいない`，被扫描排除在外，不在这 76 条里。建议下一轮一起补。
- **P7（058，超出本任务，只记录）**：リーゼ、エリオ离队时都说「城塞へ戻る」，但礼拝堂的 `npc_requirements.liese` 是 `not_flag: recruited_liese`、オークスドーンの宿屋的 `npc_requirements.elio` 是 `not_flag: recruited_elio`，离队后两人哪里都不在。ロビン说「王都で待ってる」，宿屋对她没有条件，她在宿屋——这一条是对得上的。
- **P8** 燃える民家（#4–#8）以及已定稿的燃える民家地点描述实际上都到不了（长老出场前リク不可能不在）。不影响玩家，只是这几条清单项是空转。

**机制限制造成的别扭（不需要改文字）**

- 行动按钮的标签不会被替换（P1 的「ロビンに錠を開けてもらう」就是这样）。
- 替换只发生在文本**显示的那一刻**，NPC 不在之前存进消息记录的旧文本不会改。

## 5. 最需要设计负责人裁定的几处

1. **P1、P2 走工程修复还是留替换文**：建议给两个行动补 NPC 条件，修好后 #55、#63 都变成"看不到"，不再需要替换文。如果暂时不修，这两条替换文会和"仍然进走廊 / 仍然拿到推荐信"的结果矛盾。
2. **#39 `inn_opening` 用一条中性句**：接受"只有一人不在时，在场者的招呼也消失"，还是要求机制支持按组合给替换文（P5）？
3. **#38 保留イアン的半句**：在场者照原文讲伝説，只把指向長老的那句换掉。是否符合"不替不在的人说话、不新增事实"的尺度？
4. **72 条"看不到"在第二阶段怎么标记**（规格已说届时再定），以及 P6 的两条占位句是否并入下一轮。

## 6. 自查

- **是否齐全**：用脚本把主剧本 `npc_absence_texts` 里 `status == "TODO(design)"` 的 76 条，与 hybrid 剧本里原文不在主剧本中的 2 条合并，按路径排序后逐条生成表格行。共 78 行，编号 1–78 连续，没有遗漏或重复。主剧本已有的 23 条非 TODO 条目没有纳入。
- **专有名词**：替换文里用到的名词和固定说法——鍛冶屋、槌の音、炉、宿屋、温かい食事の匂い、イアン、麓の村、氷の太刀、長老、ヴァルター、羽根ペン、礼拝堂、聖騎士、錠、針金、山道、硫黄の霧、谷の入口——逐个在两份剧本 JSON 里检索，都有出现（「閉ざされた扉」不是专有名词，对应已定稿地点描述里的「扉は閉ざされたまま」）。人物称呼沿用原文：イアン、ヴァルター、長老。没有新的人物、物品、地点、事件，没有让不在的人说话，也没有写明不在的原因。
- **长度**：6 条替换文都由脚本断言"不超过原文长度"并已通过（字符数 替换/原文：24 号 46/96，38 号 53/60，39 号 46/123，55 号 33/49，63 号 49/63，69 号 47/51）。
- **未改动**：只新增本文件；没有改剧本、`host/`、`scripts/`、`tests/`。真实引擎的验证在临时目录的脚本里运行，没有写入仓库。没有跑全量 unittest。
