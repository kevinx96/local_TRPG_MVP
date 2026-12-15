# 069 公开数据补全：陷阱警告、玩家状态分类、状态伤害日志

难度 D2 · 建议执行方：按分派规则选；验证由另一个执行方做 · 理由：三处小改动各在一个函数里，但验收里有一次很重的 golden 全量校验和一次模拟器改前改后对比，需要独立复核。

日期：2026-12-14。设计负责人裁定，事实依据是只读调查（读码加内存探针）；行号已在写本规格时逐处核对，带"约"的以实际代码为准。

## 前置条件

要等 tag `paper-v1` 已打、066（`docs/specs/066-post-tag-verification.md`，打 tag 之后的验证方式）已落地之后才能做，因为本规格要改 `host/state.py`、`host/combat.py`、`host/status_effects.py`，而论文的预注册校验按文件哈希登记了 `host/` 下全部顶层 `.py`。按 066 的分类，本规格属于第 1 类：冻结提示词的键摘要不变，回放指标不变（调查用内存补丁试改过这三处，486 条冻结提示词的摘要都不变）。验收用的 `python scripts/gate.py` 由 066 提供。

## 背景

三处都是"数据已经存在，但公开出口没有带出去"，客户端或模拟器已经需要它们。

- A：两份剧本（`host/prompt/processed/dragon_rpg.json`、`dragon_rpg_hybrid.json`）各有 10 个行动带 `hazard`（7 个 `trap`、3 个 `rockfall`），都在 `locations[*].actions[*]`，都是 `difficulty_only: ["normal"]`，形状是 `{"kind": "trap" | "rockfall", "warning": "<日语>"}`。`host/*.py` 里没有任何代码读它。其中 9 个的 `preview` 与 `warning` 相同，只有 `bone_field` 的 `hazard_054_05_holy_water` 两者不同。
- B：玩家的状态在战斗面板里要分"增益 / 减益 / 持续伤害"，但服务端给玩家的状态只有 7 个键，客户端只好用选剧本时拿到的 `status_defs` 按 id 回退补全。敌人一侧已经带 `kind`、`tags`。
- C：模拟器 `scripts/balance/battle_v3.py` 想统计每种状态造成的伤害，但状态伤害日志里没有状态 id，只能靠日志文本里的「は{状态名}で」反查，查不到的记成 `unclassified`。

## 要做的

### A. 选项的 `hazard` 转发给客户端

1. `host/state.py` 的 `player_choices_for_session`（约第 744–787 行）：约第 755–756 行用一个固定的键集合（`id`、`action_id`、`text`、`preview`、`risk`、`enabled`、`disabled_reason`、`children`、`open_shop`、`portrait_image`、`guidance`）从原始选项里复制字段，`hazard` 不在其中，所以没有下发（不是被显式删掉的）。在这个集合里加上 `hazard`，沿用现有的 `deepcopy`，原样复制。其他地方不动。
2. 未知选项（约第 751–754 行那个显示为「？？？」的固定字典）不带 `hazard`，保持现状：不能让看不见内容的选项泄露陷阱提示。
3. 不把 `hazard` 加进任何提示词。规划器提示词不经过这个函数（`host/free_actions.py` 的 `build_plan_messages` 自己重组行动，只有 `id`、`text`、`risk`、`enabled`、`reason`）；GM 提示词的 `_trim_choices`（`host/scenario_context.py` 第 749–767 行）是白名单，不含 `hazard`。这两处都不要改。
4. 客户端已经写好，不要改：`client/app.js` 第 1498 行读 `choice.hazard?.warning`，第 1551 行在 `preview` 和警告相同时不重复画 preview，第 1563–1567 行画 `<div class="choice-hazard">`。客户端只用 `warning`，不用 `kind`。

### B. 玩家状态的公开字段加 `tags`、`kind`

1. `host/combat.py` 的 `public_combat`（第 384–413 行）第 410 行把玩家状态组装成 `status_effects.public(s, definitions)` 的列表；`status_effects.public`（`host/status_effects.py` 第 112–116 行）只返回 7 个键（`id`、`name`、`icon`、`description`、`stacks`、`remaining_rounds`、`shield_remaining`）。第 412 行的敌人一侧是"原始状态展开再并上 `public(...)`"，所以已经带 `kind`、`tags`。
2. 只在第 410 行组装 `player_statuses` 的那一处，把运行时状态里已有的 `tags`、`kind` 带上。运行时状态里没有这两个键的（旧式内联状态）就不加键，不要凭 id 去定义里合成。
3. **不要改 `status_effects.public` 本身**：它还被 `status_effects.apply` 的"受到状态"日志用（第 107–108 行，写进 `data.status`），改了日志内容会跟着变，会破坏 golden。
4. 客户端 `statusCategory`（`client/app.js` 第 1946–1952 行附近）的回退逻辑和第 359–360 行的 `state.statusDefs` 保留不动。

### C. 状态伤害日志加 `status_id`

1. 状态相关日志现状：
   - `host/status_effects.py` 第 197–198 行（`tick`）：新式状态每回合的伤害，`kind` 是 `status_damage`，`data` 是 `{damage, stacks, formula, element}`，没有状态 id。
   - `host/combat.py` 第 1905–1912 行（`_tick_enemy_statuses`）：旧式（内联）持续伤害，`data` 是 `{damage, stacks, formula}`，也没有。
   - `status_effects.py` 第 157–158 行（跳过行动）已有 `status_id`；第 145–146 行（解除）用的键名是 `removed_status`；第 107–108 行（受到状态）是嵌套的 `data.status.id`。
2. 只给新式状态的那一处（`status_effects.tick` 第 197–198 行）在 `data` 里加 `status_id`，值是该状态的 `id`。**旧式那一处不动**。原因：`tests/test_combat_mechanics_v2.py` 第 556–571 行的 `test_full_log_samples_baby_and_empty_normal` 对 golden 夹具里 4 场战斗的整段日志做相等比较，夹具里的 `status_damage` 全是旧式（`data` 没有 `element`）；调查实测，给旧式那一处也加 `status_id` 会让它失败，只给新式那一处则通过。
3. 已有的 `removed_status` 键名不改。不新增"状态到期"之类的日志（新日志的文本会进 GM 看到的最近事件）。
4. 模拟器 `scripts/balance/battle_v3.py` 的 `measured_log`（第 131–150 行，反查在第 149–151 行）：`status_damage` 的 `data` 里有 `status_id` 时优先用它，没有时沿用现在的文本反查。客户端不读状态日志的 `data`，不用改。

## 不做的

- 不改 `status_effects.public`、旧式内联状态的日志、`removed_status`、客户端、任何提示词措辞（`host/gm_contract.py`、`host/free_actions.py` 里的 prompt 字符串）。
- 不改任何数值。`host/prompt/processed/difficulty/baby_numeric_freeze.json` 和 `tests/fixtures/baby_combat_golden.json` 不许变。
- 不改剧本（本规格不需要迁移）；不动 `eval/benchmark/heldout_v3/`、`eval/snapshots/`、`eval/benchmark/intent_v2.jsonl`、冻结剧本副本。

## 测试

- A：normal 会话里，用 `scenario_context.current_action_choices(session)` 取原始选项、再过 `state.player_choices_for_session`，这 10 个行动的公开选项带 `hazard`，内容等于剧本里的值（以 `goblin_fort_second_choice` 的 `hazard_054_01` 为例，写实测的断言）；baby 会话里没有这些行动；未知选项（「？？？」）没有 `hazard` 键。
- B：normal 战斗里玩家中毒后，`combat.public_combat(...)["player_statuses"]` 里那一项带 `tags`（含 `poison`、`debuff`）和 `kind`（`dot`）；旧式内联状态（没有这两个键的，参考 `tests/test_combat_mechanics_v2.py` 第 383–387 行 `test_legacy_cleanse_and_ui_descriptions` 的写法）不凭空多出键；"受到状态"日志的 `data.status` 键集合和改前相同。
- C：新式状态伤害日志带 `status_id`，等于状态的 id（参考同文件第 301–312 行的写法）；旧式状态伤害日志的 `data` 键集合不变。

## 验收

1. `python -m unittest discover -s tests -q` 通过；`node --check client/app.js` 通过。
2. `python scripts/gate.py` 在主目录通过：键摘要不变、回放指标不变。
3. `python tests/combat_v2_golden.py baby` 和 `python tests/combat_v2_golden.py normal_empty` 都通过（输出 `PASS: ...`，与入库夹具一致；22600 场，很重，机器内存紧时两种模式错开跑，把输出贴进汇报）。
4. 模拟器：同一个种子、同一场 normal 战斗（选一场有持续伤害的），改前改后的胜率、回合数等汇总数字完全相同，只有状态伤害的归类变了（`unclassified` 减少或不变）。汇报里给出改前改后的对比。
5. 浏览器：用 `.claude/launch.json` 的开发服务器（`trpg-host`）开一局 normal，走到 `goblin_fort_second_choice`，截图确认陷阱警告行出现（`⚠` 开头）；`preview` 与警告相同的行动不出现重复文字；`bone_field` 的 `hazard_054_05_holy_water`（警告和 `preview` 不同）两行都显示。到达这两个地点的方式不限（从头走，或用存档、调试手段把会话放到该地点），但截图必须是真实客户端渲染服务端真实下发的选项；汇报里写明用了哪种方式。截图存 `eval/reports/screens/069/`。
6. `git diff` 确认 `baby_numeric_freeze.json`、`baby_combat_golden.json` 无变化。
7. `git diff --stat` 里只有：`host/state.py`、`host/combat.py`、`host/status_effects.py`、`scripts/balance/battle_v3.py`、新增或修改的测试、截图。

## 汇报里要回答的问题

- 三处各改了哪几行（文件:行号）。
- golden 全量校验两种模式的输出。
- 模拟器改前改后的对比（用的哪场战斗、哪个种子、哪些数字）。
- 浏览器截图的路径，以及 `preview` 与警告相同 / 不同两种情况各自的显示。
- `python scripts/gate.py` 的结果（键摘要、回放指标是否不变）。
- 实施中发现的和规格不符的地方。
