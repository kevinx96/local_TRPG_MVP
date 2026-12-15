# 068 名称统一：「王の大剣」和「炎属性」

难度 D2（只改数据、迁移常量、一个测试夹具的 4 行）· 建议执行方：按分派规则选；验证由另一个执行方做 · 理由：范围明确，但夹具重生成和迁移常量容易漏，需要独立复核。

日期：2026-12-14。设计负责人裁定，事实依据是只读调查（读码加内存探针）。

## 前置条件

不改任何 `host/*.py`，不依赖 tag `paper-v1`，随时可做。冻结登记只钉 `host/*.py`、`scripts/eval/*` 等文件，不含 `host/prompt/processed/*.json`、`tests/`、`scripts/scenario/`，所以本规格不会触发冻结校验失败。

## 背景

1. 战斗文本里有两处名称不统一：
   - ゴブリン王的普通攻击叫「王の戦斧」，但立绘（`client/images/enemy_goblin_king.png`）是一把带锯齿的大刀，招式 `royal_cleave` 的预告文、发动文、说明三处都写「大剣」。剧本里这个名字只出现在两份剧本的 `enemies[goblin_king].combat.basic_attack.name`，各 1 处，没有叙事文本引用它。
   - 界面和 `host/item_mechanics.py` 的 `ELEMENT_LABELS` 用「炎」，而两份剧本里还剩 5 处「火属性」。客户端注音只给「炎属性」加注音，「火属性」不在其内。
2. 这些名字原本来自老生成器 `host/expand_dragon_scenario.py`（第 428 行「王の戦斧」、第 366 行「火属性」），它不在迁移链里，本规格不动它。
3. 「王の戦斧」还出现在 `tests/fixtures/baby_combat_golden.json` 里：`goblin_fort_fourth` 遭遇的 4 行（hero / cleric / mage / thief）的 `defeat_causes` 键形如 `goblin_king:1:王の戦斧 @ round N`，这 4 行的 `logs_sha256` 也含攻击名。夹具共 113 行，其余 109 行不含该名字。
4. 单元测试里只有 `tests/test_combat_mechanics_v2.py` 的 `test_full_log_samples_baby_and_empty_normal` 读这个夹具，且只重放 `cave_heat_corridor` 的 4 场，所以改名不会让任何单元测试失败；但手动金标校验（`python tests/combat_v2_golden.py`，22600 场，很重）会失败，所以夹具必须重新生成。

## 要做的

### A. 「王の戦斧」改为「王の大剣」

1. 两份剧本的 `enemies[goblin_king].combat.basic_attack.name` 各改 1 处，用一个新的幂等迁移，放在 `scripts/scenario/chain_tail.py` 的 `TAIL` 末尾。数值一个都不改。
2. 用 `tests/combat_v2_golden.py` 重新生成 `tests/fixtures/baby_combat_golden.json`（脚本支持 `baby` 和 `normal_empty` 两种模式，先看脚本末尾的用法，生成结果写到 `.tmp-test/051/golden-<mode>.json`，再覆盖夹具，再确认 `normal_empty` 模式一致）。验收见下面第 3、4 条。这是设计负责人批准的例外：baby 的 golden 夹具以往不许变，这一次只允许这 4 行因为名字变化而变。
3. 不改：冻结剧本副本 `eval/benchmark/scenario_frozen/dragon_rpg@f41af9d.json` 里的 1 处、`host/expand_dragon_scenario.py:428`、`eval/` 下的历史记录。

### B. 「火属性」改为「炎属性」

1. 只换这个词，句子其余部分不动。每份剧本 5 处（两份剧本相同），改完后的句子如下，一字不许改：
   - `items[red_dragon_core].effect`：炎属性の大ダメージ（消耗品）。
   - `items[fire_dragon_oil].effect`：炎属性の大ダメージ（消耗品）
   - `items[oil_flask].description`：燃えやすい油を詰めた小壺。敵単体に炎属性ダメージを与え、火傷を付与する。
   - `companions[fire_bat_dragon].description`：サラが飼っている小さな火竜。毎ラウンド開始時に敵へ2d3の炎属性ダメージを与え、プレイヤーのHPを3回復する（虹晶を食べると6回復）。
   - `status_defs[burn].description`：毎ラウンド、防御を無視する炎属性ダメージを受ける。
   （`items`、`companions`、`status_defs` 在剧本里都是列表，按元素的 `id` 定位。）
2. **迁移分两类**：
   - 必须改常量，否则会被它们的 `migrate()` 重写回去：`scripts/scenario/combat_mechanics_v2.py` 的 `status_definitions()`（约第 26 行 `burn` 的说明）和 `scripts/scenario/status_content_054.py` 的 `ITEM_TEXTS["oil_flask"]`（第 20 行）。`tests/test_combat_mechanics_v2.py` 约第 549–553 行要求剧本 `status_defs` 的说明等于 `status_definitions()` 的返回值，常量改了自然一致。
   - 其余 3 处（红龙核、火竜の油、火コウモリ竜）用新的幂等迁移改。可以和 A 放在同一个迁移里，放在 `TAIL` 末尾。
   - 更早的脚本（`upgrade_v2.py`、`upgrade_ch5.py`、`design_031.py`、`rewards_battlefield.py`）不改，它们没有 `migrate()`，不在重放链里。
3. 不改：`host/item_mechanics.py` 的 `ELEMENT_LABELS`、`host/expand_dragon_scenario.py:366`、冻结剧本里的 1 处「火属性」、`tests/fixtures/valley_ledge_052c3.json`（存档式夹具，`tests/test_third_round_052c.py` 读取，不能全局替换）、`eval/` 和 `docs/` 下的历史记录。

### C. 测试和版本号

1. 新增防回归测试：两份剧本的全部字符串里「火属性」和「王の戦斧」都出现 0 次；上面 5 处和「王の大剣」的新文本逐条断言；新迁移幂等（重跑无变化）。
2. 单独重跑 `combat_mechanics_v2.migrate` 和 `status_content_054.migrate` 后，上面对应的文本仍是「炎属性」（写进测试）。
3. `meta.content_revision` 升一次（A、B 合起来只升一次），名字用实现当天的日期加 `-name-consistency-068`。它必须按字符串大于实现时剧本里的当前值（写本规格时是 `2026-12-14-combat-text-061`；067 如果先落地，当前值会变）。按“日期加名称”起名不满足时，在日期后面加一个字母（例如 `2026-12-15b-name-consistency-068`），并在汇报里说明。这些改动都在基础层，覆盖层指纹不变，但 `tests/test_difficulty_freeze.py` 要求清单 `host/prompt/processed/difficulty/overlay_revision.json` 里的版本号等于剧本的 `meta.content_revision`，所以清单里两条的版本号要同步，哈希不变。
4. 该迁移加进 `TAIL` 末尾后，`tests/test_merchant_bargain_064.py` 第 247 行 `assertIs(TAIL[-1], m064)` 以及第 256–262 行的重放写法会失败。只允许把这些断言调整为"064 之后追加的迁移不影响结论"，不许放宽其余断言，调整内容在汇报里列出。

## 已知问题（接受，不处理）

旧存档里已经持有的物品，`effect` 文本不会跟着刷新：`host/state.py` 的 `_refresh_session_scenario_pack` 对背包物品只同步 `combat` 和 `description`（约第 384–386 行）。所以旧存档里已持有的红龙核、火竜の油仍显示「火属性」，`oil_flask` 的 `description` 会刷新。

## 不做的

- 不改任何 `host/*.py`、不改 `ELEMENT_LABELS`、客户端、提示词措辞。
- 不改任何数值；`host/prompt/processed/difficulty/baby_numeric_freeze.json` 不许变。
- 不动 `eval/benchmark/`、`eval/snapshots/`、`eval/` 下的历史记录。
- 不手改剧本 JSON，只通过 `scripts/scenario/` 下的幂等迁移修改，两份剧本同步。

## 验收

1. `python -m unittest discover -s tests -q` 通过；`node --check client/app.js` 通过。
2. 两份剧本里「火属性」「王の戦斧」各出现 0 次；「王の大剣」各 1 次。
3. golden 夹具：`git diff` 显示只有 `goblin_fort_fourth` 的 4 行（hero / cleric / mage / thief）变化，其余 109 行逐字节不变（用脚本逐行比较旧夹具和新夹具，给出输出）。
4. 这 4 行里只有 `defeat_causes` 的键（旧名字换成新名字，各键的计数不变）和 `logs_sha256` 变了，其余字段（胜率、回合数、剩余 HP 等）完全相同（给出逐字段对比）。
5. 对入库剧本跑 `chain_tail.replay_after_052` 是空操作；新迁移连跑两遍无变化；单独重跑 `combat_mechanics_v2.migrate`、`status_content_054.migrate` 后文本保持「炎属性」。
6. `tests/test_difficulty_freeze.py` 通过；`overlay_revision.json` 的哈希值与改前相同，只有版本号变；`baby_numeric_freeze.json` 经 `git diff` 无变化。
7. 冻结 benchmark 的缓存回放仍是 194/194、0 次缓存未命中；066 落地之后做的话，键摘要测试也要通过、回放指标与 066 记录的期望值相同。这些文本都不在规划器上下文字段里，冻结剧本是独立副本；具体在哪里跑、怎么跑按 066。
8. `git diff --stat` 里没有任何 `host/*.py`。

## 汇报里要回答的问题

- golden 那 4 行的逐字段对比，其余 109 行未变的证据（命令和输出）。
- 单独重跑 `combat_mechanics_v2`、`status_content_054` 的迁移后，文本是否保持「炎属性」。
- 两份剧本里「火属性」「王の戦斧」的出现次数。
- 缓存回放的结果；baby 数值快照是否逐字节未变。
- 改了哪些既有测试的哪些断言（文件:行号）。
- 实施中发现的和规格不符的地方。
