# 060b 新素材接线

难度 D3 · 执行方 Claude Opus 子代理 · 理由：要动两份剧本、图标登记表和写死数量的测试，normal 专用道具的图标现有测试覆盖不到，改错不容易发现。

## 背景

060 批次生成了 13 个素材的候选，设计负责人已选图（见下）。这个任务把选中的图接进游戏：复制到 `client/images/`，写进两份剧本，更新登记表、清单和测试。

现状（已核实）：

- `items[]` 里 9 个 054 道具没有 `icon` 字段：`antidote_herb`、`burn_salve`、`smelling_salts`、`panacea`、`blinding_powder`、`oil_flask`、`haze_ball`、`purifying_bell`、`trap_probe`。
- `hero_holy_sword` 现在借用 `/static/images/icon_dawn_sword.png`；`spellbook_lightning`、`spellbook_arcane_lance` 借用 `/static/images/icon_magic_scroll.png`。
- 这 12 个道具都带 `difficulty_only`（normal 专用）。`tests/test_item_icons.py` 现在是在 baby 难度下算登记表的，所以它们不在表里。
- `npcs[]` 的 `oaksdawn_priest` 没有 `image` 字段；`enemies[]` 的 `npc_oaksdawn_priest` 的 `image` 是空字符串。其他 NPC 的写法是 `"image": "/static/images/npc_elder.png"`，战斗用的敌人条目用同一张（例：`npc_liese`）。
- `tests/test_item_icons.py` 的约束：`client/images/icon_*.png` 的文件集合必须等于登记表；每张 128×128、8 位 RGBA；合计小于 2,000,000 字节（现在 78 个、1,705,679 字节）；`len(shared) == 78`；`apply()` 幂等且只改图标字段。

## 选图（设计负责人 2026-12-14）

来源目录 `assets/candidates/060/<素材 id>/candidate_NN.png`。

| 素材 | 选 | 素材 | 选 |
|---|---|---|---|
| `icon_antidote_herb` | 01 | `icon_haze_ball` | 01 |
| `icon_burn_salve` | 01 | `icon_purifying_bell` | 01 |
| `icon_smelling_salts` | 02 | `icon_trap_probe` | 01 |
| `icon_panacea` | 01 | `icon_hero_holy_sword` | 01 |
| `icon_blinding_powder` | 01 | `icon_spellbook_lightning` | 01 |
| `icon_oil_flask` | 02 | `icon_spellbook_arcane_lance` | 02 |

`npc_oaksdawn_priest`：**05**（返工后的候选 04–06 里选的；01–03 不采用）。

## 要做的

1. 把选中的候选原样复制为 `client/images/icon_<id>.png`（12 个）和 `client/images/npc_oaksdawn_priest.png`。不重新压缩、不改尺寸。
2. 两份剧本（`dragon_rpg.json`、`dragon_rpg_hybrid.json`）写入：
   - 9 个 054 道具的 `icon`：`/static/images/icon_<id>.png`；
   - `hero_holy_sword`、`spellbook_lightning`、`spellbook_arcane_lance` 的 `icon` 改成各自的新图标；
   - `npcs[oaksdawn_priest].image` 和 `enemies[npc_oaksdawn_priest].image`：`/static/images/npc_oaksdawn_priest.png`。
   
   **不许手改剧本**。沿用 `scripts/scenario/item_icons.py` 现有的做法，或新写一个幂等的迁移；用哪种由你定，在汇报里说明理由。
3. 迁移链重放之后这些字段不能丢。先查清哪些较早的迁移会重建这些道具或重写它们的 `icon`（例如 049 给聖剣写的是 dawn_sword 的图标），再决定是改源头的值，还是在链的末尾补一步并更新重放顺序的清单。要求：按文档的顺序完整重放一遍之后，字段和上面第 2 条一致；再跑一次不产生任何变化。
4. 图标登记表和测试：
   - 登记表要包含这 12 个新图标。
   - `tests/test_item_icons.py` 要能覆盖 normal 专用道具：断言"图标文件集合 == 所有难度下登记的图标的并集"。数量从 78 改为 90。合计小于 2,000,000 字节的上限**不许放宽**。
   - 新增断言：normal 难度下这 12 个道具的 `icon` 是各自的新文件，文件存在；`oaksdawn_priest` 的 NPC 和敌人条目的 `image` 相同且文件存在。
5. `assets/manifest.json`：照现有批次的写法登记这 13 个选中项（`selections`，以及 `client/images/` 里新文件对应的条目）。`approved` 保持 `false`（最终批准是用户的事）；如果现有测试要求在用的图必须有某种审核状态，照现有"已选用、未批准"的写法，并在汇报里说明。
6. 截图（放 `eval/reports/screens/060/`，真实引擎、normal 难度）：
   - 一张背包或商店界面，12 个新图标都在画面里（不够一屏就分两张）；
   - 一张战斗里使用道具的界面，至少出现 3 个新图标；
   - 一张老司祭的对话场景，一张以他为敌人的战斗界面。
   
   用现有的截图脚本做法（参考 `scripts/screenshot_*.py`），脚本入库，跑完确认无头浏览器已退出。

## 不做的

- 不改 `host/` 下任何 `.py`（论文的冻结校验会对它们做哈希）。某一项不改 `host/` 就做不了：跳过，写进汇报。
- 不改任何数值，不动 baby 的冻结快照和 golden。
- 不改其他图片，不动 `assets/candidates/` 里的候选。
- 不跑全量 unittest（主对话合入时统一跑）。

## 验证（单进程）

- `python -m unittest tests.test_item_icons -q`，以及会重放迁移链、检查剧本同步、检查素材清单的现有测试（自己搜出来，列在汇报里）。
- `python scripts/check_art_060.py`
- `node --check client/app.js`
- 迁移链重放两遍，第二遍 `git status` 无变化。

## 提交

在本分支提交，只 `git add` 具体文件，提交说明加 `[工程]` 前缀。不要 push。

## 汇报要回答

1. 13 个素材各自接到了哪里；图标合计字节数。
2. 剧本字段是用哪种方式写入的；迁移链重放怎么保证不丢。
3. 改了哪些现有测试和写死清单，各自的原因；有没有放宽任何断言。
4. `approved` 和审核状态最后怎么写的。
5. 各项验证的命令和结果。
6. 截图路径；你觉得不好看或拿不准的地方。
7. 提交号。
