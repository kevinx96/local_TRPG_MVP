# 059b P3 策略修正与重测

日期：2026-12-14。工程负责人（Claude Opus 子代理）。依据：`docs/specs/059b-p3-policy.md`、`eval/reports/059-balance-diagnosis.md`（Q1）。
全部离线，没有调用模型。代码提交 `19c5267`，返工第 1 轮见文末「返工第 1 轮」与对应提交。

> 返工第 1 轮（2026-12-14）后的口径："准备充分"的策略**只在显式指定时启用**（`branches["prepared"] is True`，且 normal、原型 P3）。冻结的测量管线（`measurement_v3`、`normal_052`、`coverage_052c`、`gate_052` 的输入）从不给这个开关，其中的 P3 仍是旧策略，仍然是硬门槛的输入。下文的"改动前 / 改动后"一律读作"冻结的 P3 / 准备充分的 P3（显式启用）"。

## 1. 改了什么规则

只改 `scripts/balance/route_v2.py`。开关 `MeasurementRun.prepared` = normal 难度 **且** 原型 id 为 `P3` **且** `branches["prepared"] is True`（返工第 1 轮；最初版本对所有 P3 和两个 P2 覆盖变体自动生效，已撤销，`PREPARED_VARIANTS` 已删除）。下面四条只在 `prepared` 为真时生效，原有代码路径一行没改。

| 规则 | 写法 |
|---|---|
| 换装不变差 | `equip_acquired` 对新见到的非武器装备先调 `not_worse`：与同槽位已装备品比较 `item_combat_spec`，① 新装备 `defense` 更低 → 不换；② 旧装备有、新装备没有的特殊效果键（`damage_taken_multipliers`、`grants_skills`、`basic_attack_followup`、`conditional_defense`）→ 不换。`kind/name/defense/requires_equipped/description` 不算特殊效果。武器不比较（沿用原规则）。被拒的装备记入 `seen_equipment`，之后不再自动换上。 |
| 低血先休息 | 阈值沿用现有的 70% 最大 HP。`paid_rest`：在 `village`（避难所 5G）或 `inn`（10G）且 HP<70%、金币够付时休息。插入点：去冰封村之前路过 `village`；ロビン那段进 `inn` 时；城下町 `go_inn` 时。剧情战败后：Xanxus 幻影战（`scripted_loss`，HP=1）回到 `village_frozen_clue` 后，若 HP<70% 且付得起 5G，先 `visit_village → rest_at_refuge → return_frozen_clue`，再调查冰封村；回城报告前若 HP<70% 且付得起 10G，绕道旅店休息。 |
| 购物留钱 | `buy` 在购买后金币会低于 `REST_RESERVE_GOLD`（= 现有休息点的最高价 10G）时不买。只影响 P3 的购买，借火コウモリ竜等非购买行动不受影响。 |
| 同伴 | 到旅店时（`MeasurementRun.invite_robin`，`run_mainline` 调用），如果当前同伴有 `heal_player` 回合效果（火コウモリ竜、パラディン・リーゼ、青いローブの魔法使い），不执行 `invite_robin`。没有同伴或同伴无回复时照旧邀请。 |

**局限（接受不改）**：低血休息只插在上面 4 个固定位置，不是每场战斗前都检查；`not_worse` 只比较特殊效果的**键名**，不比较数值（例如两件都有 `damage_taken_multipliers` 但属性不同时，照样会换）。

## 2. 范围证明（最初版本；返工后的证明见文末）

- 方法：`.tmp-test/059b/scope.py`（不入库）对 P0b、P1、P2 × 勇者/僧侶/魔法使い/盗賊，每格 i=0..99，种子 `trial_seed(20261020, "route_v2", 职业, i)`，normal、current spring、052 被动表、052c3 分支，对 `route_v2.trial` 返回的**完整记录**（`json.dumps(sort_keys=True)`）取 SHA-256。改动前（HEAD `19a8669`）与改动后各跑一次，逐局比较。
- 结果：12 格 × 100 局 = 1200 局，SHA-256 **全部一致**（已核实）。通关数与 059 一致：P2 65/67/48/42，P1 1/6/0/1，P0b 0/0/0/0。
- 现有测试：`tests.test_measurement_v3`、`test_measurement_v2`、`test_measurement_v2b`、`test_normal_tuning_052`、`test_economy_skills_052c`、`test_route_cave_retreat_052` 原样通过。其中 4 个用 P3 的测试（米娜护送、再借火コウモリ竜、F6 战败回城、熔岩房战败）没有钉住被改的行为，不受影响。没有改任何现有测试。
- 新测试 `tests/test_p3_policy_059b.py`（9 项）：P3 不换下防御更高的铠甲、不换下 紅玉の護符；P3 在剧情战败后付得起时休息、付不起时不休息；购物后剩余 ≥10G；ロビン规则的回复型判定；P1/P2 在同样情形下仍按旧规则换装、不绕道休息、按原样购物；`prepared` 只对 P3 和两个变体为真。

## 3. 冻结的 P3 对 准备充分的 P3（显式启用）

设置同 052c3：normal、current spring、052 被动表、分支 `fire_seed=accept / merchant=pay / escort_order=borrow_before_escort`，种子 `trial_seed(20261020, "route_v2", 职业, i)`，i=0..499。
改动前的通关率取自 052c3（`eval/reports/052-normal-tuning.md` 的 P3 N=500 行，059 已用当前 HEAD 在前 100 个种子上复现）。改动前的死亡点和到达 Ignis 的比例只有 059 的 n=100 数据（`.tmp-test/059/data/P3-*.json`），表中标 n=100。改动后全部是本次 n=500。

| 职业 | 通关 改动前（052c3, n=500） | 通关 改动后（n=500，Wilson 95%） | 到达 Ignis 前→后 | Ignis 胜率（到达者）后 | P2 参照（052c3） |
|---|---|---|---|---|---|
| 勇者 | 15.6% | **81.2%** [77.5, 84.4] | 72% → 84.8% | 99.5% | 64.4% |
| 僧侶 | 16.6% | **60.2%** [55.8, 64.4] | 26% → 63.6% | 95.3% | 69.2% |
| 魔法使い | 22.6% | **40.4%** [36.2, 44.8] | 34% → 48.2% | 88.0% | 51.2% |
| 盗賊 | 1.4% | **6.0%** [4.2, 8.4] | 14% → 18.6% | 37.6% | 43.6% |

（已核实）改动后 P3 的付费休息几乎每局都发生（勇者 493/500 局至少休息一次）；`invite_robin` 执行局数：勇者 187、僧侶 146、魔法使い 232、盗賊 228，其余局因为已有回复型同伴而跳过。

### 主要死亡点（改动后，n=500，占全部局数）

| 职业 | 第 1 | 第 2 | 第 3 |
|---|---|---|---|
| 勇者 | 冰封巨狼 `frost_wolf_battle` 13.8% | Draco 终战 `draco_battle` 3.2% | Ignis / 第二要塞 / 史莱姆王 各 0.4% |
| 僧侶 | 史莱姆王 `slime_king_battle` 22.4% | 冰封巨狼 8.2% | 墓地礼拜堂 `grave_chapel` 3.6% |
| 魔法使い | 冰封巨狼 35.4% | 史莱姆王 6.4% | 哥布林要塞四层 `goblin_fort_fourth` 6.0%（Ignis 5.8% 紧随） |
| 盗賊 | 冰封巨狼 29.8% | 史莱姆王 25.4% | 墓地礼拜堂 15.2%（Ignis 11.6% 紧随） |

改动前（059，n=100）：勇者 Ignis 53%、巨狼 19%、冰精灵 7%；僧侶 巨狼 27%、史莱姆王 24%、冰精灵 15%；魔法使い 巨狼 49%、要塞四层 6%、史莱姆王 6%；盗賊 史莱姆王 29%、巨狼 27%、墓地礼拜堂 16%。

## 4. 离 80% 还差多少、差在哪

- **勇者：已达标**（81.2%，CI 下限 77.5%）。剩下的主要是巨狼 13.8%（已核实：入场 HP 中位数 100%，n=100 诊断中败局入场 HP 中位数 82%、平均 8 回合）。
- **僧侶：差约 20 个百分点**。最大的一项是史莱姆王 22.4%，跟改动前（24%）几乎一样。059 Q2 已查明这一项来自在精灵之泉休息后触发的史莱姆伏击连战；这是 P2/P3 共用的 `spring_rest` 规则，不在本次 P3 四条之内（已核实机制，P3 上的占比未单独拆分）。
- **魔法使い：差约 40 个百分点**，主要是巨狼 35.4%。诊断（`.tmp-test/059b/wolf.py`，n=100，已核实）：P3 魔法使い打巨狼时入场 HP 100%、MP 均值 33、Lv7，却只赢 62%；P2 魔法使い打同一只巨狼赢 95%（059 数据，Lv6）。差别是 P3 的魔法使い全程只用 `dark_orb`，从不放 `fireball`：052c3 给 P3 定的分支 `merchant=pay` 让魔法使い执行 `pay_curse_price_mage`，效果是 `clear_skills`（清空全部已学法术），只剩 呪われた水晶球 给的 暗黒球 / 亡霊召喚。
- **盗賊：差约 74 个百分点**。同样的分支让盗賊执行 `pay_curse_price_thief`，效果是 `attribute_set dex=1`；僧侶是 `end=1`。盗賊在巨狼战的入场 HP 中位数 92%、败局中位数只撑 2 回合（已核实，n=100）。再叠加 059 Q3 的盗賊本身弱点（低输出、中毒）。
- 换句话说，修完四条策略后，P3 剩下的差距主要来自**分支选择**（魔法使い、盗賊、僧侶在 `merchant=pay` 下付出的代价）和**P2/P3 共用的泉水休息规则**（僧侶、盗賊的史莱姆王），不在本规格的四条之内。魔法使い的部分已由下面的反事实核实；盗賊、僧侶各项的具体占比是推测，没有单独拆分。

### 反事实：商人分支改成 betray（n=100，同种子 i=0..99，新策略下，已核实）

| 职业 | pay：通关 / 到达 Ignis / 巨狼死亡 | betray：通关 / 到达 Ignis / 巨狼死亡 | betray 新增死亡 |
|---|---|---|---|
| 魔法使い | 44 / 52 / 32 | 27 / 38 / 9 | 商人战 38 |
| 盗賊 | 8 / 21 / 23 | 0 / 0 / — | 商人战 46 |

保住法术后，魔法使い的巨狼死亡从 32 降到 9，说明 `clear_skills` 确实是巨狼死亡的主因；但 betray 要打商人战，魔法使い死 38%、盗賊死 46%，整体反而更差。两个分支对这两个职业都不好；第三种做法是不接商人支线（P2 就不接），本次没有测。

## 5. 建议（不动手）

1. 052c3 给 P3 的 `merchant=pay` 是四职业统一选的。对魔法使い、盗賊，pay 和 betray 都明显吃亏（上面的反事实）。建议设计负责人决定：P3 是否把"不接商人支线"作为这两个职业的选项（这会改 P3 的支线列表，属于原型定义），或者认为这是内容问题（商人代价/商人战对这两个职业过重）。定了之后再重测。
2. 僧侶、盗賊的史莱姆王死亡来自 P2/P3 共用的泉水休息规则；是否给 P3 单独的"泉水休息前先评估伏击"规则，需要另开规格（会触及共用规则，本次刻意没改）。
3. 本次的四条规则可以作为 P3 的定义写进原型说明（`scripts/balance/archetypes.py` 目前只有字段，没有这四条的文字说明）。

## 复现

- 范围证明：`.tmp-test/059b/scope.py OUT 原型/职业 ...`（改动前后各跑一遍，比较 JSON）。
- P3 重测：`.tmp-test/059b/measure.py OUT 职业 起点 数量`，每格拆成 2 段 × 250 局，单段 8–14 分钟，同时最多 2 个进程。
- 汇总：`.tmp-test/059b/summ.py`。以上脚本在 gitignore 的 `.tmp-test/` 下，不入库。

## 追补：不接商人支线的对照

日期：2026-12-14。只加了一个对照条件，`route_v2.py` 和测试都没改；对照用 `.tmp-test/059b/measure.py` 加环境变量 `NOMERCHANT=1`，在运行时把 `merchant` 从 P3 的 `sidequests` 里去掉（原型 id 仍是 P3，059b 的四条规则照常生效）。

### 一、事实（照剧本数据和代码，已核实）

**1. 行动 id 和分支取值**

- 剧本：`castle_town → go_alley`（`alley`）→ `wait_for_night_in_alley`（`alley_night`）→ `hear_curse_offer_<职业>` → `accept_curse_offer_<职业>` → 二选一：`pay_curse_price_<职业>`（去 `alley_after`）或 `betray_cursed_merchant`（进 `merchant_battle`，打 ゼボク；胜利去 `alley_after`，失败 game over）。同一地点还有 `leave_night_alley`（没有条件，随时可见）、`buy_white_scale`（60G）、`see_through_merchant`。
- 模拟器（`route_v2.forest_and_beyond`）：只有 P3 的 `sidequests` 含 `merchant`。进入后固定执行 hear → accept，然后 `branches["merchant"] == "pay"` 时付代价，**其他任何值（包括没给）都走 betray**。没有"拒绝"或"听完就走"的取值；"不去"只能靠支线列表里没有 `merchant`。
- P0b、P1、P2 的 `sidequests` 里没有 `merchant`，根本不去，`merchant` 参数对它们无效。
- P3：`measurement_v3 --tuning-052` 每次运行时按职业自动选分支（`normal_052.escort_proposals`：8 种组合里取 Ignis 胜率最高者），不是写死的。052 报告里最后一次列出的选择在 052c 节（`eval/reports/052-normal-tuning.md` 的"P3分支自动评选前后"JSON，`after`），原文：勇者 `"merchant": "pay"`，僧侶 `"merchant": "pay"`，魔法使い `"merchant": "betray"`，盗賊 `"merchant": "pay"`（四个都是 `fire_seed: accept`、`escort_order: borrow_before_escort`）。052c2、052c3 两节没有再列分支选择。
- **更正**：059 和 059b 对四个职业统一用了 `pay`，魔法使い和上面这份记录不一致。核对（n=100，i=0..99，059b 之前的旧策略）：魔法使い 走 betray 通关 11/100（商人战死 57），走 pay 是 27/100；052c3 的 n=500 结果是 22.6%。这说明 052c3 实际给魔法使い用的很可能也是 pay（推测：区间不重叠只是强证据，052c3 没有记录实际用的分支）。

**2. 付代价之前玩家看得到什么**（日语原文）

- 进夜路地之前：`wait_for_night_in_alley`「夜まで待つ」，preview「ロビンから聞いた夜の路地を調べる」，风险「判定不要」。场面：「街灯の届かない場所に、黒いローブの小柄で毛むくじゃらな商人が立っている。」
- `hear_curse_offer_*`「怪しい商人の取引を聞く」，preview「自分に見合う呪具と代価を聞く」，「判定不要」。听完后的文本已经说明代价：
  - 勇者「勇者には呪われた聖剣を。斬撃は倍になりますが、剣は使い手の血も一滴ずつ啜る。代価はその鉄の剣です」
  - 僧侶「僧侶には呪われた聖杖を。二度の行動と強大な治癒を授けましょう。ただし人への治癒は害となる。代価は生命力です」
  - 魔法使い「魔法使いには呪われた水晶球を。暗黒球と亡霊召喚を授ける。代価は、これまで得た知識の全てです」
  - 盗賊「盗賊には呪われた短剣を。傷ごとに毒は深まる。代価はあなたの敏捷さです」
- `accept_curse_offer_*`「呪われた〇〇を受け取る」，preview「受け取った後に代価を求められる」，「判定不要」。结果：「呪具を受け取ると、商人は黒い袖から手を差し出した。「では、約束の代価を」」。**这一步已经把呪具装上了**（`equip_item`），之后才显示付代价按钮。
- `pay_curse_price_*`「おとなしく代価を払う」，「判定不要」，preview 写明了数值后果：勇者「鉄の剣を渡す」、僧侶「生命力を差し出し、耐久を1にする」、魔法使い「知識を差し出し、全技能を失う」、盗賊「敏捷を差し出し、敏捷を1にする」。另一个按钮 `betray_cursed_merchant`「反悔する」，preview「怪しい商人と戦う」，风险「危険（戦闘）」。
- 付了之后，四个职业的结果文本相同：「代価が渡されると、怪しい商人は満足そうに身を引き、夜の闇へ溶けていった。」

**3. 各职业失去什么、得到什么**

| 职业 | 失去 | 得到（呪具，`items[*].combat`） |
|---|---|---|
| 勇者 | 鉄の剣（`1d8+str/3`，命中 90）。它是 049 的伏笔剣，交出后就不能再走 鍛冶屋的 `accept_sword_fusion` 了 | 呪われた聖剣：`1d8+str/3`，`damage_multiplier 2`，命中 90，属性 cursed，每次攻击自伤 1 |
| 僧侶 | END 15 → 1（`attribute_set end:1`） | 呪われた聖杖：`1d4+str/4`，每回合多行动 1 次，治疗 ×2 且技能治疗 +10，`healing_harms_humans`（对人类的治疗变成伤害） |
| 魔法使い | 付代价时已学会的全部技能（`clear_skills`；初始的 ファイアボール、アイスアロー 也在内）。`progression.py` 记下清除时的等级，之后升级新学的技能照常获得 | 呪われた水晶球（饰品）：暗黒球 `2d6+int/2`（MP3）、亡霊召喚 `7d4`（MP8，`1d20+int` DC22，失败 `undead_conversion`） |
| 盗賊 | DEX 16 → 1（`attribute_set dex:1`）；盗賊的武器伤害都按 DEX 算（呪われた短剣也是 `1d6+dex/4`），DEX 对命中和闪避的影响没有单独核对 | 呪われた短剣：`1d6+dex/4`，命中 95，命中时叠加每回合 3 点的累积毒 |

勇者几乎不受影响：交出去的是武器而不是属性或技能，换来的呪われた聖剣基础伤害相同，再乘 2，代价只是每次攻击自伤 1。059b 的数字也一致：勇者付代价 81.2%，不接商人 80.4%（见下表）。

**4. 换来的东西别处能不能拿到**

- 四件呪具只能从这个商人处拿到。走 betray 打赢后：魔法使い 换成 暗黒の水晶球（同样的技能，不带代价，`curse_price_waived`），其他职业额外得到 暗黒の水晶球。
- 呪具在之后流程里的用处只有古戦場：`show_curse_to_skeletons`（不战通过骨原）、`curse_pass_grave_knight`（不战通过礼拜堂）、屍鬼 HP ×0.6，外加 ゼボク 的几句台词。这些都有不用呪具的走法（直接战斗）。**模拟器的 P3 路线先去古戦場、后去商人**（`forest_and_beyond` 里 `battlefield_trip` 在 `merchant` 之前），所以 P3 从来没用上这些效果。
- 夜路地的 `buy_white_scale`（白い竜鱗，60G）还有别的来源：打赢冰封巨狼（`frost_wolf_battle.victory_effects`）、Ignis 战后的 `examine_ignis_wound`、净化后的 `receive_ignis_scale`。模拟器路线也从不买它。
- 剧本里没有"全收集"或图鉴之类的检查（`dragon_rpg.json` 里搜 collection / achievement / 図鑑 都没有结果）。不接商人支线不会让后面任何地方走不通（已核实：做法是检查所有引用呪具和商人 flag 的条件，见上）。

### 二、对照测量（已核实）

P3、normal，059b 的四条规则，种子 `trial_seed(20261020, "route_v2", 职业, i)`，i=0..499，其余分支 `fire_seed=accept`、`escort_order=borrow_before_escort`。左栏是 059b 那一轮（`merchant=pay`），右栏去掉商人支线。每格拆成 2 段 × 250 局，同时最多 2 个进程。

| 职业 | 通关：付代价 | 通关：不接商人 | 到达 Ignis 付 → 不接 | 前三死亡点：付代价 | 前三死亡点：不接商人 |
|---|---|---|---|---|---|
| 勇者 | 81.2% [77.5, 84.4] | 80.4% [76.7, 83.6] | 84.8% → 83.2% | 巨狼 13.8 / Draco 3.2 / Ignis 等 0.4 | 巨狼 15.4 / Draco 2.6 / 第二要塞 0.4 |
| 僧侶 | **60.2%** [55.8, 64.4] | 49.8% [45.4, 54.2] | 63.6% → 52.6% | 史莱姆王 22.4 / 巨狼 8.2 / 墓地礼拜堂 3.6 | 史莱姆王 22.4 / 巨狼 19.2 / 墓地礼拜堂 3.6 |
| 魔法使い | 40.4% [36.2, 44.8] | **56.0%** [51.6, 60.3] | 48.2% → 65.4% | 巨狼 35.4 / 史莱姆王 6.4 / 要塞四层 6.0 | 巨狼 19.2 / Ignis 6.8 / 史莱姆王 6.4 |
| 盗賊 | 6.0% [4.2, 8.4] | **12.2%** [9.6, 15.4] | 18.6% → 27.4% | 巨狼 29.8 / 史莱姆王 25.4 / 墓地礼拜堂 15.2 | 史莱姆王 25.4 / 巨狼 20.8 / 墓地礼拜堂 15.2 |

（死亡点单位是全部 500 局的百分比。）不接商人时，商人之前的死亡点（史莱姆王、墓地礼拜堂、要塞四层）次数完全相同（只比了次数，没有逐局比），因为商人在路线上排在它们之后；变化全在商人之后（巨狼、Ignis）。

- 勇者：两种走法没有差别（差 0.8pp，区间重叠）。
- 僧侶：**付代价更好**（+10.4pp）。不接商人时巨狼死亡从 8.2% 升到 19.2%。推测原因是呪われた聖杖 的每回合多行动 1 次、治疗 ×2+10 抵得过 END=1，没有单独拆分。
- 魔法使い：不接更好（+15.6pp），巨狼死亡减半（35.4 → 19.2），与 059b 的诊断（`clear_skills` 后只剩 暗黒球）一致。
- 盗賊：不接更好（+6.2pp），但仍远低于 80%，主要差在商人之前的史莱姆王和墓地礼拜堂（059 Q3）。
- 不接商人不会让后面的流程少拿必需的东西（见第一部分第 4 条），所以"不接"本身就是一条完整的走法，不需要别的替代路线。

### 建议

1. **P3 按职业选**：勇者两种都行（选不接或付代价都可以，数字一样）；僧侶付代价；魔法使い、盗賊不接。照这个选法，P3 是 勇者约 81%、僧侶 60%、魔法使い 56%、盗賊 12%。这符合"了解游戏的玩家"：付代价之前，听取交易的文本和付代价按钮的 preview 都写明了代价，知道游戏的玩家能预判。
2. **代价本身**：文本把代价写得很清楚，"看清了还选错"是玩家自己的选择，不算信息不足的陷阱。但四个职业的净收益差别很大：勇者持平，僧侶净赚约 10pp，魔法使い 净亏约 16pp，盗賊 净亏约 6pp。如果设计意图是"每个职业都是有得有失的交易"，那么 魔法使い 的代价（清空全部法术）和 僧侶 的收益明显偏离，属于内容问题，需要设计负责人决定是否调整。如果意图是"有的职业该拒绝"，现状可以接受。
3. 另外记一笔：`accept_curse_offer_*` 一点下去就装上呪具，之后夜路地仍然显示 `leave_night_alley`（没有条件）。也就是说，玩家可以拿了呪具不付代价直接回城；ゼボク 只在古戦場留一句"代価のことは、忘れておらぬぞ"。模拟器没走这条路，引擎有没有拦住也没有核对（推测是一个漏洞，建议另开检查）。
4. 更正 059/059b：两份报告写的"052c3 最终采用 `accept / pay / borrow_before_escort`"对魔法使い不准确。052 报告最后列出的魔法使い选择是 betray，但 052c3 的数字更符合 pay（见第一部分第 1 条）。059b 的四职业数字都是在 pay 下测的，这一点不变。

## 返工第 1 轮（2026-12-14）

### 开关

- `MeasurementRun.prepared = difficulty == "normal" and archetype.id == "P3" and branches.get("prepared") is True`。`PREPARED_VARIANTS` 已删除；`ARCHETYPES` 没有新增原型；`route_v2.py` 里原有的 `archetype.id == "P3"` 分支逻辑原样保留。
- 冻结的管线（`measurement_v3`、`normal_052`、`coverage_052c`、`checkpoints`、`gate_052` 的输入）从不传 `prepared`，所以其中的 P3 和全部覆盖变体都保持旧行为。最初版本把 fire_seed / optional_areas 当作 P3 的变体，这是错的：两者是用 P2 原型造出来的（`coverage_052c.archetype()` 里 `base = ARCHETYPES["P2"]`）。
- 同伴规则提成 `MeasurementRun.invite_robin()`，`run_mainline` 调用它，行为不变。

### 范围证明（已核实）

- 比法：对 `route_v2.trial` 返回的完整记录（`json.dumps(sort_keys=True)`）取 SHA-256，逐局比较改动后的工作区和 `19a8669`。旧代码用 `git archive 19a8669 scripts eval/balance host/prompt/processed` 解到 `.tmp-test/059b/old/`，放在 `sys.path` 最前面运行；日志里打印了实际加载的 `route_v2` 路径以确认。脚本是 `.tmp-test/059b/scope2.py` 和 `compare_r1.py`，不入库。
- 范围：
  - normal：P0b、P1、P2、P3 × 四职业，每格 n=100。P3 用 052c3 分支 `accept/pay/borrow_before_escort`，不传开关。
  - 两个覆盖变体 fire_seed、optional_areas × 四职业，每格 n=30，分支与 `coverage_052c.supplement` 相同。
  - baby：P0b、P1、P2、P3 × 四职业，每格 n=30。
  - 种子 `trial_seed(20261020, "route_v2", 职业, i)`。
- 结果：2320 局 **全部一致**（P0b/P1/P2 normal 1200、P3 normal 400、变体 240、baby 480）。冻结 P3 的通关数（勇者/僧侶/魔法使い/盗賊）是 14/13/27/2，与 059 一致。

### 新入口

`python -m scripts.balance.p3_prepared --n 500 [--workers N] [--characters ...] [--modes pay betray none] [--output 路径]`

- 对四职业 × 商人三种做法跑准备充分的 P3。分支固定为 `fire_seed=accept`、`escort_order=borrow_before_escort`、`prepared=True`；"不接"是把 `merchant` 从 P3 的支线列表去掉。
- 种子和其余设置同上文。默认只打印 Markdown 表，`--output` 才写 JSON。离线，只读剧本和 `eval/balance/passive_defaults_052.json`。
- 复现核对：入口对 盗賊、魔法使い × 付 / 不接 × i=0..19 共 80 局，通关、死亡点、到达 Ignis、Ignis 胜负都与上文 n=500 的逐局记录一致（已核实）。

### 准备充分的 P3 × 商人三种做法（n=500，已核实）

付代价、不接两列是上文追补的同一批逐局数据（入口已核对能复现）；背叛一列是用新入口新跑的（`--modes betray --workers 2`，每个职业单独一次，每次 12–17 分钟）。

| 职业 | 商人 | n | 通关 [95%] | 到达 Ignis | 前三死亡点（占全部局） |
|---|---|---:|---|---:|---|
| 勇者 | 付代价 | 500 | 81.2% [77.5%, 84.4%] | 84.8% | frost_wolf_battle 13.8% / draco_battle 3.2% / dragon_valley_loc 0.4% |
| 勇者 | 背叛 | 500 | 12.0% [9.4%, 15.1%] | 15.0% | merchant_battle 77.8% / frost_wolf_battle 5.8% / draco_battle 3.0% |
| 勇者 | 不接 | 500 | 80.4% [76.7%, 83.6%] | 83.2% | frost_wolf_battle 15.4% / draco_battle 2.6% / goblin_fort_second_right 0.4% |
| 僧侶 | 付代价 | 500 | 60.2% [55.8%, 64.4%] | 63.6% | slime_king_battle 22.4% / frost_wolf_battle 8.2% / grave_chapel 3.6% |
| 僧侶 | 背叛 | 500 | 57.6% [53.2%, 61.9%] | 60.8% | slime_king_battle 22.4% / frost_wolf_battle 9.2% / grave_chapel 3.6% |
| 僧侶 | 不接 | 500 | 49.8% [45.4%, 54.2%] | 52.6% | slime_king_battle 22.4% / frost_wolf_battle 19.2% / grave_chapel 3.6% |
| 魔法使い | 付代价 | 500 | 40.4% [36.2%, 44.8%] | 48.2% | frost_wolf_battle 35.4% / slime_king_battle 6.4% / goblin_fort_fourth 6.0% |
| 魔法使い | 背叛 | 500 | 25.6% [22.0%, 29.6%] | 35.6% | merchant_battle 37.6% / frost_wolf_battle 11.2% / slime_king_battle 6.4% |
| 魔法使い | 不接 | 500 | 56.0% [51.6%, 60.3%] | 65.4% | frost_wolf_battle 19.2% / dragon_valley_loc 6.8% / slime_king_battle 6.4% |
| 盗賊 | 付代价 | 500 | 6.0% [4.2%, 8.4%] | 18.6% | frost_wolf_battle 29.8% / slime_king_battle 25.4% / grave_chapel 15.2% |
| 盗賊 | 背叛 | 500 | 0.0% [0.0%, 0.8%] | 0.0% | merchant_battle 50.2% / slime_king_battle 25.4% / grave_chapel 15.2% |
| 盗賊 | 不接 | 500 | 12.2% [9.6%, 15.4%] | 27.4% | slime_king_battle 25.4% / frost_wolf_battle 20.8% / grave_chapel 15.2% |

**结论数字：每个职业取三种里通关率最高的一种**

| 职业 | 取哪种 | 通关 [95%] | 离 80% |
|---|---|---|---|
| 勇者 | 付代价（不接 80.4% 与之相当） | 81.2% [77.5, 84.4] | 已达到 |
| 僧侶 | 付代价（背叛 57.6% 区间重叠） | 60.2% [55.8, 64.4] | 差约 20pp |
| 魔法使い | 不接 | 56.0% [51.6, 60.3] | 差约 24pp |
| 盗賊 | 不接 | 12.2% [9.6, 15.4] | 差约 68pp |

- 背叛对勇者、魔法使い、盗賊都是最差的一种，因为商人战分别死 77.8%、37.6%、50.2%。僧侶背叛后不付代价也能留下呪われた聖杖，所以接近付代价（推测，没有单独拆分）。
- 上文追补里"背叛 n=100"的小表已经被这张表取代。
- 职业之间的差距和商人代价是否合理，都留给用户决定，这里不调任何数值。

### 测试

`tests/test_p3_policy_059b.py` 共 13 条，全部通过：
- 钉死"P2 变体是 prepared"的断言已改为"不是"。
- 新增：不给开关时 P3 不是 prepared，并且按旧规则换装；开关只认 `True`；baby 下不生效。
- 同伴规则的流程测试两条：一条直接在旅店调用 `invite_robin()`，另一条确认 `run_mainline` 经过它。变异检查：把 `invite_robin` 换成无条件邀请后，流程测试失败（已核实）。
- 新入口的冒烟测试：n=1 跑两次结果相同，并检查"不接"去掉了 merchant。

用到 `route_v2` 的现有测试原样通过：`test_route_cave_retreat_052`、`test_normal_tuning_052`、`test_economy_skills_052c`、`test_measurement_v3` 连同本文件共 65 条，`test_measurement_v2*` 共 39 条。按约束没有跑全量 unittest。`node --check client/app.js` 通过。
