# 064 咒具商人：补上"拿了不付"的两个漏洞

设计负责人，2026-12-14。事实依据：`.tmp-test/064r/` 的两轮调查（真实引擎实跑）。

## 问题

夜路地（`alley_night`）的咒具交易本来只有两个结局：付代价，或者反悔并打亡霊主宰ゼボク（Boss，不能逃跑，输了是坏结局）。现在有两条路可以白拿咒具：

1. 接受咒具（当场装备）之后，直接用 `leave_night_alley` 回城。按钮、地图移动、自由输入都走得通。之后永远不用付。
2. 把商人当普通 NPC 攻击。他的 NPC 形态只有 24 点 HP，还能逃跑；打赢后咒具保留，付代价和反悔两个选项消失。

另外，勇者如果背包里没有鉄の剣，`pay_curse_price_hero` 照样能执行，什么都不扣。

## 要做的（两份剧本都改，用一个新的迁移脚本 `scripts/scenario/merchant_bargain_064.py`，接在 `chain_tail.TAIL` 的最后）

### A. 交易未了结时出不了路地

"未了结"指：`curse_bargain_pending` 为真，且 `curse_price_paid`、`defeated_zebok`、`npc_gone_suspicious_merchant` 都不为真。

- `leave_night_alley` 加可见条件，未了结时不显示：
  `"visible_requirements": {"any": [{"not_flag": "curse_bargain_pending"}, {"flag": "curse_price_paid"}, {"flag": "defeated_zebok"}, {"flag": "npc_gone_suspicious_merchant"}]}`
  其他字段和效果不动。
- 同一地点新增一个只用来说明原因的禁用行动 `leave_night_alley_blocked`，紧跟在 `leave_night_alley` 后面：
  - 按钮文字、`preview`、`risk`、`portrait_image` 照抄 `leave_night_alley`。
  - `"enabled": false`，`"disabled_reason": "代価を払うか、取引を反故にするまで、商人が路地の出口を塞いでいる。"`（写法参照 `oaksdawn_wall` 的 `oaksdawn_east_pass`）。
  - 没有效果，没有 `intent_keywords`，没有 `guidance`，没有 `npc_id`。
  - 只在未了结时显示：`"visible_requirements": {"all": [{"flag": "curse_bargain_pending"}, {"not_flag": "curse_price_paid"}, {"not_flag": "defeated_zebok"}, {"not_flag": "npc_gone_suspicious_merchant"}]}`
  - 为什么不直接给 `leave_night_alley` 加 `requirements`：调查实测，flag 类条件不满足时引擎把按钮显示成「？？？」和通用理由，自己写的理由出不来。
- 四个 `accept_curse_offer_<职业>` 的 `preview` 改成（四个相同）：
  「受け取った後に代価を求められる。決着がつくまで路地からは出られない」
  先把规则告诉玩家，不让人吃暗亏。

### B. 商人不能被当作普通 NPC 攻击

- `/npcs/suspicious_merchant/npc_combat/category` 改成 `"protected"`（和 `old_soldier_ghost`、`ignis_calm` 同类），加：
  `"blocked_text": "刃を向けた瞬間、商人の輪郭が夜の闇に溶けるように揺らいだ。斬りかかっても、手応えがあるとは思えない。"`
- 他是亡霊主宰的伪装，24 点 HP 被打死本来就和设定不符。想打他只有反悔这一条路。`npc_combat` 里其他字段留着不删。

### C. 勇者付代价要真的有剑

- `pay_curse_price_hero` 加 `"requirements": {"has_item": "鉄の剣"}`。没有剑时按钮禁用（引擎自动给理由），只能反悔开打。

## 不改的

- 不清 `curse_bargain_pending`（古戦場的入场事件和后日谈在读它）。
- `grave_chapel` 那条催债的入场事件留着。改完之后正常游戏走不到它，不用删。
- 付代价、反悔、战斗、奖励、后日谈的效果和文本都不动。hybrid 的预制回合不动。
- 不改 `host/*.py`；`baby_numeric_freeze.json`、normal 覆盖层、`overlay_revision.json` 不变。

## 验收（用真实引擎，四个职业，两份剧本）

- G1 接受之后：可见的行动里有 `pay_curse_price_<职业>`、`betray_cursed_merchant`、禁用的 `leave_night_alley_blocked`（理由逐字等于上面那句），没有 `leave_night_alley`。用 id 执行 `leave_night_alley`、地图移动回城，都被拒绝，位置和 flag 不变。
- G2 以下状态 `leave_night_alley` 照常可见可用、去向和现在一样，`leave_night_alley_blocked` 不出现：从没听过提议；听了没接受；付了代价后回到夜路地；反悔并打赢后回到夜路地；`returned_to_capital` 为真（去 `festival_town`）。
- G3 未了结时付代价和反悔都能执行（没有无路可走的状态）。勇者拿掉鉄の剣后：付代价的按钮禁用，反悔可用。
- G4 攻击商人：得到 B 的 `blocked_text` 原文，没有确认框、没有战斗、没有 `npc_gone_suspicious_merchant`。听提议、接受、买鳞片、看破照常。其余 NPC 的类别一个不变（改动前后逐个比较）。
- G5 模拟器不受影响：`scripts/balance/` 里没有新行动的 id；normal 的 P3 × 四职业，商人分支取付代价和反悔各 n=30，以及覆盖变体 merchant、optional_areas × 四职业各 n=30，改动前后逐局结果相同。058 的三条模拟器约束仍然成立。
- G6 迁移连跑两遍无变化；整条迁移链重放后和入库的剧本一致；两份剧本的这几处逐字段相同。改动的 JSON 路径只属于 A、B、C。
- G7 测试：新增 `tests/test_merchant_bargain_064.py` 覆盖 G1–G4、G6。写死清单的既有测试可以扩充，不许放宽；唯一允许改期望值的是"商人的类别从 killable 变 protected"这一处。必须跑的既有测试：`tests/test_state.py`、`test_castle_town`、`test_dragon_story`、`test_benchmark_pinning_and_secrets`、`test_rewards_battlefield`、`test_story_polish_058`、`test_npc_combat`、`test_choice_visibility`、`test_playtest_fixes`、`test_ch3_routes`、062 和 063 的测试、所有调用 `chain_tail` 的测试、名字以 `test_difficulty` 开头的测试。
- G8 `node --check client/app.js`。

## 汇报

15 行以内：改了哪些 JSON 路径；G1–G6 各自的结果；改了哪些既有测试、为什么；测试条数；提交号；和规格有出入的地方。
