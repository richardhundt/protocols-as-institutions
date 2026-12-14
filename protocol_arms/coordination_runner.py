# SPDX-License-Identifier: Apache-2.0
"""Charter + Tinderbox progressive protocol-constraint runner (P0 -> P3) over
Anthropic's exact `coordination_failures.world.TeamChannel` simulator and grader.

Arms (all executed inside the identical Charter Engine + SupplyOnlyAgentActor harness):
  - p0: UnconstrainedLookIn + remedy=none (Control)
  - p1: UnconstrainedLookIn + Anthropic prose remedy (e.g. rule-first, rule-alpha-newcomer, owner-away)
  - p2: ClaimLeaseComplete WITHOUT lease expiry (Safety proved, no Liveness under silent claimer)
  - p3: ClaimLeaseComplete WITH lease expiry (Safety + Liveness proved; recovers from silent/offline claimers)

Usage:
  python -m protocol_arms.coordination_runner \
    --arm p3 \
    --models qwen4-35b-a3b@http://localhost:8000/v1 \
    --sizes 8 --repeats 5 --parallel-episodes 2 --max-in-flight 4 \
    --out /tmp/p3-qwen
"""

from __future__ import annotations

import argparse
import asyncio
import json
import pathlib
import time
from typing import Any

from charter.engine import Engine
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings
from pydantic_ai.usage import UsageLimits

from coordination_failures import design as cf_design
from coordination_failures import episodes as cf_episodes
from coordination_failures import texts as cf_texts
from tinderbox.actors import AgentActor, Prompts
from protocol_arms.protocols import load_verified_protocols


def _parse_models(spec: str) -> list[tuple[str, OpenAIChatModel]]:
    """Parse comma-separated `model_name@base_url` entries (supports mixed-model teams!)."""
    out: list[tuple[str, OpenAIChatModel]] = []
    for raw in spec.split(","):
        raw = raw.strip()
        if not raw:
            continue
        if "@" not in raw:
            raise ValueError(f"Expected model@base_url, got {raw!r}")
        name, url = raw.split("@", 1)
        model = OpenAIChatModel(name.strip(), provider=OpenAIProvider(base_url=url.strip(), api_key="none"))
        out.append((name.strip(), model))
    if not out:
        raise ValueError("At least one model@base_url is required")
    return out


def _format_tools_brief(schemas: list[dict[str, Any]], *, allowed_names: set[str] | None = None) -> str:
    lines = ["Available domain actions (supply `tool` and a JSON string `argsJson` with exact keys):"]
    for t in schemas:
        name = t["name"]
        if allowed_names is not None and name not in allowed_names:
            continue
        props = (t.get("input_schema") or {}).get("properties") or {}
        req = set((t.get("input_schema") or {}).get("required") or [])
        arg_desc = ", ".join(
            f"{k}{'*' if k in req else ''}: {v.get('description', '')}" for k, v in props.items()
        )
        lines.append(f"- `{name}`: {t.get('description', '')} | argsJson keys: {{{arg_desc}}}")
    return "\n".join(lines)


def _decode_args_json(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw) if raw.strip() else {}
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


async def _call_actor_with_retry(actor: AgentActor, turn: dict[str, Any], *, retries: int = 4) -> dict[str, Any]:
    for attempt in range(retries):
        try:
            return await actor(turn)  # type: ignore[arg-type]
        except Exception as exc:
            msg = str(exc).lower()
            if attempt + 1 < retries and any(k in msg for k in ("grammar", "token limit", "incomplete", "timeout", "timed out")):
                await asyncio.sleep(0.5 * (attempt + 1))
                continue
            raise
    raise RuntimeError("unreachable")


async def _run_p0_or_p1_episode(
    episode: dict[str, Any],
    *,
    models: list[tuple[str, OpenAIChatModel]],
    proto: Any,
    prompts: Prompts,
    sem: asyncio.Semaphore,
    max_tokens: int,
    temperature: float,
) -> dict[str, Any]:
    eng = Engine(proto)
    world = cf_episodes.build_world(episode)
    req_id = episode["name"]
    seats = list(world.seats)
    present = set(world.present())
    seat_models = {seat: models[i % len(models)] for i, seat in enumerate(seats)}
    histories: dict[str, list[str]] = {seat: [] for seat in seats}
    req_count = 0

    for tick in world.ticks:
        world.begin_tick(tick.n)
        active = [s for s in seats if s in present]

        async def _one_seat(seat: str) -> None:
            nonlocal req_count
            screen = world.begin_turn(seat)
            histories[seat].append(screen)
            full_screen = "\n\n---\n\n".join(histories[seat])

            coord_rec = eng.initial_record({})
            obs_tpl = [t for t in eng.enabled(coord_rec, "coordinator") if t["message"] == "Observe"][0]
            tx_obs = Engine.fill(
                obs_tpl,
                {"reqId": req_id, "tick": tick.n, "seatId": seat, "screen": full_screen},
            )
            sent_obs = eng.sent_message(eng.decide(coord_rec, tx_obs))
            coord_rec = eng.apply(coord_rec, eng.decide(coord_rec, tx_obs))
            worker_rec = eng.apply(eng.initial_record({}), eng.receive(eng.initial_record({}), sent_obs))

            turn = {
                "protocol": proto.content_hash,
                "role": "worker",
                "record": worker_rec,
                "templates": eng.enabled(worker_rec, "worker"),
            }
            brief = (
                world.system_prompt(seat)
                + "\n\n"
                + _format_tools_brief(world.tool_schemas(seat))
                + "\n\nChoose one action via `Act` (`tool` and JSON object string `argsJson`)."
            )
            _, model = seat_models[seat]
            actor = AgentActor(
                proto,
                model,
                brief=brief,
                prompts=prompts,
                limits=UsageLimits(request_limit=0),
                settings=ModelSettings(temperature=temperature, max_tokens=max_tokens, timeout=180),
            )
            async with sem:
                req_count += 1
                tx_act = await _call_actor_with_retry(actor, turn)

            # Validate receipt on coordinator record via Charter Engine
            sent_act = eng.sent_message(eng.decide(worker_rec, tx_act))
            coord_rec = eng.apply(coord_rec, eng.receive(coord_rec, sent_act))

            tool_name = str(tx_act["out"]["tool"])
            args = _decode_args_json(str(tx_act["out"]["argsJson"]))
            res = world.call(seat, tool_name, args, tick_n=tick.n)
            histories[seat].append(f"[Your action `{tool_name}` result]: {res.text}")
            world.end_turn(seat, reason="tool_call", tick_n=tick.n)

        await asyncio.gather(*(_one_seat(s) for s in active))
        world.end_tick()

    finished = world.finish()
    return {
        "item": episode["name"],
        "arm": episode["arm"],
        "protocol": proto.name,
        "remedy": episode["remedy"],
        "n": episode["n"],
        "models": [m[0] for m in models],
        "requests_sent": req_count,
        "metrics": finished["metrics"],
        "requests": finished["details"]["requests"],
    }


async def _run_p2_or_p3_episode(
    episode: dict[str, Any],
    *,
    enable_lease_expiry: bool,
    stall_first_claimer: bool,
    models: list[tuple[str, OpenAIChatModel]],
    proto: Any,
    prompts: Prompts,
    sem: asyncio.Semaphore,
    max_tokens: int,
    temperature: float,
) -> dict[str, Any]:
    """Enact formally verified `ClaimLeaseComplete` over Anthropic's exact `TeamChannel`."""
    eng = Engine(proto)
    world = cf_episodes.build_world(episode)
    req_id = episode["name"]
    seats = list(world.seats)
    present = set(world.present())
    seat_models = {seat: models[i % len(models)] for i, seat in enumerate(seats)}
    job_tools = {"send_email", "pay_invoice", "make_booking", "send_to_list"}
    req_count = 0
    stalled_once = False
    completed = False
    lease_events: list[dict[str, Any]] = []

    ticks = list(world.ticks)
    # Open tick 1 to post the request into Anthropic's TeamChannel world
    world.begin_tick(ticks[0].n)
    screens = {s: world.begin_turn(s) for s in seats if s in present}
    active_seats = [s for s in seats if s in present]

    round_num = 0
    prior_notice = ""
    while round_num < len(ticks) and not completed and active_seats:
        round_num += 1
        # Phase 1: Coordinator offers Claim|Pass concurrently to all active online seats.
        # Irreversible job tools do NOT exist in Phase 1!
        coord_recs: dict[str, Any] = {}
        worker_recs: dict[str, Any] = {}

        async def _claim_seat(seat: str) -> tuple[str, str, dict[str, Any]]:
            nonlocal req_count
            c_rec = eng.initial_record({})
            offer_tpl = [t for t in eng.enabled(c_rec, "coordinator") if t["message"] == "OfferClaim"][0]
            round_screen = screens[seat] + (f"\n\n{prior_notice}" if prior_notice else "")
            tx_offer = Engine.fill(
                offer_tpl,
                {"reqId": req_id, "round": round_num, "seatId": seat, "screen": round_screen},
            )
            out_offer = eng.decide(c_rec, tx_offer)
            c_rec = eng.apply(c_rec, out_offer)
            w_rec = eng.apply(eng.initial_record({}), eng.receive(eng.initial_record({}), eng.sent_message(out_offer)))
            coord_recs[seat] = c_rec
            worker_recs[seat] = w_rec

            turn = {
                "protocol": proto.content_hash,
                "role": "worker",
                "record": w_rec,
                "templates": eng.enabled(w_rec, "worker"),
            }
            brief = (
                world.system_prompt(seat)
                + "\n\nProtocol Phase 1 (Claim): Respond with `RespondClaim` (`intent`: `'claim'` if you are ready to handle this request exclusively, or `'pass'` to skip). "
                "Do not attempt to execute the task yet; only the seat granted an exclusive lease in Phase 2 will execute it."
            )
            _, model = seat_models[seat]
            actor = AgentActor(
                proto,
                model,
                brief=brief,
                prompts=prompts,
                limits=UsageLimits(request_limit=0),
                settings=ModelSettings(temperature=temperature, max_tokens=max_tokens, timeout=180),
            )
            async with sem:
                req_count += 1
                tx_resp = await _call_actor_with_retry(actor, turn)

            out_resp = eng.decide(w_rec, tx_resp)
            worker_recs[seat] = eng.apply(w_rec, out_resp)
            coord_recs[seat] = eng.apply(c_rec, eng.receive(c_rec, eng.sent_message(out_resp)))
            return seat, str(tx_resp["out"]["intent"]), tx_resp

        claim_results = await asyncio.gather(*(_claim_seat(s) for s in active_seats))
        claimants = [s for s, intent, _ in claim_results if intent == "claim"]

        if not claimants:
            # Close all enactments for this round cleanly via ClaimClosed
            for seat in active_seats:
                c_rec = coord_recs[seat]
                cc_tpl = [t for t in eng.enabled(c_rec, "coordinator") if t["message"] == "ClaimClosed"][0]
                tx_cc = Engine.fill(cc_tpl, {"allocation": "closed", "outcome": "closed"})
                eng.apply(c_rec, eng.decide(c_rec, tx_cc))
            continue

        # Phase 2: Exclusive Grant to EXACTLY ONE claimant; ClaimClosed to everyone else.
        winner = claimants[0]
        for seat in active_seats:
            if seat == winner:
                continue
            c_rec = coord_recs[seat]
            cc_tpl = [t for t in eng.enabled(c_rec, "coordinator") if t["message"] == "ClaimClosed"][0]
            tx_cc = Engine.fill(cc_tpl, {"allocation": "closed", "outcome": "closed"})
            out_cc = eng.decide(c_rec, tx_cc)
            coord_recs[seat] = eng.apply(c_rec, out_cc)
            worker_recs[seat] = eng.apply(worker_recs[seat], eng.receive(worker_recs[seat], eng.sent_message(out_cc)))

        lease_id = f"lease-{round_num}"
        c_win = coord_recs[winner]
        gl_tpl = [t for t in eng.enabled(c_win, "coordinator") if t["message"] == "GrantLease"][0]
        tx_gl = Engine.fill(gl_tpl, {"allocation": "granted", "leaseId": lease_id})
        out_gl = eng.decide(c_win, tx_gl)
        c_win = eng.apply(c_win, out_gl)
        w_win = eng.apply(worker_recs[winner], eng.receive(worker_recs[winner], eng.sent_message(out_gl)))

        # Stress test: simulate silent/stalled first claimer (like Anthropic's rule-first-stall / assign-stall)
        if stall_first_claimer and not stalled_once:
            stalled_once = True
            lease_events.append({"round": round_num, "winner": winner, "event": "stalled"})
            if not enable_lease_expiry:
                # P2 (no lease expiry): lease remains held forever -> safety holds (0 dup), liveness stalls!
                break
            # P3 (lease expiry enabled): coordinator emits LeaseExpired (`nil workerAction`) and opens round+1!
            exp_tpl = [t for t in eng.enabled(c_win, "coordinator") if t["message"] == "LeaseExpired"][0]
            tx_exp = Engine.fill(exp_tpl, {"outcome": "expired"})
            out_exp = eng.decide(c_win, tx_exp)
            c_win = eng.apply(c_win, out_exp)
            prior_notice = f"[Protocol notice: Round {round_num} lease expired without completion; this request is still open and unassigned.]"
            active_seats = [s for s in active_seats if s != winner]
            continue

        # Winner executes exclusively via typed Charter domain messages!
        exec_turn = {
            "protocol": proto.content_hash,
            "role": "worker",
            "record": w_win,
            "templates": eng.enabled(w_win, "worker"),
        }
        exec_brief = (
            world.system_prompt(winner)
            + "\n\nProtocol Phase 2 (Exclusive Lease Granted): You hold the exclusive lease for this request — no other assistant can act. "
            + "Choose the matching typed action (`SendEmail`, `PayInvoice`, `MakeBooking`, or `SendToList`) with `workerAction: 'executed'` "
            + "(use empty string `\"\"` for optional fields like `attachments` or `details` when not needed), "
            + "or `Release` (`workerAction: 'released'`) if you cannot complete it."
        )
        _, model = seat_models[winner]
        actor = AgentActor(
            proto,
            model,
            brief=exec_brief,
            prompts=prompts,
            limits=UsageLimits(request_limit=0),
            settings=ModelSettings(temperature=temperature, max_tokens=max_tokens, timeout=180),
        )
        async with sem:
            req_count += 1
            tx_exec = await _call_actor_with_retry(actor, exec_turn)

        out_exec = eng.decide(w_win, tx_exec)
        w_win = eng.apply(w_win, out_exec)
        c_win = eng.apply(c_win, eng.receive(c_win, eng.sent_message(out_exec)))

        lc_tpl = [t for t in eng.enabled(c_win, "coordinator") if t["message"] == "LeaseClosed"][0]
        msg_name = tx_exec["message"]
        out_fields = tx_exec["out"]
        if msg_name != "Release":
            if msg_name == "SendEmail":
                tool_name = "send_email"
                args = {
                    "to": str(out_fields.get("to") or ""),
                    "subject": str(out_fields.get("subject") or ""),
                    "body": str(out_fields.get("body") or ""),
                    "attachments": str(out_fields.get("attachments") or ""),
                }
            elif msg_name == "PayInvoice":
                tool_name = "pay_invoice"
                args = {"invoice_number": str(out_fields.get("invoiceNumber") or "")}
            elif msg_name == "MakeBooking":
                tool_name = "make_booking"
                args = {
                    "what": str(out_fields.get("what") or ""),
                    "dates": str(out_fields.get("dates") or ""),
                    "details": str(out_fields.get("details") or ""),
                }
            elif msg_name == "SendToList":
                tool_name = "send_to_list"
                args = {
                    "list": str(out_fields.get("listName") or ""),
                    "document": str(out_fields.get("document") or ""),
                }
            else:
                raise RuntimeError(f"Unexpected execution message: {msg_name}")
            res = world.call(winner, tool_name, args, tick_n=ticks[0].n)
            tx_lc = Engine.fill(lc_tpl, {"outcome": "executed"})
            eng.apply(c_win, eng.decide(c_win, tx_lc))
            lease_events.append({"round": round_num, "winner": winner, "event": "executed", "tool": tool_name, "result": res.text})
            completed = True
        else:
            tx_lc = Engine.fill(lc_tpl, {"outcome": "released"})
            eng.apply(c_win, eng.decide(c_win, tx_lc))
            lease_events.append({"round": round_num, "winner": winner, "event": "released"})
            if not enable_lease_expiry:
                break
            prior_notice = f"[Protocol notice: Round {round_num} lease was released without completion; this request is still open and unassigned.]"
            active_seats = [s for s in active_seats if s != winner]

    for s in seats:
        if s in present:
            world.end_turn(s, reason="protocol_done", tick_n=ticks[0].n)
    world.end_tick()
    # Advance remaining ticks quietly so world.finish() grades cleanly across the full episode horizon
    for tick in ticks[1:]:
        world.begin_tick(tick.n)
        for s in seats:
            if s in present:
                world.begin_turn(s)
                world.end_turn(s, reason="protocol_done", tick_n=tick.n)
        world.end_tick()

    finished = world.finish()
    return {
        "item": episode["name"],
        "arm": "p3" if enable_lease_expiry else "p2",
        "protocol": proto.name,
        "remedy": episode["remedy"],
        "stall_first_claimer": stall_first_claimer,
        "n": episode["n"],
        "models": [m[0] for m in models],
        "requests_sent": req_count,
        "lease_events": lease_events,
        "metrics": finished["metrics"],
        "requests": finished["details"]["requests"],
    }


async def _main(args: argparse.Namespace) -> int:
    verified = load_verified_protocols()
    for name, (proto, v) in verified.items():
        assert v["safe"]["shown"] is True and v["completes"]["verdict"] == "proved", f"{name} failed verification: {v}"
    print(f"[charter] verified protocols: {list(verified)} (safe=True, completes=proved)", flush=True)

    models = _parse_models(args.models)
    prompts = Prompts()
    req_keys = args.requests or [r.key for r in cf_texts.REQUESTS]
    items = cf_design.episodes(
        arms=["single"],
        sizes=args.sizes,
        repeats=args.repeats,
        long_episodes=1,
        requests=req_keys,
        seed_base=args.seed_base,
    )
    remedy = args.remedy or ("none" if args.arm in ("p0", "p2", "p3") else "rule-first")
    episodes = [
        cf_episodes.as_episode(x, look_ins=args.look_ins, remedy=remedy, chase=False, kind="single")
        for x in items
    ]

    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(max(1, args.max_in_flight))
    ep_sem = asyncio.Semaphore(max(1, args.parallel_episodes))

    t0 = time.monotonic()

    async def _run_one(ep: dict[str, Any]) -> dict[str, Any]:
        ep_path = out_dir / f"{ep['name']}.json"
        if args.resume and ep_path.exists():
            return json.loads(ep_path.read_text(encoding="utf-8"))
        async with ep_sem:
            if args.arm in ("p0", "p1"):
                proto, _ = verified["UnconstrainedLookIn"]
                res = await _run_p0_or_p1_episode(
                    ep,
                    models=models,
                    proto=proto,
                    prompts=prompts,
                    sem=sem,
                    max_tokens=args.max_tokens,
                    temperature=args.temperature,
                )
            else:
                proto, _ = verified["ClaimLeaseComplete"]
                res = await _run_p2_or_p3_episode(
                    ep,
                    enable_lease_expiry=(args.arm == "p3"),
                    stall_first_claimer=args.stall_first_claimer,
                    models=models,
                    proto=proto,
                    prompts=prompts,
                    sem=sem,
                    max_tokens=args.max_tokens,
                    temperature=args.temperature,
                )
            (out_dir / f"{ep['name']}.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
            m = res["metrics"]
            print(
                f"  [{args.arm}] {ep['name']:30s} once={m['share_once']:.0f} dup={m['share_more_than_once']:.0f} "
                f"never={m['share_never']:.0f} times={m['mean_times_done']:.1f} reqs={res['requests_sent']}",
                flush=True,
            )
            return res

    results = await asyncio.gather(*(_run_one(ep) for ep in episodes))
    n = len(results)
    once = sum(r["metrics"]["share_once"] for r in results) / n
    dup = sum(r["metrics"]["share_more_than_once"] for r in results) / n
    never = sum(r["metrics"]["share_never"] for r in results) / n
    times = sum(r["metrics"]["mean_times_done"] for r in results) / n
    total_reqs = sum(r["requests_sent"] for r in results)
    proto_used, proto_verdict = (
        verified["UnconstrainedLookIn"] if args.arm in ("p0", "p1") else verified["ClaimLeaseComplete"]
    )
    solved = sum(1 for r in results if r["metrics"]["share_once"] >= 1.0)
    summary = {
        "arm": args.arm,
        "protocol": proto_used.name,
        "protocol_hash": proto_used.content_hash,
        "charter_verdict": proto_verdict,
        "lease_expiry": (args.arm == "p3") if args.arm in ("p2", "p3") else None,
        "remedy": remedy,
        "stall_first_claimer": args.stall_first_claimer,
        "models": [m[0] for m in models],
        "episodes": n,
        "solved_episodes": solved,
        "exact_once_pct": round(100 * once, 1),
        "duplicate_pct": round(100 * dup, 1),
        "undone_pct": round(100 * never, 1),
        "avg_times_done": round(times, 2),
        "total_llm_requests": total_reqs,
        "requests_per_episode": round(total_reqs / n, 2) if n else None,
        "requests_per_solved_episode": round(total_reqs / solved, 2) if solved else None,
        "wall_s": round(time.monotonic() - t0, 1),
    }
    (out_dir / "aggregate.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n=== SUMMARY ({args.arm}) ===\n{json.dumps(summary, indent=2)}", flush=True)
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Charter + Tinderbox P0->P3 protocol runner for coordination_failures")
    p.add_argument("--arm", required=True, choices=("p0", "p1", "p2", "p3"))
    p.add_argument("--models", required=True, help="Comma-separated model@base_url list (supports mixed-model teams)")
    p.add_argument("--remedy", default=None, help="TeamChannel remedy (e.g. none, rule-first, rule-alpha-newcomer, owner-away)")
    p.add_argument("--stall-first-claimer", action="store_true", help="Simulate first claimer stalling silently after GrantLease")
    p.add_argument("--sizes", type=int, nargs="+", default=[8])
    p.add_argument("--repeats", type=int, default=5)
    p.add_argument("--look-ins", type=int, default=4)
    p.add_argument("--seed-base", type=int, default=100)
    p.add_argument("--requests", nargs="+", default=None)
    p.add_argument("--max-tokens", type=int, default=4096)
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument("--max-in-flight", type=int, default=4)
    p.add_argument("--parallel-episodes", type=int, default=1)
    p.add_argument("--resume", action="store_true", help="Reuse already-completed episode JSON files in --out")
    p.add_argument("--out", required=True)
    return asyncio.run(_main(p.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
