# 070 解除状态的道具在战斗外使用

难度 D3 · 建议执行方：按分派规则选；验证由另一个执行方做 · 理由：服务端两条使用路径、客户端一个按钮条件、一处进规划器上下文的文案和两份剧本数据，要证明冻结提示词不变，需要独立复核。

日期：2026-12-14。设计负责人裁定，事实依据是只读调查（读码加内存探针）；行号已在写本规格时逐处核对，带"约"的以实际代码为准。

## 前置条件

要等 tag `paper-v1` 已打、066（`docs/specs/066-post-tag-verification.md`，打 tag 之后的验证方式）已落地之后才能做，因为本规格要改 `host/shops.py`、`host/free_actions.py`、`host/item_mechanics.py`，而论文的预注册校验按文件哈希登记了 `host/` 下全部顶层 `.py`。按 066 的分类，预期属于第 1 类：冻结剧本里没有解除道具，所以键摘要和回放指标都应不变。**如果实测不是第 1 类，停下来报告，不要自行更新期望值。** 验收用的 `python scripts/gate.py` 由 066 提供。

## 背景

- 054 规格（`docs/specs/054-enemy-status-hazards-items.md` 的 G3，第 209 行；第 132 行同义）当时的决定是不做：解除道具只能在战斗中使用，陷阱附加的状态留到下一场战斗开始时处理。本规格把这个决定改为做。原因：玩家踩了陷阱中毒、手里有毒消し草，却没有"使用"按钮，读起来像缺陷；允许战斗外解除也给"随身带解除药"一个实际用处。
- 战斗一结束，状态就清空（`host/combat.py` 的 `_finish_combat` 末尾第 1599 行调 `status_effects.clear`，`clear_combat_after_resolution` 第 363 行起再清一次）。所以战斗外身上带状态的唯一来源，是 normal 里 7 个可选陷阱的失败分支（毒 1 个、火傷 3 个、弱体 1 个、麻痺 2 个），状态原样保留到下一场战斗。
- 其中 `goblin_fort_second_choice` 的 `hazard_054_01` 失败时，给玩家上毒的同时还发一个毒消し草（`failure_effects` 里的 `apply_status` 和 `add_item`）：游戏把解药和毒一起递到玩家手里，玩家却要等到下一场战斗才用得上。
- 四个解除道具（都是 normal 专用、`combat.kind` 为 `cleanse`、消耗品；两份剧本相同）：

| id | 名字 | `combat.cleanse` |
|---|---|---|
| `antidote_herb` | 毒消し草 | `{"count": "all", "tags": ["poison"]}` |
| `burn_salve` | 火傷薬 | `{"tags": ["fire"]}` |
| `smelling_salts` | 気付け薬 | `{"tags": ["paralysis", "weaken", "blind"]}` |
| `panacea` | 万能薬 | `{"count": "all", "tags": ["debuff"]}` |

  没写 `count` 时 `cleanse` 按全部处理。「気絶」（`stun`）的 `cleansable` 是 false，万能薬也解不了。
- 战斗内：`host/combat.py` 的 `_apply_utility_effects`（第 776–778 行）调 `status_effects.cleanse`（`host/status_effects.py` 第 135–146 行），每解除一个状态写一条日志「{状态名}が解除された。」。
- 战斗外，背包按钮：`host/app.py` 的 `api_use_item`（第 159–170 行）调 `host/shops.py` 的 `use_item`（第 154 行起），第 189–190 行 `if kind not in {"heal", "restore"}: raise ShopError("この行動は現在選択できません。")`。
- 战斗外，自由行动：`host/free_actions.py` 的 `_use_item`（第 455–473 行）只接受 `heal`，否则返回「その道具は持っていないか、探索中の回復には使えません。」。
- 客户端：`client/app.js` 第 788 行的 `usable` 只含 `heal`、`restore`、`permanent`，所以解除道具没有"使用"按钮。
- 实测（陷阱 `hazard_054_01` 失败得到毒，背包有毒消し草和万能薬）：两条路径都被拒绝，道具不消耗，状态不变。
- `status_effects.cleanse(session, actor, spec)` 在战斗外可以直接调用：它没有返回值；写日志走战斗日志 `combat._log`，而 `_log` 在 `session["combat"]` 不是字典时直接返回，所以战斗外不报错也不写日志（`host/state.py` 第 2316–2319 行的场景效果已经在战斗外这样调用它）。判定（`tags`、`count`、`cleansable`）和移除都照常执行。因为它不返回被解除的状态，调用方要另想办法取得"解除了哪些"：建议让 `cleanse` 返回被解除的状态列表（既有的调用方不用返回值，行为不变；一处实现、两条路径共用），也可以在调用前后各取一份状态列表对比。选了哪种在汇报里写明。
- 一处文案是反的：`host/item_mechanics.py` 的 `structured_item_effect`（第 58 行起）对 `status` 和 `cleanse` 两种道具走同一个分支（第 101–102 行），`combat.description` 没填时一律显示「状態効果を付与」。四个解除道具都没填，所以它们的效果文字现在是「状態効果を付与 / 消耗品」。这段文字会进规划器上下文的 `inventory[].effect`（`host/free_actions.py` 第 223 行），也就是说 GM 模型现在被告知毒消し草"会附加状态"。

## 要做的

### A. 背包里的"使用"（`shops.use_item`）接受 `cleanse`

- 在 `use_item` 里于 `heal` / `restore` 的判断之前加 `cleanse` 分支。解除规则和战斗内完全一样（同样的 `tags`、`count`、`cleansable`），复用 `status_effects.cleanse` 的判定，不另写一套。
- 没有可解除的状态时不消耗道具，抛 `ShopError`，文字用：`いまは解除できる状態がない。`
- 成功时消耗 1 个（沿用同一函数里 `spec.get("consumable", True)` 的写法）。返回文字和同一函数里回复道具的句式一致（回复道具是「{道具名}を使った。HPが{n}回復した。」）：先是「{道具名}を使った。」，后面每个被解除的状态接一句「{状态名}が解除された。」，按解除顺序直接连起来，中间不加分隔。例：`毒消し草を使った。毒が解除された。`、`万能薬を使った。毒が解除された。麻痺が解除された。`。状态名的取法和战斗内相同（状态的 `name`，没有时用 `id`）。
- 同时用 `record_state_event` 记一条 `item_used`，文字就是这句返回文字，`data` 是 `{"item_id": <道具 id>, "removed_statuses": [<被解除的状态 id，按解除顺序>]}`。
- 现有的限制不变：战斗中、开战请求中、游戏结束后不能用（`require_exploration`，`host/shops.py` 第 14–17 行）。

### B. 自由行动的执行器（`free_actions._use_item`）同样接受 `cleanse`

判定规则与 A 相同（同样不另写判定，没有可解除的状态时不消耗道具）。文字沿用这个函数自己的句式（它的回复分支用的是「{道具名}を使い、HPが{n}回復した。」和「HPは満タンです。道具は消費しませんでした。」）：

- 没有可解除的状态：`解除できる状態がありません。道具は消費しませんでした。`
- 成功：`{道具名}を使い、{状态名}が解除された。`，多个状态时名字之间用「・」连接。例：`毒消し草を使い、毒が解除された。`、`万能薬を使い、毒・麻痺が解除された。`
- 结果的记录方式和该函数现有的回复分支相同（经 `_commit`），不另加 `item_used` 事件。
- 函数开头对 `target_id`、`advance` 的检查和那句「ここでは自分の回復に使う道具を指定してください。」不动；既不是 `heal` 也不是 `cleanse` 的道具仍然返回原来那句拒绝文字。

规划器的提示词措辞不改（`host/free_actions.py` 第 46、70 行的「use_item(所持品で自分を回復)」保持原样）。

### C. 客户端

`client/app.js` 第 788 行的 `usable` 种类加上 `cleanse`，按钮照常显示；点了但没有可解除的状态时，显示服务端返回的那句话（沿用 `useInventoryItem`，第 973–985 行，现有的错误显示方式）。

### D. 效果文字

- `structured_item_effect`：把 `cleanse` 从 `status` 的分支里分出来，`combat.description` 没填时的默认文字改为：`状態異常を浄化`。`status` 种类的默认文字不动。
- 四个解除道具各补一条 `combat.description`（用 `scripts/scenario/` 下的幂等迁移写进两份剧本，放在 `scripts/scenario/chain_tail.py` 的 `TAIL` 末尾），文字如下，一字不许改：

| id | `combat.description` |
|---|---|
| `antidote_herb` | 毒をすべて浄化 |
| `burn_salve` | 火傷を浄化 |
| `smelling_salts` | 麻痺・弱体・目潰しを浄化 |
| `panacea` | 気絶以外の弱体状態をすべて浄化 |

- 实现前先 grep 清楚 `combat.description`（即 `spec["description"]` / `spec.get("description")`）还在哪里被读、会不会显示在别的界面上，写进汇报；如果它会出现在战斗界面的某处并且读起来不合适，停下来报告。写本规格时的核对结果：直接读取点只有 `item_mechanics.py` 第 102 行；它的结果（`structured_item_effect` 的返回值）流向：战斗界面的道具按钮说明（`combat.py` 第 478 行的 `description`，客户端 `app.js` 第 2070 行显示）、规划器上下文的 `inventory[].effect`（`free_actions.py` 第 223 行）、背包物品的 `effect` 字段（`state.py` 第 2728、2787、3203、3208 行；客户端背包第 775 行、商店第 1045、1068 行显示）、`item_mechanic_warning`（`item_mechanics.py` 第 135 行，只判断是否为空）。`combat.py` 第 458 行和 `app.js` 其余的 `description` 读的是技能、敌人、状态的说明，与此无关。
- 这是基础层的数据改动，`meta.content_revision` 要升一次，名字用实现当天的日期加 `-cure-items-070`，必须按字符串大于实现时剧本里的当前值（写本规格时是 `2026-12-14-combat-text-061`；067、068 如果先落地，当前值会变）。按"日期加名称"起名不满足时，在日期后面加一个字母（例如 `2026-12-15b-cure-items-070`），并在汇报里说明。覆盖层不变，但 `tests/test_difficulty_freeze.py` 要求 `host/prompt/processed/difficulty/overlay_revision.json` 里两条的 `content_revision` 等于剧本的 `meta.content_revision`，所以清单里的版本号要同步，哈希不变。
- 迁移加进 `TAIL` 末尾后，`tests/test_merchant_bargain_064.py` 第 247 行 `assertIs(TAIL[-1], m064)` 和第 256–262 行的重放写法会失败。只允许把这些断言调整为"064 之后追加的迁移不影响结论"，不许放宽其余断言，调整内容在汇报里列出。
- 已知、接受不处理：旧存档里已经持有的这四种道具，背包里显示的 `effect` 文字不会刷新（读档时 `_refresh_session_scenario_pack` 只同步物品的 `combat` 和 `description`）；规划器上下文里的 `effect` 是每次现算的，不受影响。

## 不做的

- 不改陷阱、不改状态的数值和持续回合；不让状态在战斗外发作。
- 不改模拟器（`scripts/balance/`）的路线策略。
- 不改规划器和 GM 的提示词措辞（`host/gm_contract.py`、`host/free_actions.py` 里的 prompt 字符串）。
- 「清めの鈴」的技能和职业技能的解除仍然只在战斗中。
- 探索界面不新增状态显示。客户端目前只在战斗面板里显示玩家的状态（`client/app.js` 第 1817 行），战斗外玩家靠陷阱的结果文字知道自己中了什么。要不要在探索界面显示状态，由设计负责人另行决定，不在本规格内。
- 不改任何数值。`host/prompt/processed/difficulty/baby_numeric_freeze.json` 和 `tests/fixtures/baby_combat_golden.json` 不许变。
- 不动 `eval/benchmark/heldout_v3/`、`eval/snapshots/`、`eval/benchmark/intent_v2.jsonl`、冻结剧本副本；剧本只通过迁移修改，两份剧本同步，不手改 JSON。

## 测试

- 陷阱失败中毒后，在战斗外从背包使用毒消し草：状态消失，道具少 1 个，返回文字是 `毒消し草を使った。毒が解除された。`，并记下了 `item_used` 事件（`removed_statuses` 是 `["poison"]`）；下一场战斗开局身上没有毒（`tests/test_combat_mechanics_v2.py` 第 449 行起的 `test_hazard_success_failure_nonlethal_and_pending_status` 有可参考的陷阱失败到开战的写法）。
- 没有对应状态时使用：抛 `ShopError`，文字是 `いまは解除できる状態がない。`，道具不减少。
- 万能薬不能解除気絶。
- 万能薬一次解除两个状态（例如毒和麻痺）时，背包路径的返回文字是 `万能薬を使った。毒が解除された。麻痺が解除された。`。
- 自由行动路径同样两种情况，文字分别是 `毒消し草を使い、毒が解除された。` 和 `解除できる状態がありません。道具は消費しませんでした。`；一次解除多个状态时名字用「・」连接。
- 战斗中、开战请求中、游戏结束后仍然不能从背包使用（`tests/test_services.py` 第 138–155 行 `test_items_and_shops_reject_combat_ending_and_wrong_location` 的既有断言原样通过）。
- `structured_item_effect` 对四个道具的返回值是上表文字加「 / 消耗品」；没有 `description` 的 `cleanse` 道具返回默认文字加「 / 消耗品」；`status` 种类不变。
- 迁移幂等，两份剧本同步；baby 会话不受影响（baby 没有这四个道具）。

## 验收

1. `python -m unittest discover -s tests -q` 通过；`node --check client/app.js` 通过。
2. `python scripts/gate.py` 在主目录通过：键摘要不变（冻结剧本里没有解除道具）、回放指标不变。
3. 浏览器（`.claude/launch.json` 的 `trpg-host`）：开一局 normal，踩一个陷阱（例如 `goblin_fort_second_choice` 的 `hazard_054_01`）失败后，在背包里用对应的解除药，截图使用前后的背包和提示；再点一次（已无状态）截图那句提示。存 `eval/reports/screens/070/`。注意：客户端目前只在战斗面板里显示玩家状态（`app.js` 第 1817 行），战斗外没有地方显示，所以"状态消失"用接口返回的会话 JSON 里的 `character.statuses` 前后对比来证明（把对比结果写进汇报），不要为此新增界面。
4. `git diff` 确认 baby 数值快照 `baby_numeric_freeze.json`、baby golden `baby_combat_golden.json` 无变化。
5. `git diff --stat` 附在汇报里；只应改动：`host/shops.py`、`host/free_actions.py`、`host/item_mechanics.py`、（如选择让 `cleanse` 返回结果）`host/status_effects.py`、`client/app.js`、两份剧本、`overlay_revision.json`、`scripts/scenario/` 下的迁移与 `chain_tail.py`、相关测试、截图。

## 汇报里要回答的问题

- `combat.description` 的全部读取点，以及这四条文字会出现在哪些界面（在上面的核对结果上补充或更正）。
- 取得"被解除的状态"用了哪种办法，`status_effects.cleanse` 的既有调用（战斗内、`state.py` 第 2316–2319 行）行为是否不变。
- 键摘要和回放指标的结果（改前改后）。
- 改了哪些既有测试的哪些断言（文件:行号），有没有任何断言被放宽。
- 浏览器截图路径，以及 `character.statuses` 前后对比。
- 实施中发现的和规格不符的地方。
