"""052 normal hard-gate check over one measurement_v3 JSON (M1, M3, M4, M9).

Thresholds and accepted exceptions come from docs/specs/052-normal-numbers.md
(rulings of 052a / 052b / 052c / 052c2 / 052c3-final); line references are in the
comments. Soft metrics are printed only. Exit code: 0 = every hard entry passed or
is covered by an exception, 1 = uncovered failure, 2 = input unreadable or a gate
checked nothing (so a missing field cannot pass silently).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

EPS = 1e-12

# M1: P0a / P0b completion (052 L51; targets p0_max 0.05, mage_max 0.15).
M1_MAX, M1_MAGE_MAX = 0.05, 0.15
# M3: P0b Boss sustain S < 0.5 (052 L52).
M3_MAX = 0.5

# M4: heuristic_v3 only (052 L412); Boss <= 14 (L53), Draco two-phase <= 30 (052 L430),
# optional content soft <= 18 (052 L414).
M4_LIMIT, M4_DRACO_LIMIT, M4_OPTIONAL_LIMIT = 14, 30, 18
M4_OPTIONAL = ("merchant_battle",)
M4_OPTIONAL_PREFIX = ("cave_", "goblin_fort")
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
# boundary tolerance 0.01 (052 L431), tutorial exempt (L386).
M9_BANDS = {"trash": (0.10, 0.15), "elite": (0.18, 0.25), "boss": (0.28, 0.35)}
M9_TOLERANCE, M9_OPTIONAL_EXTRA = 0.01, 0.05
M9_EXEMPT = {"dark_forest_loc"}
M9_STRICT = {"valley_ledge"}  # 052 L442: must be back in the elite band, no tolerance.
# 052 L445: low side accepted as soft "easy" exception, high side stays reported (fails here).
M9_EASY_OK = {"bone_field", "gorge_rockfall_path", "gorge_worm_lair", "inn_night_ambush",
              "lost_goblin_crossroads", "mansion_corridor", "village_fire_slime"}

SOFT_CLEAR = {"P1": (0.15, 0.35), "P2": (0.55, 0.75), "P3": (0.80, 1.0)}  # 052 L57–L59
SOFT_CLASS_SPREAD_PP = 20  # 052 L71; mage excluded (Q16, L378)

PASS, EXC, FAIL, UNV, REP = "pass", "exception", "FAIL", "unverified", "report"


class GateError(Exception):
    pass


def _need(row: dict[str, Any], *keys: str) -> None:
    for key in keys:
        if key not in row:
            raise GateError(f"missing field {key!r} in {row!r:.200}")


def _metric(data: dict[str, Any], identifier: str) -> list[dict[str, Any]]:
    for metric in data.get("metrics", []):
        if metric.get("id") == identifier:
            value = metric.get("value")
            return value if isinstance(value, list) else []
    return []


def is_optional(encounter: str) -> bool:
    return encounter in M4_OPTIONAL or (encounter.startswith(M4_OPTIONAL_PREFIX) and encounter != "goblin_fort_fourth")


def check_m1(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for row in _metric(data, "M1"):
        _need(row, "archetype", "character", "value")
        limit = M1_MAGE_MAX if row["character"] == "mage" else M1_MAX
        ok = row["value"] <= limit + EPS
        out.append(dict(gate="M1", key=f"{row['archetype']}/{row['character']}", value=row["value"],
                        threshold=f"<={limit}", status=PASS if ok else FAIL))
    return out


def check_m3(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for row in _metric(data, "M3"):
        _need(row, "character", "encounter", "companion", "value")
        ok = row["value"] is not None and row["value"] < M3_MAX
        out.append(dict(gate="M3", key=f"{row['character']}/{row['encounter']}/{row['companion']}",
                        value=row["value"], threshold=f"<{M3_MAX}", status=PASS if ok else FAIL,
                        note="" if row["value"] is not None else "无敌方伤害，S 无定义"))
    return out


def check_m4(data: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    out, probes = [], 0
    for row in _metric(data, "M4"):
        _need(row, "archetype", "character", "encounter", "policy", "median")
        if row["policy"] != "heuristic_v3":
            probes += 1
            continue
        enc, char, arch, median = row["encounter"], row["character"], row["archetype"], row["median"]
        limit = M4_DRACO_LIMIT if enc == "draco_battle" else M4_OPTIONAL_LIMIT if is_optional(enc) else M4_LIMIT
        status, note = (PASS, "") if median <= limit else (FAIL, "")
        if status == FAIL:
            for (e, c, a), (cap, reason, source) in M4_EXCEPTIONS.items():
                if e == enc and c in (None, char) and a in (None, arch) and median <= cap:
                    status, note = EXC, f"{reason}（上限 {cap}，{source}）"
                    break
        out.append(dict(gate="M4", key=f"{arch}/{char}/{enc}", value=median, threshold=f"<={limit}",
                        status=status, note=note))
    return out, probes


def check_m9(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for row in _metric(data, "M9"):
        _need(row, "encounter", "encounter_class", "ratio")
        enc, cls, ratio = row["encounter"], row["encounter_class"], row["ratio"]
        chars = {s["character"] for s in row.get("characters", [])}
        complete = row.get("complete", len(chars) == 4)
        band = M9_BANDS.get(cls)
        if band is None:
            continue
        key, thr = enc, f"[{band[0]},{band[1]}]"
        if enc in M9_EXEMPT:
            out.append(dict(gate="M9", key=key, value=ratio, threshold=thr, status=REP, note="教程战豁免（052 L386）"))
            continue
        if not complete:
            out.append(dict(gate="M9", key=key, value=ratio, threshold=thr, status=UNV, note="缺快照，未验证（052 L397）"))
            continue
        lo, hi = band
        optional = enc.startswith(M4_OPTIONAL_PREFIX) and enc != "goblin_fort_fourth"
        tol = 0 if enc in M9_STRICT else M9_TOLERANCE
        if lo <= ratio <= hi:
            status, note = PASS, ""
        elif enc in M9_STRICT:
            status, note = FAIL, "必须落带，无例外"
        elif optional and hi < ratio <= hi + M9_OPTIONAL_EXTRA + tol + EPS:
            status, note = EXC, f"可选内容 +{M9_OPTIONAL_EXTRA}（Q5）"
        elif lo - tol - EPS <= ratio <= hi + tol + EPS:
            status, note = EXC, f"边界 ±{M9_TOLERANCE}（052 L431）"
        elif enc in M9_EASY_OK and ratio < lo:
            status, note = EXC, "偏易软例外（052 L445）"
        else:
            status, note = FAIL, "偏难待报告" if ratio > hi else "偏易且无例外"
        out.append(dict(gate="M9", key=key, value=ratio, threshold=thr, status=status, note=note))
    return out


def soft_report(data: dict[str, Any]) -> list[str]:
    lines = []
    rates = defaultdict(dict)
    for row in data.get("rows", []):
        if "archetype" in row and "completion_rate" in row:
            rates[row["archetype"]][row["character"]] = row["completion_rate"]
    for arch, (lo, hi) in SOFT_CLEAR.items():
        cells = rates.get(arch, {})
        text = " ".join(f"{c}={v:.1%}" for c, v in sorted(cells.items())) or "无数据"
        mark = "" if all(lo <= v <= hi for v in cells.values()) and cells else "  [超出]"
        lines.append(f"原型通关率 {arch} 目标[{lo:.0%},{hi:.0%}]: {text}{mark}")
    p2 = {c: v for c, v in rates.get("P2", {}).items() if c != "mage"}
    if p2:
        spread = (max(p2.values()) - min(p2.values())) * 100
        lines.append(f"职业差 P2（不计魔法使い）{spread:.1f}pp 目标<={SOFT_CLASS_SPREAD_PP}pp"
                     + ("" if spread <= SOFT_CLASS_SPREAD_PP else "  [超出]"))
    for identifier in ("M1'", "M12"):
        metric = next((m for m in data.get("metrics", []) if m.get("id") == identifier), None)
        lines.append(f"{identifier}: " + (f"status={metric['status']} meets_target={metric.get('meets_target')}" if metric else "无数据"))
    return lines


def run(data: dict[str, Any], allow_empty: bool = False) -> tuple[int, list[str]]:
    if data.get("difficulty") != "normal" or data.get("measurement_scope") != "052":
        raise GateError("expected a normal --tuning-052 measurement (difficulty=normal, measurement_scope=052)")
    m4, probes = check_m4(data)
    groups = {"M1": check_m1(data), "M3": check_m3(data), "M4": m4, "M9": check_m9(data)}
    lines, failed = [], False
    for gate, entries in groups.items():
        counted = [e for e in entries if e["status"] in (PASS, EXC, FAIL)]
        if not counted and not allow_empty:
            raise GateError(f"{gate}: no entries checked (missing data? use --allow-empty for tiny samples)")
        lines.append(f"== {gate}: checked {len(counted)}, pass {sum(e['status'] == PASS for e in counted)}, "
                     f"exception {sum(e['status'] == EXC for e in counted)}, fail {sum(e['status'] == FAIL for e in counted)}"
                     + (f", probe rows only reported {probes}" if gate == "M4" else ""))
        for e in entries:
            if e["status"] != PASS or gate in {"M1", "M9"}:
                value = "None" if e["value"] is None else f"{e['value']:.6g}"
                lines.append(f"  [{e['status']:<10}] {e['key']}  实测 {value}  阈值 {e['threshold']}"
                             + (f"  {e['note']}" if e.get("note") else ""))
        failed = failed or any(e["status"] == FAIL for e in entries)
    lines += ["== 软指标（只打印）"] + ["  " + s for s in soft_report(data)]
    total = sum(len(g) for g in groups.values())
    lines.append(f"总计检查 {total} 条；结果：{'有未覆盖的失败' if failed else '通过（含例外）'}")
    return (1 if failed else 0), lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="052 normal hard-gate check on a measurement_v3 JSON")
    parser.add_argument("measurement", type=Path)
    parser.add_argument("--allow-empty", action="store_true", help="tiny samples: a gate with zero entries is not an error")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.measurement.read_text(encoding="utf-8"))
        code, lines = run(data, args.allow_empty)
    except (OSError, ValueError, GateError) as error:
        print(f"gate_052 error: {error}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
