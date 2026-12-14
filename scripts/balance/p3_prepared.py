"""059b: the opt-in "prepared" P3 under the three merchant choices.

The frozen measurement pipeline (measurement_v3 / gate_052) never enables this
policy. Offline and read-only: prints a table, writes JSON only with --output.

    python -m scripts.balance.p3_prepared --n 500 [--workers N] [--output PATH]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from host import state
from host.difficulty import apply_difficulty

from . import checkpoints, route_v2, sim
from .archetypes import ARCHETYPES
from .legacy_spring import select_spring
from .normal_052 import wilson

ROOT = Path(__file__).resolve().parents[2]
PASSIVES = ROOT / "eval/balance/passive_defaults_052.json"
SEED = 20261020
CHARACTERS = ("hero", "cleric", "mage", "thief")
MODES = ("pay", "betray", "none")
BASE_BRANCHES = {"fire_seed": "accept", "escort_order": "borrow_before_escort", "prepared": True}
CHUNK = 250


@lru_cache(maxsize=1)
def _pack() -> dict[str, Any]:
    return select_spring(apply_difficulty(state.load_scenario_pack(checkpoints.DEFAULT_SCENARIO), "normal"), "current")


@lru_cache(maxsize=1)
def _passives() -> dict[str, Any]:
    return json.loads(PASSIVES.read_text(encoding="utf-8"))["characters"]


def setup(mode: str) -> tuple[Any, dict[str, Any]]:
    """Archetype and branches for one merchant choice; "none" skips the side quest."""
    if mode not in MODES:
        raise ValueError(mode)
    archetype = ARCHETYPES["P3"]
    if mode == "none":
        archetype = replace(archetype, sidequests=tuple(q for q in archetype.sidequests if q != "merchant"))
    return archetype, {**BASE_BRANCHES, "merchant": "betray" if mode == "betray" else "pay"}


def run_chunk(job: tuple[str, str, int, int]) -> list[dict[str, Any]]:
    character, mode, start, n = job
    archetype, branches = setup(mode)
    rows = []
    for index in range(start, start + n):
        record = route_v2.trial(_pack(), character, sim.trial_seed(SEED, "route_v2", character, index), archetype,
                                difficulty="normal", spring="current", effective=True,
                                passive_table=_passives()[character]["choices"], branches=dict(branches))
        ignis = [b for b in record["battles"] if b["encounter"] == "dragon_valley_loc"]
        rows.append({"character": character, "mode": mode, "index": index, "completed": record["completed"],
                     "failed_at": record["failed_at"], "ignis_reached": bool(ignis),
                     "ignis_defeated": record["ignis_defeated"]})
    return rows


def measure(n: int, *, characters: tuple[str, ...] = CHARACTERS, modes: tuple[str, ...] = MODES,
            workers: int = 1) -> list[dict[str, Any]]:
    jobs = [(c, m, start, min(CHUNK, n - start)) for c in characters for m in modes for start in range(0, n, CHUNK)]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            chunks = list(pool.map(run_chunk, jobs))
    else:
        chunks = [run_chunk(job) for job in jobs]
    return [row for chunk in chunks for row in chunk]


def summarize(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cells: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        cells.setdefault((row["character"], row["mode"]), []).append(row)
    result = []
    for (character, mode), trials in cells.items():
        n = len(trials)
        done = sum(t["completed"] for t in trials)
        reached = [t for t in trials if t["ignis_reached"]]
        deaths = Counter(t["failed_at"] for t in trials if t["failed_at"])
        result.append({"character": character, "mode": mode, "n": n, "completed": done,
                       "completion_rate": done / n, "completion_ci95": wilson(done, n),
                       "ignis_reach_rate": len(reached) / n,
                       "ignis_win_given_reach": sum(t["ignis_defeated"] for t in reached) / len(reached) if reached else None,
                       "top_deaths": [[e, c, c / n] for e, c in deaths.most_common(3)]})
    return result


def table(summary: list[dict[str, Any]]) -> str:
    lines = ["| 职业 | 商人 | n | 通关 [95%] | 到达 Ignis | 前三死亡点（占全部局） |", "|---|---|---:|---|---:|---|"]
    for row in summary:
        low, high = row["completion_ci95"]
        deaths = " / ".join(f"{e} {share:.1%}" for e, _, share in row["top_deaths"])
        lines.append(f"| {row['character']} | {row['mode']} | {row['n']} | {row['completion_rate']:.1%} "
                     f"[{low:.1%}, {high:.1%}] | {row['ignis_reach_rate']:.1%} | {deaths} |")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n", type=int, default=500)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--characters", nargs="+", choices=CHARACTERS, default=list(CHARACTERS))
    parser.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES))
    parser.add_argument("--output", type=Path, help="optional JSON summary path; nothing is written by default")
    args = parser.parse_args(argv)
    if args.n < 1 or args.workers < 1:
        parser.error("--n and --workers must be positive")
    summary = summarize(measure(args.n, characters=tuple(args.characters), modes=tuple(args.modes), workers=args.workers))
    print(table(summary))
    if args.output:
        args.output.write_text(json.dumps({"seed": SEED, "branches": BASE_BRANCHES, "cells": summary},
                                          ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
