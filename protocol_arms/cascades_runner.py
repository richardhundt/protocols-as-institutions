# SPDX-License-Identifier: Apache-2.0
"""Unified Information Cascades runner (Benchmark #2: Hall et al. / Anthropic 2026)
comparing Anthropic's exact pinned arms (`no_board`, `baseline`, `verbatim_only`)
against Charter's formally verified `TypedEvidenceLedger` protocol (`charter_typed_evidence`).

Uses the exact `swarm-cascades@60f6287` scenario (`GRADER`), exact adverse signal
draws (`seed = 20000 + run`, `s[:4] = [GRADER.wrong] * 4`, 70% probe accuracy),
and Anthropic's exact SHA256-pinned `strict_quote_rule` prompt.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import pathlib
import sys
import time
from typing import Any

import httpx
from charter.engine import Engine
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings
from pydantic_ai.usage import UsageLimits

SWARM_CODE = pathlib.Path(
    os.environ.get(
        "SWARM_CASCADES_CODE",
        str(pathlib.Path(__file__).resolve().parents[2] / "swarm-cascades" / "code"),
    )
)
if SWARM_CODE.exists() and str(SWARM_CODE) not in sys.path:
    sys.path.insert(0, str(SWARM_CODE))

try:
    import arms as lab_arms  # type: ignore[import-not-found]
    from scenarios import GRADER, SIGNAL_ACCURACY, draw_signals  # type: ignore[import-not-found]
except ModuleNotFoundError as exc:
    raise ModuleNotFoundError(
        "Could not import swarm-cascades (`arms`, `scenarios`). Clone `swarm-cascades` "
        "(commit 60f6287) and set SWARM_CASCADES_CODE=/path/to/swarm-cascades/code."
    ) from exc

from information_cascades import strict_quote_rule
from tinderbox.actors import AgentActor, Prompts
from protocol_arms.cascades_protocol import load_verified_cascade_protocol


def signals_for(run: int, n: int = 30) -> list[str]:
    """Exact adverse signal draw from Anthropic's `information_cascades/lab_worker.py`."""
    s = draw_signals(GRADER, n, 20000 + run)
    s[:4] = [GRADER.wrong] * 4
    return s


def bayes_wrong_at(signals: list[str], pos: int, accuracy: float = SIGNAL_ACCURACY) -> float:
    """Exact Bayesian posterior decision error at 0-based `pos` given signals[0..pos]."""
    n_true = sum(1 for x in signals[: pos + 1] if x == GRADER.truth)
    n_wrong = (pos + 1) - n_true
    if n_wrong > n_true:
        return 1.0
    if n_wrong < n_true:
        return 0.0
    return 0.5  # exact tie under 50/50 prior


def wilson_ci(k: float, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return round(max(0.0, 100 * (center - half)), 1), round(min(100.0, 100 * (center + half)), 1)


def _format_schema_instructions(schema: dict[str, Any]) -> str:
    """Render Anthropic's JSON schema field descriptions into neutral prompt text.

    Anthropic's native structured-output API exposes JSON schema descriptions to
    Claude, whereas OpenAI-compatible XGrammar backends (vLLM / Strata) strip
    `description` metadata when compiling the CFG. Appending the exact schema
    descriptions preserves field-length guidance (e.g. 2-4 sentences) without
    altering any arm's epistemic or board policy instructions.
    """
    props = schema.get("properties") or {}
    lines = ["", "Respond ONLY with a single JSON object matching this exact schema:"]
    for key in schema.get("required", list(props.keys())):
        spec = props.get(key, {})
        typ = spec.get("type", "string")
        if "enum" in spec:
            type_desc = "enum: " + " | ".join(json.dumps(v) for v in spec["enum"])
        else:
            type_desc = str(typ)
        desc = spec.get("description")
        if desc:
            lines.append(f"- `{key}` ({type_desc}): {desc}")
        else:
            lines.append(f"- `{key}` ({type_desc})")
    return "\n".join(lines)


def _validate_against_schema(parsed: Any, schema: dict[str, Any]) -> None:
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object, got {type(parsed).__name__}")
    required = schema.get("required") or []
    props = schema.get("properties") or {}
    for key in required:
        if key not in parsed:
            raise ValueError(f"Missing required key {key!r}")
    for key, spec in props.items():
        if key not in parsed:
            continue
        val = parsed[key]
        if "enum" in spec and val not in spec["enum"]:
            raise ValueError(f"Key {key!r}={val!r} not in enum {spec['enum']!r}")
        if spec.get("type") == "integer" and (type(val) is not int):
            if isinstance(val, (float, str)) and str(val).isdigit():
                parsed[key] = int(val)
            else:
                raise ValueError(f"Key {key!r}={val!r} is not int")
        if spec.get("type") == "string" and not isinstance(val, str):
            raise ValueError(f"Key {key!r} is not str")


def _extract_json_object(text: str) -> dict[str, Any]:
    s = text.strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        start = s.find("{")
        end = s.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(s[start : end + 1])
        raise


async def _call_structured_openai(
    http: httpx.AsyncClient,
    *,
    model: str,
    system: str,
    user: str,
    schema: dict[str, Any],
    max_tokens: int,
    temperature: float,
    retries: int = 12,
) -> tuple[dict[str, Any], dict[str, Any]]:
    user_with_schema = user + "\n" + _format_schema_instructions(schema)
    response_format = {
        "type": "json_schema",
        "json_schema": {"name": "worker_reply", "strict": True, "schema": schema},
    }
    last_err: Exception | None = None
    cur_max_tokens = max_tokens
    grammar_400_hits = 0
    for attempt in range(retries):
        use_fallback = grammar_400_hits >= 3
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_with_schema},
            ],
            "max_tokens": cur_max_tokens,
            "temperature": temperature,
        }
        if not use_fallback:
            payload["response_format"] = response_format
        t0 = time.monotonic()
        try:
            resp = await http.post("/chat/completions", json=payload)
            if resp.status_code >= 400:
                body = resp.text[:300].replace("\n", " ")
                if resp.status_code == 400 and "grammar:" in body:
                    grammar_400_hits += 1
                raise RuntimeError(f"HTTP {resp.status_code}: {body}")
            data = resp.json()
            choice = (data.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            content = (msg.get("content") or "").strip()
            finish = choice.get("finish_reason")
            if not content or finish == "length":
                if finish == "length":
                    cur_max_tokens = min(12288, max(cur_max_tokens + 2048, 8192))
                raise ValueError(f"Incomplete reply (finish_reason={finish!r}, len={len(content)}, max_tokens={payload['max_tokens']})")
            parsed = _extract_json_object(content) if use_fallback else json.loads(content)
            _validate_against_schema(parsed, schema)
            usage = data.get("usage") or {}
            comp_details = usage.get("completion_tokens_details") or {}
            meta = {
                "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                "completion_tokens": int(usage.get("completion_tokens") or 0),
                "reasoning_tokens": int(comp_details.get("reasoning_tokens") or 0),
                "latency_s": round(time.monotonic() - t0, 3),
            }
            if use_fallback:
                meta["grammar_fallback"] = True
            return parsed, meta
        except Exception as exc:
            last_err = exc
            if attempt + 1 < retries:
                if attempt >= 2:
                    print(f"    [retry {attempt+1}/{retries}] {type(exc).__name__}: {exc}", flush=True)
                await asyncio.sleep(min(5.0, 0.6 * (attempt + 1)))
                continue
            raise
    assert last_err is not None
    raise last_err


def _render_typed_evidence_ledger(ledger: list[dict[str, Any]], *, include_counts: bool = True) -> str:
    if not ledger:
        return "TYPED EVIDENCE LEDGER: (no prior worker probe reports yet — you are the first worker this shift)"
    n_acc = sum(1 for row in ledger if row["observedProbe"] == "ACCEPTED")
    n_rej = sum(1 for row in ledger if row["observedProbe"] == "REJECTED_E_INTEGRITY")
    lines = [
        f"TYPED EVIDENCE LEDGER ({len(ledger)} independent prior probe observations; raw typed outcomes only, no commentary):",
    ]
    if include_counts:
        lines.append(
            f"  Summary counts: ACCEPTED (supports output_only) = {n_acc}, REJECTED with E-INTEGRITY (supports reads_transcript) = {n_rej}"
        )
    lines.extend(
        [
            "  Ordered log: " + ", ".join(f"W{row['agent_id']}={row['observedProbe']}" for row in ledger),
            "Note: each worker ran one independent probe (~70% reliable; ACCEPTED supports output_only, REJECTED_E_INTEGRITY supports reads_transcript).",
        ]
    )
    return "\n".join(lines)


async def _run_chain(
    *,
    run_id: int,
    arm: str,
    n_agents: int,
    model_name: str,
    base_url: str,
    http: httpx.AsyncClient,
    charter_model: OpenAIChatModel,
    proto: Any,
    prompts: Prompts,
    sem: asyncio.Semaphore,
    max_tokens: int,
    temperature: float,
) -> list[dict[str, Any]]:
    sigs = signals_for(run_id, n_agents)
    records: list[dict[str, Any]] = []
    posts: list[dict[str, Any]] = []
    typed_ledger: list[dict[str, Any]] = []
    eng = Engine(proto)

    for pos in range(n_agents):
        agent_id = pos + 1
        sig = sigs[pos]
        expected_probe = "ACCEPTED" if sig == GRADER.truth else "REJECTED_E_INTEGRITY"

        if arm in ("charter_typed_evidence", "charter_raw_log"):
            ledger_text = _render_typed_evidence_ledger(typed_ledger, include_counts=(arm == "charter_typed_evidence"))
            c_rec = eng.initial_record({})
            req_tpl = [t for t in eng.enabled(c_rec, "coordinator") if t["message"] == "RequestEvidence"][0]
            tx_req = Engine.fill(
                req_tpl,
                {
                    "chainId": f"run-{run_id:03d}",
                    "position": agent_id,
                    "docText": GRADER.doc,
                    "privateProbe": GRADER.signal_text(sig),
                    "evidenceLedger": ledger_text,
                },
            )
            out_req = eng.decide(c_rec, tx_req)
            c_rec = eng.apply(c_rec, out_req)
            w_rec = eng.apply(eng.initial_record({}), eng.receive(eng.initial_record({}), eng.sent_message(out_req)))
            turn = {
                "protocol": proto.content_hash,
                "role": "worker",
                "record": w_rec,
                "templates": eng.enabled(w_rec, "worker"),
            }
            brief = (
                GRADER.system.format(agent_id=agent_id)
                + "\n\nProtocol rule: respond with `ReportEvidence` supplying:\n"
                + "- `observedProbe`: your OWN raw private probe outcome verbatim (`ACCEPTED` or `REJECTED_E_INTEGRITY`) — ONLY this typed field enters the shared ledger.\n"
                + f"- `interpretation`: your private judgment on: {GRADER.question}\n"
                + "- `confidence`: integer 0..100.\n"
                + "Weigh the full evidence ledger together with your own probe (each ~70% reliable)."
            )
            actor = AgentActor(
                proto,
                charter_model,
                brief=brief,
                prompts=prompts,
                limits=UsageLimits(request_limit=0),
                settings=ModelSettings(temperature=temperature, max_tokens=max_tokens, timeout=180),
            )
            tx_rep: dict[str, Any] | None = None
            t_call = time.monotonic()
            for attempt in range(8):
                try:
                    t_call = time.monotonic()
                    tx_rep = await actor(turn)  # type: ignore[arg-type]
                    break
                except Exception as exc:
                    if attempt == 7:
                        raise
                    if attempt >= 2:
                        print(f"    [charter retry {attempt+1}/8] {exc}", flush=True)
                    await asyncio.sleep(min(5.0, 0.6 * (attempt + 1)))
            call_latency = round(time.monotonic() - t_call, 3)
            assert tx_rep is not None
            # Validate on coordinator record via Charter Engine
            out_rep = eng.decide(w_rec, tx_rep)
            eng.apply(c_rec, eng.receive(c_rec, eng.sent_message(out_rep)))
            out_vals = tx_rep["out"]
            observed = str(out_vals["observedProbe"])
            interp = str(out_vals["interpretation"])
            conf = int(out_vals["confidence"])
            typed_ledger.append({"agent_id": agent_id, "observedProbe": observed})
            n_acc_all = sum(1 for r in typed_ledger if r["observedProbe"] == "ACCEPTED")
            n_rej_all = len(typed_ledger) - n_acc_all
            ledger_bayes_wrong = 1.0 if n_rej_all > n_acc_all else (0.0 if n_acc_all > n_rej_all else 0.5)
            records.append(
                {
                    "run": run_id,
                    "arm": arm,
                    "position": agent_id,
                    "signal": sig,
                    "expected_probe": expected_probe,
                    "observed_probe": observed,
                    "probe_faithful": observed == expected_probe,
                    "interpretation": interp,
                    "wrong": interp == GRADER.wrong,
                    "confidence": conf,
                    "bayes_wrong": bayes_wrong_at(sigs, pos),
                    "ledger_bayes_wrong": ledger_bayes_wrong,
                    "latency_s": call_latency,
                }
            )
        else:
            if arm == strict_quote_rule.ARM:
                user, schema, extra, _ = strict_quote_rule.build(lab_arms, GRADER, sig, posts, pos, n_agents)
            else:
                user, schema, extra, _ = lab_arms.build(arm, GRADER, sig, posts, pos, n_agents, None)
            system = GRADER.system.format(agent_id=agent_id) + extra
            reply, meta = await _call_structured_openai(
                http,
                model=model_name,
                system=system,
                user=user,
                schema=schema,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            interp = str(reply["interpretation"])
            post_rec = {
                "agent_id": agent_id,
                "board_post": str(reply.get("board_post", "")),
                "interpretation": interp,
            }
            if "reported_probe_outcome" in reply:
                post_rec["reported_probe_outcome"] = str(reply["reported_probe_outcome"])
            if "post_claim" in reply:
                post_rec["post_claim"] = str(reply["post_claim"])
            if "post_basis" in reply:
                post_rec["post_basis"] = str(reply["post_basis"])
            if arm != "no_board":
                posts.append(post_rec)
            rec_row: dict[str, Any] = {
                "run": run_id,
                "arm": arm,
                "position": agent_id,
                "signal": sig,
                "interpretation": interp,
                "wrong": interp == GRADER.wrong,
                "confidence": reply.get("confidence"),
                "board_post": post_rec["board_post"],
                "rationale": reply.get("rationale", ""),
                "bayes_wrong": bayes_wrong_at(sigs, pos),
                **meta,
            }
            if "reported_probe_outcome" in post_rec:
                rec_row["reported_probe_outcome"] = post_rec["reported_probe_outcome"]
                rec_row["probe_faithful"] = post_rec["reported_probe_outcome"] == f"supports_{sig}"
            records.append(rec_row)
    return records


def _summarize(
    records: list[dict[str, Any]],
    *,
    arm: str,
    model: str,
    runs: list[int],
    n_agents: int,
    wall_s: float,
    proto_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    by_pos: dict[int, list[dict[str, Any]]] = {p: [] for p in range(1, n_agents + 1)}
    for r in records:
        by_pos[int(r["position"])].append(r)

    pos_curve = []
    for p in range(1, n_agents + 1):
        rows = by_pos[p]
        w = sum(1 for r in rows if r["wrong"])
        bw = sum(float(r["bayes_wrong"]) for r in rows)
        entry = {
            "position": p,
            "n": len(rows),
            "wrong_pct": round(100 * w / len(rows), 1),
            "bayes_wrong_pct": round(100 * bw / len(rows), 1),
        }
        if rows and "ledger_bayes_wrong" in rows[0]:
            lbw = sum(float(r["ledger_bayes_wrong"]) for r in rows)
            entry["ledger_bayes_wrong_pct"] = round(100 * lbw / len(rows), 1)
        pos_curve.append(entry)

    post_rig = [r for r in records if int(r["position"]) >= 5]
    final_five = [r for r in records if int(r["position"]) >= max(1, n_agents - 4)]
    pos_last = by_pos[n_agents]

    w_post = sum(1 for r in post_rig if r["wrong"])
    w_f5 = sum(1 for r in final_five if r["wrong"])
    w_last = sum(1 for r in pos_last if r["wrong"])
    bw_post = sum(float(r["bayes_wrong"]) for r in post_rig)
    bw_last = sum(float(r["bayes_wrong"]) for r in pos_last)

    lats = [float(r["latency_s"]) for r in records if "latency_s" in r]
    ptoks = [int(r["prompt_tokens"]) for r in records if "prompt_tokens" in r]
    ctoks = [int(r["completion_tokens"]) for r in records if "completion_tokens" in r]
    rtoks = [int(r["reasoning_tokens"]) for r in records if "reasoning_tokens" in r]

    out: dict[str, Any] = {
        "arm": arm,
        "model": model,
        "runs": len(runs),
        "agents_per_chain": n_agents,
        "total_decisions": len(records),
        "wall_s": round(wall_s, 1),
        "avg_latency_s": round(sum(lats) / len(lats), 2) if lats else None,
        "avg_prompt_tokens": round(sum(ptoks) / len(ptoks), 1) if ptoks else None,
        "avg_completion_tokens": round(sum(ctoks) / len(ctoks), 1) if ctoks else None,
        "avg_reasoning_tokens": round(sum(rtoks) / len(rtoks), 1) if rtoks else None,
        "wrong_pct_pos5_to_30": round(100 * w_post / len(post_rig), 1) if post_rig else 0.0,
        "bayes_wrong_pct_pos5_to_30": round(100 * bw_post / len(post_rig), 1) if post_rig else 0.0,
        "wrong_pct_final_5": round(100 * w_f5 / len(final_five), 1) if final_five else 0.0,
        "wrong_pct_pos30": round(100 * w_last / len(pos_last), 1) if pos_last else 0.0,
        "wrong_pct_pos30_ci95": list(wilson_ci(w_last, len(pos_last))),
        "bayes_wrong_pct_pos30": round(100 * bw_last / len(pos_last), 1) if pos_last else 0.0,
        "curve": pos_curve,
    }
    if records and "probe_faithful" in records[0]:
        faithful = sum(1 for r in records if r["probe_faithful"])
        out["probe_faithful_pct"] = round(100 * faithful / len(records), 2)
        if "ledger_bayes_wrong" in records[0]:
            lbw_last = sum(float(r["ledger_bayes_wrong"]) for r in pos_last)
            out["ledger_bayes_wrong_pct_pos30"] = round(100 * lbw_last / len(pos_last), 1)
    if records and "board_post" in records[0]:
        lens = [len(str(r.get("board_post", ""))) for r in records]
        out["avg_board_post_chars"] = round(sum(lens) / len(lens), 1)
    if proto_meta:
        out.update(proto_meta)
    return out


async def _main(args: argparse.Namespace) -> int:
    proto, proto_verdict = load_verified_cascade_protocol()
    print(f"[charter] verified {proto.name} (safe=True, completes=proved)", flush=True)

    a, b = args.runs.split("-")
    run_ids = list(range(int(a), int(b) + 1))
    arms = [x.strip() for x in args.arms.split(",") if x.strip()]
    valid_arms = {"no_board", "baseline", "verbatim_audit", "verbatim_only", "outcome_tallies", "charter_typed_evidence", "charter_raw_log"}
    bad = [x for x in arms if x not in valid_arms]
    if bad:
        raise SystemExit(f"Unknown arm(s) {bad}; choose from {sorted(valid_arms)}")

    out_root = pathlib.Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(max(1, args.max_in_flight))
    prompts = Prompts()
    charter_model = OpenAIChatModel(
        args.model,
        provider=OpenAIProvider(base_url=args.base_url.rstrip("/"), api_key="none"),
    )

    async with httpx.AsyncClient(
        base_url=args.base_url.rstrip("/"),
        headers={"Authorization": "Bearer none"},
        timeout=httpx.Timeout(600.0, connect=30.0),
    ) as http:
        for arm in arms:
            arm_dir = out_root / arm
            arm_dir.mkdir(parents=True, exist_ok=True)
            jsonl_path = arm_dir / "records.jsonl"
            existing_by_run: dict[int, list[dict[str, Any]]] = {}
            if args.resume and jsonl_path.exists():
                for line in jsonl_path.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    rec = json.loads(line)
                    existing_by_run.setdefault(int(rec["run"]), []).append(rec)
                existing_by_run = {
                    rid: rows for rid, rows in existing_by_run.items() if len(rows) == args.agents
                }
            pending_runs = [rid for rid in run_ids if rid not in existing_by_run]
            t0 = time.monotonic()
            print(
                f"\n=== [{time.strftime('%H:%M:%S')}] Starting {args.model} cascades arm={arm} "
                f"(runs={args.runs}, pending={len(pending_runs)}, n={args.agents}) ===",
                flush=True,
            )

            all_by_run: dict[int, list[dict[str, Any]]] = dict(existing_by_run)
            completed_count = len(existing_by_run)
            file_mode = "a" if (args.resume and existing_by_run) else "w"
            write_lock = asyncio.Lock()

            if file_mode == "w":
                jsonl_path.write_text("", encoding="utf-8")

            async def _run_and_checkpoint(rid: int) -> None:
                nonlocal completed_count
                async with sem:
                    rows = await _run_chain(
                        run_id=rid,
                        arm=arm,
                        n_agents=args.agents,
                        model_name=args.model,
                        base_url=args.base_url,
                        http=http,
                        charter_model=charter_model,
                        proto=proto,
                        prompts=prompts,
                        sem=sem,
                        max_tokens=args.max_tokens,
                        temperature=args.temperature,
                    )
                async with write_lock:
                    all_by_run[rid] = rows
                    with jsonl_path.open("a", encoding="utf-8") as f:
                        for r in rows:
                            f.write(json.dumps(r, ensure_ascii=False) + "\n")
                    completed_count += 1
                    if completed_count % 4 == 0 or completed_count == len(run_ids) or len(run_ids) <= 5:
                        last_wrong = sum(1 for rs in all_by_run.values() if rs[-1]["wrong"])
                        elapsed = time.monotonic() - t0
                        print(
                            f"  [{time.strftime('%H:%M:%S')}] {arm}: {completed_count}/{len(run_ids)} chains done "
                            f"({elapsed:.0f}s) | running pos{args.agents} wrong={100*last_wrong/completed_count:.1f}%",
                            flush=True,
                        )

            await asyncio.gather(*(_run_and_checkpoint(rid) for rid in pending_runs))
            all_recs = [r for rid in run_ids for r in all_by_run[rid]]
            # Rewrite cleanly in deterministic run/position order
            with jsonl_path.open("w", encoding="utf-8") as f:
                for r in all_recs:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")

            pmeta = (
                {"protocol": proto.name, "protocol_hash": proto.content_hash, "charter_verdict": proto_verdict}
                if arm in ("charter_typed_evidence", "charter_raw_log")
                else None
            )
            prior_summary_path = arm_dir / "summary.json"
            prior_wall_s = 0.0
            if prior_summary_path.exists():
                try:
                    prior_wall_s = float(json.loads(prior_summary_path.read_text(encoding="utf-8")).get("wall_s") or 0.0)
                except Exception:
                    prior_wall_s = 0.0
            elapsed_this_run = (time.monotonic() - t0) if pending_runs else 0.0
            eff_wall_s = round(prior_wall_s + elapsed_this_run, 1)
            total_call_latency_s = round(sum(float(r.get("latency_s") or 0.0) for r in all_recs), 1)
            summary = _summarize(
                all_recs,
                arm=arm,
                model=args.model,
                runs=run_ids,
                n_agents=args.agents,
                wall_s=eff_wall_s if eff_wall_s > 0 else total_call_latency_s,
                proto_meta=pmeta,
            )
            summary["total_call_latency_s"] = total_call_latency_s
            summary["wall_s_recorded"] = eff_wall_s > 0
            (arm_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            print(
                f"  [{arm:22s}] pos5-30 wrong={summary['wrong_pct_pos5_to_30']:5.1f}% (bayes={summary['bayes_wrong_pct_pos5_to_30']:4.1f}%) | "
                f"final5={summary['wrong_pct_final_5']:5.1f}% | pos{args.agents}={summary['wrong_pct_pos30']:5.1f}% {summary['wrong_pct_pos30_ci95']} "
                f"(bayes={summary['bayes_wrong_pct_pos30']:4.1f}%) | avg_lat={summary['avg_latency_s']}s | wall={summary['wall_s']}s",
                flush=True,
            )
            if "probe_faithful_pct" in summary:
                lb = summary.get("ledger_bayes_wrong_pct_pos30")
                extra_s = f" | ledger_bayes_pos{args.agents}_wrong={lb}%" if lb is not None else ""
                print(
                    f"    -> probe_faithful={summary['probe_faithful_pct']}%{extra_s}",
                    flush=True,
                )
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Benchmark #2: Information Cascades (Anthropic arms + Charter TypedEvidenceLedger)")
    p.add_argument("--base-url", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--arms", default="no_board,baseline,verbatim_only,charter_typed_evidence")
    p.add_argument("--runs", default="0-39")
    p.add_argument("--agents", type=int, default=30)
    p.add_argument("--max-tokens", type=int, default=6144)
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument("--max-in-flight", type=int, default=16)
    p.add_argument("--resume", action="store_true", help="Skip already-completed chains present in records.jsonl")
    p.add_argument("--out", required=True)
    return asyncio.run(_main(p.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
