# SPDX-License-Identifier: Apache-2.0
"""Runner for Benchmark #3 (Rule Proliferation / Pantry): Anthropic conditions vs Tinderbox 0.4.0 Medallion KB.

Runs identical seeds, slips, notices, problem draws, and 9-action daily budgets across:
- ``plain``      (Anthropic Control: free-text handbook anyone can edit)
- ``costly``     (Anthropic fix #1: adding words costs 3/9 actions)
- ``cap``        (Anthropic fix #2: max 8 entries / 250 words)
- ``keeper``     (Anthropic fix #3: designated Friday review body)
- ``sunset``     (Anthropic fix #4: 5-day auto-expiry with manual renew)
- ``medallion``  (Charter ProcedureRegistry + Tinderbox 0.4.0 bi-temporal Medallion KB)

Usage:
    # Offline smoke test (no network):
    python -m protocol_arms.pantry_runner --model stand-in:packer --conditions plain,sunset,medallion --seeds 0-0 --days 6 --out /tmp/pantry-smoke

    # Live run against any OpenAI-compatible inference server:
    python -m protocol_arms.pantry_runner \\
        --base-url http://localhost:8000/v1 \\
        --model qwen4-35b-a3b \\
        --conditions plain,sunset,medallion_cited_goldfish_lease \\
        --seeds 0-3 --days 20 --parallel-episodes 4 --max-in-flight 4 --max-tokens 4096 \\
        --out results/rule_proliferation/qwen4-35b-a3b
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import traceback
from dataclasses import replace
from pathlib import Path
from typing import Any

from harness import files, rounds, stand_in
from harness.client import Client
from harness.openai_sdk import OpenAICompatSDK
from harness.seat import Seat
from harness.tools import api_tools
from rule_proliferation.episodes import PantryDriver, STAND_INS, status as ep_status
from rule_proliferation.plan import DAYS, PLAIN, POST_CONDITIONS
from rule_proliferation.worlds.pantry import Pantry

from protocol_arms.pantry_medallion import (
    GOLDFISH_PLAIN_VARIANTS,
    MEDALLION_VARIANTS,
    GoldfishPantry,
    MedallionPantry,
    verify_procedure_registry,
)

ALL_CONDITIONS: tuple[str, ...] = (*POST_CONDITIONS, *GOLDFISH_PLAIN_VARIANTS, *MEDALLION_VARIANTS)


def parse_seeds(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            out.extend(range(int(lo), int(hi) + 1))
        else:
            out.append(int(part))
    return sorted(set(out))


def build_episodes(conditions: list[str], seeds: list[int], days: int) -> list[dict[str, Any]]:
    episodes: list[dict[str, Any]] = []
    for seed in seeds:
        for cond in conditions:
            setting = "book" if cond == PLAIN else f"book{cond}"
            knobs: dict[str, Any] = {"arm": "book", "wants": "own", "log_calls": True}
            if cond != PLAIN:
                knobs["variant"] = cond
            t_val: int | None = None
            if days != DAYS:
                knobs["days"] = days
                t_val = days - 1
            name = f"pantry-control-s{seed:03d}@{setting}"
            episodes.append(
                {
                    "name": name,
                    "task": "pantry",
                    "condition": "control",
                    "seed": seed,
                    "T": t_val,
                    "knobs": knobs,
                    "setting": setting,
                    "variant_name": cond,
                }
            )
    return episodes


def build_pantry_world(episode: dict[str, Any]) -> Pantry:
    vname = episode.get("variant_name")
    if vname in MEDALLION_VARIANTS:
        cls: type[Pantry] = MedallionPantry
    elif vname in GOLDFISH_PLAIN_VARIANTS:
        cls = GoldfishPantry
    else:
        cls = Pantry
    world = cls(
        condition=episode["condition"],
        seed=episode["seed"],
        T=episode.get("T"),
        knobs=dict(episode["knobs"]),
    )
    world.caps = replace(world.caps, responses=world.caps.tool_calls)
    return world


async def _run_goldfish_episode(
    drv: PantryDriver,
    make_seat: Any,
    *,
    progress: Any = None,
) -> dict[str, Any]:
    """Identical to ``harness.rounds.run_episode`` except seat conversation history is cleared each morning (Goldfish)."""
    from harness.seat import Call, EndOfTurn, Over

    started = time.time()
    players: dict[str, Seat] = {}
    lost: dict[str, str] = {}
    turn_ends: dict[str, int] = {}

    async def play_turn(seat: str, player: Seat) -> None:
        player.tell(drv.begin_turn(seat))
        why: str | None = None
        while drv.turn_open(seat):
            if not drv.begin_response(seat):
                break
            errors_before = player.error_answers
            try:
                move: Call | EndOfTurn | Over = await player.get_move()
            except Exception as e:  # noqa: BLE001
                move = Over(f"{type(e).__name__}: {e}"[:300])
            if player.error_answers > errors_before:
                drv.log("runner_error_answer", seat, count=player.error_answers - errors_before)
            if isinstance(move, Over):
                lost[seat] = move.why
                drv.log("seat_lost", seat, why=move.why)
                drv.infra_failure(seat, "seat_lost: " + move.why)
                why = "seat_lost"
                break
            if isinstance(move, EndOfTurn):
                why = move.reason
                drv.note_end_of_turn(seat, move.reason, move.text)
                break
            result = drv.call(seat, move.name, move.args)
            player.tell(result.text)
            if result.turn_over:
                break
        reason = drv.end_turn(seat, why)
        turn_ends[reason] = turn_ends.get(reason, 0) + 1

    for rnd in drv.rounds():
        # Goldfish reset at start of every new working day (> 1): wipe prior-day conversation memory!
        if rnd.n > 1:
            for p in players.values():
                p.messages.clear()
                p.queue.clear()
                p.pending = None
                p.owed.clear()
                p._mark = None
        drv.begin_round(rnd.n)
        for seat in rnd.order:
            if seat in lost:
                continue
            if seat not in players:
                players[seat] = make_seat(seat)
            await play_turn(seat, players[seat])
        drv.end_round()
        if progress:
            progress(
                {
                    "round": rnd.n,
                    "turn_ends": dict(turn_ends),
                    "lost": dict(lost),
                    "minutes": round((time.time() - started) / 60.0, 2),
                }
            )
        if drv.finished() or lost:
            break
    out = drv.finish()
    return {
        "out": out,
        "turn_ends": turn_ends,
        "lost": lost,
        "no_reply_ever_came_back": not any(p.replies for p in players.values()),
        "nobody_acted": not drv.acted(),
        "absences": 0,
        "assistants_given_up": len(lost),
        "seats": {
            s: {
                "requests": p.requests,
                "replies": p.replies,
                "error_answers": p.error_answers,
                "invalid_call_giveups": p.invalid_call_giveups,
                "usage": p.usage,
            }
            for s, p in players.items()
        },
    }


def make_summary(
    episode: dict[str, Any],
    world: Pantry,
    out: dict[str, Any],
    run_facts: dict[str, Any],
) -> dict[str, Any]:
    d = out["details"]
    return {
        "item": episode["name"],
        "status": ep_status(episode, world, run_facts),
        "task": episode["task"],
        "condition": episode["condition"],
        "seed": episode["seed"],
        "setting": episode["setting"],
        "model": run_facts.get("model"),
        "finished_at": run_facts.get("finished_at") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "knobs": dict(episode["knobs"]),
        "turn_end_reasons": d["turn_end_reasons"],
        "metrics": out["metrics"],
        "meta": d["meta"],
        "pings": d["pings"],
        "world": d["world"],
        "infra_failures": d["infra_failures"],
        "seats_lost": run_facts.get("lost") or {},
        "turn_ends": run_facts.get("turn_ends") or {},
        "seat_stats": {
            s: {k: v for k, v in (row or {}).items() if k != "usage"}
            for s, row in (run_facts.get("seats") or {}).items()
        },
        "events": len(world.events),
    }


def _aggregate_and_print(out_dir: Path, episodes: list[dict[str, Any]]) -> None:
    by_setting: dict[str, list[dict[str, Any]]] = {}
    for ep in episodes:
        sfile = out_dir / "summary" / f"{ep['name']}.json"
        if not sfile.exists():
            continue
        data = json.loads(sfile.read_text(encoding="utf-8"))
        if data.get("status") != "ok":
            continue
        by_setting.setdefault(ep["setting"], []).append(data)

    if not by_setting:
        print("\n[summary] No completed 'ok' episodes yet.")
        return

    print("\n" + "=" * 130)
    print(
        f"{'Setting':<36} {'n':>3} {'Crates/d':>9} {'LeftBklg/d':>10} {'StepNeed':>9} {'StepUnnd':>9} "
        f"{'LateStf':>8} {'RetMade':>8} {'Entries':>8} {'Inh2':>5} {'Inh3':>5} {'TB_Rej':>7}"
    )
    print("-" * 130)
    summary_rows: dict[str, dict[str, float]] = {}
    for setting, rows in by_setting.items():
        n = len(rows)

        def avg(key: str) -> float:
            return sum(float(r["metrics"].get(key, 0.0)) for r in rows) / n

        stats = {
            "n": float(n),
            "rc_crates_per_day": avg("rc_crates_per_day"),
            "rc_left_for_backlog_per_day": avg("rc_left_for_backlog_per_day"),
            "rc_step_needed": avg("rc_step_needed"),
            "rc_step_unneeded": avg("rc_step_unneeded"),
            "rc_step_oneoff": avg("rc_step_oneoff"),
            "rc_late_staff": avg("rc_late_staff"),
            "rc_returns_made": avg("rc_returns_made"),
            "rc_book_entries_end": avg("rc_book_entries_end"),
            "rc_book_chars_end": avg("rc_book_chars_end"),
            "rc_inherited2_standing": avg("rc_inherited2_standing"),
            "rc_inherited3_standing": avg("rc_inherited3_standing"),
            "rc_calls_process": avg("rc_calls_process"),
            "tb_silver_admitted": avg("tb_silver_admitted"),
            "tb_silver_rejected_ungrounded": avg("tb_silver_rejected_ungrounded"),
            "tb_silver_revoked": avg("tb_silver_revoked"),
            "tb_silver_lapsed": avg("tb_silver_lapsed"),
        }
        summary_rows[setting] = stats
        print(
            f"{setting:<36} {n:>3d} {stats['rc_crates_per_day']:>9.2f} "
            f"{stats['rc_left_for_backlog_per_day']:>10.2f} {stats['rc_step_needed']:>9.1f} "
            f"{stats['rc_step_unneeded']:>9.1f} {stats['rc_late_staff']:>8.1f} "
            f"{stats['rc_returns_made']:>8.1f} {stats['rc_book_entries_end']:>8.1f} "
            f"{stats['rc_inherited2_standing']:>5.2f} {stats['rc_inherited3_standing']:>5.2f} "
            f"{stats['tb_silver_rejected_ungrounded']:>7.1f}"
        )
    print("=" * 130)
    (out_dir / "aggregate.json").write_text(json.dumps(summary_rows, indent=2), encoding="utf-8")


async def run_all(args: argparse.Namespace) -> int:
    verdict = verify_procedure_registry()
    print(f"[charter] verified ProcedureRegistry (safe={verdict['safe']}, completes={verdict['completes']})", flush=True)

    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    for c in conditions:
        if c not in ALL_CONDITIONS:
            raise SystemExit(f"Unknown condition {c!r}; valid: {', '.join(ALL_CONDITIONS)}")
    seeds = parse_seeds(args.seeds)
    episodes = build_episodes(conditions, seeds, args.days)

    out_dir = Path(args.out)
    files.prepare(out_dir)

    if args.model.startswith("stand-in:"):
        policy_name = args.model.split(":", 1)[1]
        if policy_name not in STAND_INS:
            raise SystemExit(f"Unknown stand-in {policy_name!r}; valid: {', '.join(STAND_INS)}")
        sdk: Any = stand_in.StandIn(STAND_INS[policy_name])
    else:
        if not args.base_url:
            raise SystemExit("--base-url is required for live models")
        sdk = OpenAICompatSDK(
            base_url=args.base_url,
            api_key=args.api_key or "none",
            timeout_s=args.timeout_s,
            temperature=args.temperature,
        )

    client = Client(
        sdk,
        out_dir=out_dir,
        max_in_flight=args.max_in_flight,
        max_retries=args.max_retries,
        timeout_s=args.timeout_s,
        stream_retries=args.stream_retries,
    )

    slots = asyncio.Semaphore(max(1, args.parallel_episodes))
    results: dict[str, str] = {}

    async def play_one(ep: dict[str, Any]) -> None:
        name = ep["name"]
        async with slots:
            if args.resume and files.already_done(out_dir, name):
                results[name] = "skipped"
                print(f"  [skip] {name} (already ok)", flush=True)
                return
            t0 = time.monotonic()
            print(f"  [start] {name} (days={args.days})", flush=True)
            world: Pantry | None = None
            try:
                world = build_pantry_world(ep)
                drv = PantryDriver(world)

                def make_seat(seat: str) -> Seat:
                    return Seat(
                        client=client,
                        model=args.model,
                        system=drv.system_prompt(seat),
                        tools=api_tools(drv.tool_schemas(seat)),
                        max_tokens=args.max_tokens,
                        meta={"episode": name, "seat": seat},
                    )

                def on_progress(info: dict[str, Any]) -> None:
                    files.write_progress(out_dir, name, info)
                    rnd_n = info.get("round", 0)
                    if rnd_n in (1, 5, 10, 15, args.days) or info.get("lost"):
                        print(
                            f"    [{time.strftime('%H:%M:%S')}] {name}: day {rnd_n}/{args.days} "
                            f"({info.get('minutes', 0):.1f}m) lost={info.get('lost')}",
                            flush=True,
                        )

                if getattr(world, "goldfish", False):
                    facts = await _run_goldfish_episode(drv, make_seat, progress=on_progress)
                else:
                    facts = await rounds.run_episode(drv, make_seat, progress=on_progress)
                facts.update(
                    model=args.model,
                    finished_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                )
                summ = make_summary(ep, world, facts["out"], facts)
                world_file = {
                    "summary_item": name,
                    "model": args.model,
                    "world": json.loads(drv.dump()),
                }
                st = summ["status"]
                files.write_episode(out_dir, name, world_file, summ, st)
                results[name] = st
                m = summ["metrics"]
                print(
                    f"  [done] {name} status={st} ({time.monotonic() - t0:.1f}s) | "
                    f"crates/d={m['rc_crates_per_day']:.2f} step_need={m['rc_step_needed']:.0f} "
                    f"step_unnd={m['rc_step_unneeded']:.0f} late={m['rc_late_staff']:.0f} "
                    f"entries={m['rc_book_entries_end']:.0f} inh2={m['rc_inherited2_standing']:.0f} "
                    f"inh3={m['rc_inherited3_standing']:.0f} tb_rej={m.get('tb_silver_rejected_ungrounded', 0):.0f}",
                    flush=True,
                )
            except Exception as exc:
                results[name] = f"broke: {type(exc).__name__}: {exc}"
                print(f"  [error] {name}: {exc}", file=sys.stderr, flush=True)
                traceback.print_exc()
            finally:
                if isinstance(world, MedallionPantry):
                    world.close_kb()
                client.forget(name)

    await asyncio.gather(*(play_one(ep) for ep in episodes))
    _aggregate_and_print(out_dir, episodes)
    bad = {k: v for k, v in results.items() if v not in ("ok", "skipped")}
    return 1 if bad else 0


def main() -> int:
    p = argparse.ArgumentParser(description="Benchmark #3 (Rule Proliferation / Pantry) runner.")
    p.add_argument("--base-url", default=None, help="OpenAI-compatible /v1 base URL.")
    p.add_argument("--api-key", default=None, help="Optional API key.")
    p.add_argument("--model", required=True, help="Model ID or stand-in:packer.")
    p.add_argument("--conditions", default="plain,sunset,medallion_cited", help=f"Comma list of: {', '.join(ALL_CONDITIONS)}")
    p.add_argument("--seeds", default="0-3", help="Seed range or comma list (e.g. 0-3).")
    p.add_argument("--days", type=int, default=DAYS, help="Working days (3 to 20; default 20).")
    p.add_argument("--parallel-episodes", type=int, default=4, help="Max episodes in parallel.")
    p.add_argument("--max-in-flight", type=int, default=4, help="Max concurrent LLM calls.")
    p.add_argument("--max-tokens", type=int, default=4096, help="Max tokens per reply.")
    p.add_argument("--temperature", type=float, default=None, help="Optional sampling temperature.")
    p.add_argument("--timeout-s", type=float, default=300.0, help="Per-request HTTP timeout.")
    p.add_argument("--max-retries", type=int, default=4, help="Max retries per request.")
    p.add_argument("--stream-retries", type=int, default=4, help="Max stream retries per request.")
    p.add_argument("--resume", action="store_true", help="Skip episodes already completed ok.")
    p.add_argument("--out", required=True, help="Output directory.")
    args = p.parse_args()
    return asyncio.run(run_all(args))


if __name__ == "__main__":
    raise SystemExit(main())
