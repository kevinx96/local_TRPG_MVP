# 论文附录 A 的待定改动（tag `paper-v1` 的候选）

写于 2026-12-14 22:12。这些改动在本地分支 `paper-v1-prep` 上（`33820f3` 之后 6 个提交，头是 `7fe27c5`），**没有推送，也没有合入**，等用户决定 tag 打在哪。下面的引文由脚本从 `git diff 33820f3 7fe27c5` 逐字取出。

## 这个分支改了什么

| 类别 | 内容 |
|---|---|
| 只涉及行尾 | `eval/benchmark/heldout_v3/` 下 8 个文件按原工作目录的字节（CRLF）重新存放；`.gitattributes` 加 2 行，把 `eval/benchmark/intent_v2.jsonl` 固定为 CRLF 检出（仓库里存的内容不变） |
| 新入库 | 附录 A.8 引用的 4 份本地模型对照报告（`eval/reports/006-*-local-compare.md`，各 8 行） |
| 论文文字 | 只改附录 A，共 4 处（+19 行，−2 行），见下 |

实验数据、评测代码、论文正文和各表的数字都没有动。忽略行尾后，与 `33820f3` 有差异的只有 6 个文件。

## 为什么要改

在 `33820f3` 的干净副本上照附录 A 做，有两条命令跑不过，只在原来的工作目录里通过：

- `python -m scripts.eval.heldout verify`：任何新检出的副本都失败（`Locked file changed: preregistration.json`）。`LOCK.json` 记的是 CRLF 文件的哈希，仓库里存的是 LF。
- IAA 评分：LF 检出（Linux、macOS 的默认）下失败（`Frozen benchmark changed`），同一类原因。

另外，附录引用的 4 份报告没有入库；附录列的一条"生成"命令会直接覆盖已复核的入库文件；附录对"没有缓存时会怎样""哪些重放现在还能做"说得不够具体，其中一处与实测不符。

## 附录文字的 4 处改动

### 1. 附录 A 开头，新增（原文第一段之后）

> 本文对应的仓库状态是 tag `paper-v1`，复现请在该 tag 的检出副本上进行。此后开发分支会继续修改引擎与剧本，预注册校验（A.7 的 `heldout verify`）在开发分支上不保证通过。
>
> 没有缓存时各命令的表现如下。核对在 Windows 上进行：以两种行尾设置各检出一份 tag 的干净副本（`core.autocrlf=true`；`core.autocrlf=false` 加 `core.eol=lf`，后者检出的文件与 Linux、macOS 默认设置下的逐字节相同），没有在真实的 Linux 上运行过。
>
> | 命令 | 没有缓存时 |
> |---|---|
> | `heldout audit`、`heldout verify`（A.7） | 正常运行并通过 |
> | IAA 评分（A.7） | 正常运行，输出与 `eval/reports/paper-iaa.json` 相同 |
> | `scripts.eval.compare`（A.4），对象为汇总报告已入库的运行（`eval/reports/<run_id>.json`） | 正常运行 |
> | `scripts.eval.run`（A.4） | 退出码为 0，但全部条目记为 skipped，不产生分数 |
> | `paired_stats --paper`、`paper_table3`（A.5） | 报错退出（`no cache entries match any known prompt; cannot replay`） |
>
> 持有缓存与逐条运行记录时的实测结果：A.4 中冻结 benchmark 的六种命令（P1、P2 各取 dev 与 test，另两个变体取 dev）所需的缓存条目齐全（各 194 或 292 条全部命中）；其中 P1 的 dev 实际重放过一次，S0+S1 为 95.4%（185 条）、S3 为 1 条，与表 5 相同；A.5 的两条命令重新运行后，`eval/reports/paper-table3-v12.md` 与入库版本相同，`eval/reports/paper-paired-stats.md` 除报告中记录的 HEAD 提交号一行外与入库版本相同；A.4 中当前剧本版与补充集的三条命令不能重放（见该处的注释）。
>

### 2. A.1 表「补充集 / 当前剧本版」一行

改前：

> `eval/candidates/intent_v2_scenario.jsonl` / `eval/candidates/intent_v2_current.jsonl`（生成：`python -m scripts.eval.benchmark_v2_current`）

改后：

> `eval/candidates/intent_v2_scenario.jsonl` / `eval/candidates/intent_v2_current.jsonl`（初稿由 `python -m scripts.eval.benchmark_v2_current` 生成，入库的是其后经复核的版本。该命令不带参数，直接写入同一路径，会覆盖入库文件：486 条的 `label_status` 变回 `needs_review`，其中 6 条的 gold 与入库版本不同。复现时不要运行）

### 3. A.1 表新增一行「行尾与原始字节哈希」

> `LOCK.json`、`sample_key.json` 的 `v2_sha256`、各运行报告的 `cases_sha256` 记录的都是运行时工作文件的原始字节哈希。实验在 Windows 上进行，其中 `eval/benchmark/intent_v2.jsonl` 与 E9 的锁定文件（用例文件 `cases.jsonl` 除外）当时为 CRLF 行尾。E9 的这些文件提交进仓库时经过了 git 的行尾转换（CRLF→LF；commit `e412668`、`216f99e`、`0adca91`），所以在 tag 之前的仓库状态上，除原工作目录外的检出副本不能通过 `heldout verify`（在修正之前的 commit `33820f3` 上以上述两种行尾设置实测）。tag `paper-v1` 做了两处只涉及行尾的修正。其一，把 `eval/benchmark/heldout_v3/` 下 8 个文件按原工作目录中的字节重新存放，与仓库此前的版本相比只有行尾不同：`preregistration.json`、`PREREGISTRATION.md`、`slots.jsonl` 的哈希由此与 `LOCK.json` 的记录相符，`LOCK.json` 的哈希与正式运行记录中的 `lock_sha256` 相符；`TOOLING_NOTE.md` 与 `formal/` 下的 3 个文件没有可对照的哈希记录，一并按原工作目录的字节存放；`cases.jsonl` 本身一直是 LF，不在其内。其二，用 `.gitattributes` 把 `eval/benchmark/intent_v2.jsonl` 固定为 CRLF 检出（仓库内存放的内容不变），使 IAA 评分在各平台都能通过其一致性检查

### 4. A.4 代码块里的一行注释

改前：

```
# 当前剧本版（<V> 为 guard_sequence_item 或 guard_sequence）与补充集（guard_claims）；剧本或系统改动后缓存可能部分失效
```

改后：

```
# 当前剧本版（<V> 为 guard_sequence_item 或 guard_sequence）与补充集（guard_claims）。这三条是实跑当时的命令，依赖当时的剧本。
# 剧本此后的改动使它们的缓存键全部失效：在 tag paper-v1 上即使持有缓存也是 0 命中（486、486、50 条全部 skipped），不能重放。
# 这些运行的结果只保留在已入库的汇总报告 eval/reports/<run_id>.json 中
```

## 核对过什么，没核对什么

- 在 `7fe27c5` 的两种干净副本上（Windows 式行尾；`core.autocrlf=false` 加 `core.eol=lf`）：`heldout verify` 退出码 0，`heldout audit` 退出码 0，IAA 评分退出码 0 且输出与 `eval/reports/paper-iaa.json` 相同，检出后 `git status` 干净。对照 `33820f3`：两种副本上 `heldout verify` 都是退出码 2。
- 附录新表（改动 1）的每一行，由另一个代理在 `0c84238`（本分支的第 4 个提交，之后两个提交只改论文文字）的两种副本上逐行重跑过，全部相符。
- 带缓存的结果（改动 1 的最后一段）在 `0c84238` 上实测；六种冻结重放命令的缓存条目是否齐全，在主目录用"只算缓存键"的办法核对（主目录的引擎和评测代码与本分支相同）。
- **没有在真实的 Linux 或 macOS 上运行过。** LF 副本是在 Windows 上用等效的 git 设置检出的。
- `59246f2`、`7fe27c5` 两个提交改的文字，没有再经过独立复核。

## 本地怎么看

```powershell
git diff 33820f3 paper-v1-prep -- docs/research/paper-academic-v1.md
```

```powershell
git diff --ignore-cr-at-eol --stat 33820f3 paper-v1-prep
```
