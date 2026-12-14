"""052 normal hard-gate check over one measurement_v3 JSON (M1, M3, M4, M9).

Thresholds and accepted exceptions come from docs/specs/052-normal-numbers.md
(rulings of 052a / 052b / 052c / 052c2 / 052c3-final); line references are in the
comments. Soft metrics are printed only.

Exit codes, in priority order:
  2  bad input: unreadable, wrong structure, non-numeric / out-of-range value, unknown
     encounter_class, required key missing (without --allow-empty), or nothing checked.
  3  INCONCLUSIVE: top-level n or probe_n is below the 052 acceptance sample (500 / 500)
     or unreadable. Always 3, even when entries fail (they are still listed, tagged low-n).
  1  formal sample size and at least one uncovered failure.
  3  formal sample, no failure, but --allow-empty left coverage PARTIAL.
  0  formal sample, every hard entry passed or is covered by an exception.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

EPS = 1e-12
CHARACTERS = ("hero", "cleric", "mage", "thief")
COVERAGE_PATH = Path(__file__).with_name("gate_052_coverage.json")

# M1: P0a / P0b completion (052 L51; targets p0_max 0.05, mage_max 0.15). Other archetype
# rows in the same metric are judged by the same 5% limit.
M1_MAX, M1_MAGE_MAX = 0.05, 0.15
M1_REQUIRED = tuple(f"{a}/{c}" for a in ("P0a", "P0b") for c in CHARACTERS)
# M3: P0b Boss sustain S < 0.5 (052 L52). A null value (no incoming damage) fails, as in metrics_v2.
M3_MAX = 0.5

# M4: heuristic_v3 only (052 L412); Boss <= 14 (L53), Draco two-phase <= 30 (052 L430),
# optional content soft <= 18 (052 L414); optional = cave_* / goblin_fort* prefix, as in metrics_v3.
M4_LIMIT, M4_DRACO_LIMIT, M4_OPTIONAL_LIMIT = 14, 30, 18
M4_OPTIONAL = ("merchant_battle",)
OPTIONAL_PREFIX = ("cave_", "goblin_fort")
# (encounter, character|None, archetype|None) -> (max median, reason, source). None = any.
M4_EXCEPTIONS = {
    ("goblin_fort_fourth", "mage", None): (15, "边界例外", "052 L401"),
    ("dragon_valley_loc", "hero", None): (15, "Ignis 勇者边界例外", "052 L416"),
    ("draco_battle", None, "checkpoint"): (31, "ドラコ checkpoint 边界例外", "052 L444/L457"),
    ("cave_prism_tree", "hero", "P3"): (22, "可选内容例外", "052 L455"),
    ("merchant_battle", "hero", None): (26, "可选内容例外", "052 L443/L456"),
    ("merchant_battle", "mage", None): (38, "可选内容例外", "052 L443/L456"),
    ("merchant_battle", "thief", None): (20, "可选内容例外", "052 L443/L456"),
}

# M9: four-class mean (052 L396), bands trash/elite/boss (L54), optional +0.05 (Q5, L370),
# boundary tolerance 0.01 for every encounter, stacked on the optional +0.05
# (052 L431; same reading as metrics_v3.py), tutorial exempt (L386).
M9_BANDS = {"trash": (0.10, 0.15), "elite": (0.18, 0.25), "boss": (0.28, 0.35)}
M9_TOLERANCE, M9_OPTIONAL_EXTRA = 0.01, 0.05
M9_EXEMPT = {"dark_forest_loc"}
M9_STRICT = {"valley_ledge"}  # 052 L442: must be back in the elite band, no tolerance.
# Only accepted easy-side exception: 052 L458 (final ruling). Floor = 052c3 measured mean
# 0.109519 (eval/reports/052-normal-tuning.md, M9 table) minus 0.01.
M9_EASY = {"mansion_corridor": 0.0995}

SOFT_CLEAR = {"P1": (0.15, 0.35), "P2": (0.55, 0.75), "P3": (0.80, 1.0)}  # 052 L57–L59
SOFT_CLASS_SPREAD_PP = 20  # 052 L71; mage excluded (Q16, L378)

# Reference sample of the 052 acceptance runs (eval/reports/052-normal-tuning.md L10, 052c3 final).
REFERENCE_N, REFERENCE_PROBE_N = 500, 500
# Route archetypes judged by heuristic_v3 (P0 uses probe policies) x classes: each cell needs >=1 M4 row.
ROUTE_ARCHETYPES = ("P1", "P2", "P2s", "P3")

PASS, EXC, FAIL, UNV, REP = "pass", "exception", "FAIL", "unverified", "report"
GATES = ("M1", "M3", "M4", "M9")


class GateError(Exception):
    pass


def _num(value: Any, where: str, lo: float | None = None, hi: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise GateError(f"{where}: expected a number, got {value!r}")
    if not math.isfinite(value):
        raise GateError(f"{where}: not finite ({value!r})")
    if (lo is not None and value < lo) or (hi is not None and value > hi):
        raise GateError(f"{where}: {value!r} outside [{lo}, {hi}]")
    return value


def _str(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise GateError(f"{where}: expected a non-empty string, got {value!r}")
    return value


def _rows(data: dict[str, Any], identifier: str) -> list[tuple[str, dict[str, Any]]]:
    metrics = data.get("metrics", [])
    if not isinstance(metrics, list):
        raise GateError(f"metrics: expected a list, got {type(metrics).__name__}")
    found = [(i, m) for i, m in enumerate(metrics) if isinstance(m, dict) and m.get("id") == identifier]
    if any(not isinstance(m, dict) for m in metrics):
        raise GateError("metrics: every entry must be an object")
    if not found:
        return []
    index, metric = found[0]
    value = metric.get("value")
    if not isinstance(value, list):
        raise GateError(f"metrics[{index}]({identifier}).value: expected a list, got {type(value).__name__}")
    out = []
    for n, row in enumerate(value):
        if not isinstance(row, dict):
            raise GateError(f"{identifier}.value[{n}]: expected an object")
        out.append((f"{identifier}.value[{n}]", row))
    return out


def is_optional(encounter: str) -> bool:
    return encounter in M4_OPTIONAL or (encounter.startswith(OPTIONAL_PREFIX) and encounter != "goblin_fort_fourth")


def check_m1(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for where, row in _rows(data, "M1"):
        arch, char = _str(row.get("archetype"), where + ".archetype"), _str(row.get("character"), where + ".character")
        value = _num(row.get("value"), where + ".value", 0, 1)
        limit = M1_MAGE_MAX if char == "mage" else M1_MAX
        out.append(dict(gate="M1", key=f"{arch}/{char}", cov=f"{arch}/{char}", value=value,
                        threshold=f"<={limit}", status=PASS if value <= limit + EPS else FAIL))
    return out


def check_m3(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for where, row in _rows(data, "M3"):
        char, enc = _str(row.get("character"), where + ".character"), _str(row.get("encounter"), where + ".encounter")
        comp = _str(row.get("companion"), where + ".companion")
        value = row.get("value", "<missing>")
        if value is not None:
            value = _num(value, where + ".value", 0)
        ok = value is not None and value < M3_MAX
        out.append(dict(gate="M3", key=f"{char}/{enc}/{comp}", cov=f"{char}/{enc}", value=value, n=row.get("n"),
                        threshold=f"<{M3_MAX}", status=PASS if ok else FAIL,
                        note="" if value is not None else "无敌方伤害，S 无定义"))
    return out


def check_m4(data: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    out, probes = [], 0
    for where, row in _rows(data, "M4"):
        arch, char = _str(row.get("archetype"), where + ".archetype"), _str(row.get("character"), where + ".character")
        enc, policy = _str(row.get("encounter"), where + ".encounter"), _str(row.get("policy"), where + ".policy")
        median = _num(row.get("median"), where + ".median", 0)
        if policy != "heuristic_v3":
            probes += 1
            continue
        optional = is_optional(enc)
        limit = M4_DRACO_LIMIT if enc == "draco_battle" else M4_OPTIONAL_LIMIT if optional else M4_LIMIT
        status, note = (PASS, "") if median <= limit else (FAIL, "")
        if status == PASS and optional and median > M4_LIMIT:
            status, note = EXC, f"可选内容软上限 {M4_OPTIONAL_LIMIT}（052 L414）"
        if status == FAIL:
            for (e, c, a), (cap, reason, source) in M4_EXCEPTIONS.items():
                if e == enc and c in (None, char) and a in (None, arch) and median <= cap:
                    status, note = EXC, f"{reason}（上限 {cap}，{source}）"
                    break
        out.append(dict(gate="M4", key=f"{arch}/{char}/{enc}", cov=f"{arch}/{char}/{enc}", value=median, n=row.get("n"),
                        threshold=f"<={limit}", status=status, note=note))
    return out, probes


def check_m9(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for where, row in _rows(data, "M9"):
        enc = _str(row.get("encounter"), where + ".encounter")
        cls = _str(row.get("encounter_class"), where + ".encounter_class")
        if cls not in M9_BANDS:
            raise GateError(f"{where}.encounter_class: unknown class {cls!r} (expected one of {sorted(M9_BANDS)})")
        ratio = _num(row.get("ratio"), where + ".ratio", 0)
        samples = row.get("characters", [])
        if not isinstance(samples, list) or any(not isinstance(s, dict) for s in samples):
            raise GateError(f"{where}.characters: expected a list of objects")
        chars = {_str(s.get("character"), where + ".characters[].character") for s in samples}
        complete = len(chars) == 4 if samples or "complete" not in row else bool(row["complete"])
        lo, hi = M9_BANDS[cls]
        thr = f"[{lo},{hi}]"
        entry = dict(gate="M9", key=enc, cov=enc, value=ratio, threshold=thr, n=len(samples) or None)
        optional = enc.startswith(OPTIONAL_PREFIX) and enc != "goblin_fort_fourth"
        tol = 0 if enc in M9_STRICT else M9_TOLERANCE
        if enc in M9_EXEMPT:
            status, note = REP, "教程战豁免（052 L386）"
        elif not complete:
            status, note = UNV, "缺快照，未验证（052 L397）"
        elif lo <= ratio <= hi:
            status, note = PASS, ""
        elif enc in M9_STRICT:
            status, note = FAIL, "必须落带，无例外"
        elif optional and hi < ratio <= hi + M9_OPTIONAL_EXTRA + tol + EPS:
            status, note = EXC, f"可选内容 +{M9_OPTIONAL_EXTRA}（Q5）"
        elif lo - tol - EPS <= ratio <= hi + tol + EPS:
            status, note = EXC, f"边界 ±{M9_TOLERANCE}（052 L431）"
        elif enc in M9_EASY and ratio < lo and ratio >= M9_EASY[enc] - EPS:
            status, note = EXC, f"偏易软例外，下限 {M9_EASY[enc]}（052 L458）"
        else:
            status = FAIL
            note = "偏难待报告" if ratio > hi else (f"低于例外下限 {M9_EASY[enc]}" if enc in M9_EASY else "偏易且无例外")
        out.append({**entry, "status": status, "note": note})
    return out


def soft_report(data: dict[str, Any]) -> list[str]:
    lines = []
    rates = defaultdict(dict)
    rows = data.get("rows", [])
    if not isinstance(rows, list):
        raise GateError("rows: expected a list")
    for n, row in enumerate(rows):
        if not isinstance(row, dict):
            raise GateError(f"rows[{n}]: expected an object")
        if "archetype" in row and "completion_rate" in row:
            rates[_str(row["archetype"], f"rows[{n}].archetype")][_str(row.get("character"), f"rows[{n}].character")] = \
                _num(row["completion_rate"], f"rows[{n}].completion_rate", 0, 1)
    for arch, (lo, hi) in SOFT_CLEAR.items():
        cells = rates.get(arch, {})
        text = " ".join(f"{c}={v:.1%}" for c, v in sorted(cells.items())) or "无数据"
        mark = "" if cells and all(lo <= v <= hi for v in cells.values()) else "  [超出]"
        lines.append(f"原型通关率 {arch} 目标[{lo:.0%},{hi:.0%}]: {text}{mark}")
    p2 = {c: v for c, v in rates.get("P2", {}).items() if c != "mage"}
    if p2:
        spread = (max(p2.values()) - min(p2.values())) * 100
        lines.append(f"职业差 P2（不计魔法使い）{spread:.1f}pp 目标<={SOFT_CLASS_SPREAD_PP}pp"
                     + ("" if spread <= SOFT_CLASS_SPREAD_PP else "  [超出]"))
    for identifier in ("M1'", "M12"):
        metric = next((m for m in data["metrics"] if m.get("id") == identifier), None)
        lines.append(f"{identifier}: " + (f"status={metric.get('status')} meets_target={metric.get('meets_target')}" if metric else "无数据"))
    return lines


def collect(data: Any) -> tuple[dict[str, list[dict[str, Any]]], int]:
    if not isinstance(data, dict):
        raise GateError(f"top level: expected an object, got {type(data).__name__}")
    if data.get("difficulty") != "normal" or data.get("measurement_scope") != "052":
        raise GateError("expected a normal --tuning-052 measurement (difficulty=normal, measurement_scope=052)")
    m4, probes = check_m4(data)
    return {"M1": check_m1(data), "M3": check_m3(data), "M4": m4, "M9": check_m9(data)}, probes


def load_coverage(path: Path) -> dict[str, list[str]]:
    try:
        cov = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GateError(f"coverage list unreadable ({path}): {error}")
    if not isinstance(cov, dict) or any(not isinstance(cov.get(g), list) for g in ("M3", "M4", "M9")):
        raise GateError(f"coverage list {path}: needs list fields M3, M4, M9")
    return {"M1": list(M1_REQUIRED), **{g: [str(k) for k in cov[g]] for g in ("M3", "M4", "M9")}}


def run(data: Any, allow_empty: bool = False, coverage: dict[str, list[str]] | None = None) -> tuple[int, list[str]]:
    coverage = coverage if coverage is not None else load_coverage(COVERAGE_PATH)
    groups, probes = collect(data)
    lines, failed = [], False
    missing, new_keys = {}, {}
    for gate in GATES:
        present = {e["cov"] for e in groups[gate]}
        missing[gate] = [k for k in coverage[gate] if k not in present]
        new_keys[gate] = len(present - set(coverage[gate]))
    present_cells = {tuple(e["key"].split("/")[:2]) for e in groups["M4"]}
    missing["M4"] += [f"route:{a}/{c}" for a in ROUTE_ARCHETYPES for c in CHARACTERS if (a, c) not in present_cells]
    top_n, top_probe = data.get("n"), data.get("probe_n")
    informal = not all(isinstance(v, (int, float)) and not isinstance(v, bool) and v >= ref
                       for v, ref in ((top_n, REFERENCE_N), (top_probe, REFERENCE_PROBE_N)))
    tag = " (low-n)" if informal else ""
    if not allow_empty:
        gaps = [f"{g}:{k}" for g in GATES for k in missing[g]]
        if gaps:
            raise GateError(f"{len(gaps)} required key(s) missing: " + ", ".join(gaps[:20]) + (" ..." if len(gaps) > 20 else ""))
    if all(not groups[g] for g in GATES):
        raise GateError("every gate is empty; nothing was checked")
    for gate in GATES:
        entries = groups[gate]
        counted = [e for e in entries if e["status"] in (PASS, EXC, FAIL)]
        if not counted and not allow_empty:
            raise GateError(f"{gate}: no entries checked")
        lines.append(f"== {gate}: checked {len(counted)}, pass {sum(e['status'] == PASS for e in counted)}, "
                     f"exception {sum(e['status'] == EXC for e in counted)}, fail {sum(e['status'] == FAIL for e in counted)}"
                     f", min row n {min([e['n'] for e in entries if isinstance(e.get('n'), (int, float))], default='-')}"
                     f", missing required {len(missing[gate])}, keys not in coverage list {new_keys[gate]}"
                     + (f", probe rows only reported {probes}" if gate == "M4" else ""))
        for e in entries:
            if e["status"] != PASS or gate in {"M1", "M9"}:
                value = "None" if e["value"] is None else f"{e['value']:.6g}"
                lines.append(f"  [{e['status']:<10}] {e['key']}  实测 {value}  阈值 {e['threshold']}"
                             + (f"  {e['note']}" if e.get("note") else "") + tag)
        failed = failed or any(e["status"] == FAIL for e in entries)
    lines += ["== 软指标（只打印）"] + ["  " + s for s in soft_report(data)]
    partial = any(missing[g] for g in GATES)
    total = sum(len(g) for g in groups.values())
    code = 3 if informal else 1 if failed else 3 if partial else 0
    verdict = "有未覆盖的失败" if failed else "通过（含例外）"
    if informal:
        verdict = f"INCONCLUSIVE（样本量 n={top_n!r} probe_n={top_probe!r}，低于参考 {REFERENCE_N}/{REFERENCE_PROBE_N}；{verdict}，不作正式结论）"
    if partial:
        verdict += "；PARTIAL，缺必需键 " + " ".join(f"{g}={len(missing[g])}" for g in GATES)
        lines += [f"  缺 {g}: {', '.join(missing[g][:20])}" for g in GATES if missing[g]]
    lines.append(f"总计检查 {total} 条；结果：{verdict}")
    return code, lines


def coverage_keys(groups: dict[str, list[dict[str, Any]]]) -> dict[str, list[str]]:
    """Keys that every full run must contain. Route-archetype M4 rows depend on which branches the
    sampled trials took (e.g. P3 merchant_battle needs the betrayal branch), so only the
    checkpoint probe rows, which exist for every boss and class, are required."""
    return {"M3": sorted({e["cov"] for e in groups["M3"]}),
            "M4": sorted({e["cov"] for e in groups["M4"] if e["cov"].startswith("checkpoint/")}),
            "M9": sorted({e["cov"] for e in groups["M9"]})}


def write_coverage(data: Any, path: Path, source: str) -> dict[str, int]:
    groups, _ = collect(data)
    n = data.get("n")
    cov = {"_note": "Required-key list for gate_052.py; regenerate from a full-size measurement with "
                    "`gate_052 --write-coverage <measurement.json>`. M3 keys are character/encounter "
                    "(any companion); M4 keys are heuristic_v3 checkpoint rows only (route-archetype rows are path-dependent); M9 keys are encounters. M1 is fixed "
                    "(P0a, P0b x 4 classes) and not listed.",
           "source": source, "n": n, "probe_n": data.get("probe_n"), "passive_n": data.get("passive_n"), "seed": data.get("seed"),
           **coverage_keys(groups)}
    path.write_text(json.dumps(cov, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return {g: len(cov[g]) for g in ("M3", "M4", "M9")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="052 normal hard-gate check on a measurement_v3 JSON",
                                     epilog=(__doc__ or "").split("Exit codes", 1)[-1].join(["Exit codes", ""]),
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("measurement", type=Path, nargs="?")
    parser.add_argument("--allow-empty", action="store_true", help="allow missing required keys (PARTIAL, exit 3 if no failure)")
    parser.add_argument("--write-coverage", type=Path, metavar="MEASUREMENT", help="regenerate the coverage list from a measurement")
    parser.add_argument("--coverage", type=Path, default=COVERAGE_PATH)
    args = parser.parse_args(argv)
    try:
        source = args.write_coverage or args.measurement
        if source is None:
            raise GateError("a measurement JSON is required")
        data = json.loads(source.read_text(encoding="utf-8"))
        if args.write_coverage:
            counts = write_coverage(data, args.coverage, source.name)
            print(f"wrote {args.coverage}: {counts}")
            return 0
        code, lines = run(data, args.allow_empty, load_coverage(args.coverage))
    except (OSError, ValueError, GateError) as error:
        print(f"gate_052 error: {error}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
