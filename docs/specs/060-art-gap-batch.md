难度 D2 · 执行方 Codex Sol 6.2 medium · 理由：素材清单和规格明确，照 036 的做法批量生成

# 060 美术补缺批次（13 张）

设计负责人已审定（2026-12-14）。本任务只生成候选图并登记，不把图接进游戏。

## 1. 背景
- 054 新增了 9 个道具，没有 `icon`。
- 「勇者の聖剣」（`hero_holy_sword`）借用 `icon_dawn_sword`。
- 两件术式卷轴（`spellbook_lightning`、`spellbook_arcane_lance`，名称是「雷撃の術式巻物」「魔力の槍の術式巻物」）借用 `icon_magic_scroll`。id 里有 spellbook，但它们是卷轴，图也画卷轴。
- NPC `oaksdawn_priest`（礼拝堂の老司祭）没有立绘；敌人 `npc_oaksdawn_priest`（战斗用）的 `image` 为空，战斗时也用这张。

## 2. 现有图的口径

### 图标
- 尺寸 128×128，8 位 RGBA 的 PNG（颜色类型 6，不能是调色板），四角 alpha=0。
- 画风（036 第 2 节）：厚涂、半写实日式幻想、单个物体居中、透明背景、无文字、无边框、光源左上、四周留约 8% 空白。
- 生成时先出大图，再缩到 128×128 并无损压缩。候选文件也是 128×128。
- 视角：武器斜放；药瓶、卷物、素材正面略俯视；防具正面。
- 照这个风格的参考：`client/images/icon_dawn_sword.png`（银剑斜放，金色护手，刃上太阳纹）、`icon_magic_scroll.png`（米色羊皮卷，红蜡封印，红绳）、`icon_herb.png`（绿叶草药）、`icon_holy_water.png`。动手前先用看图工具打开这几张。
- 036 的 prompt 模板（见 `assets/candidates/036/generation.json`、`assets/manifest.json` 里 `icon_*` 条目）：`Use case: stylized-concept. Asset type: one square fantasy inventory item icon, must remain readable at 32px and will be resized to 128x128. ... Single centered object entirely visible with 8 percent empty margins. Actual transparent background with clean alpha. No text, letters, labels, symbols that resemble writing, frame, watermark, person, ground, backdrop, or extra objects. Subject: ...`。照这个模板写，把 Subject 换成下面各项。
- **大小预算（硬约束）**：现有测试要求 `client/images/icon_*.png` 合计小于 2,000,000 字节，现在是 1,705,679 字节。所以本批每个图标候选不超过 22 KB，以后选中的 12 张合计不超过 270 KB。超了先做无损优化；还超就对颜色做轻度量化后仍存成 8 位 RGBA，并在汇报里写明用了什么办法。

### 立绘
- 尺寸 1024×1536（2:3），RGBA PNG，全身，头到脚完整、四周留安全边距。033 / 041 的 prompt 都写 `Portrait 2:3 ... Actual transparent background with clean alpha, no ground plane, no shadow rectangle, no scenery, no white matte`。
- 透明底要干净：`client/images/npc_elder.png`、`npc_robin.png` 是合格的样子（alpha 基本只有 0 和 255，半透明像素约 1–2%）。`npc_liese`、`npc_walter`、`npc_brigitte`、`npc_dragon_knight` 带大片半透明光晕，**不要学它们的底色处理**。
- 参考图：`client/images/npc_elder.png`（老年角色的比例、笔触、干净的透明底）和 `client/images/npc_walter.png`（只借樫の葉と昇る太陽的纹样和白色配色）。prompt 里写明：参考画风和老年角色的比例；不要复制参考图的面孔和服装；要新面孔。

## 3. 图标清单（12 张）

每个图标 2 个候选（`candidate_01.png`、`candidate_02.png`）。候选 02 在构图或角度上变化，不换设定。素材 id 是 `icon_<道具 id>`。

### 3.1 054 新增道具（9 张）

| 素材 id | 道具（剧本文本） | 提示词要点 | 要和谁区分 |
|---|---|---|---|
| `icon_antidote_herb` | 毒消し草：苦みの強い薬草を煎じた丸薬 | 几粒深绿褐色的小丸药堆在一两片干药草叶上；偏暗绿 | `icon_herb`（整株绿草）：本图是丸药，不是整株草 |
| `icon_burn_salve` | 火傷薬：冷たい薬草を練り上げた軟膏 | 小圆陶罐，罐口敞开露出淡青绿色软膏，旁边一片小叶；冷色调 | `icon_mp_potion`、`icon_holy_water`（玻璃瓶）：本图是陶罐软膏 |
| `icon_smelling_salts` | 気付け薬：鋭い香りで意識を研ぎ澄ます薬 | 小玻璃瓶带软木塞，里面淡黄白色液体，瓶口有一缕细细的香气（不要画成文字或符号） | `icon_mp_potion`（蓝）：本图瓶小、液体淡黄白 |
| `icon_panacea` | 万能薬：希少な薬草を調合した霊薬 | 精致细长玻璃瓶，淡金绿色液体，瓶塞带金边，内有细小光点；比其他药瓶更华丽 | `icon_dragon_elixir`、`icon_elixir_*`：先看这些图，避开它们的主色 |
| `icon_blinding_powder` | 目くらまし粉：灰と薬草を混ぜた細かい粉 | 小布袋，袋口敞开，灰绿色粉末撒出一小堆，带一点飞扬的粉尘 | `icon_ash_essence`、`icon_smoke_bomb` |
| `icon_oil_flask` | 油壺：燃えやすい油を詰めた小壺 | 小陶壶，壶口塞着布条，琥珀色的油从壶口渗出，壶身有油光；不要点火 | `icon_fire_dragon_oil`（先看它；本图更朴素，是陶壶） |
| `icon_haze_ball` | 霞玉：白い霞を噴き出す小玉 | 手掌大的小圆玉，表面有细裂纹，白色霞气从缝中渗出、绕玉缭绕 | `icon_smoke_bomb`（先看它；本图是白色霞气，玉质半透明） |
| `icon_purifying_bell` | 清めの鈴：澄んだ音色で穢れを払う鈴 | 小的银制手摇铃，带短绳，表面有淡淡的清光；不要刻字 | `icon_holy_water`、`icon_ruby_charm` |
| `icon_trap_probe` | 探り棒：先端に金具のついた細長い棒 | 细长木杆，一端装金属尖头，斜放；朴素的工具，不是武器 | `icon_dagger`、`icon_thieves_tools`：本图是木杆，不是刃物 |

### 3.2 勇者の聖剣（1 张）
- 素材 id：`icon_hero_holy_sword`。
- 文本：「鉄の剣が真の輝きを取り戻した姿。盟約を乱す者を討つ、聖なる光の刃。」觉醒的叙述是「まばゆい白光が溢れ出し、古い地金を脱ぎ捨てるように」。外观的依据只有这些，没有的细节不要编造。
- 提示词要点：保留「鉄の剣」朴素长剑的轮廓（直刃、简单的十字护手，看得出是那把剑变来的）；刃身是发光的纯白，带暖金色的光晕和细细的光纹；护手和握柄保持简朴，不要繁复的金饰；对角线斜放。
- 区分要明显：`icon_dawn_sword` 是银刃加华丽的金色护手加刃上太阳纹。本图不要太阳纹，不要华丽护手，用"发光的白刃"当主要特征。同时对比 `icon_iron_sword`，看得出血缘，但更亮。

### 3.3 术式卷轴（2 张）
- 素材 id：`icon_spellbook_lightning`、`icon_spellbook_arcane_lance`。
- 两件和 `icon_magic_scroll`（米色羊皮卷、红蜡封、红绳）是同一系列的卷轴：卷法、角度、体量和它一致，靠封蜡颜色、系绳颜色和光效区分。先打开 `icon_magic_scroll.png` 看。
- `icon_spellbook_lightning`（文本：「蒼い電光の術式」）：蓝色封蜡和蓝色系绳，卷轴边缘有细小的苍蓝电弧游走。
- `icon_spellbook_arcane_lance`（文本：「純粋魔力を槍と化す」）：紫色封蜡和紫色系绳，卷轴上方浮着一道细长的枪形紫白光。
- 三者缩到 32 像素时要分得出：红（原有）、蓝加电弧、紫加枪形光。封蜡上不要有像文字的纹样。

## 4. NPC 立绘（1 张，3 个候选）
- 素材 id：`npc_oaksdawn_priest`。
- 剧本文本：「礼拝堂の老司祭」「暁の礼拝堂を守る老司祭」。支线里他收集古战场上倒下士兵的徽章，想把名字送回家人手里；口头语「光のご加護を」。属于暁の守護団的城镇。
- 提示词要点：老年男性司祭，温和、有些疲惫但安稳的表情；白色或象牙色的司祭长袍，带小而克制的金色刺绣（樫の葉と昇る太陽）；不持武器，不要画成骑士；全身站姿，头到脚完整。
- 3 个候选的变化：01 双手捧着几枚旧的士兵徽章，正面；02 一手持念珠、一手半抬作祈祷；03 略侧身，手持一册小祈祷书。
- 外貌细节（发色、胡须等）文本没有规定，由你提议，在汇报里列出。
- 区分：和 `npc_elder`（绿袍老人，持杖）、`npc_walter`（白发骑士）、`npc_liese` 都不能相像：面孔要新，服装是司祭长袍而不是铠甲，没有杖。
- 提示词写法照 033（`Use case: illustration-story ... standing NPC sprite ... Portrait 2:3 ... Actual transparent background with clean alpha ...`）和 041 的"新面孔、不要复制参考图的脸"。
- 尺寸 1024×1536。生图工具不能直接出这个尺寸时，先出最接近的 2:3 再缩放，汇报里写明。

## 5. 流程
1. 候选放 `assets/candidates/060/<素材 id>/candidate_NN.png`（NN 从 01 起）。
2. **不要往 `client/images/` 写任何文件。** 选图由设计负责人做，接进游戏由另一个任务做。你在汇报里为每个素材推荐 1 张并说明理由。
3. 在 `assets/manifest.json` 登记：
   - `images`：每个候选一条（`task: "060"`、`id`、`file`、`generator: "image_gen"`、`generation_date`、`approved: false`、`prompt`、`reference_images`、`use_case`）。格式照 041 的 `npc_dragon_knight` 候选条目。
   - `batches["060"]`：`{task, generator, generation_date, approved: false, candidate_count, icon_count, preview_count, qa: {prompts, sheet, notes}}`。
   - `tasks`：追加 `"060"`。
   - `selections` 不要写，由接线任务写。
   - prompts 另存 `assets/candidates/060/generation.json`（和 036、041 一样）。
   - manifest 必须仍是合法 JSON，UTF-8 无 BOM，已有内容一个字不改。
4. 总览图 `assets/candidates/060/contact_sheet.png`：所有候选拼在一起，每格下方标素材 id 和候选号（Pillow 的 `ImageDraw`，文字写在格子外面）。图标放大到 256 显示，旁边附 32 像素的缩小版，用来检查可读性；立绘缩到约 340×512。底色用中灰加一条深色、一条浅色的对比带，方便看透明边缘。图标按"新增道具 / 聖剣 / 卷轴"分组，立绘单独一行。
5. 临时脚本只放 `assets/candidates/060/_tmp/`，结束前删掉。检查脚本放 `scripts/check_art_060.py`，保留。

## 6. 验收（你自己跑检查脚本）
写 `scripts/check_art_060.py`（Pillow），逐项输出通过 / 不通过，有不通过时退出码非 0：
1. 第 3、4 节全部素材的候选文件都存在（图标各 2、立绘 3）。
2. 图标候选：128×128；8 位 RGBA（PNG 颜色类型 6）；四个角 alpha=0；不透明像素占比在 5%–70%；最外圈 8 像素的带里不透明像素占比低于 2%（物体没有被裁切）；每个文件不超过 22 KB。
3. 立绘候选：1024×1536；RGBA；四个角 alpha=0；不透明像素占比在 15%–60%；半透明像素（alpha 在 8–247）占比低于 8%；有内容的范围距四边至少 16 像素。
4. `assets/manifest.json` 能被 `json.load` 解析；每个候选的 `images` 条目齐全，`approved` 全为 false，`file` 指向的文件存在；`batches["060"]` 和 `tasks` 里的 `"060"` 存在。
5. `client/images/` 里没有新增文件。

脚本判断不了的两项靠你逐张目视，在汇报里写结果：画面里有没有文字或像文字的纹样；每张图和"要和谁区分"一栏里的现有图是否分得清。

## 7. 范围和限制
- 只能改 `assets/` 下的文件，以及新增 `scripts/check_art_060.py`。**不改两份剧本，不改 `host/`，不改 `client/`（包括不往 `client/images/` 放图），不改现有测试和现有脚本。**
- **不要 `git add` / `git commit`。** 本说明里的"提交"指交回汇报。
- 不要调用 `claude` CLI。不要写"验收通过"之类的话：验收由设计负责人做，你只汇报检查脚本的结果。
- 除生图外不联网。不读 `host/prompt/raw/` 和 `host/local_config.json`。
- 不要跑全量 unittest（本机还有别的重活在跑）；只跑你自己的检查脚本。
- 某一张生成失败，或者怎么调都过不了检查：跳过那一张，记进汇报，继续其余的。不要因为一张失败而停下。
- 不要改、不要覆盖任何已有的图。

## 8. 汇报要回答的问题
1. 13 个素材各有几个候选、你推荐哪张、为什么。
2. 生成失败或跳过的素材及原因。
3. 检查脚本的完整输出。
4. 你自己觉得不合格或没把握的图（例如聖剣和 `icon_dawn_sword` 区分不明显、三种卷轴缩到 32 像素难分、立绘有光晕）。
5. 生成时你补充的、文本里没有的外观设定（立绘的发色胡须、道具的颜色等），列清单。
6. 为了压到 22 KB 以内用了什么办法，哪些图用了。

## 不做
- 不改道具数值、剧本文本、提示词；不接线；不出单独的战斗图（立绘兼用）。
- 现有 4 张带光晕的立绘（liese、walter、brigitte、dragon_knight）不在本批处理。
