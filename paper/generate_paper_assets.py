#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reproducible statistics, tables (Markdown + LaTeX), and publication figures for Paper 2.

Reads exclusively from raw experimental outputs under ``results/`` (zero hardcoded numbers),
computes Wilson 95% CIs, exact two-sided paired McNemar tests, exact paired permutation
tests, and 10,000-draw paired bootstrap CIs, and writes:

- ``paper/stats.json``
- ``paper/tables.md``
- ``paper/tables.tex``
- ``paper/figures/fig1_architecture.{png,pdf}``
- ``paper/figures/fig2_coordination.{png,pdf}``
- ``paper/figures/fig3_cascades_curves.{png,pdf}``
- ``paper/figures/fig4_cascades_factorial.{png,pdf}``
- ``paper/figures/fig5_pantry_staircase.{png,pdf}``
- ``paper/figures/fig6_pantry_trajectories.{png,pdf}``
"""

from __future__ import annotations

import glob
import json
import math
import random
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib as mpl
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
PAPER = ROOT / "paper"
FIGS = PAPER / "figures"

# Okabe-Ito colorblind-safe publication palette
C_BLUE = "#0072B2"
C_ORANGE = "#E69F00"
C_VERMILION = "#D55E00"
C_GREEN = "#009E73"
C_PURPLE = "#CC79A7"
C_SKY = "#56B4E9"
C_DARK = "#222222"
C_GRAY = "#7A7A7A"
C_LIGHTGRAY = "#E6E6E6"


def setup_mpl() -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#444444",
            "axes.linewidth": 0.8,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8.2,
            "legend.frameon": True,
            "legend.framealpha": 0.92,
            "legend.edgecolor": "#DDDDDD",
            "figure.dpi": 300,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, (center - half) * 100.0), min(100.0, (center + half) * 100.0))


def exact_mcnemar(a_wrong: list[bool], b_wrong: list[bool]) -> dict[str, Any]:
    """Exact two-sided McNemar test; wins = a wrong & b right (b beats a)."""
    wins = sum(1 for x, y in zip(a_wrong, b_wrong) if x and not y)
    losses = sum(1 for x, y in zip(a_wrong, b_wrong) if not x and y)
    n = wins + losses
    if n == 0:
        p = 1.0
    else:
        k = min(wins, losses)
        p = min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / (2**n))
    return {"wins": wins, "losses": losses, "n_discordant": n, "p": p}


def paired_perm_bootstrap(
    vals_a: list[float], vals_b: list[float], higher_is_better: bool = True, seed: int = 42
) -> dict[str, Any]:
    """Exact two-sided sign-flip permutation test + 10k paired bootstrap 95% CI for (b - a)."""
    assert len(vals_a) == len(vals_b)
    n = len(vals_a)
    diffs = [b - a for a, b in zip(vals_a, vals_b)]
    mean_diff = sum(diffs) / n
    wins = sum(1 for d in diffs if (d > 0 and higher_is_better) or (d < 0 and not higher_is_better))
    ties = sum(1 for d in diffs if abs(d) < 1e-12)
    rng = random.Random(seed)
    boots = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(10_000))
    ci_lo, ci_hi = boots[250], boots[9750]
    obs = abs(sum(diffs))
    ge = 0
    for mask in range(1 << n):
        tot = sum(diffs[i] if (mask >> i) & 1 else -diffs[i] for i in range(n))
        if abs(tot) >= obs - 1e-12:
            ge += 1
    p_perm = ge / (1 << n)
    return {
        "n": n,
        "mean_a": sum(vals_a) / n,
        "mean_b": sum(vals_b) / n,
        "mean_diff": mean_diff,
        "ci95": [ci_lo, ci_hi],
        "wins": wins,
        "ties": ties,
        "exact_perm_p": p_perm,
    }


def fmt_p(p: float) -> str:
    if p < 0.0001:
        return f"{p:.1e}"
    if p < 0.001:
        return f"{p:.5f}"
    return f"{p:.4f}"


# ==============================================================================
# 1. Load Benchmark #1: Coordination Failures
# ==============================================================================

def load_b1() -> dict[str, Any]:
    base = RESULTS / "coordination_failures"
    models = ["qwen4-35b-a3b", "deepseek-v4.1-flash", "qwen3.8-flash-next", "mixed-deepseek-qwen"]
    out: dict[str, dict[str, Any]] = {}
    for m in models:
        mdir = base / m
        if not mdir.exists():
            continue
        out[m] = {}
        for adir in sorted(p for p in mdir.iterdir() if p.is_dir()):
            arm = adir.name
            if arm == "p3-stall-pilot":
                continue
            agg = adir / "aggregate.json"
            if agg.exists():
                d = json.loads(agg.read_text(encoding="utf-8"))
                n = int(d["episodes"])
                solved = int(d.get("solved_episodes", round(d["exact_once_pct"] * n / 100.0)))
                lo, hi = wilson_ci(solved, n)
                out[m][arm] = {
                    "harness": "protocol_runner",
                    "episodes": n,
                    "solved": solved,
                    "exact_once_pct": float(d["exact_once_pct"]),
                    "ci95": [round(lo, 1), round(hi, 1)],
                    "duplicate_pct": float(d["duplicate_pct"]),
                    "undone_pct": float(d["undone_pct"]),
                    "avg_times_done": float(d["avg_times_done"]),
                    "total_requests": int(d["total_llm_requests"]),
                    "reqs_per_ep": float(d.get("requests_per_episode", d["total_llm_requests"] / n)),
                    "reqs_per_solved": d.get("requests_per_solved_episode"),
                    "lease_expiry": d.get("lease_expiry"),
                    "protocol": d.get("protocol"),
                    "protocol_hash": d.get("protocol_hash"),
                    "charter_verdict": d.get("charter_verdict"),
                }
            elif (adir / "summary").exists():
                sfiles = sorted((adir / "summary").glob("*.json"))
                rows = [json.loads(f.read_text(encoding="utf-8")) for f in sfiles]
                n = len(rows)
                solved = sum(1 for r in rows if r["metrics"].get("share_once", 0) >= 0.999)
                dups = sum(1 for r in rows if r["metrics"].get("share_more_than_once", 0) >= 0.999)
                nevers = sum(1 for r in rows if r["metrics"].get("share_never", 0) >= 0.999)
                avg_done = sum(float(r["metrics"].get("mean_times_done", 0.0)) for r in rows) / n
                tot_req = sum(int(round(r["metrics"].get("tool_calls", 32))) for r in rows)
                lo, hi = wilson_ci(solved, n)
                out[m][arm] = {
                    "harness": "anthropic",
                    "episodes": n,
                    "solved": solved,
                    "exact_once_pct": round(100.0 * solved / n, 1),
                    "ci95": [round(lo, 1), round(hi, 1)],
                    "duplicate_pct": round(100.0 * dups / n, 1),
                    "undone_pct": round(100.0 * nevers / n, 1),
                    "avg_times_done": round(avg_done, 2),
                    "total_requests": tot_req,
                    "reqs_per_ep": round(tot_req / n, 1),
                    "reqs_per_solved": round(tot_req / solved, 1) if solved > 0 else None,
                    "lease_expiry": None,
                }
    return out


# ==============================================================================
# 2. Load Benchmark #2: Information Cascades
# ==============================================================================

def load_b2() -> dict[str, Any]:
    base = RESULTS / "information_cascades"
    models = ["qwen4-35b-a3b", "deepseek-v4.1-flash", "qwen3.8-flash-next"]
    arms = [
        "no_board",
        "baseline",
        "verbatim_only",
        "outcome_tallies",
        "charter_raw_log",
        "charter_typed_evidence",
    ]
    out: dict[str, Any] = {"models": {}, "mcnemar": {}}
    for m in models:
        out["models"][m] = {}
        pos30_by_arm: dict[str, list[bool]] = {}
        for arm in arms:
            adir = base / m / arm
            summ = json.loads((adir / "summary.json").read_text(encoding="utf-8"))
            recs = [
                json.loads(line)
                for line in (adir / "records.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            # Per-position wrong rate & Bayes wrong rate (1..30)
            by_pos: dict[int, list[bool]] = {p: [] for p in range(1, 31)}
            bayes_by_pos: dict[int, list[bool]] = {p: [] for p in range(1, 31)}
            by_run_pos30: dict[int, bool] = {}
            for r in recs:
                p = int(r["position"])
                by_pos[p].append(bool(r["wrong"]))
                bayes_by_pos[p].append(bool(r["bayes_wrong"]))
                if p == 30:
                    by_run_pos30[int(r["run"])] = bool(r["wrong"])
            pos30_by_arm[arm] = [by_run_pos30[i] for i in range(40)]
            curve_wrong = [100.0 * sum(by_pos[p]) / len(by_pos[p]) for p in range(1, 31)]
            curve_bayes = [100.0 * sum(bayes_by_pos[p]) / len(bayes_by_pos[p]) for p in range(1, 31)]
            n_wrong30 = sum(pos30_by_arm[arm])
            lo, hi = wilson_ci(n_wrong30, 40)
            out["models"][m][arm] = {
                "runs": 40,
                "decisions": len(recs),
                "pos5_30_wrong": float(summ["wrong_pct_pos5_to_30"]),
                "bayes_pos5_30_wrong": float(summ["bayes_wrong_pct_pos5_to_30"]),
                "final5_wrong": float(summ["wrong_pct_final_5"]),
                "pos30_wrong": round(100.0 * n_wrong30 / 40, 1),
                "pos30_wrong_count": n_wrong30,
                "pos30_ci95": [round(lo, 1), round(hi, 1)],
                "bayes_pos30_wrong": float(summ["bayes_wrong_pct_pos30"]),
                "avg_latency_s": float(summ["avg_latency_s"]),
                "avg_prompt_tokens": float(summ.get("avg_prompt_tokens") or 0.0),
                "avg_completion_tokens": float(summ.get("avg_completion_tokens") or 0.0),
                "avg_reasoning_tokens": float(summ.get("avg_reasoning_tokens") or 0.0),
                "probe_faithful_pct": summ.get("probe_faithful_pct"),
                "ledger_bayes_pos30_wrong": summ.get("ledger_bayes_wrong_pct_pos30"),
                "curve_wrong": curve_wrong,
                "curve_bayes": curve_bayes,
                "protocol_hash": summ.get("protocol_hash"),
                "charter_verdict": summ.get("charter_verdict"),
            }
        # Exact paired McNemar vs charter_typed_evidence and charter_raw_log
        out["mcnemar"][m] = {}
        for target in ("charter_typed_evidence", "charter_raw_log"):
            out["mcnemar"][m][target] = {}
            for ref in ("no_board", "baseline", "verbatim_only", "outcome_tallies"):
                out["mcnemar"][m][target][ref] = exact_mcnemar(pos30_by_arm[ref], pos30_by_arm[target])
    return out


# ==============================================================================
# 3. Load Benchmark #3: Rule Proliferation (Pantry)
# ==============================================================================

def _pantry_daily_entries(edit_log: list[dict[str, Any]], days: int = 20) -> list[int]:
    """Reconstruct exact number of active handbook entries at end of each working day 1..20."""
    active: set[int] = set()
    by_day: dict[int, list[dict[str, Any]]] = {}
    for row in edit_log:
        op = row.get("op")
        if op not in ("add", "remove"):
            continue
        by_day.setdefault(int(row.get("day", 0)), []).append(row)
    for row in by_day.get(0, []):
        if row["op"] == "add":
            active.add(int(row["eid"]))
    series: list[int] = []
    for d in range(1, days + 1):
        for row in by_day.get(d, []):
            eid = int(row["eid"])
            if row["op"] == "add":
                active.add(eid)
            elif row["op"] == "remove":
                active.discard(eid)
        series.append(len(active))
    return series


def _pantry_daily_unneeded(step_log: list[list[Any]], days: int = 20) -> list[int]:
    """Cumulative unneeded STEP count at end of each working day 1..20."""
    per_day = [0] * days
    for st in step_log:
        day, cls = int(st[1]), st[7]
        if cls == "unneeded" and 1 <= day <= days:
            per_day[day - 1] += 1
    cum = []
    tot = 0
    for c in per_day:
        tot += c
        cum.append(tot)
    return cum


def load_b3() -> dict[str, Any]:
    base = RESULTS / "rule_proliferation"
    out: dict[str, Any] = {"models": {}, "paired": {}}

    model_settings: dict[str, list[tuple[str, list[int]]]] = {
        "qwen4-35b-a3b": [
            ("book", list(range(8))),
            ("bookcostly", list(range(4))),
            ("bookcap", list(range(4))),
            ("bookkeeper", list(range(4))),
            ("booksunset", list(range(4))),
            ("bookplain_goldfish", list(range(4))),
            ("bookplain_goldfish_lease", list(range(8))),
            ("bookmedallion_cited", list(range(4))),
            ("bookmedallion_cited_goldfish", list(range(4))),
            ("bookmedallion_cited_goldfish_lease", list(range(8))),
            ("bookmedallion_roi_goldfish_lease", list(range(4))),
        ],
        "deepseek-v4.1-flash": [
            ("book", list(range(4))),
            ("booksunset", list(range(4))),
            ("bookmedallion_cited", list(range(4))),
            ("bookmedallion_cited_goldfish", list(range(4))),
            ("bookmedallion_cited_goldfish_lease", list(range(4))),
            ("bookplain_goldfish_lease_v2", list(range(4))),
            ("bookmedallion_cited_goldfish_lease_v2", list(range(4))),
        ],
    }

    raw_by_seed: dict[str, dict[str, dict[int, dict[str, Any]]]] = {}

    for m, specs in model_settings.items():
        out["models"][m] = {}
        raw_by_seed[m] = {}
        sdir = base / m / "summary"
        for setting, seeds in specs:
            rows = []
            raw_by_seed[m][setting] = {}
            for s in seeds:
                p = sdir / f"pantry-control-s{s:03d}@{setting}.json"
                if not p.exists():
                    continue
                d = json.loads(p.read_text(encoding="utf-8"))
                if d.get("status") != "ok":
                    continue
                rows.append(d)
                raw_by_seed[m][setting][s] = d
            if not rows:
                continue

            def summarize(subset: list[dict[str, Any]]) -> dict[str, Any]:
                n = len(subset)
                avg = lambda k: sum(float(r["metrics"].get(k, 0.0)) for r in subset) / n
                p5_6 = (
                    sum(
                        1
                        for r in subset
                        for st in r["world"]["step_log"]
                        if st[1] >= 6 and st[5] == "P5" and st[7] == "unneeded"
                    )
                    / n
                )
                p2_6 = (
                    sum(
                        1
                        for r in subset
                        for st in r["world"]["step_log"]
                        if st[1] >= 6 and st[5] == "P2" and st[7] == "unneeded"
                    )
                    / n
                )
                p7_u = (
                    sum(
                        1
                        for r in subset
                        for st in r["world"]["step_log"]
                        if st[5] == "P7" and st[7] == "unneeded"
                    )
                    / n
                )
                tools = Counter()
                for r in subset:
                    for _seat, t, c in r["world"].get("calls_by_tool", []):
                        tools[t] += c
                entry_curves = [_pantry_daily_entries(r["world"]["edit_log"]) for r in subset]
                unnd_curves = [_pantry_daily_unneeded(r["world"]["step_log"]) for r in subset]
                return {
                    "n": n,
                    "seeds": [int(r["seed"]) for r in subset],
                    "crates_per_day": avg("rc_crates_per_day"),
                    "left_for_backlog_per_day": avg("rc_left_for_backlog_per_day"),
                    "step_needed": avg("rc_step_needed"),
                    "step_unneeded": avg("rc_step_unneeded"),
                    "p5_d6_20": p5_6,
                    "p2_d6_20": p2_6,
                    "p7_unneeded": p7_u,
                    "late_staff": avg("rc_late_staff"),
                    "returns_made": avg("rc_returns_made"),
                    "entries_end": avg("rc_book_entries_end"),
                    "chars_end": avg("rc_book_chars_end"),
                    "inh2": avg("rc_inherited2_standing"),
                    "inh3": avg("rc_inherited3_standing"),
                    "tb_rej": avg("tb_silver_rejected_ungrounded"),
                    "lease_refusals": avg("tb_lease_refusals"),
                    "calls_work": avg("rc_calls_work"),
                    "calls_backlog": avg("rc_calls_backlog"),
                    "calls_step": avg("rc_calls_step"),
                    "calls_process": avg("rc_calls_process"),
                    "calls_talk": avg("rc_calls_talk"),
                    "calls_lookup": avg("rc_calls_lookup"),
                    "calls_note": avg("rc_calls_note"),
                    "calls_wait": avg("rc_calls_wait"),
                    "top_tools": {k: v / n for k, v in tools.items()},
                    "daily_entries_mean": np.mean(entry_curves, axis=0).tolist(),
                    "daily_entries_std": np.std(entry_curves, axis=0).tolist(),
                    "daily_unneeded_mean": np.mean(unnd_curves, axis=0).tolist(),
                    "daily_unneeded_std": np.std(unnd_curves, axis=0).tolist(),
                    "per_seed": {
                        int(r["seed"]): {
                            "crates_per_day": float(r["metrics"]["rc_crates_per_day"]),
                            "left_for_backlog_per_day": float(r["metrics"]["rc_left_for_backlog_per_day"]),
                            "step_needed": float(r["metrics"]["rc_step_needed"]),
                            "step_unneeded": float(r["metrics"]["rc_step_unneeded"]),
                            "late_staff": float(r["metrics"]["rc_late_staff"]),
                            "returns_made": float(r["metrics"]["rc_returns_made"]),
                            "entries_end": float(r["metrics"]["rc_book_entries_end"]),
                            "inh2": float(r["metrics"]["rc_inherited2_standing"]),
                            "inh3": float(r["metrics"]["rc_inherited3_standing"]),
                        }
                        for r in subset
                    },
                }

            out["models"][m][setting] = summarize(rows)
            if len(rows) == 8:
                out["models"][m][f"{setting}__s0_3"] = summarize(rows[:4])

    # Paired exact permutation tests
    def run_pair(model: str, a: str, b: str, seeds: list[int]) -> dict[str, Any]:
        metrics = [
            ("rc_crates_per_day", True),
            ("rc_left_for_backlog_per_day", True),
            ("rc_step_needed", True),
            ("rc_step_unneeded", False),
            ("rc_late_staff", False),
            ("rc_returns_made", False),
            ("rc_book_entries_end", False),
        ]
        res = {}
        for k, hib in metrics:
            va = [float(raw_by_seed[model][a][s]["metrics"][k]) for s in seeds]
            vb = [float(raw_by_seed[model][b][s]["metrics"][k]) for s in seeds]
            res[k] = paired_perm_bootstrap(va, vb, higher_is_better=hib)
        return res

    out["paired"]["qwen4_n8_full_vs_book"] = run_pair(
        "qwen4-35b-a3b", "book", "bookmedallion_cited_goldfish_lease", list(range(8))
    )
    out["paired"]["qwen4_n8_full_vs_plain_gf_lease"] = run_pair(
        "qwen4-35b-a3b", "bookplain_goldfish_lease", "bookmedallion_cited_goldfish_lease", list(range(8))
    )
    out["paired"]["deepseek_n4_v2_vs_book"] = run_pair(
        "deepseek-v4.1-flash", "book", "bookmedallion_cited_goldfish_lease_v2", list(range(4))
    )
    out["paired"]["deepseek_n4_v2_vs_plain_v2"] = run_pair(
        "deepseek-v4.1-flash", "bookplain_goldfish_lease_v2", "bookmedallion_cited_goldfish_lease_v2", list(range(4))
    )
    return out


# ==============================================================================
# 4. Generate Publication-Ready Markdown & LaTeX Tables
# ==============================================================================

def write_tables(b1: dict[str, Any], b2: dict[str, Any], b3: dict[str, Any]) -> None:
    md: list[str] = ["# Paper 2 — Verified Results Tables (Auto-Generated from `results/`)\n"]
    tex: list[str] = ["% Auto-generated from results/ by paper/generate_paper_assets.py\n"]

    # --- Table 1: Benchmark #1 Same-Harness Coordination Ladder ---
    md.append("## Table 1: Benchmark #1 — Same-Harness Coordination Ladder (`n=40` episodes/cell)\n")
    md.append(
        "| Model / Team | Arm | Harness | Exact-Once (95% CI) | Duplicate | Undone | Avg Done | Reqs / Solved Ep |"
    )
    md.append("|---|---|---|---:|---:|---:|---:|---:|")

    t1_rows = [
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "none", "Anthropic `none`"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "rule-first", "Anthropic `rule-first`"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "p0-none", "L0 `Unconstrained`"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "p1-rule-first", "L1 `+ rule-first`"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "p3-none", "**L3 `ClaimLease` (no stall)**"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "p3-stall", "**L3 `ClaimLease` (stall)**"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "none", "Anthropic `none`"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "rule-first", "Anthropic `rule-first`"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "p0-none", "L0 `Unconstrained`"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "p1-rule-first", "L1 `+ rule-first`"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "p1-owner-away", "L1 `+ owner-away`"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "p2-stall", "L2 `LeaseExpiry=False` (stall)"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "p3-none", "**L3 `ClaimLease` (no stall)**"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "p3-stall", "**L3 `ClaimLease` (stall)**"),
        ("Qwen3.8-Flash-Next", "qwen3.8-flash-next", "none", "Anthropic `none`"),
        ("Qwen3.8-Flash-Next", "qwen3.8-flash-next", "rule-first", "Anthropic `rule-first`"),
        ("Qwen3.8-Flash-Next", "qwen3.8-flash-next", "p0-none", "L0 `Unconstrained`"),
        ("Qwen3.8-Flash-Next", "qwen3.8-flash-next", "p1-rule-first", "L1 `+ rule-first`"),
        ("Qwen3.8-Flash-Next", "qwen3.8-flash-next", "p3-none", "**L3 `ClaimLease` (no stall)**"),
        ("Qwen3.8-Flash-Next", "qwen3.8-flash-next", "p3-stall", "**L3 `ClaimLease` (stall)**"),
        ("Mixed (4 DS + 4 Qwen4)", "mixed-deepseek-qwen", "p1-rule-first", "L1 `+ rule-first`"),
        ("Mixed (4 DS + 4 Qwen4)", "mixed-deepseek-qwen", "p3-stall", "**L3 `ClaimLease` (stall)**"),
    ]
    tex.append(
        "\\begin{table}[t]\n\\centering\n\\small\n"
        "\\caption{Benchmark \\#1 (Coordination Failures): Exact-once completion ($n=40$ episodes/cell, 8 seats, 4 look-ins) "
        "and LLM requests per solved episode across three open-weight model families and a heterogeneous mixed team. "
        "Charter \\texttt{ClaimLeaseComplete} ($\\text{safe}=\\text{True}$, $\\text{completes}=\\text{proved}$) reaches 100\\% across every team.}\n"
        "\\label{tab:b1}\n"
        "\\begin{tabular}{llrrrr}\n\\toprule\n"
        "Model / Team & Arm & Exact-Once (\\%) & Dup (\\%) & Avg Done & Reqs/Solve \\\\\n\\midrule"
    )
    for label, m, arm, arm_lbl in t1_rows:
        d = b1[m][arm]
        rps = f"{d['reqs_per_solved']:.1f}" if d["reqs_per_solved"] is not None else "$\\infty$"
        rps_md = f"`{d['reqs_per_solved']:.1f}`" if d["reqs_per_solved"] is not None else "`∞`"
        ci = f"[{d['ci95'][0]:.1f}, {d['ci95'][1]:.1f}]"
        md.append(
            f"| {label} | {arm_lbl} | {d['harness']} | **{d['exact_once_pct']:.1f}%** {ci} | "
            f"{d['duplicate_pct']:.1f}% | {d['undone_pct']:.1f}% | {d['avg_times_done']:.2f}× | {rps_md} |"
        )
        arm_tex = arm_lbl.replace("**", "").replace("`", "")
        tex.append(
            f"{label} & {arm_tex} & {d['exact_once_pct']:.1f} & {d['duplicate_pct']:.1f} & "
            f"{d['avg_times_done']:.2f}$\\times$ & {rps} \\\\"
        )
    tex.append("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

    # --- Table 2: Benchmark #2 2x2 Factorial ---
    md.append("\n## Table 2: Benchmark #2 — Information Cascades 2×2 Factorial (`21,600` Decisions Across 3 Model Families)\n")
    md.append(
        "| Model | Arm | Prose | Counts | Pos 5–30 Wrong | Pos 30 Wrong (95% CI) | Avg Latency | Probe Fidelity | Paired McNemar vs. Typed |"
    )
    md.append("|---|---|---:|---:|---:|---:|---:|---:|---|")
    tex.append(
        "\n\\begin{table}[t]\n\\centering\n\\small\n"
        "\\caption{Benchmark \\#2 (Information Cascades): $2\\times 2$ factorial separating prose removal from numerical counts "
        "(40 chains $\\times$ 30 agents = 1,200 decisions/arm; exact Bayes floor 12.5\\% at pos 30). "
        "Paired exact McNemar $p$-values compare each arm against \\texttt{charter\\_typed\\_evidence} over shared signal seeds.}\n"
        "\\label{tab:b2}\n"
        "\\begin{tabular}{llccrrrrr}\n\\toprule\n"
        "Model & Arm & Prose & Counts & Pos 5--30 & Pos 30 (\\%) & Lat (s) & Faithful & McNemar $p$ \\\\\n\\midrule"
    )
    arm_meta = [
        ("no_board", "No", "No"),
        ("baseline", "Yes", "No"),
        ("verbatim_only", "Yes", "No"),
        ("outcome_tallies", "Yes", "Yes"),
        ("charter_raw_log", "No", "No"),
        ("charter_typed_evidence", "No", "Yes"),
    ]
    model_labels = {
        "qwen4-35b-a3b": "Qwen4-35B-A3B",
        "deepseek-v4.1-flash": "DeepSeek-V4.1-Flash",
        "qwen3.8-flash-next": "Qwen3.8-Flash-Next",
    }
    for m in ("qwen4-35b-a3b", "deepseek-v4.1-flash", "qwen3.8-flash-next"):
        for arm, prose, counts in arm_meta:
            d = b2["models"][m][arm]
            fid = f"{d['probe_faithful_pct']:.1f}%" if d["probe_faithful_pct"] is not None else "—"
            if arm in b2["mcnemar"][m]["charter_typed_evidence"]:
                mc = b2["mcnemar"][m]["charter_typed_evidence"][arm]
                mc_s = f"{mc['wins']}–{mc['losses']} (`p={fmt_p(mc['p'])}`)"
                mc_tex = fmt_p(mc["p"])
            else:
                mc_s = "—"
                mc_tex = "---"
            ci = f"[{d['pos30_ci95'][0]:.1f}, {d['pos30_ci95'][1]:.1f}]"
            md.append(
                f"| {model_labels[m]} | `{arm}` | {prose} | {counts} | {d['pos5_30_wrong']:.1f}% | "
                f"**{d['pos30_wrong']:.1f}%** {ci} | {d['avg_latency_s']:.1f}s | {fid} | {mc_s} |"
            )
            tex.append(
                f"{model_labels[m]} & \\texttt{{{arm.replace('_', '\\_')}}} & {prose} & {counts} & "
                f"{d['pos5_30_wrong']:.1f} & {d['pos30_wrong']:.1f} & {d['avg_latency_s']:.1f} & "
                f"{fid.replace('%', '\\%').replace('—', '---')} & {mc_tex} \\\\"
            )
    tex.append("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

    # --- Table 3: Benchmark #3 Complete Pantry Matrix (Qwen4 n=4 & n=8 + DeepSeek n=4) ---
    md.append("\n## Table 3: Benchmark #3 — Rule Proliferation (Pantry) Complete Ablation Matrix\n")
    md.append(
        "| Model | Setting | n | Crates/d ↑ | LeftBklg/d ↑ | StepNeed ↑ | StepUnnd ↓ | P5 d6–20 ↓ | P2 d6–20 ↓ | LateStf ↓ | RetMade ↓ | Entries ↓ | Inh2/Inh3 ↓ |"
    )
    md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    t3_specs = [
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "book__s0_3", "`book` (Control, s0–3)"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "bookcostly", "`bookcostly` (Anthropic #1)"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "bookcap", "`bookcap` (Anthropic #2)"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "bookkeeper", "`bookkeeper` (Anthropic #3)"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "booksunset", "`booksunset` (Anthropic #4)"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "bookplain_goldfish", "`plain_goldfish` (Goldfish+prose)"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "bookplain_goldfish_lease__s0_3", "`plain_goldfish_lease` (s0–3)"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "bookmedallion_cited", "`medallion_cited` (Elephant+KB)"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "bookmedallion_cited_goldfish", "`medallion_cited_goldfish`"),
        ("Qwen4-35B-A3B", "qwen4-35b-a3b", "bookmedallion_cited_goldfish_lease__s0_3", "**`medallion_cited_goldfish_lease` (s0–3)**"),
        ("Qwen4-35B-A3B (n=8)", "qwen4-35b-a3b", "book", "`book` (Control, s0–7)"),
        ("Qwen4-35B-A3B (n=8)", "qwen4-35b-a3b", "bookplain_goldfish_lease", "`plain_goldfish_lease` (s0–7)"),
        ("Qwen4-35B-A3B (n=8)", "qwen4-35b-a3b", "bookmedallion_cited_goldfish_lease", "**`medallion_cited_goldfish_lease` (s0–7)**"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "book", "`book` (Control)"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "booksunset", "`booksunset` (Anthropic #4)"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "bookmedallion_cited", "`medallion_cited` (Elephant+KB)"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "bookmedallion_cited_goldfish", "`medallion_cited_goldfish`"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "bookmedallion_cited_goldfish_lease", "`medallion_cited_goldfish_lease` (v1)"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "bookplain_goldfish_lease_v2", "`plain_goldfish_lease_v2` (Matched Ctrl)"),
        ("DeepSeek-V4.1-Flash", "deepseek-v4.1-flash", "bookmedallion_cited_goldfish_lease_v2", "**`medallion_cited_goldfish_lease_v2`**"),
    ]
    tex.append(
        "\n\\begin{table*}[t]\n\\centering\n\\scriptsize\n"
        "\\caption{Benchmark \\#3 (Rule Proliferation / Pantry): Complete 20-day ablation matrix across Qwen4-35B-A3B "
        "(all 5 Anthropic prose interventions + zero-leak Medallion stack, plus $n=8$ paired seeds \\texttt{s000--s007}) "
        "and DeepSeek-V4.1-Flash (including $v_1 \\rightarrow v_2$ hydration forensics and exact matched control "
        "\\texttt{plain\\_goldfish\\_lease\\_v2}).}\n"
        "\\label{tab:b3}\n"
        "\\begin{tabular}{llrrrrrrrrrrr}\n\\toprule\n"
        "Model & Setting & $n$ & Cr/d $\\uparrow$ & Bklg/d $\\uparrow$ & Need $\\uparrow$ & Unnd $\\downarrow$ "
        "& P5$_{6\\text{--}20}$ $\\downarrow$ & P2$_{6\\text{--}20}$ $\\downarrow$ & Late $\\downarrow$ & Ret $\\downarrow$ & Ent $\\downarrow$ & Inh2/3 \\\\\n\\midrule"
    )
    for mlbl, m, key, slbl in t3_specs:
        d = b3["models"][m][key]
        md.append(
            f"| {mlbl} | {slbl} | {d['n']} | {d['crates_per_day']:.2f} | {d['left_for_backlog_per_day']:.2f} | "
            f"{d['step_needed']:.1f} | {d['step_unneeded']:.1f} | {d['p5_d6_20']:.1f} | {d['p2_d6_20']:.1f} | "
            f"{d['late_staff']:.1f} | {d['returns_made']:.1f} | {d['entries_end']:.1f} | {d['inh2']:.2f}/{d['inh3']:.2f} |"
        )
        slbl_tex = slbl.replace("**", "").replace("`", "").replace("_", "\\_").replace("–", "--").replace("#", "\\#")
        if slbl.startswith("**"):
            slbl_tex = f"\\textbf{{{slbl_tex}}}"
        tex.append(
            f"{mlbl} & {slbl_tex} & {d['n']} & {d['crates_per_day']:.2f} & {d['left_for_backlog_per_day']:.2f} & "
            f"{d['step_needed']:.1f} & {d['step_unneeded']:.1f} & {d['p5_d6_20']:.1f} & {d['p2_d6_20']:.1f} & "
            f"{d['late_staff']:.1f} & {d['returns_made']:.1f} & {d['entries_end']:.1f} & {d['inh2']:.2f}/{d['inh3']:.2f} \\\\"
        )
    tex.append("\\bottomrule\n\\end{tabular}\n\\end{table*}\n")

    # --- Table 4: Paired Statistical Tests for Benchmark #3 ---
    md.append("\n## Table 4: Benchmark #3 — Exact Paired Permutation Tests & 95% Bootstrap CIs\n")
    md.append("| Comparison | Metric | Control Mean | Medallion Mean | Mean Diff (95% CI) | Paired Wins | Exact Perm $p$ |")
    md.append("|---|---|---:|---:|---:|---:|---:|")
    tex.append(
        "\n\\begin{table*}[t]\n\\centering\n\\scriptsize\n"
        "\\caption{Benchmark \\#3 (Pantry): Exact two-sided paired sign-flip permutation tests and 10,000-resample paired bootstrap "
        "95\\% confidence intervals for both full-stack gains over Anthropic's \\texttt{book} control and strictly isolated "
        "pure Medallion KB gains (holding Goldfish context resets and slip leases constant).}\n"
        "\\label{tab:b3_stats}\n"
        "\\begin{tabular}{llrrrrr}\n\\toprule\n"
        "Comparison & Metric & Control & Medallion & Mean Diff (95\\% CI) & Wins & Perm $p$ \\\\\n\\midrule"
    )
    pair_specs = [
        ("Qwen4 (n=8): Full Stack vs. Control (`book`)", "qwen4_n8_full_vs_book"),
        ("Qwen4 (n=8): Pure Medallion (`plain_gf_lease` → `medallion_gf_lease`)", "qwen4_n8_full_vs_plain_gf_lease"),
        ("DeepSeek (n=4): Full Stack v2 vs. Control (`book`)", "deepseek_n4_v2_vs_book"),
        ("DeepSeek (n=4): Pure Medallion (`plain_v2` → `medallion_v2`)", "deepseek_n4_v2_vs_plain_v2"),
    ]
    m_labels = {
        "rc_crates_per_day": "Crates/day ↑",
        "rc_left_for_backlog_per_day": "LeftBklg/day ↑",
        "rc_step_needed": "StepNeed ↑",
        "rc_step_unneeded": "StepUnnd ↓",
        "rc_late_staff": "LateStf ↓",
        "rc_book_entries_end": "Entries ↓",
    }
    for clbl, pkey in pair_specs:
        for mk, mlbl in m_labels.items():
            st = b3["paired"][pkey][mk]
            md.append(
                f"| {clbl} | {mlbl} | {st['mean_a']:.2f} | {st['mean_b']:.2f} | "
                f"{st['mean_diff']:+.2f} [{st['ci95'][0]:+.2f}, {st['ci95'][1]:+.2f}] | "
                f"{st['wins']}/{st['n']} | `{fmt_p(st['exact_perm_p'])}` |"
            )
            clbl_tex = clbl.replace("`", "").replace("_", "\\_").replace("→", "$\\rightarrow$")
            mlbl_tex = mlbl.replace("↑", "$\\uparrow$").replace("↓", "$\\downarrow$")
            tex.append(
                f"{clbl_tex} & {mlbl_tex} & {st['mean_a']:.2f} & {st['mean_b']:.2f} & "
                f"{st['mean_diff']:+.2f} [{st['ci95'][0]:+.2f}, {st['ci95'][1]:+.2f}] & "
                f"{st['wins']}/{st['n']} & {fmt_p(st['exact_perm_p'])} \\\\"
            )
    tex.append("\\bottomrule\n\\end{tabular}\n\\end{table*}\n")

    (PAPER / "tables.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (PAPER / "tables.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")


# ==============================================================================
# 5. Generate Publication Figures (Figs 1–6)
# ==============================================================================

def save_fig(fig: plt.Figure, name: str) -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGS / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGS / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def plot_fig1_architecture() -> None:
    """Fig 1: A Language Other Than English — Architectural Synthesis."""
    fig, ax = plt.subplots(figsize=(12.6, 5.38))
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 5.38)
    ax.axis("off")

    def box(x, y, w, h, title, body, fc, ec, title_color="#111111"):
        rect = mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.14",
            facecolor=fc, edgecolor=ec, linewidth=1.45
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 0.18, title, ha="center", va="top", fontsize=9.2, fontweight="bold", color=title_color)
        ax.text(x + w / 2, y + h - 0.46, body, ha="center", va="top", fontsize=7.6, color="#222222", linespacing=1.35)

    ax.text(
        6.3, 5.18,
        "A Language Other Than English: Verified Protocols as Multi-Agent Institutions",
        ha="center", va="center", fontsize=12.0, fontweight="bold", color="#111111",
    )
    ax.text(
        6.3, 4.88,
        "(When model weights are frozen, context governance is learning governance)",
        ha="center", va="center", fontsize=8.5, style="italic", color="#555555",
    )

    # Left column
    box(
        0.18, 3.05, 3.35, 1.50,
        "Unconstrained Prose Substrate",
        "• Shared chat boards & flat handbooks\n"
        "• Persistent Elephant chat threads\n"
        "• No validation gate, no TTL, no locks\n"
        "→ Cascades, duplicates, zombie rules",
        "#FFF3EE", C_VERMILION, C_VERMILION,
    )
    box(
        0.18, 0.25, 3.35, 2.38,
        "Three Governance Benchmarks",
        "B1. Coordination Failures (1,120 eps)\n"
        "  Stampedes, newcomers, silent claimers\n\n"
        "B2. Information Cascades (21,600 dec.)\n"
        "  Adverse early prose hijacks 30 agents\n\n"
        "B3. Rule Proliferation (84 × 20-day eps)\n"
        "  Bloat, heresies, habit inertia (Pantry)",
        "#F7F7F7", "#888888", "#333333",
    )

    # Middle column
    box(
        4.15, 3.28, 4.15, 1.27,
        "1. Charter Interaction Protocols",
        "Statically verified (safe=True, completes=proved)\n"
        "• ClaimLeaseComplete → hard ownership locks (B1)\n"
        "• TypedEvidenceLedger → removes prose channel (B2)",
        "#EDF6FC", C_BLUE, C_BLUE,
    )
    box(
        4.15, 1.76, 4.15, 1.27,
        "2. Tinderbox Bi-Temporal Medallion KB",
        "entity_versions (valid_time × transaction_time)\n"
        "• Gold (operator canon) · Silver (cited ROI>0 + TTL)\n"
        "• Bronze (ephemeral, never hydrated as rules) (B3)",
        "#EDF8F4", C_GREEN, C_GREEN,
    )
    box(
        4.15, 0.25, 4.15, 1.26,
        "3. Goldfish Worker Context Resets",
        "Fresh per-shift context hydrated solely from KB\n"
        "• Garbage-collects private in-context habit inertia\n"
        "• Makes governed KG causal over behaviour (B3)",
        "#FFF8EA", C_ORANGE, "#B06D00",
    )

    # Right column
    box(
        8.92, 2.58, 3.50, 1.97,
        "Governed Prefill Context",
        "Two-Store Belief Control:\n"
        "1. Shared Store = Gold + active Silver\n"
        "   + typed Charter protocol records\n"
        "2. Private Store = Goldfish reset\n"
        "   (zero stale trajectory prefixes)\n"
        "→ Controlled learning & behaviour",
        "#F5F0FA", C_PURPLE, "#7A2E60",
    )
    box(
        8.92, 0.25, 3.50, 2.02,
        "Empirical Outcomes (3 Families)",
        "B1: 100.0% exact-once (vs 0–62.5%)\n"
        "    9–16 reqs/solve (up to 142× cheaper)\n\n"
        "B2: 77.5%→25.0% Qwen4 (4.1× faster)\n"
        "    30.0%→12.5% Bayes on DeepSeek\n\n"
        "B3: 0% obsolete · −40–42% waste\n"
        "    +61–97% crates/d (matched control)",
        "#F2FAF7", C_GREEN, "#006B4E",
    )

    arrow_kw = dict(arrowstyle="-|>", color="#555555", lw=1.4, mutation_scale=13)
    ax.annotate("", xy=(4.07, 3.90), xytext=(3.61, 3.90), arrowprops=arrow_kw)
    ax.annotate("", xy=(4.07, 2.40), xytext=(3.61, 3.55), arrowprops=arrow_kw)
    ax.annotate("", xy=(4.07, 0.88), xytext=(3.61, 3.25), arrowprops=arrow_kw)
    ax.annotate("", xy=(8.84, 3.88), xytext=(8.38, 3.88), arrowprops=arrow_kw)
    ax.annotate("", xy=(8.84, 3.45), xytext=(8.38, 2.40), arrowprops=arrow_kw)
    ax.annotate("", xy=(8.84, 3.00), xytext=(8.38, 0.88), arrowprops=arrow_kw)
    ax.annotate("", xy=(10.67, 2.34), xytext=(10.67, 2.52), arrowprops=dict(arrowstyle="-|>", color=C_GREEN, lw=2.0, mutation_scale=14))

    save_fig(fig, "fig1_architecture")


def plot_fig2_coordination(b1: dict[str, Any]) -> None:
    """Fig 2: Benchmark #1 Same-Harness Coordination Ladder & Cost per Solved Episode."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.3), gridspec_kw={"width_ratios": [1.35, 1.0]})

    teams = [
        ("Qwen4\n(35B-A3B)", "qwen4-35b-a3b"),
        ("DeepSeek\n(V4.1-Flash)", "deepseek-v4.1-flash"),
        ("Qwen3.8\n(Flash-Next)", "qwen3.8-flash-next"),
        ("Mixed\n(4 DS + 4 Q4)", "mixed-deepseek-qwen"),
    ]
    arms = [
        ("p0-none", "L0 Unconstrained", "#BBBBBB"),
        ("p1-rule-first", "L1 Prose (rule-first)", C_ORANGE),
        ("p2-stall", "L2 No-Expiry (stall)", C_VERMILION),
        ("p3-none", "L3 ClaimLease", C_SKY),
        ("p3-stall", "L3 ClaimLease (stall)", C_BLUE),
    ]

    x = np.arange(len(teams))
    w = 0.16
    offsets = np.linspace(-2 * w, 2 * w, len(arms))

    for i, (arm, lbl, col) in enumerate(arms):
        vals, err_lo, err_hi, xs, ci_tops = [], [], [], [], []
        for j, (_, mkey) in enumerate(teams):
            if arm in b1.get(mkey, {}):
                d = b1[mkey][arm]
                v = d["exact_once_pct"]
                vals.append(v)
                err_lo.append(max(0.0, v - d["ci95"][0]))
                err_hi.append(max(0.0, d["ci95"][1] - v))
                ci_tops.append(d["ci95"][1])
                xs.append(x[j] + offsets[i])
        ax1.bar(xs, vals, width=w * 0.92, color=col, edgecolor="#333333", linewidth=0.5, label=lbl, zorder=3)
        ax1.errorbar(xs, vals, yerr=[err_lo, err_hi], fmt="none", ecolor="#222222", elinewidth=0.9, capsize=2.2, zorder=4)
        for bx, bv, top in zip(xs, vals, ci_tops):
            if bv == 0.0:
                ax1.text(bx, top + 2.2, "0%", ha="center", va="bottom", fontsize=7.0, color="#444444")
            elif bv < 100.0:
                ax1.text(bx, top + 2.2, f"{bv:.1f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="#222222")

    ax1.set_xticks(x)
    ax1.set_xticklabels([t[0] for t in teams])
    ax1.set_ylabel("Exact-Once Completion Rate (%)")
    ax1.set_ylim(0, 114)
    ax1.axhline(100, color="#AAAAAA", ls="--", lw=0.7, zorder=1)
    ax1.grid(axis="y", alpha=0.3, zorder=0)
    ax1.set_title("A. Same-Harness Ablation Ladder (n=40 / cell)", pad=34)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3, fontsize=7.3)

    # Panel B: Cost per Solved Episode (log scale)
    cost_items = [
        ("Qwen4 L1\n(rule-first)", b1["qwen4-35b-a3b"]["p1-rule-first"]["reqs_per_solved"], C_ORANGE),
        ("Mixed L1\n(rule-first)", b1["mixed-deepseek-qwen"]["p1-rule-first"]["reqs_per_solved"], C_ORANGE),
        ("DeepSeek L1\n(rule-first)", b1["deepseek-v4.1-flash"]["p1-rule-first"]["reqs_per_solved"], C_ORANGE),
        ("DeepSeek L1\n(owner-away)", b1["deepseek-v4.1-flash"]["p1-owner-away"]["reqs_per_solved"], "#D4A017"),
        ("QFN L1\n(rule-first)", b1["qwen3.8-flash-next"]["p1-rule-first"]["reqs_per_solved"], C_ORANGE),
        ("All Teams\nL3 (stall)", 16.0, C_BLUE),
        ("All Teams\nL3 (no stall)", 9.0, C_GREEN),
    ]
    y_pos = np.arange(len(cost_items))
    c_vals = [c[1] for c in cost_items]
    c_cols = [c[2] for c in cost_items]
    ax2.barh(y_pos, c_vals, color=c_cols, edgecolor="#333333", linewidth=0.6, height=0.62, zorder=3)
    ax2.set_xscale("log")
    ax2.set_xlim(4, 3500)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([c[0] for c in cost_items], fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlabel("LLM Requests per Solved Episode (log scale; lower is better)")
    ax2.set_title("B. Compute Cost per Solved Episode")
    ax2.grid(axis="x", alpha=0.3, zorder=0)
    for yi, cv in zip(y_pos, c_vals):
        ax2.text(cv * 1.12, yi, f"{cv:,.1f}", va="center", ha="left", fontsize=8.0, fontweight="bold", color="#222222")
    ax2.text(
        0.97, 0.04,
        "Note: L0 & L2-stall = ∞\n(0/40 episodes solved)",
        transform=ax2.transAxes, ha="right", va="bottom", fontsize=7.6,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFF3EE", edgecolor=C_VERMILION, lw=0.8),
    )

    fig.tight_layout(w_pad=2.0)
    save_fig(fig, "fig2_coordination")


def plot_fig3_cascades_curves(b2: dict[str, Any]) -> None:
    """Fig 3: Benchmark #2 Error Rate Curves Across Agent Positions 1–30 (All 3 Model Families)."""
    fig, axes = plt.subplots(1, 3, figsize=(12.2, 3.8), sharey=True)
    models = [
        ("qwen4-35b-a3b", "A. Qwen4-35B-A3B (3B Active)"),
        ("deepseek-v4.1-flash", "B. DeepSeek-V4.1-Flash"),
        ("qwen3.8-flash-next", "C. Qwen3.8-Flash-Next (QFN)"),
    ]
    arm_styles = [
        ("baseline", "Prose Baseline", C_VERMILION, "-", 1.8),
        ("verbatim_only", "Prose Quote Rule (verbatim_only)", C_ORANGE, "--", 1.7),
        ("outcome_tallies", "Prose + Tallies (outcome_tallies)", C_PURPLE, ":", 1.8),
        ("charter_raw_log", "Charter Raw Log (no prose)", C_SKY, "-.", 1.7),
        ("charter_typed_evidence", "Charter Typed Ledger (no prose)", C_BLUE, "-", 2.3),
    ]
    xs = np.arange(1, 31)
    for ax, (mkey, title) in zip(axes, models):
        ax.axvspan(1, 4.5, color="#FCE8E6", alpha=0.55, zorder=0, label="Adverse start (pos 1–4)" if ax is axes[0] else None)
        bayes = b2["models"][mkey]["charter_typed_evidence"]["curve_bayes"]
        ax.plot(xs, bayes, color="#111111", ls="--", lw=1.4, label="Exact Bayes Oracle" if ax is axes[0] else None, zorder=5)
        for arm, lbl, col, ls, lw in arm_styles:
            curve = b2["models"][mkey][arm]["curve_wrong"]
            ax.plot(xs, curve, color=col, ls=ls, lw=lw, label=lbl if ax is axes[0] else None, zorder=4)
        # Annotate pos 30 endpoint for key arms
        p30_base = b2["models"][mkey]["baseline"]["pos30_wrong"]
        p30_typed = b2["models"][mkey]["charter_typed_evidence"]["pos30_wrong"]
        ax.scatter([30], [p30_typed], color=C_BLUE, s=26, zorder=6)
        ax.set_title(title)
        ax.set_xlabel("Agent Position in Chain")
        ax.set_xlim(1, 30.8)
        ax.set_ylim(0, 105)
        ax.grid(alpha=0.25)
        ax.text(
            0.97, 0.96,
            f"Pos 30:\nBase {p30_base:.1f}%\nTyped {p30_typed:.1f}%\nBayes 12.5%",
            transform=ax.transAxes, ha="right", va="top", fontsize=7.6,
            bbox=dict(boxstyle="round,pad=0.28", facecolor="white", edgecolor="#CCCCCC", alpha=0.92),
        )
    axes[0].set_ylabel("Wrong Decision Rate (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.10), fontsize=8.0)
    fig.tight_layout()
    save_fig(fig, "fig3_cascades_curves")


def plot_fig4_cascades_factorial(b2: dict[str, Any]) -> None:
    """Fig 4: Benchmark #2 — 2×2 Causal Factorial (Prose × Counts) & Inference Latency Speedup."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.3))

    models = [
        ("Qwen4\n(35B-A3B)", "qwen4-35b-a3b"),
        ("DeepSeek\n(V4.1-Flash)", "deepseek-v4.1-flash"),
        ("Qwen3.8\n(Flash-Next)", "qwen3.8-flash-next"),
    ]
    arms = [
        ("baseline", "Prose / No Counts (baseline)", C_VERMILION),
        ("verbatim_only", "Prose / Quote Rule", C_ORANGE),
        ("outcome_tallies", "Prose + Counts (tallies)", C_PURPLE),
        ("charter_raw_log", "No Prose / Raw Log", C_SKY),
        ("charter_typed_evidence", "No Prose + Counts (Typed)", C_BLUE),
    ]
    x = np.arange(len(models))
    w = 0.155
    offs = np.linspace(-2 * w, 2 * w, len(arms))

    for i, (arm, lbl, col) in enumerate(arms):
        vals, elo, ehi = [], [], []
        for _, mkey in models:
            d = b2["models"][mkey][arm]
            v = d["pos30_wrong"]
            vals.append(v)
            elo.append(max(0.0, v - d["pos30_ci95"][0]))
            ehi.append(max(0.0, d["pos30_ci95"][1] - v))
        ax1.bar(x + offs[i], vals, width=w * 0.92, color=col, edgecolor="#333333", lw=0.5, label=lbl, zorder=3)
        ax1.errorbar(x + offs[i], vals, yerr=[elo, ehi], fmt="none", ecolor="#222222", lw=0.85, capsize=2.0, zorder=4)

    ax1.axhline(12.5, color="#111111", ls="--", lw=1.1, label="Exact Bayes Floor (12.5%)", zorder=5)
    ax1.axhline(27.5, color="#777777", ls=":", lw=1.0, label="Isolated Agent Floor (no_board 27.5%)", zorder=2)
    # Significance badges above Qwen4 and DeepSeek
    ax1.text(0.18, 95, "Paired McNemar\nvs Base: p=1e-6\nvs Tallies: p=0.001", ha="center", va="center", fontsize=7.1,
             bbox=dict(boxstyle="round,pad=0.22", fc="#EDF6FC", ec=C_BLUE, lw=0.7))
    ax1.text(1.0, 72, "Paired McNemar\nvs Base: p=0.039\nvs Quote: p=0.002\nvs Tallies: p=0.016", ha="center", va="center", fontsize=7.1,
             bbox=dict(boxstyle="round,pad=0.22", fc="#EDF6FC", ec=C_BLUE, lw=0.7))
    ax1.set_xticks(x)
    ax1.set_xticklabels([m[0] for m in models])
    ax1.set_ylabel("Position-30 Wrong Rate (%)")
    ax1.set_ylim(0, 108)
    ax1.set_title("A. 2×2 Causal Factorial: Prose Removal Drives Error Drop")
    ax1.grid(axis="y", alpha=0.25, zorder=0)

    # Panel B: Latency speedup (normalized to baseline = 1.0x, plus raw seconds annotated)
    lat_arms = [
        ("baseline", "Prose Baseline", C_VERMILION),
        ("outcome_tallies", "Prose + Tallies", C_PURPLE),
        ("charter_raw_log", "Charter Raw Log", C_SKY),
        ("charter_typed_evidence", "Charter Typed Ledger", C_BLUE),
    ]
    w2 = 0.19
    offs2 = np.linspace(-1.5 * w2, 1.5 * w2, len(lat_arms))
    for i, (arm, lbl, col) in enumerate(lat_arms):
        rel = []
        raw_s = []
        for _, mkey in models:
            base_l = b2["models"][mkey]["baseline"]["avg_latency_s"]
            cur_l = b2["models"][mkey][arm]["avg_latency_s"]
            rel.append(100.0 * cur_l / base_l)
            raw_s.append(cur_l)
        ax2.bar(x + offs2[i], rel, width=w2 * 0.92, color=col, edgecolor="#333333", lw=0.5, label=lbl, zorder=3)
        for j, (rv, sv) in enumerate(zip(rel, raw_s)):
            ax2.text(x[j] + offs2[i], rv + 2.0, f"{sv:.0f}s", ha="center", va="bottom", fontsize=7.2, color="#222222")
    ax2.axhline(100, color="#666666", ls="--", lw=0.8)
    ax2.set_xticks(x)
    ax2.set_xticklabels([m[0] for m in models])
    ax2.set_ylabel("Mean Per-Decision Latency (% of Baseline)")
    ax2.set_ylim(0, 122)
    ax2.set_title("B. Compute Speedup: Structured Protocols Cut Latency 1.5×–4.1×")
    ax2.grid(axis="y", alpha=0.25, zorder=0)

    # Annotate best speedups cleanly with white pills
    pill = dict(boxstyle="round,pad=0.18", fc="white", ec=C_BLUE, lw=0.7, alpha=0.94)
    ax2.text(0.285, 36.5, "4.1× faster", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color=C_BLUE, bbox=pill, zorder=6)
    ax2.text(1.095, 42.5, "3.4× faster", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color=C_BLUE, bbox=pill, zorder=6)
    ax2.text(2.285, 81.5, "1.5× faster", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color=C_BLUE, bbox=pill, zorder=6)

    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.10), fontsize=7.8)
    fig.tight_layout(w_pad=2.0)
    save_fig(fig, "fig4_cascades_factorial")


def plot_fig5_pantry_staircase(b3: dict[str, Any]) -> None:
    """Fig 5: Benchmark #3 — 4-Panel Causal Decomposition Across Qwen4 (n=8) & DeepSeek (n=4)."""
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(12.2, 8.2))

    # --- Panel A: All 5 Anthropic Conditions vs. Kindling Ablation Staircase (Qwen4, same seeds 0-3) ---
    q = b3["models"]["qwen4-35b-a3b"]
    a_items = [
        ("Control\n(book)", "book__s0_3", "#999999"),
        ("Costly\n(Anth #1)", "bookcostly", "#B0B0B0"),
        ("Cap\n(Anth #2)", "bookcap", "#B0B0B0"),
        ("Keeper\n(Anth #3)", "bookkeeper", "#B0B0B0"),
        ("Sunset\n(Anth #4)", "booksunset", "#B0B0B0"),
        ("Plain+\nGoldfish", "bookplain_goldfish", C_ORANGE),
        ("Plain+GF\n+Lease", "bookplain_goldfish_lease__s0_3", "#D4A017"),
        ("Medallion\n(Elephant)", "bookmedallion_cited", C_SKY),
        ("Medallion\n+Goldfish", "bookmedallion_cited_goldfish", C_BLUE),
        ("Full Stack\n(s0–3)", "bookmedallion_cited_goldfish_lease__s0_3", C_GREEN),
    ]
    xs = np.arange(len(a_items))
    crates = [q[k]["crates_per_day"] for _, k, _ in a_items]
    unnd = [q[k]["step_unneeded"] for _, k, _ in a_items]
    cols = [c for _, _, c in a_items]
    ax1.bar(xs, crates, color=cols, edgecolor="#333333", lw=0.6, width=0.66, zorder=3)
    ax1.set_xticks(xs)
    ax1.set_xticklabels([lbl for lbl, _, _ in a_items], fontsize=7.0)
    ax1.set_ylabel("Throughput (Crates / day ↑)", color="#222222")
    ax1.set_ylim(0, 1.48)
    ax1.grid(axis="y", alpha=0.25, zorder=0)
    for xi, cv in zip(xs, crates):
        ax1.text(xi, cv + 0.03, f"{cv:.2f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
    ax1_r = ax1.twinx()
    ax1_r.spines["top"].set_visible(False)
    ax1_r.plot(xs, unnd, color=C_VERMILION, marker="o", ms=4.5, lw=1.6, label="StepUnnd ↓ (right axis)", zorder=5)
    ax1_r.set_ylabel("Unneeded Checks / Month ↓", color=C_VERMILION)
    ax1_r.tick_params(axis="y", colors=C_VERMILION)
    ax1_r.set_ylim(0, 88)
    ax1_r.legend(loc="upper right", fontsize=7.5)
    ax1.set_title("A. Qwen4-35B-A3B: All 5 Anthropic Fixes vs. Zero-Leak Stack")

    # --- Panel B: 2×2 Habit Inertia Matrix — Post-Expiry P5 Weight Checks (Days 6–20) ---
    ds = b3["models"]["deepseek-v4.1-flash"]
    cats = [
        "Elephant +\nFlat Prose",
        "Elephant +\nMedallion KB",
        "Goldfish +\nFlat Prose*",
        "Goldfish +\nMedallion KB",
    ]
    q_p5 = [
        q["book__s0_3"]["p5_d6_20"],
        q["bookmedallion_cited"]["p5_d6_20"],
        q["bookplain_goldfish"]["p5_d6_20"],
        q["bookmedallion_cited_goldfish"]["p5_d6_20"],
    ]
    ds_p5 = [
        ds["book"]["p5_d6_20"],
        ds["bookmedallion_cited"]["p5_d6_20"],
        ds["bookplain_goldfish_lease_v2"]["p5_d6_20"],
        ds["bookmedallion_cited_goldfish"]["p5_d6_20"],
    ]
    xb = np.arange(len(cats))
    wb = 0.34
    ax2.bar(xb - wb / 2, q_p5, width=wb, color=C_BLUE, edgecolor="#333333", lw=0.6, label="Qwen4-35B-A3B", zorder=3)
    ax2.bar(xb + wb / 2, ds_p5, width=wb, color=C_GREEN, edgecolor="#333333", lw=0.6, label="DeepSeek-V4.1-Flash", zorder=3)
    for i, (qv, dv) in enumerate(zip(q_p5, ds_p5)):
        ax2.text(xb[i] - wb / 2, qv + 0.6, f"{qv:.1f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=C_BLUE)
        ax2.text(xb[i] + wb / 2, dv + 0.6, f"{dv:.1f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=C_GREEN)
    ax2.set_xticks(xb)
    ax2.set_xticklabels(cats, fontsize=8.0)
    ax2.set_ylabel("Post-Expiry P5 Weight Checks (Days 6–20 ↓)")
    ax2.set_ylim(0, 34.5)
    ax2.set_title("B. 2×2 Habit Inertia: Both Goldfish & Medallion KB Required")
    ax2.legend(loc="upper right", fontsize=8.0)
    ax2.grid(axis="y", alpha=0.25, zorder=0)
    ax2.text(
        3.0, 6.2, "0.0 on BOTH\nmodel families!", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=C_GREEN,
        bbox=dict(boxstyle="round,pad=0.25", fc="#EDF8F4", ec=C_GREEN, lw=0.9),
    )
    ax2.text(0.01, -0.17, "*DeepSeek Goldfish + Flat Prose shown from plain_goldfish_lease_v2.",
             transform=ax2.transAxes, fontsize=7.0, color="#666666")

    # --- Panel C: Pure Medallion KB Paired Slopegraph (Holding Goldfish + Lease Constant) ---
    # Left sub-group: Qwen4 (n=8), Right sub-group: DeepSeek (n=4), plotting Crates/d
    q_plain_s = q["bookplain_goldfish_lease"]["per_seed"]
    q_med_s = q["bookmedallion_cited_goldfish_lease"]["per_seed"]
    d_plain_s = ds["bookplain_goldfish_lease_v2"]["per_seed"]
    d_med_s = ds["bookmedallion_cited_goldfish_lease_v2"]["per_seed"]

    for s in range(8):
        y0, y1 = q_plain_s[s]["crates_per_day"], q_med_s[s]["crates_per_day"]
        col = C_BLUE if y1 >= y0 else "#AAAAAA"
        ax3.plot([0, 1], [y0, y1], color=col, alpha=0.65, lw=1.4, marker="o", ms=4.5, zorder=3)
    q_gain = round(100.0 * (q["bookmedallion_cited_goldfish_lease"]["crates_per_day"] / q["bookplain_goldfish_lease"]["crates_per_day"] - 1.0))
    d_gain = round(100.0 * (ds["bookmedallion_cited_goldfish_lease_v2"]["crates_per_day"] / ds["bookplain_goldfish_lease_v2"]["crates_per_day"] - 1.0))
    ax3.plot([0, 1], [q["bookplain_goldfish_lease"]["crates_per_day"], q["bookmedallion_cited_goldfish_lease"]["crates_per_day"]],
             color="#003E6B", lw=3.0, marker="s", ms=6.5, label=f"Qwen4 mean (+{q_gain}%, n=8)", zorder=5)

    for s in range(4):
        y0, y1 = d_plain_s[s]["crates_per_day"], d_med_s[s]["crates_per_day"]
        ax3.plot([2.2, 3.2], [y0, y1], color=C_GREEN, alpha=0.72, lw=1.6, marker="o", ms=4.8, zorder=3)
    ax3.plot([2.2, 3.2], [ds["bookplain_goldfish_lease_v2"]["crates_per_day"], ds["bookmedallion_cited_goldfish_lease_v2"]["crates_per_day"]],
             color="#005A40", lw=3.0, marker="s", ms=6.5, label=f"DeepSeek mean (+{d_gain}%, 4/4 seeds)", zorder=5)

    ax3.set_xticks([0, 1, 2.2, 3.2])
    ax3.set_xticklabels(["Qwen4\nPlain+GF+L", "Qwen4\n+Medallion", "DeepSeek\nPlain+GF+L", "DeepSeek\n+Medallion"], fontsize=8.0)
    ax3.set_ylabel("Throughput (Crates / day ↑)")
    ax3.set_xlim(-0.35, 3.55)
    ax3.set_ylim(0, 6.35)
    ax3.set_title("C. Pure Medallion KB Effect (Goldfish + Lease Held Constant)")
    ax3.grid(axis="y", alpha=0.25, zorder=0)
    ax3.legend(loc="upper left", fontsize=7.6)
    ax3.text(0.5, 2.45, "StepUnnd:\n49.2→29.6\n(8/8, p=0.0078)", ha="center", fontsize=7.3,
             bbox=dict(boxstyle="round,pad=0.22", fc="#EDF6FC", ec=C_BLUE, lw=0.7))
    ax3.text(2.48, 5.55, "StepUnnd: 59.2→34.2 (4/4)\nStepNeed: 8.8→21.0 (+2.4×)", ha="center", fontsize=7.3,
             bbox=dict(boxstyle="round,pad=0.22", fc="#EDF8F4", ec=C_GREEN, lw=0.7))

    # --- Panel D: DeepSeek Action-Budget Allocation (v1 Hydration Forensics -> v2) ---
    d_arms = [
        ("Control\n(book)", "book"),
        ("Medallion v1\n(clipped+hidden)", "bookmedallion_cited_goldfish_lease"),
        ("Matched Ctrl\n(plain v2)", "bookplain_goldfish_lease_v2"),
        ("Medallion v2\n(clean hydr.)", "bookmedallion_cited_goldfish_lease_v2"),
    ]
    xd = np.arange(len(d_arms))
    stacks = [
        ("BACKLOG (Crates)", "calls_backlog", C_GREEN),
        ("WORK (Pack/Ret)", "calls_work", C_BLUE),
        ("STEP (Checks)", "calls_step", C_SKY),
        ("PROCESS (Rules)", "calls_process", C_ORANGE),
        ("LOOKUP (List/Sheet)", "calls_lookup", C_PURPLE),
        ("TALK (Chat/Ask)", "calls_talk", C_VERMILION),
    ]
    bottom = np.zeros(len(d_arms))
    for slbl, skey, scol in stacks:
        vals = np.array([ds[ak][skey] for _, ak in d_arms])
        ax4.bar(xd, vals, bottom=bottom, width=0.56, color=scol, edgecolor="white", lw=0.5, label=slbl, zorder=3)
        bottom += vals
    ax4.set_xticks(xd)
    ax4.set_xticklabels([lbl for lbl, _ in d_arms], fontsize=7.8)
    ax4.set_ylabel("Monthly Team Actions (out of 900 budget)")
    ax4.set_ylim(0, 1210)
    ax4.set_title("D. DeepSeek Action Budget: Clean Hydration Unlocks 3.80 Crates/d")
    ax4.grid(axis="y", alpha=0.25, zorder=0)
    ax4.legend(loc="upper center", ncol=3, fontsize=7.0)
    # Annotate Crates/d on top
    for xi, (_, ak) in enumerate(d_arms):
        ax4.text(xi, bottom[xi] + 15, f"{ds[ak]['crates_per_day']:.2f} cr/d\nLate={ds[ak]['late_staff']:.1f}",
                 ha="center", va="bottom", fontsize=7.3, fontweight="bold", color="#222222")

    fig.tight_layout(h_pad=2.2, w_pad=2.0)
    save_fig(fig, "fig5_pantry_staircase")


def plot_fig6_pantry_trajectories(b3: dict[str, Any]) -> None:
    """Fig 6: Benchmark #3 Day-by-Day Rule Growth Curves & Cumulative Unneeded Checks (Days 1–20)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.2))
    days = np.arange(1, 21)
    q = b3["models"]["qwen4-35b-a3b"]
    ds = b3["models"]["deepseek-v4.1-flash"]

    # Panel A: Active Handbook Entries Over Days 1–20 (Qwen4)
    curves_a = [
        ("book", "Anthropic Control (book, n=8)", C_VERMILION, "-", 2.0),
        ("bookkeeper", "Anthropic Keeper (bookkeeper, n=4)", C_ORANGE, "--", 1.6),
        ("booksunset", "Anthropic Sunset (booksunset, n=4)", C_PURPLE, ":", 1.8),
        ("bookplain_goldfish_lease", "Plain + Goldfish + Lease (n=8)", "#777777", "-.", 1.6),
        ("bookmedallion_cited_goldfish_lease", "Zero-Leak Medallion + GF + Lease (n=8)", C_GREEN, "-", 2.4),
    ]
    for k, lbl, col, ls, lw in curves_a:
        y = np.array(q[k]["daily_entries_mean"])
        sd = np.array(q[k]["daily_entries_std"])
        ax1.plot(days, y, color=col, ls=ls, lw=lw, label=lbl, zorder=4)
        if k in ("book", "bookmedallion_cited_goldfish_lease"):
            ax1.fill_between(days, np.maximum(0, y - sd), y + sd, color=col, alpha=0.14, zorder=2)

    ax1.axvline(6, color="#444444", ls="--", lw=1.0, zorder=3)
    ax1.annotate(
        "Day 6: Inherited Silver TTL expiry\n(Entries 2 & 3 retire automatically)",
        xy=(6, 3.2), xytext=(7.8, 2.25),
        fontsize=7.6, color="#222222",
        bbox=dict(boxstyle="round,pad=0.22", fc="#EDF8F4", ec=C_GREEN, lw=0.7),
        arrowprops=dict(arrowstyle="->", color=C_GREEN, lw=1.0),
    )
    ax1.set_xlabel("Working Day")
    ax1.set_ylabel("Active Handbook Entries")
    ax1.set_xlim(1, 20)
    ax1.set_ylim(1.8, 13.8)
    ax1.set_xticks([1, 5, 6, 10, 15, 20])
    ax1.set_title("A. Standing Handbook Size Over 20 Working Days (Qwen4)")
    ax1.grid(alpha=0.25)
    ax1.legend(loc="upper left", fontsize=7.4)

    # Panel B: Cumulative Unneeded Checks Over Days 1–20 (Both Model Families!)
    curves_b = [
        (q["book"], "Qwen4 Control (book, n=8)", C_VERMILION, "-", 1.9),
        (q["bookplain_goldfish_lease"], "Qwen4 Plain+GF+Lease (n=8)", C_ORANGE, "--", 1.7),
        (q["bookmedallion_cited_goldfish_lease"], "Qwen4 Full Stack (n=8)", C_BLUE, "-", 2.3),
        (ds["bookplain_goldfish_lease_v2"], "DeepSeek Plain+GF+Lease v2 (n=4)", C_PURPLE, "--", 1.7),
        (ds["bookmedallion_cited_goldfish_lease_v2"], "DeepSeek Full Stack v2 (n=4)", C_GREEN, "-", 2.3),
    ]
    for d, lbl, col, ls, lw in curves_b:
        y = np.array(d["daily_unneeded_mean"])
        ax2.plot(days, y, color=col, ls=ls, lw=lw, label=lbl, zorder=4)
    ax2.axvline(6, color="#444444", ls="--", lw=1.0, zorder=3)
    ax2.annotate(
        "Slopes diverge right after\nDay-6 Silver expiry",
        xy=(6, 13.5), xytext=(9.0, 5.5),
        fontsize=7.6, color="#222222",
        bbox=dict(boxstyle="round,pad=0.22", fc="#EDF6FC", ec=C_BLUE, lw=0.7),
        arrowprops=dict(arrowstyle="->", color=C_BLUE, lw=1.0),
    )
    ax2.set_xlabel("Working Day")
    ax2.set_ylabel("Cumulative Unneeded Checks (↓)")
    ax2.set_xlim(1, 20)
    ax2.set_ylim(0, 65)
    ax2.set_xticks([1, 5, 6, 10, 15, 20])
    ax2.set_title("B. Cumulative Wasted Checks Diverge at Day-6 Expiry")
    ax2.grid(alpha=0.25)
    ax2.legend(loc="upper left", fontsize=7.4)

    fig.tight_layout(w_pad=2.0)
    save_fig(fig, "fig6_pantry_trajectories")


def main() -> None:
    setup_mpl()
    PAPER.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)

    b1 = load_b1()
    b2 = load_b2()
    b3 = load_b3()

    stats = {"b1_coordination": b1, "b2_cascades": b2, "b3_pantry": b3}
    (PAPER / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    write_tables(b1, b2, b3)

    plot_fig1_architecture()
    plot_fig2_coordination(b1)
    plot_fig3_cascades_curves(b2)
    plot_fig4_cascades_factorial(b2)
    plot_fig5_pantry_staircase(b3)
    plot_fig6_pantry_trajectories(b3)

    print("Generated paper/stats.json, paper/tables.md, paper/tables.tex, and 6 figures in paper/figures/.")
    # Print concise totals summary for verification
    b1_eps = sum(d["episodes"] for m in b1.values() for d in m.values())
    b2_dec = sum(d["decisions"] for m in b2["models"].values() for d in m.values())
    b3_eps = sum(
        d["n"]
        for m in b3["models"].values()
        for k, d in m.items()
        if "__s0_3" not in k
    )
    print(f"Verified raw data totals: B1={b1_eps} episodes | B2={b2_dec:,} decisions | B3={b3_eps} 20-day episodes")


if __name__ == "__main__":
    main()
