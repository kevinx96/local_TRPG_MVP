# 067 战斗文本定稿：去掉「【仮】」，补 normal 版招式说明

难度 D3（跨引擎校验、迁移重放链、覆盖层版本、三个测试文件）· 建议执行方：按分派规则选；验证由另一个执行方做 · 理由：改 `host/difficulty.py`，牵动重放链和冻结校验，需要独立复核。

日期：2026-12-14。设计负责人裁定，事实依据是只读调查（读码加内存探针）。

## 前置条件

本规格要等 tag `paper-v1` 打完、066（`docs/specs/066-post-tag-verification.md`，打 tag 之后的验证方式）落地之后才能做，因为它要改 `host/difficulty.py`，而论文的预注册校验按文件哈希登记了 `host/` 下全部顶层 `.py`。具体怎么校验、在哪里跑，按 066 的规定。按 066 的分类，本规格属于第 1 类：冻结提示词的键摘要不变，回放指标不变。

## 背景

- 061 把 40 处战斗文本（敌人招式的 `release_text` 和 `telegraph.warning`）审定完毕，但按当时的约束保留了「【仮】」前缀，因为 `host/difficulty.py` 第 575–580 行要求 normal 覆盖层里的 `telegraph.warning` 和 `release_text` 必须以「【仮】」开头。现在文本已审定，前缀该去掉。
- 40 处的分布：每份剧本（`host/prompt/processed/dragon_rpg.json`、`dragon_rpg_hybrid.json`）各 40 处，两份位置和文本相同，共 80 个字符串。基础层 30 处在 `enemies[<敌人 id>].skills[<招式 id>]` 下（20 个 normal 专用招式带 `release_text`，其中 10 个另带 `telegraph.warning`）；覆盖层 10 处在 `difficulty_overlays.normal[]` 中（7 条 `skills.@id=<招式>.release_text`，3 条 `skills.@id=<招式>.telegraph`，文本在 `set.warning`）。当前两份剧本里「【仮】」整份只出现这 40 次。
- 审定稿保存在 `scripts/scenario/combat_text_061.py` 的 `PROVISIONAL_TEXTS`（40 条，值为 `(061 之前的原文, 审定稿或 None)`，None 表示保留原文）。该脚本的 `_review()` 要求当前值必须是原文或审定稿之一，否则抛 `ValueError`。
- 服务端不去前缀：`host/combat.py` 把带前缀的文本写进战斗日志，`combat_result_for_llm`（`combat.py:322`，`app.py:927` 调用）把最近 8 条日志（`recent_events`，`combat.py:1542`）送给 GM 模型。所以在线游玩时 GM 模型很可能能看到「【仮】」（读码结论，尚未实测）。客户端 `client/app.js:1861-1864` 的 `displayText` 会去掉前缀，所以玩家看不到。
- normal 难度下，有 9 个共用招式的机制由 normal 覆盖层改过（百分比伤害、状态、段数），但说明文是两档共用的基础层文本，没有写出 normal 的差异。覆盖层现在不允许覆盖 `description`（`host/difficulty.py` 第 605–607 行会抛 "not whitelisted"）。

## 要做的

### A. 去掉「【仮】」

1. **数据**：80 个字符串去掉开头的「【仮】」，其后文本一字不改。
2. **引擎**：`host/difficulty.py` 第 575–580 行（`group == "enemies"` 分支里的 `skills.*.telegraph` 和 `skills.*.release_text`）删掉 `startswith("【仮】")` 条件。其余校验保留：`release_text` 必须是非空字符串；`telegraph` 必须是只含 `charge_rounds`（整数且至少为 1）和 `warning`（非空字符串）的字典。**不要**改成"禁止前缀"，引擎不管流程标记。
3. **迁移**：实现者在两种做法里选一种，并在汇报里写明选了哪种、为什么。(a) 在 `scripts/scenario/chain_tail.py` 的 `TAIL` 末尾加一个幂等迁移去前缀；(b) 改 052、061 里的常量。无论哪种，都要满足：
   - 对当前剧本重跑 `chain_tail.replay_after_052` 是空操作（两份剧本逐字节不变）；
   - 既有的迁移测试、重放测试原样通过（会整链重放的测试清单见下面的"验收"）；
   - `normal_tuning_052.py`（`_keep_reviewed_texts`、reuse 分支）和 `status_content_054.py` 里"保留已审定文本"的逻辑仍然有效：单独重跑 052 或 054，不会把前缀加回来，也不会撤回 061 的文本；
   - 061 的迁移在文本已无前缀时重跑不报错（现在 `_review` 会抛错，必须改成接受无前缀形态）。
4. **测试**：
   - `tests/test_combat_text_061.py`（约第 123–136 行 `test_provisional_texts`、约第 40–63 行 `ADOPTED_TEXTS`）：把"恰好 40 个以前缀开头"改为，两份剧本的全部字符串里「【仮】」出现 0 次；这 40 处等于审定稿去掉前缀后的文本；`{enemy}` 等占位符数量不变。
   - `tests/test_progression_v2.py`（约第 626–636 行）、`tests/test_spring_postgame.py`（约第 255–264 行）：依赖 `PROVISIONAL_TEXTS` 的断言同步修改。改时要分清：048 的泉和后日谈暂定文是另一套占位符，不在这 40 处里，不能连带放宽。
   - 新增：normal 覆盖层里不带前缀的 `telegraph`、`release_text` 能通过 `difficulty.validate_difficulty` 并正常加载。
5. **约定**：以后工程录入、设计还没审的文本仍然带「【仮】」。测试里维护一份"允许带前缀"的清单，现在为空。`client/app.js` 的 `displayText` 去前缀逻辑保留不动（对无前缀文本是空操作）。
6. **顺带效果**：去掉之后，GM 模型经 `combat_result_for_llm` 看到的是干净文本。要用一次真实的 normal 战斗结果实测这一点：任选一场改前 `recent_events` 里出现「【仮】」的 normal 战斗（例如邪竜イグニス的 `fire_breath`，它带蓄力预告），改前、改后用同一场、同一随机种子，各取一次传给模型的内容（不调用模型，只看内容），对比其中「【仮】」的出现次数。

### B. normal 版招式说明

1. **引擎**：`host/difficulty.py` 的 `MECHANIC_FIELDS["enemies"]`（约第 334–339 行）加入 `"skills.*.description": ()`，并在 `group == "enemies"` 的分支链里加一支：值必须是非空字符串（去空白后非空），且只允许 `set`。如果不加这一支，会落进末尾的整数校验分支而全部判非法。
2. **数据**：normal 覆盖层新增 9 条 `set`（`{"entity": "enemies", "id": <敌人>, "path": "skills.@id=<招式>.description", "set": <文本>}`），文本如下，一字不许改。基础层的说明不动，baby 仍显示基础层说明。

| 敌人 id / 招式 id | normal 版说明 |
|---|---|
| `draco_dragon` / `frozen_breath` | 冷気を溜めてから白い吐息を浴びせる。氷属性で、最大HPに応じた大ダメージを与える。 |
| `dragon_knight_mounted` / `dive` | 空高く舞い上がって力を溜め、急降下する。最大HPに応じた大ダメージを与える。 |
| `ice_assassin` / `ice_blade_combo` | 氷の刃で素早く斬りつける。氷属性で、最大HPに応じたダメージを与える。 |
| `ice_assassin` / `frozen_poison` | 凍てつく毒を刃に乗せて斬りつける氷属性攻撃。毒を重ねて負わせる。 |
| `ice_sentinel` / `ice_hammer` | 凍りついた大槌を振り下ろし、最大HPに応じたダメージを与える。気絶することがある。 |
| `ignis` / `fire_breath` | 灼熱の炎を溜めてから広範囲に吐き出す。最大HPに応じた大ダメージを与え、火傷を負わせる。 |
| `lava_drake` / `lava_breath` | 溶岩混じりの吐息を浴びせ、最大HPに応じたダメージを与える。火傷を負わせることがある。 |
| `ruby_golem` / `ruby_fist` | 赤い水晶の拳で殴りつけ、最大HPに応じたダメージを与える。 |
| `ash_wraith` / `resentment` | 積もった怨みをぶつける闇属性攻撃。弱体にすることがある。 |

   写法沿用 061：蓄力招用「大ダメージ」，不蓄力的百分比招用「ダメージ」；有概率的状态用「…ことがある」，必定的用「…を負わせる」；不写数字；每条不超过 45 个字。这 9 个招式是调查里逐个比对 baby 与 normal 有效剧本后确认的，`ash_wraith/ash_embrace` 的说明已写「窒息」，不在其内。
3. **新迁移**：放在 `TAIL` 末尾，幂等，两份剧本同步，只增覆盖层条目；`normal_tuning_052.migrate` 会保留它不管理的覆盖层条目（按 `(entity, id, path)` 重新排序），重放不会丢。
4. **覆盖层版本**：A、B 合起来只升一次 `meta.content_revision`，名字用实现当天的日期加 `-combat-text-067`。它必须按字符串大于实现时剧本里的当前值（写本规格时是 `2026-12-14-combat-text-061`；068 如果先落地，当前值会变）。按“日期加名称”起名不满足时，在日期后面加一个字母（例如 `2026-12-15b-combat-text-067`），并在汇报里说明。`host/prompt/processed/difficulty/overlay_revision.json` 同步（覆盖层指纹必变）。
5. **测试**：normal 的有效剧本（`apply_difficulty(pack, "normal")`）里这 9 个招式的说明等于上表；baby 的有效剧本里仍是基础层说明；9 条都不超过 45 个字、不含数字；覆盖层里 `description` 为空串或非字符串时被拒（加到 `tests/test_difficulty.py` 的非法值用例附近，约第 78–100 行）。注意该用例第 85 行现有一条 `overlay(path="skills.@id=heal.description", set="説明")` 被列为非法，开放白名单后它会变成合法，必须改成非法值（空串、非字符串）。

## 不做的

- `ice_blade_combo` 在 normal 只有一段，招式名「氷刃の連撃」和发动文「続けざまに」是否要改：不在本批。
- 玩家技能、道具的说明；客户端。
- 不改任何数值。`baby_numeric_freeze.json` 不许变。
- 不动：`eval/benchmark/`、`eval/snapshots/`、提示词措辞（`gm_contract.py`、`free_actions.py` 的 prompt 字符串）、`host/expand_dragon_scenario.py`、`tests/fixtures/valley_ledge_052c3.json`、`eval/` 下的历史记录、`scripts/scenario/playtest_fixes.py`。
- 剧本只通过 `scripts/scenario/` 下的幂等迁移修改，两份剧本同步；不手改 JSON。

## 验收

1. `python -m unittest discover -s tests -q` 通过；`node --check client/app.js` 通过。
2. 对两份剧本，字符串里「【仮】」出现 0 次（新测试断言）。
3. 重放链空操作：对入库剧本跑 `scripts.scenario.chain_tail.replay_after_052`，结果与入库内容相等；会整链重放的既有测试全部原样通过（`test_checks_e`、`test_combat_mechanics_v2`、`test_loot_economy`、`test_npc_combat`、`test_oaksdawn`、`test_oaksdawn_quests`、`test_rewards_battlefield`、`test_rumbling_gorge`、`test_spring_postgame`、`test_status_content_054`、`test_third_round_052c`、`test_tutorial_slime`）。已知例外：`tests/test_merchant_bargain_064.py` 第 247 行断言 `TAIL[-1] is m064`，并按"064 是最后一项"重放（第 256–262 行），在 `TAIL` 末尾追加迁移后会失败；只允许把这些断言调整为"064 之后追加的迁移不影响结论"，不许放宽其余断言，调整内容在汇报里列出。
4. 单独重跑 `normal_tuning_052.migrate` 和 `status_content_054.migrate`，再重跑 061，结果与入库内容相等，且不出现「【仮】」。
5. `tests/test_difficulty_freeze.py` 通过；`overlay_revision.json` 两条的 `content_revision` 等于剧本的 `meta.content_revision`，哈希等于 `overlay_fingerprint` 的重算值。
6. baby 数值快照 `host/prompt/processed/difficulty/baby_numeric_freeze.json` 经 `git diff` 无变化；`tests/fixtures/baby_combat_golden.json` 经 `git diff` 无变化。
7. 冻结提示词的键摘要测试通过（066 新增的测试）；冻结 benchmark 的缓存回放仍是 194/194、0 次缓存未命中，指标与 066 记录的期望值相同。这两项改动都不进规划器提示词（规划器上下文里没有敌人招式、预告文，冻结剧本是独立副本且覆盖层为空）；具体在哪里跑、怎么跑按 066。
8. 只改了本规格列出的文件：`host/difficulty.py`、两份剧本、`overlay_revision.json`、`scripts/scenario/` 下的迁移、上述测试。`git diff --stat` 附在汇报里。

## 汇报里要回答的问题

- 迁移选了 (a) 还是 (b)，为什么；重放链怎么验证的（命令和输出）。
- 改了哪些测试的哪些断言（文件:行号）；有没有任何断言被放宽。
- GM 提示词里的「【仮】」改前改后的实测（取了哪场战斗、怎么取、两次的出现次数）。
- 覆盖层指纹的旧值和新值；baby 数值快照、baby golden 是否逐字节未变（命令和输出）。
- 缓存回放的结果。
- 实施中发现的和规格不符的地方。
