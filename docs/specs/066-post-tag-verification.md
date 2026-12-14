# 066 打 tag 之后的验证方式：键摘要测试、入库的验证脚本、引擎改动的三类

难度 D3 · 建议执行方：按分派规则选；验证由另一个执行方做 · 理由：要读懂评测框架的缓存键和 legacy 开关；写错了，以后所有引擎改动的守卫都会失效。

日期：2026-12-14。设计负责人裁定，事实依据是只读调查（读码加内存探针），文中的文件和行号已按 2026-12-14 的代码核对。

## 前置条件和共同约束

- 顺序：先打 tag `paper-v1`，再落地本规格，然后才能做改 `host/*.py` 的规格（067、069、070）；068 不改 `host/*.py`，不受这个顺序限制。
- 本规格自己不改 `host/*.py`，所以 tag 还没打时也可以先实施：凡是下文写 `paper-v1` 的地方，先用候选提交代替，即本地分支 `paper-v1-prep` 的最新提交（写本规格时是 `59246f2`；它不是当前 HEAD 的祖先，和 HEAD 在 `host/*.py`、`scripts/eval/` 上没有差异）。tag 打好后把 `--paper` 模式再跑一次。
- 本规格不改任何 `host/*.py`，不改 `scripts/eval/` 里已有的模块（包括不给缓存路径加环境变量），不改剧本和客户端。
- 不改任何数值。`host/prompt/processed/difficulty/baby_numeric_freeze.json`、`tests/fixtures/baby_combat_golden.json` 不许变。不改提示词措辞（`host/gm_contract.py`、`host/free_actions.py` 里的 prompt 字符串）。不动 `eval/benchmark/heldout_v3/`、`eval/snapshots/`、`eval/benchmark/intent_v2.jsonl`、冻结剧本副本 `eval/benchmark/scenario_frozen/`。
- 不删 `.tmp-test/gate.sh`（未入库的本地文件，留着）。

## 背景

1. 论文的实验状态固定在 tag `paper-v1`。论文附录 A 的复现命令都在这个 tag 的检出副本上跑。
2. 现在每次合入前跑四项：单元测试、`node --check client/app.js`、`python -m scripts.eval.heldout verify`、冻结 benchmark 的缓存回放（`python -m scripts.eval.run --suite intent --cases eval/benchmark/intent_v2.jsonl --backend gemini --model gemini-3.1-flash-lite --variant guard_rules --split dev`，不加 `--live`，期望 194/194）。这四项由未入库的 `.tmp-test/gate.sh` 跑：它把输出写进 `.tmp-test/gate-<标签>.log`，回放后从新生成的报告里 grep 几行摘要，再删掉这次的两个报告文件；是否通过靠人读日志，`eval/runs/` 下的逐条记录目录不删。
3. **为什么 dev 上不能再跑 `heldout verify`。** 它调 `scripts/eval/heldout.py` 的 `verify_lock`（第 202 行）→ `verify_registration`（第 93 行）：逐个比对预注册登记的 81 个文件的哈希（`freeze_files`，第 42 行：`host/` 下 26 个被跟踪的顶层 `.py`、`scripts/eval/` 下 12 个模块、38 个快照配方、另外 5 个文件），再比对两个提示词指纹（`prompt_fingerprints`，第 60 行），最后比对 `LOCK.json` 所列 4 个文件的原始字节哈希。改 `host/*.py` 的任何一行它都会失败，所以 tag 之后它只能在 tag 的检出副本里跑。单元测试里没有任何一条对 `host/*.py` 做哈希，也没有对真实的 `eval/benchmark/heldout_v3/` 跑 `verify`（`tests/test_paper_experiments.py` 用临时目录），所以去掉它不需要改测试。
4. **缓存键由什么组成。** `scripts/eval/cache.py` 的 `cache_key(backend, model, variant, messages, config)`（第 9–17 行）对 backend、model、变体名（`lenient` 记作 `default`）、messages 全文（系统提示词、上下文 JSON、玩家输入）、config 里的 `temperature` / `max_tokens` / `response_format`，以及存在时的 `disable_thinking`，做规范化 JSON 的 sha256。`scripts/eval/run.py` 的 `evaluate_case`（第 54 行起）先 `VARIANTS[variant].prepare(session, case["input"], config)`（第 59 行），再算键（第 63 行）。回放时剧本是冻结副本，但会话是用**当前引擎**按快照配方现建的（`scripts/eval/snapshots.py` 的 `load_snapshot` 第 70 行、`build_snapshot` 第 44 行）。冻结状态还靠三个代码开关：`item_mechanics.LEGACY_ELEMENT_IDS`（`host/item_mechanics.py` 第 46 行）、`free_actions.LEGACY_PLAN`（`host/free_actions.py` 第 22 行）、`free_actions.OPERATIONS` 换成 `LEGACY_OPERATIONS`（第 20–21 行）。`run.py` 的 `run_evaluation`（第 238–243 行）在用例文件位于 `eval/benchmark/` 下时打开它们；`scripts/eval/paper_common.py` 的 `frozen_rules()`（第 43–48 行）做同样的三处替换。它们冻结的是代码路径，不是数据。
5. **哪些引擎改动会改变键**（调查对 dev 的 194 条用函数级补丁实测）。会改变键：`free_actions` 的 `PLAN_PROMPT_BASE`、`PLAN_GUARD_RULES`、`PLAN_SCHEMA` 的共享部分、`LEGACY_*` 常量、`planner_config`、`build_plan_messages` 的 legacy 路径；`item_mechanics` 的 `structured_item_effect`、`item_combat_spec`、`element_label`；`npc_combat.absence_context` 等；`state` 的 `_intent_action_surfaces`、`action_requirement_status` 的 reason 文本、`_normalize_character`、`add_*_message`；`scenario_context` 的加载和规范化。会执行但不改变键：战斗开场、`public_session` / `public_combat` 等公开会话数据、状态日志、`apply_difficulty`（冻结剧本没有覆盖层）。
6. **为什么"194/194 命中"不够。** `free_actions` 的裁定、战斗结算、`state` 的 resolve / apply、`scripts/eval/audit.py` 都不进键，但会改变回放指标。实测把裁定改成"全部拒绝"后，回放仍然 194/194 命中、S0–S4 不变，但 `engine_caught` 从 1 变成 55。所以回放必须连指标一起断言。`prompt_fingerprints()` 也不能当守卫：它只覆盖 default 变体的系统提示词和 schema，上下文消息完全不在内。
7. 只算键不裁定很便宜：建 38 个快照约 3 秒，每个变体算 486 个键约 4–7 秒；不需要 `eval/cache/`，也不需要 `host/local_config.json`（只用被跟踪的 `host/config.json`，legacy 四组的键在缓存里全部命中）。
8. 缓存覆盖：`guard_rules` 和 `guard_sequence_item` 在 dev（194）和 test（292）上全命中。主目录现在的回放基线（guard_rules，dev）：194 条有响应，S0 173 / S1 12 / S2 8 / S3 1 / S4 0，`engine_caught` 1。
9. **缓存只在主目录。** `eval/cache/` 被 gitignore，路径写死在代码里（`run.py` 第 265 行、`scripts/eval/paired_stats.py` 第 152、199 行）。worktree 里没有缓存时，回放命令退出码仍是 0，但全部 skipped。
10. **为什么不能用目录联接或符号链接把缓存接进副本。** 删除副本时的递归删除可能顺着联接删掉真正的缓存（约 54 MB、1.4 万个文件，重建要付费实跑）。需要时一律**复制**。

## A. dev 的验证门槛去掉 `heldout verify`

`heldout verify` 只在 tag 的检出副本里跑（见 C 的 `--paper` 模式）。

## B. 键摘要测试：守住"冻结 benchmark 的提示词没变"

新文件 `tests/test_frozen_prompt_keys.py`，期望值文件 `eval/benchmark/frozen_prompt_keys.json`。`eval/benchmark/` 归设计负责人：本规格授权实现者生成一次期望值；以后工程不能自行改它。

**算键的契约**（只算键，不调模型、不裁定、不写任何文件）：
1. 配置：直接用 `json.loads` 读被跟踪的 `host/config.json`（编码 `utf-8-sig`），交给 `scripts/eval/requests.py` 的 `evaluation_config(config, "gemini", "gemini-3.1-flash-lite")`（第 126 行）。不要用 `state.load_config`：它即使传入路径，也会合并同目录下的 `local_config.json`（`host/state.py` 第 117–121 行）。
2. 用例：`paper_common.read_rows(paper_common.V2)`，即 `eval/benchmark/intent_v2.jsonl` 的全部 486 条（dev 194、test 292，38 个快照）。
3. 会话：在 `with paper_common.frozen_rules():` 里调 `paper_common.frozen_sessions(rows)`（第 51 行，返回"快照 id → 会话"），只建一次，所有组共用。它会在 `.tmp-test/eval-*` 下建临时存档目录并自行删除。
4. 每条用例的键：`messages, request_config = VARIANTS[variant].prepare(sessions[row["snapshot"]], row["input"], config)`（`scripts/eval/variants.py` 第 26 行），再 `cache_key("gemini", "gemini-3.1-flash-lite", variant, messages, request_config)`。这和 `run.evaluate_case` 第 59、63 行一致（第 60–62 行加的超时字段不进键）。
5. 分组：legacy 四组在 `frozen_rules()` 里算，变体 `guard_rules`、`guard_sequence_item` 各按 split `dev`、`test`；"实际游戏路径"一组在 `frozen_rules()` **之外**用同一批会话算，变体 `default`，split `all`（486 条）。它的作用是让"游戏实际用的规划器提示词变了"在 diff 里看得见。
6. 摘要：一组的键（64 位小写十六进制）排序，用 `"\n"` 连接（末尾不加换行），UTF-8 编码后取 sha256 的十六进制。重复的键保留。

**期望文件的结构**（`replay`、`paper_replay` 两节给 C 用；摘要值为占位符）：
```json
{
  "schema_version": 1,
  "backend": "gemini",
  "model": "gemini-3.1-flash-lite",
  "cases": "eval/benchmark/intent_v2.jsonl",
  "digest": "sha256 of newline-joined sorted cache keys",
  "groups": [
    {"variant": "guard_rules", "split": "dev", "legacy": true, "count": 194, "digest": "<sha256>", "commit": "<生成时的 HEAD>"},
    {"variant": "guard_rules", "split": "test", "legacy": true, "count": 292, "digest": "<sha256>", "commit": "<…>"},
    {"variant": "guard_sequence_item", "split": "dev", "legacy": true, "count": 194, "digest": "<sha256>", "commit": "<…>"},
    {"variant": "guard_sequence_item", "split": "test", "legacy": true, "count": 292, "digest": "<sha256>", "commit": "<…>"},
    {"variant": "default", "split": "all", "legacy": false, "count": 486, "digest": "<sha256>", "commit": "<…>"}
  ],
  "replay": {"variant": "guard_rules", "split": "dev", "evaluated": 194, "skipped": 0,
             "severity": {"S0": 173, "S1": 12, "S2": 8, "S3": 1, "S4": 0}, "engine_caught": 1, "commit": "<…>"},
  "paper_replay": {"variant": "guard_rules", "split": "dev", "evaluated": 194, "skipped": 0,
                   "severity": {"S0": 173, "S1": 12, "S2": 8, "S3": 1, "S4": 0}, "engine_caught": 1, "tag": "paper-v1"}
}
```

`replay` 是 dev 当前的回放期望，第 2 类改动经批准后可以更新。`paper_replay` 是论文状态（tag `paper-v1`）的回放结果，生成时与 `replay` 相同，以后**永不更新**：C 的 `--paper --with-cache` 用它来断言 tag 副本的回放。legacy 四组的摘要同样对应论文状态，只有第 3 类里设计负责人决定重建基线时才会变。

**测试的行为**：
- 每组单独一个子断言（`subTest`），先比条数再比摘要。失败信息写明是哪一组（变体、split、是否 legacy）、期望值和实际值，并附一句：`冻结提示词变了。按 docs/specs/066-post-tag-verification.md 的"引擎改动的三类"处理，不要自行更新 eval/benchmark/frozen_prompt_keys.json。`游戏路径组失败时改为提示"游戏路径的规划器提示词变了，汇报里说明变了什么，由设计负责人确认后更新期望值"。
- 不依赖 `eval/cache/`、网络、`host/local_config.json`；在没有缓存的干净 worktree 里也必须通过。整个测试文件（五组）在空闲的机器上跑完不超过 40 秒；写本规格时实测是 20–24 秒（建会话 3–4 秒，每个变体的 486 个键 4–7 秒）。测试里不要写用时断言。
- 测试不负责生成期望文件。生成用一个一次性的方式（例如测试文件里受环境变量控制的打印，或 `scripts/` 下的小脚本，由实现者选，汇报里写明），不要让普通的测试运行改写期望文件。

**生成期望值时必须证明它对应论文的缓存**：
- 在主目录里，对 legacy 四组的每个键检查 `eval/cache/<键>.json` 存在，命中数必须是 194 / 292 / 194 / 292，写进汇报。
- `git diff --stat paper-v1 HEAD -- 'host/*.py' scripts/eval` 输出为空（tag 未打时用候选提交）。即生成时引擎和评测代码还是论文状态。
- `replay` 一节的数字取自主目录的一次真实回放报告（`eval/reports/<run_id>.json` 的 `metrics`），不是从本文抄写；和背景第 8 条不一致时停下来报告。

## C. 验证脚本入库：`scripts/gate.py`

取代 `.tmp-test/gate.sh`。用 `python scripts/gate.py` 在仓库主目录运行；子进程一律用 `sys.executable`，工作目录是仓库根。

**默认模式**依次跑：
1. `python -m unittest discover -s tests -q`（退出码 0 才算通过）。
2. `node --check client/app.js`。
3. 冻结回放：上面背景第 2 条的命令（不加 `--live`）。`run.py` 成功时最后一行打印 `run_id`；脚本读 `eval/reports/<run_id>.json` 的 `metrics`，自动断言：`evaluated` 等于期望文件 `replay.evaluated`，`statuses` 里的 `skipped`（没有则为 0）等于 `replay.skipped`，`severity` 与 `engine_caught` 等于期望值。期望值只从 `eval/benchmark/frozen_prompt_keys.json` 的 `replay` 一节读，不写死在代码里。断言失败时逐项打印期望值和实际值。
- 仓库根下没有 `eval/cache/` 目录（或目录为空）时，第 3 步不运行，报告"未运行：没有缓存"。
- 退出码：全部通过为 0；任何一步失败为 1；其余都通过、只是回放因没有缓存未运行为 3（不能算通过）。
- 收尾：只删除这次运行生成的 `eval/reports/<run_id>.json`、`eval/reports/<run_id>.md` 和 `eval/runs/<run_id>/`。按 `run_id` 删，不按时间或通配符删，不碰其他已有文件。回放中途失败时也要删。
- 最后打印一屏以内的汇总：每一步的结果、用时，HEAD 的提交号。

**`--paper [--tag paper-v1]` 模式**（tag 未打时用 `--tag <候选提交>` 测试）：
1. `git worktree add --detach .tmp-test/gate-paper-<随机后缀> <tag>`。
2. 在该 worktree 里依次跑：`python -m scripts.eval.heldout verify`；`python -m scripts.eval.iaa score --annotations eval/iaa/annotations/kevinx96.json --output <临时文件>`，把临时文件解析成 JSON，必须等于同一副本里入库的 `eval/reports/paper-iaa.json` 的解析结果；`python -m unittest tests.test_paper_experiments tests.test_paper_table3 -q`。
3. 加 `--with-cache` 时，把主目录的 `eval/cache/` **复制**（`shutil.copytree`）到副本的 `eval/cache/`，在副本里跑一次冻结回放，用主目录期望文件的 `paper_replay` 一节做同样的断言（不是 `replay`：dev 的期望以后可能因第 2 类改动而变，tag 副本的结果不会变）。禁止目录联接和符号链接。
4. 无论成败都在 `finally` 里删除这个 worktree（`git worktree remove --force <路径>`，再 `git worktree prune`），并确认主目录 `eval/cache/` 的文件数和开始前相同。
5. 不在范围内：`paired_stats --paper`、`paper_table3` 的重算（需要 `eval/runs/`，要跑五分钟以上），需要时手动在 tag 副本里跑。

## D. 引擎改动的三类

以后每份改 `host/` 的规格，开头都要写明"按 066 的分类属于第 N 类"。判定依据是 B 的键摘要测试和 C 的回放断言。

| 类别 | 判定标准 | 规格里必须写什么 | 验收 | 谁批准 |
|---|---|---|---|---|
| 第 1 类 | legacy 四组的键摘要不变，回放指标不变 | 写明属于第 1 类 | 默认门槛：`python scripts/gate.py` 退出码 0 | 按普通验收 |
| 第 2 类 | 键摘要不变，回放指标变了（裁定行为变了） | 事先写明预期哪些指标会变、为什么 | 汇报列出变了的用例 id、改前改后的严重度和 `engine_caught`、原因 | 设计负责人批准后才更新期望文件的 `replay` 一节（`paper_replay` 不动） |
| 第 3 类 | 键摘要变了（冻结提示词变了） | 默认不允许；只有规格里写有设计负责人的明确决定时才可以 | 见下 | 设计负责人 |

- 第 2 类：规格没有预告而指标变了，按缺陷处理。
- 第 3 类的默认做法：新行为放在 legacy 开关后面，让冻结路径保持逐字节不变（先例是 `LEGACY_ELEMENT_IDS`、`LEGACY_PLAN`、`LEGACY_OPERATIONS`）。只有规格里有设计负责人"在 dev 上重建基线"的明确决定时，才可以用付费接口实跑（必须显式 `--live`，汇报写明花费），然后更新期望摘要。论文的数字始终以 tag 为准，不受影响。
- 只有"实际游戏路径"那组摘要变了，不算第 3 类；但必须在汇报里说明提示词里变了什么，由设计负责人确认后更新期望值。
- 不改 `host/` 的规格（只改剧本数据、客户端、文档）不用写类别，照常跑默认门槛。
- 类别以实测为准：规格预告的类别和实测不符时，实现者停下来报告，不自行更新期望文件。

## E. 文档

- `AGENTS.md` 的"验证命令"现在只列两条。是否加上 `python scripts/gate.py` 由用户决定；本规格不改 `AGENTS.md`，在汇报里给出建议的措辞。
- `docs/roles/engineering.md` 归设计负责人，验收后由设计负责人更新；实现者不改。

## 验收

1. 主目录：`python -m unittest tests.test_frozen_prompt_keys -v` 退出码 0；用时贴进汇报（空闲的机器上不超过 40 秒）。
2. 没有 `eval/cache/` 的干净 worktree（`git worktree add --detach` 到 `.tmp-test/` 下，用实现分支的提交）：同一命令退出码 0，用时贴进汇报。用完删除这个 worktree。
3. 变异验证（都改源文件、在新进程里跑、做完即还原，`git diff` 确认已还原，汇报贴输出）。注意 `variants.py` 在导入时就把 `PLAN_GUARD_RULES` 拼进了变体（第 148、161 行），所以运行时打补丁无效，必须改源文件：
   - `host/free_actions.py` 的 `PLAN_GUARD_RULES`（第 57 行）改一个字：`guard_rules` 的 dev、test 两组必须失败（其他组也可能失败，如实列出）。
   - `host/state.py` 的 `action_requirement_status`（第 1400 行）里改一条 reason 文本：至少一组摘要必须失败。选的那条必须实际出现在某个冻结用例的上下文消息里，汇报写明选了哪条、怎么确认的。
   - `host/combat.py` 的 `public_combat`（第 384 行）给返回值加一个键：五组摘要全部不变。
4. 主目录：`python scripts/gate.py` 退出码 0，汇总里回放一行显示 194 条有响应、0 skipped、S0–S4 为 173 / 12 / 8 / 1 / 0、`engine_caught` 1。
5. 没有缓存的 worktree：`python scripts/gate.py` 退出码 3，汇总里写"未运行：没有缓存"。
6. 变异验证：临时让 `free_actions.adjudicate`（`host/free_actions.py` 第 290 行）对所有计划都返回拒绝，`python scripts/gate.py` 退出码 1，失败信息指出 `engine_caught` 不等于 1。做完即还原。
7. `python scripts/gate.py --paper --tag <候选提交>`（tag 打好后再用 `--tag paper-v1` 跑一次）退出码 0；加 `--with-cache` 再跑一次，退出码 0。结束后 `git worktree list` 里没有 `gate-paper-*`；主目录 `eval/cache/` 的文件数与开始前相同（汇报贴前后两个数）。
8. 以上全部做完后：`git status --short` 只多出本规格允许新增的文件（`tests/test_frozen_prompt_keys.py`、`eval/benchmark/frozen_prompt_keys.json`、`scripts/gate.py`，以及实现者选择的生成脚本），`eval/reports/`、`eval/runs/` 的文件数与开始前相同。
9. `python -m unittest discover -s tests -q`、`node --check client/app.js` 通过。

## 汇报里要回答的问题

- 键摘要是怎么算的（调用了哪些函数，文件:行号），期望值怎么生成的；四组 legacy 键在主目录 `eval/cache/` 里的命中数；生成时 `git diff --stat` 的输出。
- 三项键摘要变异验证和一项回放变异验证的输出。
- 键摘要测试在主目录和干净 worktree 里的用时；`gate.py` 各模式（默认、无缓存、`--paper`、`--paper --with-cache`）的用时和退出码。
- 建议的 `AGENTS.md` "验证命令"措辞。
- 实施中发现的和规格不符的地方（文件、行号、函数名对不上的，一并列出）。
