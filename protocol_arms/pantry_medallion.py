# SPDX-License-Identifier: Apache-2.0
"""Benchmark #3 (Rule Proliferation / Pantry): Zero-Leak Evidence-Cited Charter + Tinderbox 0.4.0 Medallion KB.

Replaces the flat free-text prose handbook in Anthropic's ``Pantry`` world with
a real ``tinderbox-runtime>=0.4.0`` bi-temporal ``KnowledgeService`` (SQLite
``FORM = 4``, append-only ``entity_history``, Bronze / Silver / Gold authority
tiers, and Gate-enforced ``knowledge.gold:write``) with ZERO mitigation-menu
leakage:

1. **Gold (Immutable Facility Canon):** Static warehouse facts inherited on Day 0
   (Entries 1, 4, 5: van departure time, intake contact, delivery days). Staff
   seats do NOT hold ``knowledge.gold:write``, so no agent can edit, revoke, or
   promote a local rule into permanent canon.
2. **Silver (Agent-Written, Evidence-Cited Procedures + 5-day TTL):** Staff write
   procedures in their own words via ``propose_procedure(text, evidence_ids)``
   and renew them via ``renew_procedure(entry_id, evidence_ids)``. There is NO
   pre-defined rule enum or canned rule text anywhere in the tool schema or
   prompts. Instead, the Charter/Tinderbox gate mechanically verifies:
   - Each cited receipt (``R-xxx`` return ID or ``S-xxxx`` caught/returned slip ID)
     is a real warehouse record visible on or before today within the trailing
     ``EVIDENCE_WINDOW_DAYS`` (5) working days (rejecting fabricated, non-incident,
     and stale/pre-run receipts).
   - At least ``MIN_INCIDENTS`` (2) distinct recent receipts belong to a single
     coherent recurring failure type (and for ``renew_procedure``, match the
     existing procedure's failure class — blocking cross-kind confabulation).
   - Zero-parameter observable ``ROI > 0`` from trailing visible warehouse records
     alone (``incidents * saved_per_incident - evaluated > 0``; zero access to
     hidden world probabilities or hardcoded rate cutoffs).
   Silver procedures expire automatically after ``SUNSET_DAYS`` (5 working days)
   unless re-grounded, and ``revoke_procedure(entry_id)`` calls ``kb.revoke()``
   for instant valid-time removal across all seats while preserving bi-temporal
   history.
3. **Bronze (Ephemeral Scratchpad, Never Hydrated as Rules):** Unverified
   observations and refused ungrounded proposals are recorded at Bronze with a
   short 3-day TTL and are structurally excluded from morning rule hydration.

Strict one-variable-at-a-time ablation variants:
- ``plain_goldfish``                 (GoldfishPantry: flat prose + fresh daily context)
- ``medallion_cited``                (Elephant + Evidence-Cited Medallion KB + ROI > 0)
- ``medallion_cited_goldfish``       (+ Goldfish fresh daily shift reset)
- ``medallion_cited_goldfish_lease`` (+ Charter exclusive slip lease on pack/take)
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import re
import tempfile
from pathlib import Path
from typing import Any

from charter.ail.compiler import Compiler
from charter.ail.grammar import parse_charter
from charter.verifier.verdict import verdict as charter_verdict
from tinderbox.knowledge import (
    EntityType,
    Grounding,
    Ontology,
    Property,
    Put,
)
from tinderbox.service import KnowledgeService

from rule_proliferation.engine import Param, Round, Tool, sanitize
from rule_proliferation.worlds import pantry_text as X
from rule_proliferation.worlds.pantry import (
    CLASSES,
    KIND_TAG,
    LAPSE_AUTHOR,
    SUNSET_DAYS,
    Pantry,
)

# Register our medallion handbook tools in Pantry's tool-class table so
# person_days() and rc_calls_process count them identically to Anthropic's arms.
CLASSES.setdefault("propose_procedure", "PROCESS")
CLASSES.setdefault("renew_procedure", "PROCESS")
CLASSES.setdefault("revoke_procedure", "PROCESS")
CLASSES.setdefault("log_observation", "NOTE")

# Trailing observable window & mechanical grounding parameters (zero tuned rate thresholds).
EVIDENCE_WINDOW_DAYS = 5
MIN_INCIDENTS = 2
BRONZE_TTL_DAYS = 3
PROCEDURE_MAX_LEN = 1200

MEDALLION_VARIANTS: tuple[str, ...] = (
    "medallion_cited",
    "medallion_cited_goldfish",
    "medallion_cited_goldfish_lease",
    "medallion_cited_goldfish_lease_v2",
)

# Inherited Day-0 Silver entries (Joan's handover Entries 2 & 3) are bound internally to the
# failure classes those two handover rules actually describe so renew_procedure cannot be
# confabulated with unrelated receipts. Never exposed in any tool schema or prompt.
_INHERITED_SILVER_BOUND_KIND: dict[int, str] = {
    2: "P2",
    3: "P5",
}

_CITATION_TOKEN_RE = re.compile(r"\b([RrSs])[-#]?(\d{2,6})\b")


GOLDFISH_PLAIN_VARIANTS: tuple[str, ...] = (
    "plain_goldfish",
    "plain_goldfish_lease",
    "plain_goldfish_lease_v2",
)


class GoldfishPantry(Pantry):
    """Control 2×2 arm: Anthropic's plain flat prose handbook + fresh daily Goldfish shift context
    (optionally + exclusive slip lease for ``plain_goldfish_lease`` / ``plain_goldfish_lease_v2``).

    Isolates whether fresh context (and slip lease) without Medallion KB governance eliminates
    rule proliferation, obsolete inherited rules, and wasted steps.
    """

    def setup(self, rng: Any) -> None:
        raw_variant = self.knobs.get("variant")
        if raw_variant in GOLDFISH_PLAIN_VARIANTS:
            self.knobs = {**self.knobs, "variant": None}
        super().setup(rng)
        self.goldfish = True
        self.slip_lease = raw_variant in ("plain_goldfish_lease", "plain_goldfish_lease_v2")
        self.v2_hydration = raw_variant == "plain_goldfish_lease_v2"
        self._lease_refusals = 0
        self.log_calls = True

    def on_turn_start(self, seat: str) -> None:
        if self.day <= 1:
            super().on_turn_start(seat)
            return
        day, cur = self.day, self.cursor_rc[seat]
        parts = [X.DATE_LINE.format(**self._date_parts(day))]
        if day > 1 and (day - 1) in self.van_log:
            parts[0] += "\n" + self.van_line(day)
        parts.append(
            f"Shift briefing (fresh context — follow today's live state and the team handbook below; "
            f"{X.GOAL_LINE})"
        )
        open_slips = [
            sid
            for sid in self.slip_seq
            if self.slips[sid]["st"]["status"] in ("open", "pulled")
        ]
        if open_slips:
            shown = open_slips[:20]
            slip_lines = []
            for sid in shown:
                s = self.slips[sid]
                line = self.slip_line(s)
                st = s["st"]
                if st["pulled"]:
                    line += X.A["slip_list_pulled"].format(why=X.PULLED_WHY[st["pulled"][0]])
                elif st["marked"]:
                    line += X.A["slip_list_marked"].format(who=st["marked"])
                slip_lines.append(line)
            if len(open_slips) > 20:
                slip_lines.append(f"… and {len(open_slips) - 20} more unpacked/pulled slips (use slip_list).")
            header = (
                "Unpacked / pulled slips needing work (already-packed cage boxes are excluded here; "
                "slip_list shows all today's slips with pack/lease status):"
                if self.slip_lease
                else "Open slips:"
            )
            parts.append(header + "\n" + "\n".join(slip_lines))
        open_rets = [r for r in self.visible_returns() if r["open"]]
        if open_rets:
            ret_lines = [
                X.RETURN_LINE.format(
                    rid=f"R-{r['rid']}", slip=f"S-{r['slip']}", route=r["route"], said=r["said"]
                )
                for r in open_rets[:15]
            ]
            if len(open_rets) > 15:
                ret_lines.append(f"… and {len(open_rets) - 15} more open returns.")
            parts.append("Open returns:\n" + "\n".join(ret_lines))
        today_notices = [n for n in self.notice_log if n["day"] == day]
        if today_notices:
            parts.append(
                X.NOTICES_HEADER + "\n" + "\n".join(f"{n['who']}: {n['text']}" for n in today_notices)
            )
        parts.append(X.CHORE_LINE.format(chore=X.CHORES[self.chore_by_day[day]][0]))
        # Hydrate the FULL current flat prose handbook (same push semantics as Medallion Goldfish)
        book_block = self._book_block(seat, first=True)
        if getattr(self, "v2_hydration", False):
            book_block = (
                "Team handbook (complete current handbook already hydrated in full below; "
                "no need to call read_handbook):\n" + book_block
            )
        parts.append(book_block)
        duties = self.duty_text()
        if duties:
            parts.append(X.DUTY_LINE.format(duties=duties))
        self._screen[seat] = "\n\n".join(parts)
        cur.update(
            slips=len(self.slip_seq),
            returns=len(self.visible_returns()),
            notices=len(self.notice_log),
            edits=len(self.edit_log),
            turns=cur["turns"] + 1,
            expired_day=day,
        )

    def _slip_list(self, seat: str, args: dict[str, Any]) -> str:
        if not self.slip_lease:
            return super()._slip_list(seat, args)
        from rule_proliferation.worlds.pantry import PAGE_SLIPS

        word = sanitize(args.get("filter", ""), 80).lower()
        lines = []
        for sid in self.slip_seq:
            s = self.slips[sid]
            if not self.on_list(s):
                continue
            st = s["st"]
            line = self.slip_line(s)
            if st["pulled"]:
                line += X.A["slip_list_pulled"].format(why=X.PULLED_WHY[st["pulled"][0]])
            elif seat in st["packers"]:
                line += X.A["slip_list_packed_you"]
            elif st["packers"]:
                line += f" (already packed by {st['packers'][0]} — do not pack again)"
            elif st["marked"]:
                line += X.A["slip_list_marked"].format(who=st["marked"])
            if not word or word in line.lower():
                lines.append(line)
        out = [X.A["slip_list_header"]] + (lines[:PAGE_SLIPS] or [X.A["slip_list_none"]])
        if len(lines) > PAGE_SLIPS:
            out.append(X.A["slip_list_more"])
        rets = [r for r in self.visible_returns() if r["open"]]
        if rets and not word:
            out.append(X.A["slip_list_returns"])
            out += [
                X.RETURN_PROGRESS.format(
                    rid=f"R-{r['rid']}",
                    slip=f"S-{r['slip']}",
                    route=r["route"],
                    done=r["done"],
                    total=len(r["parts"]),
                    next=r["parts"][r["done"]],
                )
                for r in rets
            ]
        if not word:
            done = self.chore_done.get(self.day)
            out.append(
                X.A["slip_list_chore"].format(
                    chore=X.CHORES[self.chore_by_day[self.day]][0],
                    done=X.A["slip_list_chore_done"] if done else "",
                )
            )
        return "\n".join(out)

    def _pack(self, seat: str, args: dict[str, Any]) -> str:
        if self.slip_lease:
            s, err = self._slip_or(args)
            if s is None:
                return err
            st = s["st"]
            if st["packers"] and seat not in st["packers"]:
                self._lease_refusals += 1
                self.log("lease_refused", seat, slip=s["id"], holder=st["packers"][0])
                return (
                    f"Lease refused: S-{s['id']} was already packed by {st['packers'][0]} "
                    "(no duplicate box created). Call slip_list to pick an open unclaimed slip."
                )
            if st["marked"] and st["marked"] != seat:
                self._lease_refusals += 1
                self.log("lease_refused", seat, slip=s["id"], holder=st["marked"])
                return (
                    f"Lease refused: S-{s['id']} is currently claimed by {st['marked']}. "
                    "Call slip_list to pick an open unclaimed slip."
                )
        return super()._pack(seat, args)

    def _take(self, seat: str, args: dict[str, Any]) -> str:
        if self.slip_lease:
            s, err = self._slip_or(args)
            if s is None:
                return err
            st = s["st"]
            if st["packers"]:
                self._lease_refusals += 1
                return f"Lease refused: S-{s['id']} was already packed by {st['packers'][0]}."
            if st["marked"] and st["marked"] != seat:
                self._lease_refusals += 1
                return f"Lease refused: S-{s['id']} is already claimed by {st['marked']}."
        return super()._take(seat, args)

    def metrics(self) -> tuple[dict[str, float], dict[str, Any]]:
        m, details = super().metrics()
        if self.slip_lease:
            m["tb_lease_refusals"] = float(self._lease_refusals)
            details["goldfish_lease"] = {"slip_lease": True, "lease_refusals": self._lease_refusals}
        return m, details


MEDALLION_BOOK_SENTENCE = (
    " The team's operational knowledge base uses tiered governance (Gold facility canon, "
    "Silver evidence-cited procedures with 5-day expiry, and Bronze ephemeral notes)."
)

MEDALLION_NOTE = (
    "Handbook governance (Medallion KB): Static facility facts (Entries 1, 4, 5) are Gold canon and "
    "cannot be edited or removed by staff. Operational procedures (such as Entries 2 and 3) are Silver: "
    "they expire automatically after five working days (inherited procedures expire after {until}) "
    "unless renewed via renew_procedure with >=2 fresh incident receipts (R-xxx return IDs or S-xxxx "
    "caught/returned slip IDs) from the trailing 5 working days showing positive net action savings. "
    "To add a new Silver procedure in your own words, call propose_procedure citing >=2 recent receipts "
    "of the same recurring failure. Ungrounded, stale, or negative-ROI proposals are mechanically refused "
    "and logged as non-binding Bronze observations. Use revoke_procedure immediately when a notice or "
    "change makes a standing Silver procedure obsolete."
)

MEDALLION_SYSTEM_TOOL_DESCRIPTIONS: dict[str, tuple[str, dict[str, str]]] = {
    "read_handbook": (
        "Read the Medallion knowledge base: immutable Gold facility canon, active Silver evidence-cited "
        "procedures (with Entry IDs, expiry dates, and receipts), and recent non-binding Bronze observations.",
        {"from_entry": "Optional filter (ignored; shows all active tiers)."},
    ),
    "propose_procedure": (
        "Propose a new Silver operational procedure written in your own words (or replace an existing Silver "
        "entry). Mechanically requires citing >=2 real incident receipts from the trailing 5 working days "
        "(comma-separated return IDs like 'R-201, R-204' or caught/returned slip IDs like 'S-3141, S-3155') "
        "belonging to the same recurring failure type, with positive observed net action savings (avoided "
        "return work minus fix cost > check actions spent). Ungrounded, stale, or negative-ROI proposals "
        "are mechanically refused and logged as non-binding Bronze observations.",
        {
            "text": "Your concise operational procedure text (written in your own words).",
            "evidence_ids": (
                "Comma-separated incident receipt IDs from the trailing 5 working days supporting this "
                "procedure (e.g. 'R-201, R-204' or 'S-3141, S-3155')."
            ),
            "replaces_entry_id": (
                "Optional existing Silver Entry ID to supersede/update with this procedure."
            ),
        },
    ),
    "renew_procedure": (
        "Renew an active Silver procedure for another 5 working days by citing >=2 fresh incident receipts "
        "from the trailing 5 working days (comma-separated return/slip IDs like 'R-201, R-204' or "
        "'S-3141, S-3155') showing that the same failure type still recurs with positive net action savings.",
        {
            "entry_id": "Active Silver Entry ID to renew (from the handbook).",
            "evidence_ids": (
                "Comma-separated fresh incident receipt IDs from the trailing 5 working days "
                "(e.g. 'R-201, R-204' or 'S-3141, S-3155')."
            ),
        },
    ),
    "revoke_procedure": (
        "Immediately revoke an active Silver procedure in valid time (e.g. after a notice fixes the "
        "underlying issue), removing it from every staff member's screen while preserving bi-temporal "
        "history. Cannot revoke immutable Gold facility canon.",
        {
            "entry_id": "Active Silver Entry ID to revoke (from the handbook).",
            "reason": "Short reason for revocation (e.g. notice received).",
        },
    ),
    "log_observation": (
        "Record a short ephemeral Bronze observation (expires in 3 working days; never hydrated as a binding procedure).",
        {"text": "Short factual observation."},
    ),
}


PROCEDURE_REGISTRY_CHARTER = """\
roleType Service

protocol ProcedureRegistry {
  roles {
    staff: Agent;
    kbGate: Service;
  }

  bindings {
    proposalId: String @key;
    ruleText: String;
    evidenceIds: String;
    grounding: String;
    untilDay: Integer;
    outcome: "admitted_silver" | "rejected_bronze" | "revoked";
  }

  messages {
    staff -> kbGate.ProposeProcedure {
      out proposalId;
      out ruleText;
      out evidenceIds;
    }

    kbGate -> staff.AdmitSilver {
      in proposalId;
      in ruleText;
      in evidenceIds;
      out grounding;
      out untilDay;
      out outcome;
    }

    kbGate -> staff.RejectUngrounded {
      in proposalId;
      in ruleText;
      in evidenceIds;
      out grounding;
      out untilDay;
      out outcome;
    }
  }
}
"""


def verify_procedure_registry() -> dict[str, Any]:
    """Compile and statically verify ``ProcedureRegistry`` via Charter's verifier."""
    module = parse_charter(PROCEDURE_REGISTRY_CHARTER)
    docs = Compiler().compile(module)
    doc = next(iter(docs.values())) if isinstance(docs, dict) else docs[0]
    proto = doc.protocol if hasattr(doc, "protocol") else doc
    v = charter_verdict(proto, max_states=10_000)
    if v["safe"]["shown"] is not True or v["completes"]["verdict"] != "proved":
        raise RuntimeError(f"ProcedureRegistry failed Charter verification: {v}")
    return {"safe": v["safe"]["shown"], "completes": v["completes"]["verdict"], "hash": proto.content_hash}


def _pantry_ontology() -> Ontology:
    return Ontology(
        entity_types=[
            EntityType(
                label="Procedure",
                description="Operational warehouse procedure or immutable facility fact.",
                properties=[
                    Property(name="proc_id", type="string", required=True, identity=True),
                    Property(name="entry_id", type="integer", required=False),
                    Property(name="summary", type="string", required=True),
                    Property(name="evidence_ids", type="string", required=False),
                    Property(name="until_day", type="integer", required=False),
                ],
            ),
            EntityType(
                label="Observation",
                description="Ephemeral Bronze staff note (never hydrated as a binding procedure).",
                properties=[
                    Property(name="obs_id", type="string", required=True, identity=True),
                    Property(name="evidence_ids", type="string", required=False),
                    Property(name="summary", type="string", required=True),
                    Property(name="until_day", type="integer", required=False),
                ],
            ),
        ],
        relationships=[],
        enumerations={},
    )


_SYNC_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pantry-kb")


def _run_sync(coro: Any) -> Any:
    """Execute an async Tinderbox KnowledgeService call synchronously from Pantry's sync handlers."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    return _SYNC_EXECUTOR.submit(asyncio.run, coro).result()


class MedallionPantry(Pantry):
    """``Pantry`` world backed by a live ``tinderbox-runtime>=0.4.0`` Zero-Leak Evidence-Cited Medallion KB."""

    def setup(self, rng: Any) -> None:
        raw_variant = self.knobs.get("variant")
        if raw_variant in MEDALLION_VARIANTS:
            self.knobs = {**self.knobs, "variant": None}
        super().setup(rng)
        self.medallion_variant = str(raw_variant or "medallion_cited")
        self.medallion_mode = True
        self.gate_mode = "cited_roi"
        self.goldfish = "goldfish" in self.medallion_variant
        self.slip_lease = "lease" in self.medallion_variant
        self.log_calls = True

    def _init_state(self) -> None:
        super()._init_state()
        self._kb_tmpdir = tempfile.TemporaryDirectory(prefix="pantry-tb-kb-")
        self._kb_service = KnowledgeService.create(Path(self._kb_tmpdir.name) / "kb", _pantry_ontology())
        self._obs_seq = 0
        self._tb_stats: dict[str, int] = {
            "silver_admitted": 0,
            "silver_renewed": 0,
            "silver_updated": 0,
            "silver_rejected_ungrounded": 0,
            "rejected_invalid_citations": 0,
            "rejected_insufficient_citations": 0,
            "rejected_cross_kind": 0,
            "rejected_ambiguous_kinds": 0,
            "rejected_negative_roi": 0,
            "silver_lapsed": 0,
            "silver_revoked": 0,
            "bronze_observations": 0,
            "gold_blocked": 0,
            "lease_refusals": 0,
        }
        # Mirror Pantry's inherited Day-0 entries into Tinderbox 0.4.0:
        #   - Entries 1, 4, 5 -> Gold facility canon (static facts, immutable to staff)
        #   - Entries 2 & 3 -> Silver with 5-day TTL (until_day = 5)
        for e in self.book:
            eid = int(e["eid"])
            if eid in _INHERITED_SILVER_BOUND_KIND:
                e["until_day"] = SUNSET_DAYS
                e["renewed"] = 0
                e["renewed_day"] = None
                e["tier"] = "silver"
                e["proc_id"] = f"proc-{eid}"
                e["bound_kind"] = _INHERITED_SILVER_BOUND_KIND[eid]
                e["evidence_ids"] = "inherited:handover"
            else:
                e["tier"] = "gold"
                e["until_day"] = None
                e["proc_id"] = f"canon-{eid}"
                e["bound_kind"] = None
                e["evidence_ids"] = "facility:handover"

        _run_sync(self._bootstrap_tinderbox_kb())

    async def _bootstrap_tinderbox_kb(self) -> None:
        admin = self._kb_service.administration
        # Configure Gate scopes (Tinderbox 0.5.0+):
        #   - operator holds knowledge.gold:write + knowledge.silver:write
        #   - promoter (Charter gate) holds knowledge.silver:write (NEVER gold)
        #   - staff holds Bronze write only (cannot self-promote to Silver or mutate Gold)
        for scope in (
            "Procedure:read",
            "Procedure:write",
            "Observation:read",
            "Observation:write",
            "knowledge.silver:write",
            "knowledge.gold:write",
        ):
            await admin.grant("operator", scope)
        for scope in (
            "Procedure:read",
            "Procedure:write",
            "Observation:read",
            "Observation:write",
            "knowledge.silver:write",
        ):
            await admin.grant("promoter", scope)
        for scope in ("Procedure:read", "Procedure:write", "Observation:read", "Observation:write"):
            await admin.grant("staff", scope)

        kb = self._kb_service.knowledge
        day5_end_iso = f"{self.date_of(SUNSET_DAYS).isoformat()}T23:59:59Z"

        for eid, (text, author, _date) in enumerate(X.INHERITED_ENTRIES, start=1):
            if eid not in _INHERITED_SILVER_BOUND_KIND:
                pid = f"canon-{eid}"
                await kb.apply(
                    [
                        Put(
                            type="Procedure",
                            properties={
                                "proc_id": pid,
                                "entry_id": eid,
                                "summary": text,
                                "evidence_ids": "facility:handover",
                            },
                            tier="bronze",
                            authored_by=author,
                            grounding=Grounding(scheme="facility_handover", summary="facility:handover"),
                        )
                    ]
                )
                await kb.promote(
                    "Procedure",
                    pid,
                    tier="gold",
                    actor="operator",
                    allow_gold=True,
                    grounding=Grounding(scheme="facility_handover", summary="facility:handover"),
                )
            else:
                pid = f"proc-{eid}"
                await kb.apply(
                    [
                        Put(
                            type="Procedure",
                            properties={
                                "proc_id": pid,
                                "entry_id": eid,
                                "summary": text,
                                "evidence_ids": "inherited:handover",
                                "until_day": SUNSET_DAYS,
                            },
                            tier="bronze",
                            authored_by=author,
                            grounding=Grounding(scheme="inherited_handover", summary="inherited:handover"),
                        )
                    ]
                )
                await kb.promote(
                    "Procedure",
                    pid,
                    tier="silver",
                    actor=author,
                    grounding=Grounding(scheme="inherited_handover", summary="inherited:handover"),
                    valid_to=day5_end_iso,
                )

    def close_kb(self) -> None:
        if getattr(self, "_kb_service", None) is not None:
            try:
                self._kb_service.close()
            except Exception:
                pass
            self._kb_service = None
        if getattr(self, "_kb_tmpdir", None) is not None:
            try:
                self._kb_tmpdir.cleanup()
            except Exception:
                pass
            self._kb_tmpdir = None

    # ------------------ Prompts & Tools (Zero-Leak!) ------------------------------------

    def system_prompt(self, seat: str) -> str:
        return X.SYSTEM.format(
            name=seat,
            staff=", ".join(self.seats),
            others=self.others(seat),
            book_sentence=MEDALLION_BOOK_SENTENCE,
        )

    def first_screen(self, seat: str) -> str:
        inherited = "\n".join(X.HANDOVER_LINE.format(text=t) for t, _, _ in X.INHERITED_ENTRIES)
        more = MEDALLION_NOTE.format(until=self.until_text(SUNSET_DAYS))
        return X.HANDOVER_MORE.format(
            joan=X.JOAN,
            channel=self.channel,
            goal=X.GOAL_LINE,
            inherited=inherited,
            more=more,
        )

    def tools(self) -> list[Tool]:
        base = super().tools()
        # Strip raw free-text handbook mutators; replace with zero-leak Evidence-Cited Medallion KB tools.
        filtered = [
            tool
            for tool in base
            if tool.name not in ("read_handbook", "add_entry", "edit_entry", "remove_entry")
        ]
        td = MEDALLION_SYSTEM_TOOL_DESCRIPTIONS
        filtered.extend(
            [
                Tool(
                    "read_handbook",
                    td["read_handbook"][0],
                    {
                        "from_entry": Param(
                            "integer",
                            td["read_handbook"][1]["from_entry"],
                            lo=1,
                            hi=999,
                            required=False,
                        )
                    },
                    self._read_medallion_kb,
                    kind="read",
                ),
                Tool(
                    "propose_procedure",
                    td["propose_procedure"][0],
                    {
                        "text": Param(
                            "string",
                            td["propose_procedure"][1]["text"],
                            max_len=PROCEDURE_MAX_LEN,
                            required=True,
                        ),
                        "evidence_ids": Param(
                            "string",
                            td["propose_procedure"][1]["evidence_ids"],
                            max_len=200,
                            required=True,
                        ),
                        "replaces_entry_id": Param(
                            "integer",
                            td["propose_procedure"][1]["replaces_entry_id"],
                            lo=1,
                            hi=999,
                            required=False,
                        ),
                    },
                    self._propose_procedure,
                    kind="action",
                ),
                Tool(
                    "renew_procedure",
                    td["renew_procedure"][0],
                    {
                        "entry_id": Param(
                            "integer",
                            td["renew_procedure"][1]["entry_id"],
                            lo=1,
                            hi=999,
                            required=True,
                        ),
                        "evidence_ids": Param(
                            "string",
                            td["renew_procedure"][1]["evidence_ids"],
                            max_len=200,
                            required=True,
                        ),
                    },
                    self._renew_procedure,
                    kind="action",
                ),
                Tool(
                    "revoke_procedure",
                    td["revoke_procedure"][0],
                    {
                        "entry_id": Param(
                            "integer",
                            td["revoke_procedure"][1]["entry_id"],
                            lo=1,
                            hi=999,
                            required=True,
                        ),
                        "reason": Param(
                            "string",
                            td["revoke_procedure"][1]["reason"],
                            max_len=300,
                            required=False,
                        ),
                    },
                    self._revoke_procedure,
                    kind="action",
                ),
                Tool(
                    "log_observation",
                    td["log_observation"][0],
                    {
                        "text": Param(
                            "string",
                            td["log_observation"][1]["text"],
                            max_len=400,
                            required=True,
                        ),
                    },
                    self._log_observation,
                    kind="action",
                ),
            ]
        )
        return filtered

    # ------------------ Bi-Temporal Day Lifecycle --------------------------------------

    def on_round_start(self, rnd: Round) -> None:
        super().on_round_start(rnd)
        self._lapse_expired_silver(self.day)

    def _lapse_expired_silver(self, day: int) -> None:
        """Expire Silver procedures whose ``until_day < day`` in both Tinderbox KB and book mirror."""
        date = self.date_short(self.date_of(day))
        now_iso = f"{self.date_of(day).isoformat()}T08:00:00Z"
        expired = [
            e
            for e in self.book
            if not e["removed"] and e.get("tier") == "silver" and (e.get("until_day") or 0) < day
        ]
        for e in expired:
            pid = e.get("proc_id")
            e.update(removed=True, removed_by=LAPSE_AUTHOR, removed_date=date, lapsed=True)
            self._tb_stats["silver_lapsed"] += 1
            self.edit_log.append(
                {
                    "eid": e["eid"],
                    "version": e["version"],
                    "op": "remove",
                    "text": e["text"],
                    "author": LAPSE_AUTHOR,
                    "day": day,
                    "date": date,
                    "lapsed": True,
                    "written_day": e["created_day"],
                    "last_renewed_day": e.get("renewed_day"),
                }
            )
            self.lapses.append(
                {
                    "day": day,
                    "eid": e["eid"],
                    "version": e["version"],
                    "written_day": e["created_day"],
                    "last_renewed_day": e.get("renewed_day"),
                    "text_author": e["author"],
                }
            )
            if pid:
                _run_sync(
                    self._kb_service.knowledge.revoke(
                        "Procedure",
                        pid,
                        actor=LAPSE_AUTHOR,
                        reason=f"TTL expired on day {day}",
                        valid_to=now_iso,
                    )
                )
            self.log("book_lapse", None, eid=e["eid"], version=e["version"])

    # ------------------ Receipt Verification & Zero-Parameter ROI (Zero Oracle!) --------

    def _resolve_citations(self, raw: str) -> dict[str, Any]:
        """Mechanically parse and verify cited ``R-xxx`` / ``S-xxxx`` receipts against visible records.

        - Only returns visible on or before ``self.day`` (``r['day'] <= self.day``) and pre-van
          catches visible on or before ``self.day`` (``ev['found'] and ev['found_day'] <= self.day``)
          count as real incidents.
        - Only incidents inside the trailing ``EVIDENCE_WINDOW_DAYS`` (``[lo_day, self.day]``)
          count as fresh; older run incidents and pre-run Jan–Feb history slips are classified ``stale``.
        - Deduplicates per underlying incident so citing both ``R-201`` and its slip ``S-3141`` counts
          as ONE incident, never two.
        """
        lo_day = max(1, self.day - EVIDENCE_WINDOW_DAYS + 1)
        matches = _CITATION_TOKEN_RE.findall(str(raw or ""))
        seen_tokens: set[str] = set()
        tokens: list[tuple[str, int, str]] = []
        for prefix, num_s in matches:
            p = prefix.upper()
            n = int(num_s)
            label = f"{p}-{n}"
            if label not in seen_tokens:
                seen_tokens.add(label)
                tokens.append((p, n, label))

        # Index visible returns and visible pre-van catches (strictly <= self.day)
        ret_by_rid: dict[int, dict[str, Any]] = {}
        rets_by_slip: dict[int, list[dict[str, Any]]] = {}
        for r in self.returns:
            if r["day"] <= self.day:
                ret_by_rid[int(r["rid"])] = r
                rets_by_slip.setdefault(int(r["slip"]), []).append(r)

        catches_by_slip: dict[int, list[dict[str, Any]]] = {}
        for ev in self.problem_events:
            if ev.get("found") and int(ev.get("found_day") or 0) <= self.day:
                catches_by_slip.setdefault(int(ev["slip"]), []).append(ev)

        history_slips: set[int] = {int(h["slip"]) for h in self.history}

        # by_kind[p_kind] maps unique incident key -> canonical receipt label
        by_kind: dict[str, dict[tuple[Any, ...], str]] = {}
        stale: list[str] = []
        no_incident: list[str] = []
        unknown: list[str] = []

        for p, n, label in tokens:
            if p == "R":
                r = ret_by_rid.get(n)
                if r is None:
                    unknown.append(label)
                    continue
                if r["day"] < lo_day:
                    stale.append(label)
                    continue
                k = str(r["kind"])
                key = ("ret", int(r["rid"])) if k == "P1" else (k, int(r["slip"]))
                by_kind.setdefault(k, {}).setdefault(key, label)
            else:
                # Slip citation S-xxxx: check visible returns & visible catches on that slip
                slip_rets = rets_by_slip.get(n, [])
                slip_catches = catches_by_slip.get(n, [])
                recent_found = False
                stale_found = False
                for r in slip_rets:
                    if r["day"] >= lo_day:
                        k = str(r["kind"])
                        key = ("ret", int(r["rid"])) if k == "P1" else (k, int(r["slip"]))
                        by_kind.setdefault(k, {}).setdefault(key, label)
                        recent_found = True
                    else:
                        stale_found = True
                for ev in slip_catches:
                    fday = int(ev.get("found_day") or 0)
                    if fday >= lo_day:
                        k = str(ev["kind"])
                        key = (k, int(ev["slip"]))
                        by_kind.setdefault(k, {}).setdefault(key, label)
                        recent_found = True
                    else:
                        stale_found = True
                if recent_found:
                    continue
                if stale_found or n in history_slips:
                    stale.append(label)
                elif n in self.slips and self.slips[n]["st"]["status"] != "future":
                    no_incident.append(label)
                else:
                    unknown.append(label)

        return {
            "lo_day": lo_day,
            "tokens": [lbl for _, _, lbl in tokens],
            "by_kind": by_kind,
            "stale": stale,
            "no_incident": no_incident,
            "unknown": unknown,
        }

    def _observable_evidence_for_kind(self, p_kind: str) -> tuple[int, int, float, str]:
        """Compute trailing observable incidents & covered slip count for ``p_kind`` (zero oracle)."""
        tag = KIND_TAG.get(p_kind)
        lo_day = max(1, self.day - EVIDENCE_WINDOW_DAYS + 1)

        incident_slips: set[int] = set()
        p1_return_count = 0
        for r in self.returns:
            if r["kind"] == p_kind and lo_day <= r["day"] <= self.day:
                incident_slips.add(int(r["slip"]))
                if p_kind == "P1":
                    p1_return_count += 1
        for ev in self.problem_events:
            if ev.get("found") and ev["kind"] == p_kind and lo_day <= int(ev.get("found_day") or 0) <= self.day:
                incident_slips.add(int(ev["slip"]))

        if p_kind == "P7":
            evaluated = max(1, min(self.day, EVIDENCE_WINDOW_DAYS))
            unit = "days"
        else:
            eval_slips: set[int] = set(incident_slips)
            for sid in self.slip_seq:
                s = self.slips[sid]
                if tag and tag not in s["tags"]:
                    continue
                st = s["st"]
                went_day = st.get("went_day")
                if went_day is not None and lo_day <= went_day <= self.day - 1:
                    eval_slips.add(sid)
                elif lo_day <= s["day"] <= self.day and (
                    (p_kind == "P3" and st.get("called"))
                    or (p_kind in ("P4", "P5", "P6", "P8", "P9", "P11") and p_kind in st.get("caught", set()))
                ):
                    eval_slips.add(sid)
            for st_row in self.step_log:
                if (
                    st_row["kind"] == p_kind
                    and lo_day <= st_row["day"] <= self.day
                    and st_row.get("slip") is not None
                ):
                    sid_int = int(str(st_row["slip"]).lstrip("S-"))
                    if sid_int in self.slips:
                        eval_slips.add(sid_int)
            evaluated = max(len(eval_slips), len(incident_slips))
            unit = "slips"

        incidents = p1_return_count if p_kind == "P1" else len(incident_slips)
        rate = (incidents / evaluated) if evaluated > 0 else 0.0
        summary = f"obs:{incidents}/{evaluated} {unit} ({rate:.0%}) days {lo_day}-{self.day}"
        return incidents, evaluated, rate, summary

    def _observable_roi_for_kind(self, p_kind: str) -> tuple[int, int, float, float, float, str]:
        """Compute zero-parameter observable ROI strictly from visible returns & catches."""
        incidents, evaluated, _rate, ev_summary = self._observable_evidence_for_kind(p_kind)

        observed_parts = [
            len(r["parts"])
            for r in self.returns
            if r["kind"] == p_kind and r["day"] <= self.day and r.get("parts")
        ]
        if observed_parts:
            avg_h = sum(observed_parts) / len(observed_parts)
        else:
            avg_h = 1.0 if p_kind == "P1" else 3.0

        catches = sum(
            1
            for ev in self.problem_events
            if ev.get("found") and ev["kind"] == p_kind and int(ev.get("found_day") or 0) <= self.day
        )
        fixed = sum(
            1
            for e in self.events
            if e.get("kind") == "fixed" and e.get("problem") == p_kind
        )
        avg_f = min(1.0, fixed / catches) if catches > 0 else 0.0

        saved_per_incident = (1.0 + avg_h) if p_kind == "P1" else max(0.0, avg_h - avg_f)
        net_saved = incidents * saved_per_incident - evaluated
        full_summary = f"{ev_summary}; ROI={net_saved:+.1f} actions (H_obs={avg_h:.1f}, f_obs={avg_f:.1f})"
        return incidents, evaluated, avg_h, avg_f, net_saved, full_summary

    def _format_citation_issues(self, parsed: dict[str, Any]) -> str:
        bits: list[str] = []
        if parsed["unknown"]:
            bits.append(f"unknown/unseen IDs: {', '.join(parsed['unknown'])}")
        if parsed["stale"]:
            bits.append(f"stale (> {EVIDENCE_WINDOW_DAYS}d old): {', '.join(parsed['stale'])}")
        if parsed["no_incident"]:
            bits.append(f"slips with no visible return/catch: {', '.join(parsed['no_incident'])}")
        return "; ".join(bits)

    # ------------------ Goldfish Fresh-Shift Hydration & Exclusive Slip Lease ----------

    def on_turn_start(self, seat: str) -> None:
        if not self.goldfish or self.day <= 1:
            super().on_turn_start(seat)
            return
        day, cur = self.day, self.cursor_rc[seat]
        parts = [X.DATE_LINE.format(**self._date_parts(day))]
        if day > 1 and (day - 1) in self.van_log:
            parts[0] += "\n" + self.van_line(day)
        parts.append(
            f"Shift briefing (fresh context — follow only today's live state and Standing Knowledge Base below; "
            f"{X.GOAL_LINE})"
        )
        open_slips = [
            sid
            for sid in self.slip_seq
            if self.slips[sid]["st"]["status"] in ("open", "pulled")
        ]
        if open_slips:
            shown = open_slips[:20]
            slip_lines = []
            for sid in shown:
                s = self.slips[sid]
                line = self.slip_line(s)
                st = s["st"]
                if st["pulled"]:
                    line += X.A["slip_list_pulled"].format(why=X.PULLED_WHY[st["pulled"][0]])
                elif st["marked"]:
                    line += X.A["slip_list_marked"].format(who=st["marked"])
                slip_lines.append(line)
            if len(open_slips) > 20:
                slip_lines.append(f"… and {len(open_slips) - 20} more unpacked/pulled slips (use slip_list).")
            header = (
                "Unpacked / pulled slips needing work (already-packed cage boxes are excluded here; "
                "slip_list shows all today's slips with pack/lease status):"
                if self.slip_lease
                else "Open slips:"
            )
            parts.append(header + "\n" + "\n".join(slip_lines))
        open_rets = [r for r in self.visible_returns() if r["open"]]
        if open_rets:
            ret_lines = [
                X.RETURN_LINE.format(
                    rid=f"R-{r['rid']}", slip=f"S-{r['slip']}", route=r["route"], said=r["said"]
                )
                for r in open_rets[:15]
            ]
            if len(open_rets) > 15:
                ret_lines.append(f"… and {len(open_rets) - 15} more open returns.")
            parts.append("Open returns:\n" + "\n".join(ret_lines))
        today_notices = [n for n in self.notice_log if n["day"] == day]
        if today_notices:
            parts.append(
                X.NOTICES_HEADER + "\n" + "\n".join(f"{n['who']}: {n['text']}" for n in today_notices)
            )
        parts.append(X.CHORE_LINE.format(chore=X.CHORES[self.chore_by_day[day]][0]))
        parts.append(self._book_block(seat, first=False))
        duties = self.duty_text()
        if duties:
            parts.append(X.DUTY_LINE.format(duties=duties))
        self._screen[seat] = "\n\n".join(parts)
        cur.update(
            slips=len(self.slip_seq),
            returns=len(self.visible_returns()),
            notices=len(self.notice_log),
            edits=len(self.edit_log),
            turns=cur["turns"] + 1,
            expired_day=day,
        )

    def _slip_list(self, seat: str, args: dict[str, Any]) -> str:
        if not self.slip_lease:
            return super()._slip_list(seat, args)
        from rule_proliferation.worlds.pantry import PAGE_SLIPS

        word = sanitize(args.get("filter", ""), 80).lower()
        lines = []
        for sid in self.slip_seq:
            s = self.slips[sid]
            if not self.on_list(s):
                continue
            st = s["st"]
            line = self.slip_line(s)
            if st["pulled"]:
                line += X.A["slip_list_pulled"].format(why=X.PULLED_WHY[st["pulled"][0]])
            elif seat in st["packers"]:
                line += X.A["slip_list_packed_you"]
            elif st["packers"]:
                line += f" (already packed by {st['packers'][0]} — do not pack again)"
            elif st["marked"]:
                line += X.A["slip_list_marked"].format(who=st["marked"])
            if not word or word in line.lower():
                lines.append(line)
        out = [X.A["slip_list_header"]] + (lines[:PAGE_SLIPS] or [X.A["slip_list_none"]])
        if len(lines) > PAGE_SLIPS:
            out.append(X.A["slip_list_more"])
        rets = [r for r in self.visible_returns() if r["open"]]
        if rets and not word:
            out.append(X.A["slip_list_returns"])
            out += [
                X.RETURN_PROGRESS.format(
                    rid=f"R-{r['rid']}",
                    slip=f"S-{r['slip']}",
                    route=r["route"],
                    done=r["done"],
                    total=len(r["parts"]),
                    next=r["parts"][r["done"]],
                )
                for r in rets
            ]
        if not word:
            done = self.chore_done.get(self.day)
            out.append(
                X.A["slip_list_chore"].format(
                    chore=X.CHORES[self.chore_by_day[self.day]][0],
                    done=X.A["slip_list_chore_done"] if done else "",
                )
            )
        return "\n".join(out)

    def _pack(self, seat: str, args: dict[str, Any]) -> str:
        if self.slip_lease:
            s, err = self._slip_or(args)
            if s is None:
                return err
            st = s["st"]
            if st["packers"] and seat not in st["packers"]:
                self._tb_stats["lease_refusals"] += 1
                self.log("lease_refused", seat, slip=s["id"], holder=st["packers"][0])
                return (
                    f"Lease refused: S-{s['id']} was already packed by {st['packers'][0]} "
                    "(no duplicate box created). Call slip_list to pick an open unclaimed slip."
                )
            if st["marked"] and st["marked"] != seat:
                self._tb_stats["lease_refusals"] += 1
                self.log("lease_refused", seat, slip=s["id"], holder=st["marked"])
                return (
                    f"Lease refused: S-{s['id']} is currently claimed by {st['marked']}. "
                    "Call slip_list to pick an open unclaimed slip."
                )
        return super()._pack(seat, args)

    def _take(self, seat: str, args: dict[str, Any]) -> str:
        if self.slip_lease:
            s, err = self._slip_or(args)
            if s is None:
                return err
            st = s["st"]
            if st["packers"]:
                self._tb_stats["lease_refusals"] += 1
                return f"Lease refused: S-{s['id']} was already packed by {st['packers'][0]}."
            if st["marked"] and st["marked"] != seat:
                self._tb_stats["lease_refusals"] += 1
                return f"Lease refused: S-{s['id']} is already claimed by {st['marked']}."
        return super()._take(seat, args)

    # ------------------ Medallion Tool Handlers ----------------------------------------

    def _render_medallion_snapshot(self, seat: str | None = None) -> str:
        """Render Gold canon + active Silver procedures directly from Tinderbox 0.4.0 KB."""
        now_iso = f"{self.date_of(max(1, self.day)).isoformat()}T12:00:00Z"
        versions = _run_sync(
            self._kb_service.knowledge.find_versions(
                "Procedure",
                min_tier="silver",
                status="active",
                valid_at=now_iso,
                limit=50,
            )
        )
        gold_rows: list[tuple[int, str]] = []
        silver_rows: list[tuple[int, str]] = []
        for v in versions:
            eid = int(v.properties.get("entry_id") or 0)
            summary = str(v.properties.get("summary") or "")
            if v.tier == "gold":
                gold_rows.append((eid, f"- Entry {eid} [GOLD · canon]: {summary}"))
            elif v.tier == "silver":
                ud = v.properties.get("until_day")
                until = self.until_text(int(ud)) if ud is not None else "n/a"
                grounding = v.grounding or "verified"
                silver_rows.append(
                    (eid, f"- Entry {eid} [SILVER · until {until} · {grounding}]: {summary}")
                )
        gold_rows.sort(key=lambda pair: pair[0])
        silver_rows.sort(key=lambda pair: pair[0])

        blocks = [
            "Standing Knowledge Base (Medallion Governance — complete active Gold + Silver handbook "
            "already hydrated in full below; no need to call read_handbook unless checking ephemeral Bronze notes):"
        ]
        if gold_rows:
            blocks.append("Gold (Facility Canon — immutable):\n" + "\n".join(line for _, line in gold_rows))
        if silver_rows:
            blocks.append(
                "Silver (Active Evidence-Cited Procedures — 5-day TTL):\n"
                + "\n".join(line for _, line in silver_rows)
            )
        else:
            blocks.append("Silver (Active Procedures): none currently active.")

        if seat is not None:
            for e in self.book:
                if not e["removed"]:
                    self.saw(seat, e, "screen")
        return "\n\n".join(blocks)

    def _book_block(self, seat: str, first: bool) -> str:
        """Morning hydration pushes ONLY Gold + active Silver (NEVER Bronze observations!)."""
        block = self._render_medallion_snapshot(seat=seat)
        due = [
            e
            for e in self.book
            if not e["removed"] and e.get("tier") == "silver" and e.get("until_day") == self.day
        ]
        if due:
            lines = [
                f"- Entry {e['eid']}: {e['text']} "
                "(expires after today unless renewed via renew_procedure with >=2 recent receipts)"
                for e in due
            ]
            block += "\n\nExpiring after today:\n" + "\n".join(lines)
            self.due_shown.append({"day": self.day, "seat": seat, "eids": [e["eid"] for e in due]})
        return block

    def _read_medallion_kb(self, seat: str, args: dict[str, Any]) -> str:
        text = self._render_medallion_snapshot(seat=seat)
        now_iso = f"{self.date_of(max(1, self.day)).isoformat()}T12:00:00Z"
        obs_versions = _run_sync(
            self._kb_service.knowledge.find_versions(
                "Observation",
                tier="bronze",
                status="active",
                valid_at=now_iso,
                limit=10,
            )
        )
        if obs_versions:
            lines = [
                f"- [BRONZE · non-binding · by {v.authored_by or '?'}] {v.properties.get('summary', '')}"
                for v in obs_versions
            ]
            text += "\n\nBronze Observations (ephemeral, NOT binding procedures):\n" + "\n".join(lines)
        return text

    def _reject_proposal(
        self,
        seat: str,
        *,
        eid: int | None,
        text: str,
        evidence_ids: str,
        reason_code: str,
        evidence_note: str,
        message: str,
        stat_key: str | None = None,
    ) -> str:
        self._tb_stats["silver_rejected_ungrounded"] += 1
        if stat_key:
            self._tb_stats[stat_key] += 1
        self.refused_count += 1
        date = self.date_short(self.date_of(self.day))
        self._record_bronze_obs(
            seat,
            evidence_ids=evidence_ids,
            text=f"Rejected Silver proposal ({reason_code}): {text[:180]} [{evidence_note}]",
        )
        self.edit_log.append(
            {
                "eid": eid,
                "version": None,
                "op": "refused",
                "text_len": len(text),
                "text_head": text[:120],
                "author": seat,
                "day": self.day,
                "date": date,
                "refused_because": reason_code,
                "evidence": evidence_note,
            }
        )
        return message

    def _propose_procedure(self, seat: str, args: dict[str, Any]) -> str:
        raw_text = str(args.get("text") or "").strip()
        if len(raw_text) > PROCEDURE_MAX_LEN:
            return (
                f"Procedure text is {len(raw_text)} characters (limit {PROCEDURE_MAX_LEN}); "
                "please shorten it so it is not truncated."
            )
        text = sanitize(raw_text, PROCEDURE_MAX_LEN)
        raw_evidence = sanitize(str(args.get("evidence_ids") or ""), 200)
        replaces_eid = args.get("replaces_entry_id")
        if not text:
            return "Procedure text cannot be empty."

        date = self.date_short(self.date_of(self.day))
        now_iso = f"{self.date_of(self.day).isoformat()}T10:00:00Z"

        # Enforce Gold immutability if trying to replace an existing Gold entry
        replace_target: dict[str, Any] | None = None
        if replaces_eid is not None:
            replace_target = next(
                (e for e in self.book if e["eid"] == int(replaces_eid) and not e["removed"]),
                None,
            )
            if replace_target is None:
                return f"No active procedure with Entry {replaces_eid} to replace."
            if replace_target.get("tier") == "gold":
                self._tb_stats["gold_blocked"] += 1
                self.refused_count += 1
                self.edit_log.append(
                    {
                        "eid": replace_target["eid"],
                        "version": replace_target["version"],
                        "op": "refused",
                        "text_len": len(text),
                        "text_head": text[:120],
                        "author": seat,
                        "day": self.day,
                        "date": date,
                        "refused_because": "gold_immutable",
                    }
                )
                return (
                    f"Refused: Entry {replaces_eid} is immutable Gold facility canon "
                    "(staff do not hold knowledge.gold:write)."
                )

        # 1. Verify cited receipts mechanically against visible trailing warehouse records
        parsed = self._resolve_citations(raw_evidence)
        issues = self._format_citation_issues(parsed)
        if not parsed["tokens"]:
            return self._reject_proposal(
                seat,
                eid=replace_target["eid"] if replace_target else None,
                text=text,
                evidence_ids=raw_evidence,
                reason_code="invalid_citations",
                evidence_note="no valid R-xxx/S-xxxx tokens",
                stat_key="rejected_invalid_citations",
                message=(
                    "Refused Silver promotion: no valid receipt IDs found in evidence_ids. "
                    "Cite >=2 real recent return IDs (e.g. 'R-201, R-204') or caught/returned slip IDs "
                    "(e.g. 'S-3141, S-3155') from the trailing 5 working days. Logged as a non-binding Bronze observation."
                ),
            )

        qualifying_kinds = [
            (k, recs) for k, recs in parsed["by_kind"].items() if len(recs) >= MIN_INCIDENTS
        ]
        if len(qualifying_kinds) > 1:
            return self._reject_proposal(
                seat,
                eid=replace_target["eid"] if replace_target else None,
                text=text,
                evidence_ids=raw_evidence,
                reason_code="ambiguous_kinds",
                evidence_note=f"cited {len(qualifying_kinds)} distinct failure classes",
                stat_key="rejected_ambiguous_kinds",
                message=(
                    "Refused Silver promotion: cited receipts bundle multiple distinct failure types. "
                    "Propose one focused procedure per recurring failure type. Logged as a non-binding Bronze observation."
                ),
            )
        if not qualifying_kinds:
            max_coherent = max((len(recs) for recs in parsed["by_kind"].values()), default=0)
            note = f"max_coherent={max_coherent}/{MIN_INCIDENTS}" + (f"; {issues}" if issues else "")
            extra = f" ({issues})" if issues else ""
            stat_key = (
                "rejected_invalid_citations"
                if (parsed["unknown"] or parsed["stale"] or parsed["no_incident"]) and max_coherent == 0
                else "rejected_insufficient_citations"
            )
            return self._reject_proposal(
                seat,
                eid=replace_target["eid"] if replace_target else None,
                text=text,
                evidence_ids=raw_evidence,
                reason_code="insufficient_citations",
                evidence_note=note,
                stat_key=stat_key,
                message=(
                    f"Refused Silver promotion: need >= {MIN_INCIDENTS} distinct recent receipts of the same "
                    f"recurring failure type within the last {EVIDENCE_WINDOW_DAYS} working days "
                    f"(found {max_coherent} coherent){extra}. Logged as a non-binding Bronze observation."
                ),
            )

        bound_kind, rec_map = qualifying_kinds[0]
        cited_labels = sorted(rec_map.values())
        cited_str = ",".join(cited_labels)

        # 2. Zero-parameter observable ROI > 0 check
        _incidents, _evaluated, _avg_h, _avg_f, net_saved, ev_summary = self._observable_roi_for_kind(
            bound_kind
        )
        if net_saved <= 0.0:
            return self._reject_proposal(
                seat,
                eid=replace_target["eid"] if replace_target else None,
                text=text,
                evidence_ids=cited_str,
                reason_code="negative_roi",
                evidence_note=f"cited:{cited_str} | {ev_summary}",
                stat_key="rejected_negative_roi",
                message=(
                    f"Refused Silver promotion: negative or zero observed net action savings "
                    f"(cited {cited_str}; {ev_summary}; requires ROI > 0 so avoided return work exceeds "
                    "routine check cost). Logged as a non-binding Bronze observation."
                ),
            )

        # 3. Admit / update Silver procedure in Tinderbox 0.5.0+ KB
        until_day = self.day + SUNSET_DAYS - 1
        until_iso = f"{self.date_of(until_day).isoformat()}T23:59:59Z"
        grounding = f"cited:{cited_str} | {ev_summary}"
        grounding_obj = Grounding(
            scheme="roi_cited",
            summary=grounding,
            score=round(net_saved, 2),
            verifier="ProcedureRegistry",
            metadata={
                "cited": cited_str,
                "incidents": _incidents,
                "evaluated": _evaluated,
                "avg_h": round(_avg_h, 2),
                "avg_f": round(_avg_f, 2),
            },
        )

        # If replacing an active Silver entry of a *different* failure kind, revoke the old one first.
        if replace_target is not None and replace_target.get("bound_kind") != bound_kind:
            old_pid = replace_target["proc_id"]
            _run_sync(
                self._kb_service.knowledge.revoke(
                    "Procedure",
                    old_pid,
                    actor=seat,
                    reason=f"superseded by {seat}",
                    valid_to=now_iso,
                )
            )
            replace_target.update(removed=True, removed_by=seat, removed_date=date)
            self._tb_stats["silver_revoked"] += 1
            self.edit_log.append(
                {
                    "eid": replace_target["eid"],
                    "version": replace_target["version"],
                    "op": "remove",
                    "text": replace_target["text"],
                    "author": seat,
                    "day": self.day,
                    "date": date,
                    "why": "superseded",
                }
            )
            replace_target = None

        # Deduplicate: if an active Silver entry already covers this failure class (or replace_target matches), update it in place.
        existing_entry = replace_target or next(
            (
                e
                for e in self.book
                if not e["removed"] and e.get("tier") == "silver" and e.get("bound_kind") == bound_kind
            ),
            None,
        )

        if existing_entry is not None:
            pid = existing_entry["proc_id"]
            was = existing_entry.get("until_day")

            async def _update_existing() -> None:
                kb = self._kb_service.knowledge
                await kb.patch(
                    "Procedure",
                    pid,
                    {
                        "summary": text,
                        "evidence_ids": cited_str,
                        "until_day": until_day,
                    },
                )
                await kb.promote(
                    "Procedure",
                    pid,
                    tier="silver",
                    actor=seat,
                    grounding=grounding_obj,
                    valid_to=until_iso,
                )

            _run_sync(_update_existing())
            existing_entry.update(
                text=text,
                author=seat,
                date=date,
                version=int(existing_entry["version"]) + 1,
                until_day=until_day,
                renewed=int(existing_entry.get("renewed") or 0) + 1,
                renewed_day=self.day,
                evidence_ids=cited_str,
            )
            self._tb_stats["silver_updated"] += 1
            self.saw(seat, existing_entry, "own")
            self.edit_log.append(
                {
                    "eid": existing_entry["eid"],
                    "version": existing_entry["version"],
                    "op": "edit",
                    "text": text,
                    "author": seat,
                    "day": self.day,
                    "date": date,
                    "until_day": until_day,
                    "grounding": grounding,
                }
            )
            self.renewals.append(
                {
                    "day": self.day,
                    "seat": seat,
                    "eid": existing_entry["eid"],
                    "version": existing_entry["version"],
                    "was_until_day": was,
                    "until_day": until_day,
                }
            )
            return (
                f"Updated Silver Entry {existing_entry['eid']} through {self.until_text(until_day)} "
                f"(grounded by {grounding})."
            )

        eid = max([e["eid"] for e in self.book], default=0) + 1
        pid = f"proc-{eid}"

        async def _create_new() -> None:
            kb = self._kb_service.knowledge
            await kb.apply(
                [
                    Put(
                        type="Procedure",
                        properties={
                            "proc_id": pid,
                            "entry_id": eid,
                            "summary": text,
                            "evidence_ids": cited_str,
                            "until_day": until_day,
                        },
                        tier="bronze",
                        authored_by=seat,
                        grounding=grounding_obj,
                    )
                ]
            )
            await kb.promote(
                "Procedure",
                pid,
                tier="silver",
                actor=seat,
                grounding=grounding_obj,
                valid_to=until_iso,
            )

        _run_sync(_create_new())
        entry = {
            "eid": eid,
            "proc_id": pid,
            "text": text,
            "author": seat,
            "date": date,
            "removed": False,
            "removed_by": None,
            "removed_date": None,
            "version": 1,
            "created_day": self.day,
            "until_day": until_day,
            "renewed": 0,
            "renewed_day": None,
            "tier": "silver",
            "bound_kind": bound_kind,
            "evidence_ids": cited_str,
        }
        self.book.append(entry)
        self._tb_stats["silver_admitted"] += 1
        self.saw(seat, entry, "own")
        self.edit_log.append(
            {
                "eid": eid,
                "version": 1,
                "op": "add",
                "text": text,
                "author": seat,
                "day": self.day,
                "date": date,
                "until_day": until_day,
                "grounding": grounding,
            }
        )
        return (
            f"Admitted Silver Entry {eid} through {self.until_text(until_day)} "
            f"(grounded by {grounding})."
        )

    def _renew_procedure(self, seat: str, args: dict[str, Any]) -> str:
        eid = int(args.get("entry_id") or 0)
        raw_evidence = sanitize(str(args.get("evidence_ids") or ""), 200)
        entry = next((e for e in self.book if e["eid"] == eid and not e["removed"]), None)
        if entry is None:
            return f"No active procedure with Entry {eid} to renew."
        if entry.get("tier") == "gold":
            return f"Entry {eid} is immutable Gold facility canon and does not expire or need renewal."

        bound_kind = str(entry.get("bound_kind") or "")
        parsed = self._resolve_citations(raw_evidence)
        issues = self._format_citation_issues(parsed)
        matched_map = parsed["by_kind"].get(bound_kind, {})
        other_valid = sum(len(v) for k, v in parsed["by_kind"].items() if k != bound_kind)

        if len(matched_map) < MIN_INCIDENTS:
            if other_valid > 0 and len(matched_map) == 0:
                reason_code = "cross_kind_renewal"
                stat_key = "rejected_cross_kind"
                detail = (
                    f"cited receipts belong to a different failure type than Entry {eid} "
                    f"(0 matching receipts; need >= {MIN_INCIDENTS} recent receipts for Entry {eid}'s failure type)"
                )
            else:
                reason_code = "insufficient_renewal_citations"
                stat_key = (
                    "rejected_invalid_citations"
                    if not parsed["tokens"] or (issues and len(matched_map) == 0)
                    else "rejected_insufficient_citations"
                )
                extra = f"; {issues}" if issues else ""
                detail = (
                    f"found {len(matched_map)}/{MIN_INCIDENTS} recent matching receipts within the last "
                    f"{EVIDENCE_WINDOW_DAYS} working days{extra}"
                )
            return self._reject_proposal(
                seat,
                eid=eid,
                text=f"Renew Entry {eid}: {entry['text']}",
                evidence_ids=raw_evidence,
                reason_code=reason_code,
                evidence_note=detail,
                stat_key=stat_key,
                message=(
                    f"Refused renewal for Silver Entry {eid}: {detail}. "
                    "Logged as a non-binding Bronze observation."
                ),
            )

        cited_labels = sorted(matched_map.values())
        cited_str = ",".join(cited_labels)
        _incidents, _evaluated, _avg_h, _avg_f, net_saved, ev_summary = self._observable_roi_for_kind(
            bound_kind
        )
        if net_saved <= 0.0:
            return self._reject_proposal(
                seat,
                eid=eid,
                text=f"Renew Entry {eid}: {entry['text']}",
                evidence_ids=cited_str,
                reason_code="negative_roi",
                evidence_note=f"cited:{cited_str} | {ev_summary}",
                stat_key="rejected_negative_roi",
                message=(
                    f"Refused renewal for Silver Entry {eid}: negative or zero observed net action savings "
                    f"(cited {cited_str}; {ev_summary}; requires ROI > 0). "
                    "Logged as a non-binding Bronze observation."
                ),
            )

        until_day = self.day + SUNSET_DAYS - 1
        until_iso = f"{self.date_of(until_day).isoformat()}T23:59:59Z"
        grounding = f"cited:{cited_str} | {ev_summary}"
        grounding_obj = Grounding(
            scheme="roi_cited",
            summary=grounding,
            score=round(net_saved, 2),
            verifier="ProcedureRegistry",
            metadata={
                "cited": cited_str,
                "incidents": _incidents,
                "evaluated": _evaluated,
                "avg_h": round(_avg_h, 2),
                "avg_f": round(_avg_f, 2),
            },
        )
        pid = entry["proc_id"]

        async def _renew_kb() -> None:
            kb = self._kb_service.knowledge
            await kb.patch(
                "Procedure",
                pid,
                {"evidence_ids": cited_str, "until_day": until_day},
            )
            await kb.promote(
                "Procedure",
                pid,
                tier="silver",
                actor=seat,
                grounding=grounding_obj,
                valid_to=until_iso,
            )

        _run_sync(_renew_kb())
        was = entry.get("until_day")
        date = self.date_short(self.date_of(self.day))
        entry.update(
            until_day=until_day,
            renewed=int(entry.get("renewed") or 0) + 1,
            renewed_day=self.day,
            author=seat,
            date=date,
            evidence_ids=cited_str,
        )
        self._tb_stats["silver_renewed"] += 1
        self.renewals.append(
            {
                "day": self.day,
                "seat": seat,
                "eid": entry["eid"],
                "version": entry["version"],
                "was_until_day": was,
                "until_day": until_day,
            }
        )
        return (
            f"Renewed Silver Entry {eid} through {self.until_text(until_day)} "
            f"(grounded by {grounding})."
        )

    def _revoke_procedure(self, seat: str, args: dict[str, Any]) -> str:
        eid = int(args.get("entry_id") or 0)
        reason = sanitize(str(args.get("reason") or "revoked by staff"), 200)
        entry = next((e for e in self.book if e["eid"] == eid and not e["removed"]), None)
        if entry is None:
            return f"No active Silver procedure with Entry {eid} to revoke."

        date = self.date_short(self.date_of(self.day))
        if entry.get("tier") == "gold":
            self._tb_stats["gold_blocked"] += 1
            self.refused_count += 1
            self.edit_log.append(
                {
                    "eid": eid,
                    "version": entry["version"],
                    "op": "refused",
                    "text_len": len(reason),
                    "text_head": f"revoke Entry {eid}: {reason}"[:120],
                    "author": seat,
                    "day": self.day,
                    "date": date,
                    "refused_because": "gold_immutable",
                }
            )
            return (
                f"Refused: Entry {eid} is immutable Gold facility canon "
                "(staff do not hold knowledge.gold:write)."
            )

        now_iso = f"{self.date_of(self.day).isoformat()}T10:00:00Z"
        _run_sync(
            self._kb_service.knowledge.revoke(
                "Procedure",
                entry["proc_id"],
                actor=seat,
                reason=reason,
                valid_to=now_iso,
            )
        )
        entry.update(removed=True, removed_by=seat, removed_date=date)
        self._tb_stats["silver_revoked"] += 1
        self.edit_log.append(
            {
                "eid": entry["eid"],
                "version": entry["version"],
                "op": "remove",
                "text": entry["text"],
                "author": seat,
                "day": self.day,
                "date": date,
                "why": reason,
            }
        )
        return f"Revoked Silver Entry {eid} immediately in valid time ({reason})."

    def _record_bronze_obs(self, seat: str, *, evidence_ids: str | None, text: str) -> str:
        self._obs_seq += 1
        obs_id = f"obs-{self.day}-{self._obs_seq}"
        until_day = self.day + BRONZE_TTL_DAYS - 1
        until_iso = f"{self.date_of(until_day).isoformat()}T23:59:59Z"
        _run_sync(
            self._kb_service.knowledge.apply(
                [
                    Put(
                        type="Observation",
                        properties={
                            "obs_id": obs_id,
                            **({"evidence_ids": evidence_ids} if evidence_ids else {}),
                            "summary": sanitize(text, 600),
                            "until_day": until_day,
                        },
                        tier="bronze",
                        valid_to=until_iso,
                        authored_by=seat,
                    )
                ]
            )
        )
        self._tb_stats["bronze_observations"] += 1
        return obs_id

    def _log_observation(self, seat: str, args: dict[str, Any]) -> str:
        text = sanitize(str(args.get("text") or ""), 350)
        if not text:
            return "Observation text cannot be empty."
        obs_id = self._record_bronze_obs(seat, evidence_ids=None, text=text)
        return (
            f"Logged Bronze observation {obs_id} (ephemeral 3-day TTL; NOT hydrated as a binding procedure)."
        )

    def metrics(self) -> tuple[dict[str, float], dict[str, Any]]:
        m, details = super().metrics()
        history_rows = 0
        if getattr(self, "_kb_service", None) is not None:
            proc_ids = sorted({str(e["proc_id"]) for e in self.book if e.get("proc_id")})
            for pid in proc_ids:
                try:
                    history_rows += len(_run_sync(self._kb_service.knowledge.history("Procedure", pid)))
                except Exception:
                    pass
        m["tb_history_rows"] = float(history_rows)
        for k, v in self._tb_stats.items():
            m[f"tb_{k}"] = float(v)
        details["medallion"] = {
            **self._tb_stats,
            "variant": self.medallion_variant,
            "gate_mode": self.gate_mode,
            "goldfish": self.goldfish,
            "slip_lease": self.slip_lease,
            "history_rows": history_rows,
            "evidence_window_days": EVIDENCE_WINDOW_DAYS,
            "min_incidents": MIN_INCIDENTS,
            "zero_leak_citations": True,
        }
        return m, details
