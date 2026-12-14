# 058 剧情补强 · 第一阶段文稿（提案）

起草：Claude Opus 子代理，2026-12-14。依据 `docs/specs/058-story-polish.md`。**本文是提案，不是决定**；拿不准处给两案并标【推荐】。

通用说明：
- 所有 id、flag、道具名都从 `host/prompt/processed/dragon_rpg.json` 逐字核对过；两份剧本（`dragon_rpg.json` / `dragon_rpg_hybrid.json`）在下面涉及的地点的 `actions`、`objects`、`entry_events`、`epilogues`、`status_defs` 上完全一致，只有 `hybrid.prepared_turns` 是 hybrid 专用。新增行动录入时，两份都要加；`hybrid` 字段里有 `prepared_turns` 的地点（如 `xanxus_ultimatum`、`inn`、`castle`），新行动也要补一条 `choice_response`，`gm_text` 用本文的结果文。
- 新增行动一律不带 `hazard` 字段；不改任何地点的 `entry_effects`（按设计负责人 12-14 的补充约束）。
- 新增文本里出现会被击杀的 NPC 时，都带 `npc_id` 或 `npc_ids_required`，NPC 不在时由引擎（`npc_combat.related_available`）自动隐藏。

---

## S1 拒绝 Xanxus 的活路

### 现状核对
- 到达 `xanxus_ultimatum` 的唯一途径：`xanxus_battle`（`encounter_class: scripted_loss`，ザンザス HP 999）战败，`defeat_effects` 置 `hp: 1`、`lost_to_xanxus`、`xanxus_encountered`。所以玩家在这里**必然 HP=1**——新活路的代价不能扣 HP。
- `xanxus_confrontation` 的入口：`village_frozen_clue.skip_frozen_clue_before_xanxus`、`ian_ice_katana_aftermath.refuse_ian_before_xanxus`、`village_approach.escape_from_burning_village`。
- 现有被救走向：`refuse_xanxus_with_rescue` → 置 `warlock_rescue_triggered` → `warlock_rescue_battle` 胜利置 `warlock_defeated_xanxus`、`xanxus_encountered`，去 `village_frozen_clue`。**不置** `accepted_fire_seed`、`defeated_xanxus`。
- 巣前分支（`valley_nest_gate.entry_effects`）：只有 `accepted_fire_seed` 且未除火种、未击败ザンザス才进 `xanxus_at_nest`；否则 `warlock_rescue_available` 且ワーロック在世才进 `warlock_at_nest`；都不满足就什么也不发生。
- 结论：新活路照抄被救走向——**终点 `village_frozen_clue`，不置 `accepted_fire_seed`、不置 `defeated_xanxus`**。这样巣前不会触发 `xanxus_at_nest`，ザンザス在第 4 章不再出现，`xanxus_at_nest` 的后续不会矛盾；之后在 `village_frozen_clue` 显示的是 `skip_frozen_clue_after_xanxus`（因 `xanxus_encountered` 已置）。

### 设计（按 12-14 补充约束）
- **不动** `refuse_xanxus_without_rescue`（条件、效果、文字都不改），它照旧可选，仍通向 `defied_xanxus`；什么条件都不满足时，玩家能选的拒绝就只有它。
- 新活路全部是**新行动 id**，各有自己的文字和 `visible_requirements`，条件不满足时不显示。玩家能同时看到"和某某一起拒绝"与原来的"死んでも従わない"，风险文字写明代价。
- 起草时曾考虑"在同一个行动里用 branch 分流"，因模拟器按写死的行动 id 行动、会改变平衡数字，已放弃。

| 新行动 id | 类型 | 显示条件 | 代价 | 留下的 flag |
|---|---|---|---|---|
| `refuse_xanxus_with_robin` | 同伴 | `companion_id: robin` | ロビン离队 | `xanxus_escape_robin` |
| `refuse_xanxus_with_liese` | 同伴 | `companion_id: paladin_liese` | リーゼ离队 | `xanxus_escape_liese` |
| `refuse_xanxus_with_elio` | 同伴 | `companion_id: hydromancer_elio` | エリオ离队 | `xanxus_escape_elio` |
| `refuse_xanxus_with_gald` | 之前的选择 | `flag: saved_gald` 且 `not_flag: npc_gone_gald` | 金币 -30 | `xanxus_escape_gald` |
| `refuse_xanxus_holy_water` | 持有的道具/职业 | 聖水 ≥2，或（僧侶 且 MP≥6） | 聖水 ×2 或 MP 6 | `xanxus_escape_holy` |

五个行动都额外置一个共用 flag `escaped_xanxus`，方便以后统一引用。效果的共同部分：`set_flag`（上表 + `escaped_xanxus`）→ `current_location: village_frozen_clue`。不置 `start_combat`。

#### 可达性
- ロビン：`inn.ask_robin.invite_robin` 成功即 `set_companion: robin`（第 1 章）。同伴只会被另一个 `set_companion` 顶掉，`forest_exit.leave_forest_for_village` 只清 `blue_robed_mage`。所以带ロビン走到燃える街道是常见状态。
- リーゼ / エリオ：在オークスドーン招募（`oaksdawn_chapel.recruit_liese_*`、`oaksdawn_inn.recruit_elio_*`）。路线：`forest_exit.enter_old_battlefield` → 古戦場 → `battlefield_to_oaksdawn`（或洞窟 `cave_waterway` → 水门）→ 招募 → `oaksdawn_wall` → 峡谷 → `gorge_worm_lair.gorge_to_village`（无条件，到 `village`）→ `village.return_frozen_clue` → `village_frozen_clue.skip_frozen_clue_before_xanxus`（未遇ザンザス时可见）→ `xanxus_confrontation`。可达。
- ガルド：`forest_wolves` 胜利/通过时置 `saved_gald`（第 2 章，必在村子之前）。ガルド在村子有店（`village.open_gald_shop`），出现在村外街道说得通。
- 聖水：`castle.check_supplies` 首次给 2 个（第 1 章），另有道具屋、`village.tend_refugees`、オークスドーン礼拝堂商店等来源。僧侶 MP 写法照抄 `xanxus_at_nest.cleanse_fire_seed` 的 `{"all":[{"character_id":"cleric"},{"mp_gte":6}]}`。
- 没覆盖的同伴：`mina`（见习生，冰 1d6）、`fire_bat_dragon`（火属性，ザンザス火抗 0）上阵救人说不通，不给活路，带着它们时仍走其他条件或坏结局。

#### 同伴离队代价：两案
- **A【推荐】永久离队**：`clear_companion: true`。リーゼ/エリオ的招募行动都 `hidden_after: recruited_*`，离队后不会再出现，也不能再招；ロビン的 `invite_robin` 是 `once`，同样不能再招，但 `recruited_robin` 还在，所以终战的首飾り（`draco_battle.encounter_modifiers.robin`）和屋敷的 `robin_picks_lock` 不受影响。代价清楚，也和聖水、金币这些"消耗"并列。
- B 轻代价：离队后在 `village`（避难所）加一个新行动"〇〇と合流する"（`visible_after: xanxus_escape_*`，`once`，`set_companion`）。代价只剩"HP 1 时孤身走一段"。如果设计负责人觉得 A 太重再用 B。

#### 正文

`refuse_xanxus_with_robin`
- text：ロビンと共に拒む
- preview：ロビンの矢で隙を作り、炎の外へ逃れます
- risk：判定不要（ロビンが離脱）
- npc_id：`robin`
- result_text：
  「お断りだね」ロビンの矢がザンザスの眼窩に突き立ち、炎が一瞬揺らいだ。続けざまの矢が火の壁に穴を穿つ。あなたはロビンの肩を借り、その隙間から転がり出た。背後で骸骨の笑い声が響く。「小賢しい。……今は見逃してやろう。紅竜の心臓は、いずれ我がもらう」
  煙の届かない路地まで来ると、ロビンは焼け焦げた弓を見下ろした。「弦が焼けちまった。悪いけど、ここから先は付き合えない。……王都で待ってるよ」

`refuse_xanxus_with_liese`
- text：リーゼと共に拒む
- preview：聖騎士の祈りで炎を退け、退路を開きます
- risk：判定不要（リーゼが離脱）
- npc_id：`liese`
- result_text：
  リーゼが剣を掲げ、あなたの前に立った。「光よ、この者を守りたまえ」白い光の壁がザンザスの炎を押し返し、骸骨の魔法使いが顔を背ける。リーゼに支えられ、あなたは炎の外へ逃れた。
  煙の届かない場所まで来ると、リーゼは膝をついた。銀の鎧の半分が黒く焼け焦げている。「……申し訳ありません。この傷では足手まといになります。私は城塞へ戻ります。あなたの旅路に、光のご加護を」

`refuse_xanxus_with_elio`
- text：エリオと共に拒む
- preview：水の帳で炎をしのぎ、退路を開きます
- risk：判定不要（エリオが離脱）
- npc_id：`elio`
- result_text：
  「今だ、息を止めて！」エリオが杖を振ると、村の井戸から水が噴き上がり、二人を包む水の帳となった。ザンザスの炎が水の膜に触れ、白い蒸気に変わる。視界が蒸気に閉ざされた隙に、あなたたちは街道の外へ駆け抜けた。
  ようやく足を止めると、エリオは杖にすがって荒い息をついた。「……ごめん、水を使いすぎた。しばらくは術が組めそうにない。僕は城塞へ戻るよ。君は、行くんだろう？」

`refuse_xanxus_with_gald`
- text：街道の荷馬車に賭ける
- preview：近づいてくる車輪の音に気づきます。行商人ガルドかもしれません
- risk：判定不要（所持金を失う）
- npc_id：`gald`
- visible_requirements：`{"all":[{"flag":"saved_gald"},{"not_flag":"npc_gone_gald"}]}`
- effects 追加：`{"gold_change": -30}`
- result_text：
  「どけどけえっ！」炎の街道に、荷馬車が突っ込んできた。手綱を握っているのは行商人ガルドだ。荷台から転がり落ちた油樽が燃え上がり、ザンザスの前に火柱が立つ。「乗れ、命の恩人！」あなたが荷台に転がり込むと、馬は煙の中を一直線に駆け抜けた。
  荷馬車が止まったのは、炎が凍りついた奇妙な一角だった。ガルドは焦げた荷台を振り返り、乾いた笑い声を上げた。「売り物は半分灰になっちまった。あんたの財布も少し焦げたみたいだが……ま、命あっての物種だ。これで貸し借りなしだぜ」
- 代价两案：**A【推荐】`gold_change: -30`**（引擎在 0 处截断，见 `state.py` 的 `max(0, …)`；量级参照 `alley_night.buy_white_scale` 60G、`oaksdawn_inn.recruit_elio_gold` 50G）。B 不扣钱，改为ガルド在村子的店本章关闭——要给已有行动 `village.open_gald_shop` 加条件，违反"不改已有行动"，不推荐。

`refuse_xanxus_holy_water`
- text：聖水を浴びせて拒む
- preview：聖水 ×2（僧侶はMP6でも可）。骸骨の炎をひるませ、その隙に逃れます
- risk：判定不要
- visible_requirements / requirements：`{"any":[{"has_item":"聖水","item_quantity_gte":2},{"all":[{"character_id":"cleric"},{"mp_gte":6}]}]}`
- effects：`{"branch":{"requirements":{"has_item":"聖水","item_quantity_gte":2},"then":[{"remove_item":{"name":"聖水","quantity":2}}],"else":[{"mp_change":-6}]}}` + 共同部分
- result_text（默认 = 僧侶用 MP 的情况）：
  あなたは残る魔力のすべてを祈りに変えた。白い光が弾け、骸骨の魔法使いが顔を覆ってよろめく。「おのれ……忌々しい光め！」炎の壁が揺らいだ一瞬を逃さず、あなたは煙の中へ身を投げた。背後から、怒りに満ちた声が追ってくる。「覚えておけ。火種を拒んだ者に、紅竜の炎は容赦せぬぞ」
- result_variants[0]（`{"has_item":"聖水","item_quantity_gte":2}`）：
  あなたは懐の聖水を、残る力を振り絞ってザンザスへ浴びせた。白い蒸気が噴き上がり、骸骨の魔法使いが顔を覆ってよろめく。「おのれ……教会の水か！」炎の壁が揺らいだ一瞬を逃さず、あなたは煙の中へ身を投げた。背後から、怒りに満ちた声が追ってくる。「覚えておけ。火種を拒んだ者に、紅竜の炎は容赦せぬぞ」
- 用量两案：**A【推荐】聖水 ×2**：这里是全力的ザンザス，比巣前对付分身的 `cleanse_fire_seed`（×1）贵一档；开局的 2 个聖水没用掉的玩家正好能用。B ×1，与 `cleanse_fire_seed` 完全一致，但聖水太容易拿到，坏结局几乎只剩"主动选死"。
- 注意：risk 字段里不要出现"僧侶のみ/必要"，`_character_id_from_risk` 会把它解析成职业条件；所以职业说明只写在 preview。

**为什么这样写**：三类活路分别奖励"带了谁""救过谁""留着什么"，坏结局原样保留；落点复用被救走向，后续 flag 链不用改。
**口吻参考**：ザンザス「大人しく先を探索しろ。そして私の火種を飲め」「火種を持つ限り、お前は我に逆らえぬ」（第一人称"我"、对玩家"お前"）；ロビン `postgame_chat_robin`「あんたを狙う妙な視線には気をつけなよ」；リーゼ `talk_liese`「暁の守護団の聖騎士です」及 `deliver_nameless_soldiers` 的「光のご加護を」（司祭台词，同一教团用语）；エリオ `talk_elio`「僕はエリオ」「君も峠を越えるつもりかい？」；ガルド「助かった！命の恩人だ」`ask_gald_extra`「参ったね、あんたには敵わない」。
**后续引用**：S3 的リーゼ、エリオ后日谈读 `xanxus_escape_liese` / `xanxus_escape_elio`；`xanxus_escape_robin/gald/holy`、`escaped_xanxus` 本次只预留，不读取。

---

## S2 王の私室的提示

### 5 个助力的判定条件（`draco_battle.combat.encounter_modifiers`）
| id | 条件 | 第 5 章还能补上吗 |
|---|---|---|
| `king`（近衛兵） | `flag: king_trust` | 能：`king_private_room.confide_in_king`（once 置 `king_trust`）就在本房间 |
| `robin` / `robin_dragon`（首飾り） | `recruited_robin` 且 `cleared_goblin_fort` | 只有"砦已攻略、但还没邀请过ロビン"时能：`inn` 在第 5 章开放（`chapter_locks`），`invite_robin` 是 once，失败就置 `robin_refused`、永远不行。砦本身第 5 章去不了 |
| `mina`（結界） | `mina_quest_done` | 只有"已救出（`mina_rescued`）但还没回报"时能：`magic_shop.report_mina_safe` |
| `robert`（刻印） | `robert_hammer_returned` | 只有"手里有 `刻印のハンマー`"时能：`forge.return_robert_hammer` |
| `charm`（护符） | 持有 `霜封じの護符` | 能：`mansion_study.open_scale_box`，前提是能进屋敷（`festival_town.go_general_mansion` 需要 `heard_gald_rumor`/`noticed_general_frost`/`heard_xanxus_betrayal`/白い竜鱗之一） |

第 5 章可去的地点（`chapter_locks[0].location_ids`）只有王城、凱旋の城下町、屋敷、私室、宿屋、道具屋、魔法店、鍛冶屋；第 1–4 章的地点都回不去。所以只提示**还能补上**的助力，补不上的不提（不然只是吊胃口）。

### 实现方式：两案
- **A【推荐】新行动 `ask_king_allies`**（王の私室），`visible_after: king_trust`，不设 once（可反复问），`npc_id: king`。`result_variants` 按优先级排，一次只说缺的第一项；玩家补上之后再问，就会说下一项。全部齐了说默认文。近衛兵就是 `king_trust` 本身，所以这个行动出现时近衛兵已经到手。
- B 用 `entry_events`（带 requirements 和 once）在进房间时说。问题：引擎（`state.py` 约 2528 行）先处理 `entry_events`、后写 `entry_text`，提示会出现在"王は静かに人払いをした"**之前**，顺序别扭；而且每条只说一次。不推荐。（B 不改 `entry_effects`，不违反补充约束，只是体验差。）

### 正文（方案 A）
- text：力を貸してくれる者について尋ねる
- preview：（空）
- risk：判定不要
- result_variants（按顺序，命中第一条即止）：
  1. 魔法店。条件 `{"all":[{"flag":"mina_rescued"},{"not_flag":"mina_quest_done"},{"not_flag":"npc_gone_warlock"},{"not_flag":"npc_gone_blue_robed_mage"},{"not_flag":"npc_gone_mina"}]}`
     王は少し考えてから口を開いた。「宮廷の魔術師どもが申すには、城下の魔法店の主は、ああ見えて冷気を退ける術に通じておるそうだ。……あの者の力を借りられれば心強いのだが」
  2. 鍛冶屋。条件 `{"all":[{"has_item":"刻印のハンマー"},{"not_flag":"robert_hammer_returned"},{"not_flag":"npc_gone_blacksmith"}]}`
     「城下の鍛冶屋は、かつて竜の鱗をも断つ剣を打った家だと聞く。……あの家の技が、今も絶えずに残っておればよいが」
  3. 宿屋の弓使い。条件 `{"all":[{"flag":"cleared_goblin_fort"},{"not_flag":"invited_robin"},{"not_flag":"npc_gone_robin"}]}`
     「近衛の報告では、城下の宿に、貴族の屋敷ばかり狙う女の弓使いが出入りしておるそうな。……捕らえよとは言わぬ。今は、そういう者の手も借りたい」
  4. 将軍的屋敷。条件 `{"all":[{"lacks_item":"霜封じの護符"},{"not_flag":"opened_scale_box"},{"any":[{"flag":"heard_gald_rumor"},{"flag":"noticed_general_frost"},{"flag":"heard_xanxus_betrayal"},{"has_item":"白い竜鱗"}]}]}`
     「ドラコは己の屋敷に、誰も近づけぬ部屋を持っておる。長年仕えた侍従でさえ、中を見たことがないそうだ」
- result_text（默认）：王は静かに頷いた。「そなたの周りには、もう頼もしい者たちが揃っておるようだ。……あとは、わしが近衛を動かすだけだ」

**为什么**：只点人或地方，不说步骤；按可补性过滤，不提示补不上的。
**核对**：王的口吻参考 `confide_in_king`「わしはそれを信じ、紅竜を怒らせてしまった」、`gauge_king_resolve`「わしが証人になろう」——自称"わし"、称玩家"そなた"、句尾"～だ/～ておる"，现有台词不用「じゃ」，本稿也不用。"竜の鱗をも断つ剣"取自已有后日谈 `robert`「再び竜の鱗をも断つ剣を打ち始めた」。"贵族的屋敷"一句依据 `robin` NPC 描述"義賊として富裕層から盗み"。
**已知缺口**：第 4 条要求屋敷能进；能进屋敷又拿不到护符的情形不存在（护符在书斋、无条件）。没有屋敷入口 flag 的玩家不会收到第 4 条——是否要让国王这句台词**顺带**置 `noticed_general_frost` 来打开屋敷？见文末"需要设计定的问题 Q3"。

---

## S3 后日谈

### 引擎拼接方式（`state.py::_epilogue_lines`，只读核对）
按 `epilogues` 数组顺序逐条：`endings` 非空时结局 id 必须在列表里；`related_available`（`npc_id` + `npc_ids_required` 里的 NPC 都没有 gone）；`requirements` 通过；全部命中的都显示，**没有条数上限，也没有优先级**。要限制条数只能靠条件互斥。注意 `gone(session,"dragon_knight")` 在 `dragon_knight_defeated` 时为真，所以ガレス被击退的那条**不能**写 `npc_ids_required: ["dragon_knight"]`。

### 现有条数估计
"全收集"一局（勇者、真结局 `draco_defeated_with_ignis`）：`king_confession`、`ignis_returns`、`mina_done`、`warlock`、`robin`、`sarah`、`gald_saved`、`robert`、`riku_returned`、`goblin_returned`、（`fire_seed_removed` / `defeated_xanxus` 二选一或都没有）、圣剑 1–2 条，约 **12–13 条**。

### 新增条目
`endings` 未注明的都是 `["ignis_defeated","ignis_purified","draco_defeated","draco_defeated_with_ignis"]`（与现有 21 条一致）。

| 新 id | requirements | npc_ids_required | 文本 |
|---|---|---|---|
| `liese` | `{"all":[{"flag":"recruited_liese"},{"not_flag":"xanxus_escape_liese"}]}` | `["liese"]` | 聖騎士リーゼは暁の守護団に戻り、今も古戦場への見回りを欠かさない。 |
| `liese_scorched` | `{"flag":"xanxus_escape_liese"}` | `["liese"]` | ザンザスの炎からあなたを庇ったリーゼの鎧は、焼け跡を残したまま礼拝堂に納められた。本人は新しい鎧をまとい、今日も城壁に立っている。 |
| `elio` | `{"all":[{"flag":"recruited_elio"},{"not_flag":"xanxus_escape_elio"}]}` | `["elio"]` | 水術士エリオは峡谷の地鳴りの記録を書き上げ、また流れの旅に出た。 |
| `elio_spent` | `{"flag":"xanxus_escape_elio"}` | `["elio"]` | 炎の街道で水を使い果たしたエリオは、城塞でしばらく養生したのち、また流れの旅に戻ったという。 |
| `fire_bat` | `{"all":[{"flag":"borrowed_fire_bat_dragon"},{"not_flag":"fire_bat_empowered"}]}` | `["sarah","fire_bat_dragon"]` | 旅から戻った火コウモリ竜は、毎晩サラの枕元で小さな炎を灯している。 |
| `fire_bat_prism` | `{"all":[{"flag":"borrowed_fire_bat_dragon"},{"flag":"fire_bat_empowered"}]}` | `["sarah","fire_bat_dragon"]` | 虹晶を食べた火コウモリ竜の炎は、今も七色にきらめいている。サラの道具屋のちょっとした名物になった。 |
| `gareth_watch` | `{"all":[{"flag":"visited_oaksdawn"},{"not_flag":"town_blood"}]}` | `["dragon_knight"]` | 城塞の城壁では、今日も竜騎士ガレスと飛竜ノクスが峠を見張っている。何も起きない日が続いているそうだ。 |
| `gareth_withdrawn` | `{"flag":"dragon_knight_defeated"}` | （不写） | 竜騎士ガレスは二度と城壁に戻らなかった。灰色の飛竜が夜空を横切るのを見たという噂だけが、ときおり町に流れてくる。 |
| `zebok_paid` | `{"flag":"curse_price_paid"}` | — | 夜の路地裏から、怪しい商人の姿はいつの間にか消えていた。手元に残った呪いの品だけが、ときおり笑い声のように軋む。 |
| `zebok_escaped` | `{"flag":"zebok_escaped"}` | — | 亡霊主宰ゼボクは夜の路地から姿を消した。滅びたのか、別の町で店を開いたのか、知る者はいない。 |
| `ian_avenged` | endings `["draco_defeated","draco_defeated_with_ignis"]`；`{"flag":"accepted_ian_request"}` | `["ian"]` | イアンは砕けた氷の太刀の欠片を、宿の暖炉の上に飾った。「仇は取ってもらった」と、客に話すことがあるという。 |
| `ian_unresolved` | endings `["ignis_defeated","ignis_purified"]`；`{"flag":"accepted_ian_request"}` | `["ian"]` | イアンは今も、氷の太刀を砕いた霜の正体を知らない。宿の客に、白い竜の噂を尋ねることがあるという。 |
| `battlefield_both` | `{"all":[{"flag":"laid_battlefield_to_rest"},{"flag":"completed_nameless_soldiers"}]}` | `["oaksdawn_priest"]` | 古戦場の霧は年ごとに薄れていった。老司祭の手紙を受け取った家族たちが、花を携えてその街道を訪れるという。 |
| `battlefield_bell` | `{"all":[{"flag":"laid_battlefield_to_rest"},{"not_flag":"completed_nameless_soldiers"}]}` | — | 鐘が鳴って以来、古戦場の霧は年ごとに薄れ、旅人がその街道を使うようになった。 |
| `nameless_soldiers` | `{"all":[{"flag":"completed_nameless_soldiers"},{"not_flag":"laid_battlefield_to_rest"}]}` | `["oaksdawn_priest"]` | 老司祭の手紙は、十年ぶりに兵士たちの家族のもとへ届いた。 |
| `workshop_hearth` | `{"flag":"rewarded_workshop_hearth"}` | `["brigitte"]` | 城塞工房の炉は新しい火床で燃え続け、守護団の剣には今も光の紋が刻まれている。 |
| `refuge_hearth` | `{"flag":"completed_refuge_hearth"}` | — | 避難所の竈の火は、村が建て直されるまで一度も消えなかった。 |
| `sarah_scarf` | `{"flag":"completed_sarah_scarf"}` | `["sarah"]` | その冬、サラの母親の首元には、娘が編んだ襟巻きが巻かれていた。 |

- 鐘、名もなき兵士写成三条互斥，任何一局最多显示 1 条。
- `ian_avenged` 的依据：`side_ian` 的 `complete_flags` 就是 `draco_revealed`，真结局等于委托完成。
- ゼボク与诅咒武器：`pay_curse_price_*` 置 `curse_price_paid`，反悔并胜利置 `zebok_escaped`，两者互斥；只拿了诅咒品、没付也没反悔（`curse_bargain_pending`）的不写。
- `sarah_scarf` 故意不写"母亲在店里"：光苔支线（`sarah_moss_done`）没做时母亲仍在病中，不能写她站在店里。
- `gareth_watch` 引用他自己的台词「何も起きないのが一番だ」（`npc_combat.dialogue[2]`）。

### 条数和取舍
全部采用后，"全收集"一局最多再加：リーゼ 1、エリオ 1、火コウモリ竜 1、ガレス 1、ゼボク 1、イアン 1、古戦場 1、工房 1、避難所 1、襟巻き 1 = **+10，合计约 22–23 条**。普通一局（不去オークスドーン、不碰诅咒品）只多 2–4 条。

- **A【推荐】全部采用**，排列顺序把同一人物/地点的条目放在一起（建议插在 `robin` 之后：リーゼ、エリオ、火コウモリ竜、ガレス；`riku_returned` 之后：避難所、襟巻き；末尾：古戦場、工房、ゼボク、イアン）。只有收集型玩家才会看到 20 条以上，这本身就是奖励。
- B 精简：不加 `workshop_hearth`、`refuge_hearth`、`sarah_scarf`（这三条只是"交了道具"的小支线），最多约 19–20 条。
- 想要"最多显示 N 条"需要引擎支持优先级/截断，见"做不了的"。

---

## S4 没有后续的选择

### `scale_stolen` → 新线索来源
- 现状：`inn_night_ambush` 战败时 `inventory_remove` 白い竜鱗 ×99，置 `scale_stolen`，回到 `inn`（结果文「部屋は荒らされ、白い鱗だけが消えていた」）。触发袭击的条件是持有白い竜鱗或白竜の日誌（`inn.rest_at_inn` 的 branch），日誌不会被拿走（`item_flags.draco_journal` 是 persistent）。
- 风险：只靠鳞片的玩家被偷之后，告发条件和 `go_general_mansion` 都可能一起失效。
- 新增行动（地点 `inn`；第 5 章开放，见 `chapter_locks`）：
  - id：`inspect_ransacked_room`
  - text：荒らされた部屋を調べる
  - risk：判定不要
  - `visible_after: scale_stolen`，`once: inspected_ransacked_room`，`npc_id: ian`（`rest_at_inn` 本身带 `npc_id: ian`，イアン不在时不可能触发袭击，所以这里イアン一定在）
  - effects：`set_flag: noticed_general_frost`
  - result_text：
    荒らされた部屋を、イアンと二人で見て回った。窓は外から凍らされ、内側へ砕けている。床に散ったガラスの縁には、真夏だというのに白い霜がこびりついていた。窓の下の足跡は、貴族街の坂の方へ続いている。「……ただの物盗りじゃないな。こんな真似ができる奴は、そうはいない」
  - result_variants[0]（`{"any":[{"flag":"accepted_ian_request"},{"flag":"read_ian_grief_done"}]}`）：
    荒らされた部屋を、イアンと二人で見て回った。窓は外から凍らされ、内側へ砕けている。床に散ったガラスの縁には、真夏だというのに白い霜がこびりついていた。窓の下の足跡は、貴族街の坂の方へ続いている。イアンは霜を指でなぞり、顔をしかめた。「この霜……太刀を砕いたのと同じだ。鱗を持っていったのは、俺の太刀を駄目にした奴と同じ手だ」
- 给哪个 flag：两案
  - **A【推荐】`noticed_general_frost`**：同时是告发计数之一，也是 `go_general_mansion` 的入口之一。被偷的玩家能借此进屋敷拿日誌和护符，鳞片的损失有路可补。"霜在真夏不化"和 `mansion_garden.frozen_fountain`「真夏の夜だというのに」是同一个意象。
  - B `frost_trace_seen`：有先例（イアン的 `read_ian_grief` 成功置的就是它），但不开屋敷。
- 与真结局告发条件不冲突：只给 1 个计数 flag，告发仍要凑满 2 个或拿到日誌；不新增 flag 名，不改 `report_with_evidence`。玩家已有 `noticed_general_frost` 时没有额外收益，只是剧情。
- 口吻参考：イアン `read_ian_grief`「……あの太刀は、俺の最後の仕事だった。砕いたのは氷の精霊じゃない。誰かが、芯に霜を仕込んでいたんだ」。

### `robin_refused` → 讨伐后闲聊的变化
- 现状：`inn.ask_robin.invite_robin` 失败置 `robin_refused`（once，不能再邀）。
- 修改 `inn.postgame_chat_robin` 的 `result_variants`：在现有 `ignis_purified` 变体**之前**插入两条（只加文本变体，不改效果）：
  1. `{"all":[{"flag":"robin_refused"},{"flag":"ignis_purified"}]}`：ロビンは目を丸くして、やがて肩をすくめた。「殺さずに手懐けてきた、ねえ。……あの時あんたの誘いを断ったの、ちょっと惜しいことしたかもね」
  2. `{"flag":"robin_refused"}`：ロビンは窓の外に目をやったまま、ふっと笑った。「本当に赤竜を仕留めてくるとはね。……あの時、ついて行けばよかったかな。ま、今さらだけど」
- 口吻参考：`postgame_chat_robin` 现有两条（"あんた""～ね""～さ"）。

### `xanxus_denied_core` → 后日谈
- 现状：`ignis_purified.entry_effects` 在"答应交出心臓、火种未除、ザンザス未死"时置它，并显示「遠くで、ザンザスの怒りに満ちた咆哮が聞こえた」；之后没人读。此时火种还在胸中（任务 `fire_seed_curse` 既没完成也没失败）。
- 新增后日谈 `xanxus_denied`：requirements `{"all":[{"flag":"xanxus_denied_core"},{"not_flag":"fire_seed_removed"}]}`，`npc_ids_required: ["xanxus"]`，endings 同 S3。
  - 文本：紅竜の心臓を手に入れ損ねたザンザスの行方は知れない。あなたの胸の火種は、今も時おり思い出したように熱を帯びる。
- 与 `fire_seed_removed`、`xanxus_core`、`defeated_xanxus` 三条互斥，不增加最大条数。
- 另一案（不推荐）：在 `magic_shop` 加"ワーロックに火種を見せる"来除火种，但那会新增机制效果（完成任务），超出本项范围。

### 其余写入后无人读取的 flag（只列清单，不处理）
用脚本在剧本 JSON 内统计"被 set_flag/flags_set 写入、但除写入处外没有出现"的 flag（未逐一核查 `host/` 代码里是否读取；`scripts/scenario/` 里只找到写入迁移）：
`assassins_defeated`、`avoided_village_monsters`、`blue_mage_discouraged_player`、`blue_mage_silent`、`burned_at_village_approach`、`caught_goblin_stealing`、`curse_price_waived`、`elder_mourning`、`entered_festival_town`、`entered_inn_night_ambush`、`entered_king_private_room`、`entered_mansion_corridor`、`entered_mansion_garden`、`entered_mansion_study`、`fire_bat_dragon_dislikes_player`、`found_hobgoblin_savings`、`general_advice_failed`、`goblin_password_clue`、`got_general_advice`、`heard_dragon_weakness`、`heard_ian_advice`、`heard_ice_weapon_legend`、`ian_legend_refused`、`lost_to_xanxus`、`robbed_by_lost_goblin`、`stole_shrinking_gun`、`warlock_defeated_xanxus`、`warlock_disappeared_at_village`、`warlock_rescue_triggered`、`xanxus_core_scene_seen`、`xanxus_nest_seen`（另有 `robin_refused`、`scale_stolen`、`xanxus_denied_core` 已在上面处理）。

---

## S5 ドラコ（将軍）的前期铺垫

原则：只让玩家觉得"这个人哪里不对"，不出现"白竜""ヴァイス"等字眼。

### 王城 `castle`（第 1 章）

1. 新增行动 `ask_general_valley`
   - text：将軍に竜の谷のことを尋ねる
   - risk：判定不要；`once: asked_general_valley`；`npc_id: general`
   - visible_requirements：`{"all":[{"not_flag":"defeated_ignis"},{"not_flag":"ignis_purified"}]}`（照抄同地点 `ask_general_advice`）
   - effects：无
   - result_text：ドラコは穏やかな笑みを崩さずに答えた。「紅竜は十年前、王国の兵を一人残らず焼いた獣だ。情けをかける必要はない。……凍てつかせ、確実に止めを刺すことだ」
   - result_variants[0]（`{"flag":"heard_human_caused_dragon_return"}`，即先问过国王"十年前"）：ドラコは穏やかな笑みを崩さずに答えた。「紅竜は十年前、王国の兵を一人残らず焼いた獣だ。……あの遠征か。陛下がご自身でお決めになったことだ。誰の進言でもない」将軍はそれだけ言うと、静かに目を逸らした。
   - 为什么：变体让 ドラコ 的话和国王 `ask_king_ten_years`「強く勧めた者がいたのだ」直接矛盾，细心的玩家会起疑，但不给 flag、不揭底。
   - 核对："兵一人も帰らず"依据 `oaksdawn_hq.ask_guardian_refusal`「あの時に谷へ向かった兵は、一人も帰ってこなかった」；"冰"的建议依据 `scenario-v2.md` §1（他故意建议用冰）与 `castle.ask_king_info` 的冷气弱点。口吻参考 hybrid `ask_general_success`「見事だ。お前なら邪竜の猛攻にも耐えうるかもしれん」、`postgame_chat_general`。
2. 新增观察对象 `royal_guards`（近衛兵）
   - name：近衛兵；description：玉座の左右に並ぶ近衛兵たち。
   - observe_reveals：`roll {"dice_type":"1d20+wis","dc":10,"skill":"洞察"}`，`once: observed_royal_guards`，无 flag
   - success_text：近衛兵たちは、国王よりも先に将軍の顔色をうかがっている。将軍が小さく頷くまで、誰一人として動かなかった。
   - failure_text：近衛兵たちは直立したまま、身じろぎもしない。
   - 为什么：显示ドラコ对王城的掌控，也给终战"近衛兵听国王号令"（`encounter_modifiers.king`）做对照。

### 凱旋の城下町 `festival_town`（第 5 章）

3. 新增行动 `ask_festival_guard`
   - text：行き交う近衛兵に声をかける
   - risk：判定不要；`once: asked_festival_guard`；无 npc_id（近衛兵不是 NPC 实体，地点描述里已有「王国の近衛兵たちが慌ただしく行き来していた」）
   - effects：无
   - result_text：近衛兵は足を止めずに答えた。「将軍閣下のご命令で、今夜は宿屋の周りを固めることになっておりまして。……英雄殿の護衛、だそうです」
   - result_variants[0]（`{"flag":"assassins_attacked"}`）：近衛兵は声をひそめた。「昨夜、宿屋で騒ぎがあったそうですね。……おかしいな。将軍閣下のご命令で、あの辺りの見回りは外されていたはずなんですが」
   - 为什么：给 `inn_night_ambush` 埋伏笔；袭击之后的变体让"将軍撤了巡逻"成为可疑点，但仍不置 flag。
   - 核对：`assassins_attacked` 在 `inn.rest_at_inn` 触发袭击时写入。

（凯旋后再加观察对象的提案放在 S6 的 `royal_gate`。`festival_town` 已有 `parade_banners` 给 `noticed_general_frost`，不再重复给同一 flag。）

---

## S6 薄弱地点和单来源线索

观察对象格式照抄现有（`id`、`name`、`description`、`traits: []`、`observe_reveals{roll, success_text, failure_text, success_effects, failure_effects, once}`）。

### 5 个地点

`cave_waterway`（地底の水路）
- `oak_sun_crest` 騎士団の紋章：「壁に刻まれた、樫の葉と昇る太陽の紋章。」 roll 1d20+int 調査 DC10，once `observed_oak_sun_crest`。
  - success：紋章の下に、削れかけた文字が残っていた。「この水、暁の砦を守る」。水路は、どこかの城塞へ通じているらしい。
  - failure：苔に覆われて、紋章の細部までは読み取れなかった。
  - 效果：无（两案：**A【推荐】无 flag**；B 置 `heard_treaty_lore`——守护团以盟约为由拒绝出兵，但刻字本身没提盟约，说服力弱）。
  - 核对：紋章「樫の葉と昇る太陽」出自本地点 description；本营的旗「昇る太陽を掲げた本営の旗」。
- `drifted_pack` 流れ着いた荷袋：roll 1d20+wis 知覚 DC8，once `observed_drifted_pack`。
  - success：岩に引っかかった荷袋の中に、濡れずに残った薬草が一束あった。 → `add_item {"id":"herb","name":"薬草","quantity":1}`
  - failure：水音が反響して、何も見つけられなかった。

`valley_lava_bridge`（溶岩の吊り橋，已有 `bridge_ropes`）
- `charred_shields` 焦げた盾：「橋のたもとに積み重なった、焼け焦げた盾。」 roll 1d20+int 調査 DC12，once `observed_charred_shields`。
  - success：盾の表には、煤の下に王国軍の紋章が残っていた。どれも同じ頃に焼かれたものらしい。……十年前、この谷へ送られた兵たちのものだろうか。
  - failure：盾は炭のように脆く、触れたそばから崩れていった。
  - 效果两案：**A【推荐】`heard_human_caused_dragon_return`**（"是人先进了谷"的实物证据；该 flag 现有来源是魔法店传闻与国王 `ask_king_ten_years`，都在第 1 章）；B 无 flag。
  - 核对：`oaksdawn_hq.ask_guardian_refusal`「十年前、将軍ドラコは竜の谷への出兵を命じた……一人も帰ってこなかった」。

`valley_nest_gate`（竜の巣の前）
- `nest_frost_streak` 岩肌の霜：「巣穴の入口の岩肌。」 roll 1d20+wis 知覚 DC12，once `observed_nest_frost_streak`。
  - success：灼熱の風が吹きつける岩肌に、一筋だけ白い霜がこびりついていた。霜は、巣の奥へ向かって続いている。
  - failure：熱気で目が霞み、よく見えなかった。
  - 效果：`set_flag: frost_trace_seen`（与 `village_frozen_clue.inspect_frost_core` 同一意象："不自然的结冰"）。
  - 可达性：`valley_nest_gate.entry_effects` 只在首次进入分流，之后回到本地点（`xanxus_at_nest.obey_xanxus_core`、`warlock_at_nest.continue_after_warlock` 都回到 `valley_nest_gate`），观察随时可做。

`oaksdawn_square`（城塞の大通り）
- `watch_log_board` 見張り番の掲示板：「兵舎の前に掲げられた、見張り番の記録板。」 roll 1d20+wis 知覚 DC10，once `observed_watch_log_board`。
  - success：板には、峠が崩れた夜の記録が残っていた。「夜半、白く大きな影、谷の方角へ飛び去る。直後に峠崩落。要確認」
  - failure：細かい字がびっしりと並び、読む気が失せた。
  - 效果：`set_flag: heard_pass_rumor`（第二来源，见下）。
- 只加 1 个也满足"1–2 个"；不再加纯装饰对象。

`royal_gate`（凱旋の城門）
- `triumph_petals` 舞い散る花びら：「凱旋を祝って撒かれる花びら。」 roll `{"dice_type":"none","dc":0}`（照抄 `village.gald_cart`），once `observed_triumph_petals`，无 flag。
  - success：舞い落ちる花びらに、季節外れの雪片がひとひら混じっていた。手のひらに受けると、すぐに溶けて消えた。
- `waving_general` 人混みの向こうの将軍：「歓声の向こうで手を振る将軍ドラコ。」 roll 1d20+wis 洞察 DC12，once `observed_waving_general`，无 flag。
  - success：将軍は笑顔で手を振っている。だがその目は歓声ではなく、あなたの荷物を追っていた。
  - failure：将軍は穏やかに手を振っている。
  - 为什么：暗示刺客为什么来抢证据；本地点不设 npc_id（ドラコ不在 `royal_gate.npc_ids` 里）。

### 3 条线索的第二来源

| 线索 | 现有来源 | 新增来源（类型） | 位置理由 |
|---|---|---|---|
| `heard_gald_rumor` | `castle_town.ask_gald_rumor`（对话，需 `saved_gald`） | `castle_town` 新观察对象 `mansion_hill`（观察） | 同一城下町；补给丢下ガルド的玩家 |
| `read_miner_diary` | `gorge_miner_camp.search_miner_camp`（探索，once 即该 flag） | `village` 新行动 `ask_refugee_miner`（对话） | 地图上 `gorge_worm_lair.gorge_to_village` 直通避难所，逃下山的矿工落脚在这里说得通 |
| `heard_pass_rumor` | `oaksdawn_inn.ask_oaksdawn_rumor`（对话，once 即该 flag） | `oaksdawn_square.watch_log_board`（观察，见上） | 守护团就在看守东峠 |

`mansion_hill`（`castle_town` 新观察对象）
- name：屋敷町へ続く坂；description：大通りの奥、貴族の屋敷が並ぶ坂道。
- roll 1d20+wis 知覚 DC12，once `observed_mansion_hill`
- success：坂の上の将軍の屋敷から、夏の夕暮れだというのに白い霧が流れ下ってくる。坂の途中の物売りが、気味悪そうに首をすくめた。「あのお屋敷、夜な夜なああなんですよ」
- failure：坂の上の屋敷は、夕日に照らされて静まり返っている。
- 效果：`set_flag: heard_gald_rumor`
- 注：flag 名带 gald，但引擎只看 flag，内容（"将軍様の屋敷に、夜な夜な白い霧が出る"）一致。`ask_gald_rumor` 没有 once/hidden_after，不会被这个来源挡掉。

`ask_refugee_miner`（`village` 新行动）
- text：煤けた鉱夫に話しかける；risk：判定不要
- `once: asked_refugee_miner`，`hidden_after: read_miner_diary`
- effects：`set_flag: read_miner_diary`
- result_text：避難所の隅で、煤だらけの男が膝を抱えていた。峡谷の鉱夫だという。「……あの夜、峠の上を白いものが飛んでいったんだ。その直後に山が崩れた。あれは竜だ。白い竜だった。道具も何もかも置いて、この村まで逃げてきたよ」
- 核对：台词与日记原文「昨夜、峠の上を白いものが飛んでいった。その直後に山が崩れた。あれは竜だ。白い竜だ」对应；"逃げ出した鉱夫たち"出自 `gorge_miner_camp` description。矿工是否逃到村子，剧本里**未查到**，属于新细节（不与现有文本矛盾）。
- **副作用（需要设计确认）**：`search_miner_camp` 带 `hidden_after: read_miner_diary`，先听矿工的玩家到野营地时"鉱夫の荷物を調べる"会消失，少拿 携帯食 ×2，`hazard_054_08` 的优势条件照常（它读的就是 `read_miner_diary`）。同理 `watch_log_board` 先看会让 `ask_oaksdawn_rumor` 消失（那个行动没有道具，只损失一句台词）。不改现有行动就无法避免；见 Q5。

---

## S7 小修

- `status_defs` 中 `mana_veil`（凝縮の構え）：加 `"icon": "凝"`。核对：现有图标字里没有「凝」（火毒弱麻気聖目神聖魔福聖魔窒霞）。
- `items` 中 `grey_dragon_scale`（灰竜の鱗）：description 改为「竜騎士の飛竜から剥がれ落ちた、くすんだ灰色の鱗。鉄のように硬い。」 唯一来源是ガレス战胜利（`dragon_valley_return` 与 `npc_combat.dragon_encounter` 的 `victory_effects`），飞竜在文本里一贯写作「灰色の飛竜」。长度参照同类 loot `drake_scale`「熱を帯びた赤黒い鱗。鍛冶屋が高く買う。」
- `inn` 的空条件分支文本：`ask_ian` 本身和三个子行动都**没有**条件分支文本（结果文在 hybrid 的 prepared_turns 里）。`inn` 里唯一的空文本是 `rest_at_inn.result_variants[0].text = ""`（该行动 `npc_id: ian`，规格里写的 `ask_ian` 应指它）。条件是"第 5 章、持证据、未揭发、未遇袭"，即触发 `inn_night_ambush` 的同一条件。这里留空是**有意的**：如果不留空，会显示默认文「一晩ぐっすりと眠った……疲れがすっかり抜けている」，与随即发生的深夜袭击矛盾；袭击的叙述由 `inn_night_ambush` 的 `entry_text`（`narrate_entry`）接上。**建议不改。** 如果想补一句过渡，可用：「温かいスープをすすり、寝台に横になった。……眠りは、長くは続かなかった。」（不推荐，会和袭击开场重复）

---

## 做不了的（需要引擎功能）

1. **后日谈的条数上限/优先级**：`_epilogue_lines` 只按顺序全部列出，没有优先级和截断。只能用条件互斥控制。
2. **王の私室一次说出全部缺少的助力**：`result_variants` 只取第一条命中的文本，没有"拼接多条"的写法；`entry_events` 会排在 `entry_text` 之前，而且只说一次。所以 S2 采用"可反复问、一次一条"。
3. **"聖水少于 2 个"这类数量否定条件**：`lacks_item` 只判断完全没有，S1 聖水行动只能用"默认文 = MP 版、变体 = 聖水版"的顺序来区分。
4. **同伴暂时离队、过几章自动归队**：没有计时机制；只能用 S1 方案 B 的"到某地手动合流"。
5. **S6 的第二来源不挡原来源**：原来源的 `hidden_after` 就是线索 flag 本身，不改现有行动就无法区分"自己读过日记"和"听矿工说过"。

## 需要设计负责人定的问题

- **Q1（S1）同伴离队是永久还是可在避难所合流？** A 永久【推荐】/ B 避难所合流。
- **Q2（S1）聖水活路的用量？** A ×2【推荐】/ B ×1（与 `cleanse_fire_seed` 一致，但坏结局几乎形同虚设）。ガルド活路的代价：A -30G【推荐】/ B 关店（违反不改已有行动）。
- **Q3（S2）国王提示屋敷时，是否顺带置 `noticed_general_frost`？** A 不置，纯台词【推荐】；B 置，作为没有屋敷入口的玩家的兜底（但等于给了一个告发计数 flag，且条件要改成"没有入口时"）。
- **Q4（S3）后日谈全收、还是去掉 3 条小支线？** A 全收（最多约 22–23 条）【推荐】/ B 去掉工房、避難所、襟巻き（约 19–20 条）。
- **Q5（S6）第二来源会让原来源的行动隐藏**（矿工 → 野营地少 携帯食 ×2）。A 接受【推荐，影响小】/ B 矿工改成只说台词、不置 flag（那就不算第二来源，不满足规格）。
- **Q6（S6）`valley_lava_bridge.charred_shields` 是否给 `heard_human_caused_dragon_return`？** A 给【推荐】/ B 纯描写。`cave_waterway.oak_sun_crest` 是否给 `heard_treaty_lore`？A 不给【推荐】/ B 给。
- **Q7（S4）`scale_stolen` 的新来源给哪个 flag？** A `noticed_general_frost`【推荐，可重开屋敷】/ B `frost_trace_seen`。
