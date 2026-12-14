难度 D2 · 执行方 Codex Sol 6.2 medium · 理由：素材清单和规格明确，照 036 的做法批量生成

# 060 美术补缺批次（13 张）

草稿，待设计负责人审。标「待定」的地方写了依据和备选，不是已定。

## 1. 背景
- 054 新增了 9 个道具，没有 `icon`。
- 「勇者の聖剣」（`hero_holy_sword`）借用 `icon_dawn_sword`；魔導書两本（`spellbook_lightning`、`spellbook_arcane_lance`）借用 `icon_magic_scroll`。
- NPC `oaksdawn_priest`（礼拝堂の老司祭）没有立绘；敌人 `npc_oaksdawn_priest`（战斗用）的 `image` 为空，战斗时也用这张。
- 两份剧本（`dragon_rpg.json`、`dragon_rpg_hybrid.json`）里这些对象的名称、说明文本完全相同。

## 2. 现有图的口径（已用 Read 看过 + PIL 量过）

### 图标
- 尺寸 128×128，RGBA PNG，四角 alpha=0（量过 `icon_dawn_sword`、`icon_magic_scroll`、`icon_herb`、`icon_holy_water`、`icon_smoke_bomb`、`icon_fire_dragon_oil`、`icon_grimoire` 全部如此）。
- 画风（036 第 2 节）：厚涂、半写实日式幻想、单个物体居中、透明背景、无文字、无边框、光源左上、四周留约 8% 空白。
- 生成时先出大图，再缩到 128×128 并无损压缩。036 的做法是不留大图；本批要保留候选（见第 5 节），候选文件也是 128×128。
- 视角：武器斜放；药瓶、卷物、素材正面略俯视；防具正面。
- 照这个风格的参考：`icon_dawn_sword.png`（银剑斜放，金色护手，刃上太阳纹，暖白高光）、`icon_magic_scroll.png`（米色羊皮卷，红蜡封印，红绳）、`icon_herb.png`（绿叶草药）、`icon_grimoire.png`（深蓝皮封面、金角饰、紫宝石、书签，斜置的书，是本批魔導書的最近参照）。
- 036 的 prompt 模板（见 `assets/candidates/036/generation.json`、`manifest.json` 里 `icon_*` 条目）：`Use case: stylized-concept. Asset type: one square fantasy inventory item icon, must remain readable at 32px and will be resized to 128x128. ... Single centered object entirely visible with 8 percent empty margins. Actual transparent background with clean alpha. No text, letters, labels, symbols that resemble writing, frame, watermark, person, ground, backdrop, or extra objects. Subject: ...`。照这个模板写，把 Subject 换成下面各项。

### 立绘
- 尺寸 1024×1536（2:3），RGBA PNG，全身，头到脚完整、四周留安全边距。033 / 041 的 prompt 都写 `Portrait 2:3 ... Actual transparent background with clean alpha, no ground plane, no shadow rectangle, no scenery, no white matte`。
- 透明底处理，量到的现状有两种（需设计负责人知道）：
  - 干净 alpha：`npc_elder`、`npc_robin`（alpha 只有 0 和 255 两档，半透明像素约 1–2%）。
  - 带大片半透明光晕：`npc_liese`、`npc_walter`、`npc_brigitte`、`npc_dragon_knight`（半透明像素 38–59%，完全不透明像素约 0%，Read 打开时背景呈黑色渐变光晕）。这是 033 / 041 生成物的现状，不应当作新图的标准。
  - 本批验收按「干净 alpha」要求（见第 6 节）。
- 参考图（待定）：
  - 首选 `client/images/npc_elder.png`（老人、长袍、杖，干净 alpha，同样是老年 NPC 的体态与笔触）+ `client/images/npc_walter.png`（樫と太陽の紋章、白い外套的暁の守護団配色与纹样，但它有光晕，只借设计，不借底色处理）。
  - 备选：`npc_robin.png`（033 spec 指定的 alpha 参考）。
  - 依据：033、041 都以 `npc_robin`、`npc_blacksmith`、`npc_walter` 为参考；老司祭是老人，`npc_elder` 体态最接近。参考图在 prompt 中要明确写：「参考画风和老年角色的比例；不要复制其面孔与服装」，并要求新面孔（041 对 npc_dragon_knight 的做法）。

## 3. 清单（13 张）

通用：每个图标 2 个候选（`candidate_01.png`、`candidate_02.png`），立绘 3 个候选。候选 02 / 03 在构图或角度上变化，不换设定。

### 3.1 054 新增道具图标（9 张，素材 id 即 `icon_<道具id>`，选中的复制为 `client/images/icon_<道具id>.png`）

| 素材 id | 道具（剧本文本） | 提示词要点 | 要和谁区分 |
|---|---|---|---|
| `icon_antidote_herb` | 毒消し草：苦みの強い薬草を煎じた丸薬 | 几粒深绿褐色的小丸药堆在一两片干药草叶上；偏暗绿，带一点点毒消的青 | `icon_herb`（整株绿草）：本图是「丸药」不是整株草 |
| `icon_burn_salve` | 火傷薬：冷たい薬草を練り上げた軟膏 | 小圆陶罐，罐口敞开露出淡青绿色软膏，旁边一片小叶；冷色调 | `icon_mp_potion`、`icon_holy_water`（玻璃瓶）：本图是陶罐软膏，偏冷色 |
| `icon_smelling_salts` | 気付け薬：鋭い香りで意識を研ぎ澄ます薬 | 小玻璃瓶带软木塞，里面淡黄白色液体，瓶口有一缕细细的香气（不要画成文字或符号） | `icon_mp_potion`（蓝）、`icon_herb`：本图瓶小、液体淡黄白 |
| `icon_panacea` | 万能薬：希少な薬草を調合した霊薬 | 精致细长玻璃瓶，虹彩般的淡金绿液体，瓶塞带金边，内有细小光点；比其他药瓶更华丽 | `icon_dragon_elixir`、`icon_elixir_*`：先看这些图，避开它们的主色 |
| `icon_blinding_powder` | 目くらまし粉：灰と薬草を混ぜた細かい粉 | 小布袋或纸包，袋口敞开，灰绿色粉末撒出一小堆，并有一点飞扬的粉尘 | `icon_ash_essence`（灰）、`icon_smoke_bomb` |
| `icon_oil_flask` | 油壺：燃えやすい油を詰めた小壺 | 小陶壺，壺口塞着布条，琥珀色的油从壺口渗出，壺身有一点油光；不要点火 | `icon_fire_dragon_oil`（先看它；本图要更朴素、是陶壺） |
| `icon_haze_ball` | 霞玉：白い霞を噴き出す小玉 | 手掌大的小圆玉，表面有细裂纹，白色霞气从缝中渗出、绕玉缭绕 | `icon_smoke_bomb`（先看它；本图是白色霞气，玉质偏半透明） |
| `icon_purifying_bell` | 清めの鈴：澄んだ音色で穢れを払う鈴（accessory） | 一个小铜或银制手摇铃，带短绳或环，表面有淡淡的清光；不要刻字 | `icon_holy_water`、`icon_ruby_charm`（饰品类的视角和大小感） |
| `icon_trap_probe` | 探り棒：先端に金具のついた細長い棒 | 细长木杆，一端装金属尖头，斜放；朴素的工具，不是武器 | `icon_dagger`、`icon_thieves_tools`：本图是木杆而不是刃物 |

### 3.2 勇者の聖剣（1 张）
- `icon_hero_holy_sword`；选中后复制为 `client/images/icon_hero_holy_sword.png`。
- 文本：「鉄の剣が真の輝きを取り戻した姿。盟約を乱す者を討つ、聖なる光の刃。」（来自 `awakening_origin`：觉醒前是 `iron_sword`，觉醒叙述「まばゆい白光が溢れ出し、古い地金を脱ぎ捨てるように」）。外观的依据只有这些文本，`docs/design/holy-sword-texts-draft.md` 里没有外观细节，没有的细节不要编造。
- 提示词要点：保留「鉄の剣」的朴素长剑轮廓（直刃、简单十字护手，让人认得出是那把剑变来的）；刃身是发光的纯白，带暖金边的光晕和细细的光纹，光感强过 `icon_dawn_sword`；护手和握柄保持简朴，不要繁复金饰；对角线斜放。
- 区分（要明显）：`icon_dawn_sword` 是银色刃加金色繁复护手加刃上太阳纹。本图不要太阳纹、不要金色华丽护手；用「发光的白刃」当主要特征。同时对比 `icon_iron_sword`，保持可辨认的血缘但更亮。
- 注意：剧本里 `ignores_resistance`（无视耐性）等数值效果不用画出来。

### 3.3 魔導書 2 本（2 张）
- `icon_spellbook_lightning`、`icon_spellbook_arcane_lance`；复制到 `client/images/` 同名。
- 注意：剧本里这两件的名字叫「雷撃の術式巻物」「魔力の槍の術式巻物」，说明文是「古い羊皮紙」「巻物」，而本批要求图是「书」。这是设计负责人的决定（按 spec 要求照做）；提请注意：图是书、文本是卷轴，名称与文本是否同步改由设计负责人另定，本任务不改文本。
- 共同点（两本是同一系列）：厚重的小型魔导书，斜置，皮封面，金属包角，一条书签；体量和 `icon_grimoire` 接近。
- `icon_spellbook_lightning`：封面深蓝黑底，蒼い電光（锯齿状闪电纹路）自封面中央迸出，边缘蓝白电弧；金属件偏银。（文本：「蒼い電光の術式」）
- `icon_spellbook_arcane_lance`：封面深紫底，中央是一支由纯粹魔力凝成的光之长枪的抽象纹样（发光的长枪形状，贯穿封面）；金属件偏金。（文本：「純粋魔力を槍と化す」）
- 区分：和 `icon_magic_scroll`（卷轴，红封蜡）、`icon_grimoire`（蓝皮，金角，紫宝石）区分：两本都不要用 grimoire 那样的月形或宝石饰；两本之间靠主色（蓝黑加电光 对 深紫加金色光枪）和封面图案区分，缩到 32px 时也要能分得出。

## 4. NPC 立绘（1 张，3 个候选）
- 素材 id：`npc_oaksdawn_priest`；选中后复制为 `client/images/npc_oaksdawn_priest.png`（敌人 `npc_oaksdawn_priest` 战斗时用同一张，不另出图）。
- 剧本文本：「礼拝堂の老司祭」「暁の礼拝堂を守る老司祭」；任务线里他收集古战场倒下士兵的徽章、想把名字送到家人手中；说「光のご加護を」，战败文本「祈りの言葉を最後まで言えずに、祭壇の前に倒れた」。场景是 `bg_oaksdawn_chapel`（暁の礼拝堂，高窗朝光与祭坛）。属于暁の守護団的城镇。
- 提示词要点：老年男性司祭，温和、有点疲惫但安稳的表情；白色或象牙色的司祭长袍，带一点暁の守護団的樫の葉と昇る太陽的刺绣（金色、小而克制，别画成武将）；手里捧着几枚旧的兵士徽章或一串念珠（二选一，候选之间可以变化）；不持武器；全身站姿，头到脚完整。不要写成骑士。外貌细节（发色、胡须等）文本没有规定，由生成方提议，汇报里列出，设计负责人审。
- 3 个候选的变化：01 双手捧徽章，正面；02 一手持念珠、一手半抬作祈祷；03 略侧身，手持一册小祈祷书。
- 区分：和 `npc_elder`（绿袍老人，持杖）、`npc_walter`（白发骑士）、`npc_liese` 都不能相像：面孔要新，服装是司祭长袍而不是铠甲，没有杖。
- 参考图（待定，见第 2 节）：`client/images/npc_elder.png`、`client/images/npc_walter.png`。
- 提示词写法照 033：`Use case: illustration-story ... standing NPC sprite ... Portrait 2:3 ... Actual transparent background with clean alpha, no ground plane, no shadow rectangle, no scenery, no white matte ...`，以及 041 的「新面孔、不要复制参考图的脸」。
- 尺寸待定：用 1024×1536（和现有全部 NPC 立绘一致）。无备选，除非生图工具不能直接出此尺寸；那样就先出最接近的 2:3 再缩放，汇报里写明。

## 5. 流程
1. 候选放 `assets/candidates/060/<素材id>/candidate_NN.png`（NN 从 01 起）。图标候选已是 128×128；立绘候选 1024×1536。
2. 每个素材自选 1 张，复制到 `client/images/<素材id>.png`（图标文件名 `icon_<id>.png`，立绘 `npc_oaksdawn_priest.png`）。选中不代表通过，设计负责人会重新选。
3. 在 `assets/manifest.json` 登记：
   - `images`：每个候选一条（`task: "060"`、`id`、`file`、`generator: "image_gen"`、`generation_date`、`approved: false`、`prompt`、`reference_images`、`use_case`），选中的 `client/images/...` 一条另加 `source_candidate` 和 `selection_reason`。格式照 041 的 `npc_dragon_knight` 条目。
   - `selections`：每个素材一条（`task`、`id`、`file`、`candidates`、`selected_candidate`、`approved: false`、`note`）。
   - `batches["060"]`：`{task, generator, generation_date, approved:false, candidate_count, icon_count, preview_count, qa:{prompts, sheet, notes}}`。
   - `tasks`：追加 `"060"`。
   - 保存 prompts 到 `assets/candidates/060/generation.json`（和 036、041 一样）。manifest 必须仍是合法 JSON，UTF-8 无 BOM，保留已有内容不改。
4. 总览图：`assets/candidates/060/contact_sheet.png`，所有候选拼在一起，每格下方标「素材 id」和「候选号」（用 Pillow 的 `ImageDraw` 加说明文字；字体选支持日文或至少 ASCII 的系统字体，Windows 有微软雅黑/Meiryo 可用）。图标放大到 256 以上显示，旁边附 32px 缩小版，用来检查可读性；立绘缩放到约 340×512。图标按「新增道具 / 圣剑 / 魔導書」分组，立绘单独一行。总览图只供审阅，文字写在格子外面。
5. 临时脚本放 `scripts/` 以外的临时位置（例如 `assets/candidates/060/_tmp/`，汇报时说明保留还是删除）；也可以放 `scripts/`，但本任务写的脚本只限于图的处理和检查。

## 6. 验收（Codex 自己跑检查脚本）
写一个 Pillow 脚本（建议 `scripts/check_art_060.py`，Windows 下 `python scripts/check_art_060.py`），输出每项通过 / 不通过，不通过时退出码非 0：
1. 第 3、4 节全部素材的候选文件都存在（图标各 2、立绘 3），`client/images/` 里 13 个选中文件都存在。
2. 图标（候选和选中）：128×128，模式 RGBA，四个角 alpha=0；整体不能是全透明或全不透明（不透明像素占比 5%–70%）；边缘 8 像素带里不透明像素占比低于 2%（物体没有被裁切）。
3. 立绘：1024×1536，RGBA，四个角 alpha=0；不透明像素占比 15%–60%；**半透明像素（alpha 在 8–247）占比低于 8%**（避免像 liese、walter 那样的大片光晕；干净 alpha 的 `npc_elder`、`npc_robin` 约 1–2%）；alpha 外框不贴图边（外框距四边至少 16 像素）。
4. 画面没有文字：脚本无法自动判断，靠 Codex 逐张目视检查，在汇报里写「已逐张看过，无文字 / 以下有」。生成时 prompt 已写 no text。
5. `assets/manifest.json` 能被 `json.load` 解析；13 个素材的 `selections` 条目、每个候选的 `images` 条目齐全，`approved` 全为 false；每条 `file` 指向的文件存在。
6. `client/images/icon_*.png` 总大小：Codex 报告增加量（原有 036 约 1.4MB，tests 里有总量上限 2MB；本批增量大约 13 个图标内不应超出，超了要在汇报里写明，不要自己压或删旧图）。
7. 修改范围检查：`git status` 显示只有 `assets/`、`client/images/`（和脚本）有变动；两份剧本、`host/`、`client/` 下的代码没动。

## 7. 范围和限制（给 Codex 的固定提醒）
- 只能改 `assets/`、`client/images/`，以及自己的临时脚本 / 检查脚本。**不改两份剧本、不改 `host/`、不改 `client/` 的代码**；把图接进游戏（写 `icon` 字段、`npc_oaksdawn_priest.image`）由别的任务做。
- **不要 `git add` / `git commit`**。本说明里说的「提交」指交回汇报。
- 不要调用 `claude` CLI，不要写「验收通过」之类的话（验收由设计负责人做；你只汇报检查脚本的结果）。
- 除生图外不联网。不读 `host/prompt/raw/` 和 `host/local_config.json`。
- 某一张生成失败就跳过那一张、记进汇报、继续其余的；不要因为一张失败而停下。
- 不要改已有图，不要覆盖已有的 `client/images/` 文件（本批全是新文件名，若发现重名先停下写进汇报）。
- 总览图和脚本不要提交进 `client/images/`。

## 8. 汇报要回答的问题
1. 每张图（13 个素材）各有几个候选、选了哪张、为什么选。
2. 生成失败或跳过的素材及原因。
3. 检查脚本的运行结果（完整输出）。
4. 你自己觉得不合格或没把握的图（比如圣剑与 `icon_dawn_sword` 区分不明显、两本魔導書缩到 32px 难分、立绘有光晕）。
5. 生成时自己补充的、文本里没有的外观设定（立绘的发色胡须、道具的颜色等），列清单。
6. 实际使用的参考图，和第 2 节的预案是否一致。

## 不做
- 不改道具数值、剧本文本、提示词；不接线；不出战斗图（立绘兼用）。

## 设计负责人要定的事（草稿备注）
1. 立绘参考图：`npc_elder` + `npc_walter`（预案）还是 `npc_robin`。
2. 现有 liese / walter / brigitte / dragon_knight 立绘的半透明光晕是否要另开任务修；本批验收已按干净 alpha 要求。
3. 魔導書的名称和说明文本（现为「術式巻物」「羊皮紙」「巻物」）是否改成「書」，与图一致。
4. 圣剑图标要「亮白发光的朴素剑」（预案）还是「华丽圣剑」。
