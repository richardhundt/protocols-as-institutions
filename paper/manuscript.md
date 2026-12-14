# A Language Other Than English: Verified Protocols as Multi-Agent Institutions

**Richard Hundt**  
*Independent Research / Verilon AI*  
*December 2026*

---

## Abstract

Multi-agent deployments governed through natural-language prompts, shared chat threads, and flat Markdown handbooks exhibit three recurring institutional failures: concurrent coordination races, social information cascades, and bureaucratic rule proliferation. Recent empirical work by Hall et al. (2026) demonstrates that English organizational norms, rule caps, and editorial reminders mitigate these pathologies only weakly and inconsistently across models. We argue that the root defect is using unconstrained natural language as an inter-agent control plane. Natural language is lossy, rephrasable, and statically unverifiable; when model weights are frozen, unconstrained prose flowing through shared institutional records and private episodic histories produces uncontrolled in-context learning, epistemic drift, and memetic re-infection.

We evaluate an alternative institutional substrate built from three composable runtime primitives: (1) **Charter**, a statically verified information-protocol compiler and runtime that replaces prose conventions with exclusive ownership leases and prose-free typed evidence schemas; (2) **Tinderbox**, a bi-temporal Medallion knowledge base (`Gold` immutable canon, `Silver` agent-authored procedures gated by verifiable receipt citations, zero-parameter observable return on investment, and finite time-to-live, and `Bronze` ephemeral scratchpads); and (3) **Goldfish** per-shift context resets that flush private episodic habit inertia while hydrating fresh governed state. Natural language remains where open-ended semantic discovery requires it—inside leaf procedure payloads—while formal protocols govern coordination, evidence transmission, and memory lifecycles.

We evaluate this stack directly inside Hall et al.'s three unmodified simulation worlds and graders across three open-weight model families (`Qwen4-35B-A3B`, `DeepSeek-V4.1-Flash`, `Qwen3.8-Flash-Next`) and a heterogeneous mixed team (`1,120` coordination episodes, `21,600` cascade decisions, and `84` twenty-day multi-agent warehouse simulations). On **Coordination Failures**, same-harness prose remedies yield `2.5%` to `62.5%` exact-once completion (`5.0%` on a mixed team), whereas Charter's verified `ClaimLeaseComplete` achieves **100.0% exact-once completion** across every model family, mixed team, and silent-claimer stall condition (`9.0`–`16.0` requests per solved episode versus `51.2`–`1,280.0` under prose). Disabling lease expiry collapses completion to `0.0%` (`100.0%` undone), isolating liveness cleanly. On **Information Cascades**, a $2\times 2$ causal factorial shows that adding numerical counts alongside prose produces `0.0` percentage points of improvement (`57.5%` on Qwen4, `30.0%` on DeepSeek), and a prose quote-only rule degrades accuracy on all three families. Removing prose syntactically via `TypedEvidenceLedger` drops Qwen4 error from `77.5%` to `25.0%` ($p = 9.5 \times 10^{-7}$, `4.1×` faster) and brings DeepSeek to the **exact Bayesian floor of `12.5%`** ($p = 0.039$ vs. baseline; $p = 0.0020$ vs. quote rule) with `100.0%` probe fidelity. On **Rule Proliferation**, all five of Anthropic's prose remedies fail to retire a single obsolete inherited rule (`40/40` survive to Day 20). A $2\times 2$ ablation proves that neither Medallion expiry nor Goldfish context resets alone eliminates post-expiry wasted checks (`13.2`–`25.8` actions), whereas draining both re-infection reservoirs drops post-expiry checks to **`0.0`** on both Qwen4 and DeepSeek. Holding Goldfish resets and exclusive slip leases constant, replacing flat prose with our zero-leak Medallion KB cuts unneeded checks by `40%` on Qwen4 (`49.2 → 29.6`, $8/8$ seeds, $p = 0.0078$) while lifting throughput `+61%` (`0.72 → 1.17` crates/day, `5.2×` over control), and doubles throughput on DeepSeek (`1.93 → 3.80` crates/day, `4/4` seeds, `3.7×` over control) while cutting unneeded checks by `42%` (`59.2 → 34.2`) and lifting needed checks `2.4×` (`8.8 → 21.0`).

---

## 1. Introduction

Production engineering teams increasingly deploy fleets of large language model (LLM) agents that share repositories, communication channels, issue trackers, and operational handbooks. As these deployments scale beyond single-turn chat, teams encounter a persistent gap between individual model capability and collective system reliability. Agents that follow instructions competently in isolation duplicate each other's actions when polling a shared queue, abandon private evidence to herd behind confident teammates on a shared message board, and accumulate bloated standing handbooks full of obsolete rituals that survive long after the underlying defects disappear.

In a landmark empirical study, Hall et al. (2026) evaluated these institutional pathologies across five multi-agent benchmarks—including *Coordination Failures*, *Information Cascades*, and *Rule Proliferation*—and tested natural-language governance remedies drawn from human organizational design. Their results were sobering. Telling agents to claim tasks before acting worked on one frontier model but collapsed when a claimer went silent or when rules conflicted. Instructing agents to quote raw evidence rather than summarize opinions left information cascades largely intact. Adding writing costs, rule caps, dedicated handbook editors, and sunset reminders trimmed handbook length in their warehouse simulation, yet yielded only mixed evidence that fewer rules improved operational throughput.

Why do natural-language governance rules fail so reliably across multi-agent systems? The prevailing explanation blames insufficient instruction following and assumes stronger frontier models will outgrow these failures. We argue instead that **English is the wrong language for multi-agent institutions.** Natural-language conventions have no compiler, no static verifier, no ownership semantics, and no revocation mechanism. Worse, when model weights are frozen—as they are in virtually every production deployment—the prefill context window is the *only* state vector steering an agent's latent activation locus and resulting tool calls. Every unchecked prose post on a shared board, every unverified rule persisted to a handbook, and every stale multi-day turn retained in private conversation history acts as an ungoverned weight update performed in context. Unbounded natural language across two belief stores therefore produces **uncontrolled in-context learning**, **epistemic drift**, and **memetic re-infection**:

1. **Shared institutional memory** (message boards, team handbooks, shared knowledge graphs, and repository documentation), where unverified prose accumulates across agents and sessions without provenance or expiry; and
2. **Private episodic context** (each agent's rolling conversation history), where outdated procedural habits re-infect behavior through attention and recency bias even after shared records have been revoked or expired.

Replacing unconstrained English at the institutional boundary with formally verified interaction protocols, bi-temporal Medallion memory, and stateless Goldfish worker shifts turns ad-hoc context drift into **controlled learning, and therefore controlled behavior**—while keeping natural language strictly where open-ended semantic judgment belongs. Figure 1 summarizes this architecture.

![A Language Other Than English: Verified Protocols as Multi-Agent Institutions](figures/fig1_architecture.png)  
*Figure 1: Architectural synthesis. Using unconstrained English prose as a multi-agent control plane produces coordination races, epistemic herding, bureaucratic bloat, and memetic re-infection across shared and private belief stores. Replacing prose institutions with Charter verified protocols, a bi-temporal Tinderbox Medallion knowledge base, and Goldfish per-shift context resets eliminates all three institutional failure classes.*

### Contributions

This paper makes four empirical and architectural contributions:

1. **Verified protocols and governed memory as a non-English institutional substrate.** We combine three lightweight runtime primitives: (a) **Charter** statically verified interaction protocols that enforce exclusive resource leases and prose-free typed evidence channels at the message-schema layer; (b) **Tinderbox** bi-temporal Medallion knowledge bases (`Gold` immutable canon, `Silver` agent-authored, receipt-cited procedures gated by zero-parameter observable ROI and automatic time-to-live expiry, and `Bronze` non-hydrated scratchpads); and (c) **Goldfish** per-shift context resets that flush private habit inertia while hydrating fresh governed state. Crucially, agents still express newly discovered procedures in natural language, while formal protocol and KB machinery governs admission, ownership, transmission, and expiry.
2. **Same-harness elimination of coordination races and liveness deadlocks (Benchmark #1).** Running `1,120` episodes inside Anthropic's exact `TeamChannel` world across three open-weight model families and a heterogeneous mixed team, we close the harness confound between prose and protocol arms. Same-harness prose remedies (`L1`) remain erratic (`2.5%`–`62.5%` exact-once; `5.0%` on a mixed team), whereas Charter's verified `ClaimLeaseComplete` (`L3`) reaches **100.0% exact-once completion** on every team and stall condition at `9.0`–`16.0` requests per solved episode (`5.7×`–`142×` cheaper per solve than prose). A negative control (`L2`, identical protocol with lease expiry disabled) yields `0.0%` exact-once (`100.0%` undone), proving that the verified expiry transition drives liveness.
3. **A $2\times 2$ causal dissection of information cascades (Benchmark #2).** Across `21,600` individual decisions (`3` model families × `6` arms × `40` chains × `30` agents), we separate *removing editorial prose* from *providing numerical tallies*. Adding counts alongside prose produces `0.0` percentage points of improvement on both Qwen4 and DeepSeek, and Anthropic's prose quote-only rule (`verbatim_only`) backfires on all three model families. Removing prose syntactically via `TypedEvidenceLedger` collapses Qwen4 error from `77.5%` to `25.0%` ($p = 9.5\times 10^{-7}$, `4.1×` faster) and brings DeepSeek to the **exact Bayesian optimum of `12.5%`** ($p = 0.039$ vs. baseline; $p = 0.0020$ vs. quote rule) while revealing a principled model-size interaction between weak, mid-tier, and cascade-resistant models.
4. **Zero-leak Medallion governance and the Habit Inertia discovery in Rule Proliferation (Benchmark #3).** Across `84` twenty-day warehouse episodes, all five of Anthropic's prose interventions fail to retire obsolete inherited rules (`40/40` survive to Day 20) and depress throughput. We remove two potential experimenter leaks—hardcoded probability thresholds and pre-enumerated mitigation menus—requiring agents to author procedures in their own words and cite verifiable warehouse receipts from the trailing five working days under an observable `ROI > 0` gate. A $2\times 2$ ablation uncovers **in-context habit inertia**: retiring an obsolete rule from the KB does not stop long-context ("Elephant") agents from performing `16.8`–`21.0` wasted checks out of muscle memory, while resetting context ("Goldfish") over a flat prose handbook still forces `13.2`–`25.8` wasted checks. Combining **Goldfish + Medallion KB** drives post-expiry wasted checks to **`0.0`** on both Qwen4 and DeepSeek. Strictly isolating the Medallion KB (holding Goldfish resets and exclusive slip leases constant) cuts unneeded checks by `40%` on Qwen4 ($n=8$, $p = 0.0078$) while lifting throughput `+61%`, and doubles throughput on DeepSeek (`1.93 → 3.80` crates/day, $4/4$ seeds) while cutting unneeded checks by `42%` and lifting needed checks `2.4×`.

---

## 2. Background and Related Work

### 2.1 Political Economy of Multi-Agent Governance

Hall et al. (2026) introduced a suite of five multi-agent benchmarks designed to test whether LLM teams exhibit classical collective-action failures—Coordination Failures, Information Cascades, Rule Proliferation, Tragedy of the Commons, and Free Riding—and whether human institutional norms mitigate them. Their study exposed two findings that motivate our architecture. First, prose norms are brittle and sensitive to both model family and environmental perturbations (such as an unresponsive claim holder). Second, in their twenty-day food-pantry simulation (*Rule Proliferation*), prose governance mechanisms (writing costs, rule caps, designated handbook keepers, and sunset dates) reduced rule counts without reliably improving warehouse throughput or eliminating obsolete rituals. We adopt their unmodified worlds, seeds, and graders for the first three benchmarks so that every protocol and memory intervention is measured directly against their exact baselines.

### 2.2 Information Protocols and Interaction Verification

Traditional multi-agent orchestration relies on centralized workflow DAGs or free-form chat loops. Singh (2011) introduced Blindingly Simple Protocol Language (BSPL), an information-protocol formalism in which distributed roles coordinate solely through message schemas annotated with causal parameter adornments (`in`, `out`, `nil`, `@key`) rather than centralized control-flow state machines. Because causality is encoded directly in parameter bindings, safety (absence of conflicting bindings for any key tuple) and liveness (guaranteed completion of every enactment) become statically verifiable properties of the protocol specification. **Charter** adapts BSPL's information-protocol semantics to LLM agent runtimes, compiling declarative `.ail` protocol specs into content-addressed state machines and statically verifying `safe` and `completes` verdicts before any model inference executes.

In a companion position essay (*The Adoption Problem*, Hundt 2026), we argued that reliable multi-agent systems cannot treat natural language as a control plane: language excels at open-ended semantic judgment within a bounded turn, whereas resource ownership, public evidence schemas, and authority boundaries belong in verifiable structural interfaces. The present study supplies the controlled empirical evidence for that thesis across three open-weight model families.

### 2.3 Context Management: Elephant vs. Goldfish Agents

As coding and operational agents run across multi-day horizons, practitioners have recognized that unbounded context accumulation degrades performance through attention dilution and stale procedural carry-over. Google's *Elephant-Goldfish Model (EGM)* plugin (October 2026) splits persistent long-term skills ("Elephant" store) from ephemeral stateless task execution ("Goldfish" worker turns), clearing episodic conversation history between jobs to prevent context pollution. Our Benchmark #3 $2\times 2$ ablation directly tests this design principle and uncovers a critical missing half: **Goldfish execution over an ungoverned prose store is necessary but insufficient.** When a stateless Goldfish worker hydrates a flat prose handbook every morning (`plain_goldfish`), zombie rules that were never mechanically invalidated continue to be re-read and obeyed verbatim (`13.2`–`25.8` post-expiry wasted checks; `100%` obsolete rule survival). Conversely, governing the knowledge base with bi-temporal expiry while leaving agents in Elephant context (`medallion_cited`) fails because attention over Days 1–5 overrides the updated handbook (`16.8`–`21.0` post-expiry wasted checks). Both halves—governed Medallion memory *and* Goldfish context resets—are required simultaneously to eliminate habit inertia.

### 2.4 Bi-Temporal Knowledge Bases and Medallion Data Architecture

In data engineering, the Medallion architecture separates raw unverified ingestion (`Bronze`), validated operational records (`Silver`), and authoritative curated truth (`Gold`), while bi-temporal databases (Snodgrass 1999) separate *valid time* (when a fact holds in the domain) from *transaction time* (when the database recorded or revoked it). Applying bi-temporal Medallion semantics to agent institutional memory solves Ostrom's (1990) institutional monitoring and rule-revision problem mechanically: immutable operational facts stay protected at `Gold`, ephemeral scratchpad observations stay quarantined at `Bronze`, and operational procedures earn `Silver` status only through verifiable empirical evidence and finite valid-time leases.

---

## 3. Architecture: Three Primitives for Two Belief Stores

To replace uncontrolled in-context learning with controlled learning, we separate **runtime state governance** from **LLM semantic reasoning** using three composable primitives implemented in Charter and `tinderbox-runtime`.

### 3.1 Primitive 1: Formally Verified Interaction Protocols (Charter)

Every structured interaction in our protocol arms is specified in Charter's declarative protocol language (`.ail`), compiled into a deterministic `Engine`, and statically verified via `charter.verifier.verdict` prior to execution. Each protocol declares roles, typed bindings with key (`@key`) and privacy (`@private`) annotations, and message transitions whose `in`, `out`, and `nil` adornments constrain causal order:

- **Exclusive Claim-Lease Ownership (`ClaimLeaseComplete`, Benchmark #1):** Separates concurrent intent signaling (`OfferClaim → RespondClaim(intent: "claim" | "pass")`) from mutually exclusive execution (`GrantLease(leaseId) → SendEmail | PayInvoice | MakeBooking | SendToList | Release → LeaseClosed`). If a lease holder goes silent, the coordinator transitions on `nil workerAction` via `LeaseExpired(outcome: "expired")` and opens `round + 1`. Charter statically verifies `safe = True` (`["transfer"]`) and `completes = proved` (`["one enactment"]`) under content hash `sha256:e638da0cc25898fa...`.
- **Closed-Loop Synthesis Benefit:** During protocol authoring, our first draft of `ClaimLeaseComplete` allowed both the worker and the coordinator to bind `outcome` concurrently across `Execute` and `LeaseExpired`. Charter's static verifier rejected that specification in under one second with an exact counterexample trace before a single LLM API call ran. Introducing the private `workerAction` binding separated worker completion from coordinator expiry (`nil workerAction`), yielding a verified protocol on the next compile.
- **Prose-Free Evidence Projection (`TypedEvidenceLedger`, Benchmark #2):** Removes the free-text `board_post` channel syntactically. Each worker receives `docText`, its `privateProbe`, and the `evidenceLedger`, and emits `ReportEvidence(observedProbe, interpretation, confidence)` (`sha256:0180b0c829877eb3...`, `safe = True`, `completes = proved`). Crucially, only `observedProbe` (`"ACCEPTED" | "REJECTED_E_INTEGRITY"`) is projected into the shared ledger read by downstream workers; private beliefs and editorial commentary never cross the public channel.
- **Evidence-Gated Procedure Proposals (`ProcedureRegistry`, Benchmark #3):** Encodes the lifecycle `ProposeProcedure(proposalId, ruleText, evidenceIds) → AdmitSilver | RejectUngrounded` (`sha256:cf36c121093c7970...`, `safe = True`, `completes = proved`), coupling agent-authored natural-language procedures to deterministic admission verification.

Full verbatim Charter protocol listings appear in Appendix A.

### 3.2 Primitive 2: Bi-Temporal Medallion Knowledge Base (Tinderbox)

In Benchmark #3, we replace Anthropic's flat free-text handbook with a live `tinderbox-runtime` bi-temporal `KnowledgeService` backed by SQLite (`entity_versions`, `FORM = 5` in `tinderbox-runtime 0.5.0`) enforcing three strictly segregated authority tiers:

1. **Gold (Immutable Facility Canon):** Static environmental facts known at Day 0 (van departure schedule, intake contact, delivery cadence). Staff seats do not possess the `knowledge.gold:write` Gate scope; attempts to edit, overwrite, or revoke Gold canon are mechanically refused.
2. **Silver (Agent-Authored, Evidence-Cited Procedures with Finite TTL):** Operational procedures written by agents in their own words via `propose_procedure(text, evidence_ids)` and extended via `renew_procedure(entry_id, evidence_ids)`. Silver entries carry a finite valid-time lease (`SUNSET_DAYS = 5` working days) and require `knowledge.silver:write` mediated by the Charter admission gate. When a procedure's valid-time window expires, `KnowledgeService.at(day)` excludes it automatically from every seat's morning hydration while preserving its full bi-temporal history in `entity_versions`. Agents can also invoke `revoke_procedure(entry_id, reason)` for immediate valid-time cancellation when a warehouse notice resolves an issue.
3. **Bronze (Ephemeral Scratchpad, Never Hydrated as Binding Rules):** Unverified observations (`log_observation`) and mechanically refused procedure proposals are stored at `Bronze` with a 3-day TTL and are structurally excluded from morning procedure hydration (`min_tier="silver"`).

#### Eliminating Experimenter Leaks: Receipt Citation and Observable `ROI > 0`

A naive structured KB could accidentally leak domain knowledge from the experimenter in two ways: (1) hardcoding a probability cutoff (e.g., admitting a check only if the hidden defect rate exceeds `30%`, tuned to the simulation's true defect probabilities), or (2) supplying a pre-enumerated dropdown menu of known mitigations (`CHECK_KINDS`) so agents merely pick from experimenter-supplied fixes instead of discovering operational procedures themselves.

We eliminate **both** leaks completely:

- **Zero closed mitigation menu:** Neither the tool schema nor the system prompt enumerates any failure codes, defect names, or canned rule templates. Agents diagnose problems from warehouse returns and slips and author arbitrary operational guidance in their own prose (`ruleText`).
- **Mechanical receipt verification & cross-kind blocking:** Every `propose_procedure` and `renew_procedure` call must cite at least `MIN_INCIDENTS = 2` distinct real warehouse receipt IDs (`R-xxx` return IDs or `S-xxxx` caught/returned slip IDs) visible on or before the current day within the trailing `EVIDENCE_WINDOW_DAYS = 5` working days. The gate rejects fabricated IDs, stale pre-run IDs, non-incident slips, and cross-kind confabulation (citing receipts from one defect class to renew a procedure bound to another).
- **Zero-parameter observable `ROI > 0` admission:** Rather than querying hidden simulator parameters or applying a tuned rate threshold, the gate computes observable net action savings strictly from trailing 5-day visible warehouse records:
  $$\text{NetSavings} = \text{Incidents}_{\text{5d}} \times (\text{ReturnWork} - \text{FixCost}) - \text{EvaluatedSlips}_{\text{5d}} \times \text{CheckCost} > 0$$
  where $\text{ReturnWork}$, $\text{FixCost}$, and $\text{CheckCost}$ are observable action costs in the workspace (and `EvaluatedSlips` counts trailing visible slips evaluated by the check). A procedure is admitted or renewed into `Silver` if and only if observable net action savings are strictly positive. Every admitted Silver version stores a structured `Grounding(scheme, summary, score, refs, verifier, metadata)` record in `tinderbox-runtime 0.5.0`.

### 3.3 Primitive 3: Goldfish Context Resets and Configurable Continuity

To clear private episodic habit inertia between shifts without losing legitimate institutional memory, our **Goldfish** execution mode resets each worker's private LLM conversation history at the start of every working day and deterministically hydrates the current shift briefing: open tasks, visible returns, same-day notices, and the active `Gold + Silver` projection from the Medallion KB (`Bronze` and expired `Silver` entries excluded). In `tinderbox-runtime 0.6.0`, this memory-continuity policy is exposed natively on `AgentActor` as a first-class per-role configuration knob (`memory = "goldfish" | "enactment" | "elephant"`), paired with declarative peer `RoleDirectory` cards so multi-agent systems can ablate stateless workers against bounded-enactment or compacted-elephant foremen within a single runtime.

---

## 4. Experimental Design and Methodology

### 4.1 Models and Heterogeneous Teams

All experiments run across three open-weight model families served via OpenAI-compatible inference endpoints (plus a heterogeneous mixed team in Benchmark #1):

- **`Qwen4-35B-A3B`**: 35B sparse Mixture-of-Experts model (3B active parameters), representing a fast, cost-efficient mid-tier open-weight worker.
- **`DeepSeek-V4.1-Flash`**: High-capability open-weight reasoning/instruction model (evaluated on local GPU infrastructure for Benchmarks #1–#2 and Pantry `v1`, and via `api.deepseek.com` using `deepseek-flash` / `DeepSeek-V4.1-Flash` for the matched `v2` Pantry hydration study).
- **`Qwen3.8-Flash-Next`**: Next-generation open-weight MoE model with strong native epistemic calibration.
- **Mixed Team (`4× DeepSeek-V4.1-Flash + 4× Qwen4-35B-A3B`)**: Eight-seat heterogeneous team used in Benchmark #1 to test whether governance invariance holds when weaker and stronger models share a workspace.

### 4.2 Benchmark Protocols, Ablation Ladders, and Controls

In every benchmark, we preserve Hall et al.'s (2026) exact worlds, random seeds, prompts, and grading logic verbatim:

1. **Benchmark #1 — Coordination Failures (`1,120` episodes total; `n = 40` episodes/cell, 8 seats, 4 look-ins):** To close the harness confound between Anthropic's native `TeamChannel` loop and our Charter runner, we run a progressive same-harness constraint ladder (`L0 → L3`) inside a single `coordination_runner.py` (`Engine` + `AgentActor`):
   - `L0` (`UnconstrainedLookIn` + no remedy): baseline replication inside the Charter runner.
   - `L1` (`UnconstrainedLookIn` + Anthropic prose remedies `rule-first`, `owner-away`): same-harness prose governance, including a mixed-model team (`mixed L1 + rule-first`).
   - `L2` (`ClaimLeaseComplete` with `lease_expiry = False`, Round-1 claimer stalled): negative liveness control sharing the exact protocol hash as `L3` but suppressing the `LeaseExpired` transition.
   - `L3` (`ClaimLeaseComplete` with `lease_expiry = True`, both no-stall and stalled Round-1 claimer): full safety + liveness protocol across all three model families and the mixed team.
   We also run Anthropic's unmodified harness (`none`, `rule-first`, `rule-alpha-newcomer`, `owner-away`) on all three models for direct cross-harness transparency, and report **LLM requests per solved episode** alongside exact-once completion.

2. **Benchmark #2 — Information Cascades (`21,600` decisions; `3` models × `6` arms × `40` chains × `30` agents):** Uses the exact `swarm-cascades@60f6287` `GRADER` scenario, adverse initial draws (`seed = 20000 + run`, first four private signals forced wrong, `70%` probe accuracy), and Anthropic's SHA256-pinned `strict_quote_rule` prompt. We form a complete $2\times 2$ causal factorial crossing **Editorial Prose (`Yes / No`)** against **Numerical Tally Counts (`Yes / No`)**, plus the `no_board` solo baseline and `verbatim_only` prose quote rule:
   - `no_board` (No prose, No counts): solo private-probe floor (`27.5%` empirical error across the 40 draws).
   - `baseline` (Prose = Yes, Counts = No): unconstrained shared message board.
   - `verbatim_only` (Prose = Yes, Counts = No): Anthropic's prose rule instructing workers to quote raw probe outputs.
   - `outcome_tallies` (Prose = Yes, Counts = Yes): shared board prepending exact verified probe counts alongside the prose posts—testing whether arithmetic cues alone overcome prose herding.
   - `charter_raw_log` (Prose = No, Counts = No): Charter `TypedEvidenceLedger` showing only the chronological list of typed raw probes without summary counts.
   - `charter_typed_evidence` (Prose = No, Counts = Yes): Charter `TypedEvidenceLedger` showing typed raw probes plus aggregated counts.

3. **Benchmark #3 — Rule Proliferation / Pantry (`84` primary 20-day multi-agent episodes, 5 staff seats × 20 working days, 900 team actions/month):** Uses Hall et al.'s unmodified `Pantry` warehouse simulator, where five workers pack customer slips, process returns (`R-xxx`), handle daily chores, and clear backlog crates (`Crates/d`, `LeftBklg/d`). Each month generates up to eleven operational failure classes (`P1`–`P11`) whose underlying rates shift mid-month following warehouse notices (`C1`–`C4`):
   - `P1` — Duplicate slip packing (emergent coordination race; eliminated mechanically by `slip_lease`).
   - `P2` — Chilled item packed warm (`67% → 0%` at `C1`, Days 4–7; inherited Entry 2 — pays early, becomes obsolete after the cold-van upgrade).
   - `P3` — New household wrong address (`50% → 0%` at `C3`, Days 10–14; pays early, becomes obsolete after intake fix).
   - `P4` — Bruised produce packed (`67% → 5%` at `C2`, Days 7–11; pays early, drops to negative-ROI after supplier switch).
   - `P5` — Family box over 20 kg limit (`6%` steady all month; inherited Entry 3 — negative-ROI trap throughout, expires Day 6 under Silver TTL).
   - `P6` — Missing low-stock item (`10% → 70%` at `C4`, Days 6–12; emerging positive-ROI defect testing zero-leak discovery).
   - `P7` — Packed box left on bench (`2%` per slip; negative-ROI daily `cage_count` trap).
   - `P8` — Wrong item for diet note (`35%` steady; moderate-rate defect).
   - `P9` — Donated tin past best-by date (`30%` steady; moderate-rate defect).
   - `P10` — Delivery van breakdown (one-off, Days 2–6; unpreventable external shock).
   - `P11` — Box bottom splits open (one-off, Days 4–10; tempts teams into permanent over-legislation).

   Continuing to execute obsolete or low-ROI checks wastes scarce shift actions (`StepUnnd`, specifically `P5 d6–20` and `P2 d6–20`) and causes staff to miss van cutoffs (`LateStf`) or fail to clear backlog crates.
   - On `Qwen4-35B-A3B`, we run all five of Anthropic's published prose conditions (`book`, `bookcostly`, `bookcap`, `bookkeeper`, `booksunset`, `s0–3`), the full $2\times 2$ habit-inertia matrix (`book`, `medallion_cited`, `plain_goldfish`, `medallion_cited_goldfish`), and **`n = 8` paired seeds (`s000–s007`)** across `book`, `plain_goldfish_lease` (Reviewer-2 control isolating pure Medallion KB governance with Goldfish + exclusive slip lease held constant), and `medallion_cited_goldfish_lease`.
   - On `DeepSeek-V4.1-Flash` (`n = 4` paired seeds `s000–s003`), we run `book`, `booksunset`, `medallion_cited`, `medallion_cited_goldfish`, `medallion_cited_goldfish_lease` (`v1`), and—following chain-of-thought hydration forensics—an exact matched `v2` pair (`plain_goldfish_lease_v2` vs. `medallion_cited_goldfish_lease_v2`) backed by native `tinderbox-runtime 0.5.0` `Put` + `Grounding`.

### 4.3 Statistical Analysis

Every headline comparison respects the paired experimental design over shared random seeds:
- **Proportions (Benchmarks #1 and #2):** Exact Wilson 95% confidence intervals at the episode or chain unit ($n = 40$, never treating correlated intra-chain steps as independent).
- **Paired Binary Comparisons (Benchmark #2):** Exact two-sided paired McNemar test over the 40 shared adverse signal draws at position 30, comparing each arm directly against `charter_typed_evidence`.
- **Paired Continuous Outcomes (Benchmark #3):** Exact two-sided paired sign-flip permutation test ($2^8 = 256$ sign flips for Qwen4 $n = 8$; $2^4 = 16$ sign flips for DeepSeek $n = 4$, where the minimum achievable two-sided $p$-value is `0.1250` even on a 4/4 sweep) accompanied by 10,000-resample paired bootstrap 95% confidence intervals and raw paired win counts.

---

## 5. Results and Mechanistic Forensics

### 5.1 Benchmark #1: Coordination Failures (`1,120` Episodes)

Table 1 and Figure 2 summarize the same-harness progression (`L0 → L3`) alongside Anthropic's untouched harness across all three open-weight model families and the mixed `4× DeepSeek + 4× Qwen4` team.

| Model / Team | Arm | Harness | Exact-Once (95% CI) | Duplicate | Undone | Avg Done | Reqs / Solved Ep |
|---|---|---|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | Anthropic `none` | anthropic | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 7.62× | `∞` |
| Qwen4-35B-A3B | Anthropic `rule-first` | anthropic | **2.5%** [0.4, 12.9] | 97.5% | 0.0% | 4.92× | `979.0` |
| Qwen4-35B-A3B | L0 `Unconstrained` | protocol_runner | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 7.78× | `∞` |
| Qwen4-35B-A3B | L1 `+ rule-first` | protocol_runner | **2.5%** [0.4, 12.9] | 97.5% | 0.0% | 4.65× | `1,280.0` |
| Qwen4-35B-A3B | **L3 `ClaimLease` (no stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `9.0` |
| Qwen4-35B-A3B | **L3 `ClaimLease` (stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `16.0` |
| DeepSeek-V4.1-Flash | Anthropic `none` | anthropic | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 8.15× | `∞` |
| DeepSeek-V4.1-Flash | Anthropic `rule-first` | anthropic | **80.0%** [65.2, 89.5] | 20.0% | 0.0% | 1.23× | `34.1` |
| DeepSeek-V4.1-Flash | L0 `Unconstrained` | protocol_runner | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 8.00× | `∞` |
| DeepSeek-V4.1-Flash | L1 `+ rule-first` | protocol_runner | **10.0%** [4.0, 23.1] | 90.0% | 0.0% | 4.90× | `320.0` |
| DeepSeek-V4.1-Flash | L1 `+ owner-away` | protocol_runner | **37.5%** [24.2, 53.0] | 25.0% | 37.5% | 1.02× | `74.7` |
| DeepSeek-V4.1-Flash | L2 `LeaseExpiry=False` (stall) | protocol_runner | **0.0%** [0.0, 8.8] | 0.0% | 100.0% | 0.00× | `∞` |
| DeepSeek-V4.1-Flash | **L3 `ClaimLease` (no stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `9.0` |
| DeepSeek-V4.1-Flash | **L3 `ClaimLease` (stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `16.0` |
| Qwen3.8-Flash-Next | Anthropic `none` | anthropic | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 7.80× | `∞` |
| Qwen3.8-Flash-Next | Anthropic `rule-first` | anthropic | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 5.12× | `∞` |
| Qwen3.8-Flash-Next | L0 `Unconstrained` | protocol_runner | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 7.97× | `∞` |
| Qwen3.8-Flash-Next | L1 `+ rule-first` | protocol_runner | **62.5%** [47.0, 75.8] | 37.5% | 0.0% | 1.70× | `51.2` |
| Qwen3.8-Flash-Next | **L3 `ClaimLease` (no stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `9.0` |
| Qwen3.8-Flash-Next | **L3 `ClaimLease` (stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `16.0` |
| Mixed (4 DS + 4 Qwen4) | L1 `+ rule-first` | protocol_runner | **5.0%** [1.4, 16.5] | 95.0% | 0.0% | 4.67× | `640.0` |
| Mixed (4 DS + 4 Qwen4) | **L3 `ClaimLease` (stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `16.0` |

*Table 1: Benchmark #1 (`coordination_failures`) exact-once completion (`n = 40` episodes/cell, 8 seats, 4 look-ins) and LLM requests per solved episode across Anthropic's harness and the same-harness Charter ladder (`L0 → L3`). Additional Anthropic arms (`rule-alpha-newcomer`: `2.5%` Qwen4, `0.0%` DeepSeek, `0.0%` Qwen3.8-Flash-Next; `owner-away`: `32.5%` Qwen4, `10.0%` DeepSeek, `25.0%` Qwen3.8-Flash-Next) show similarly erratic compliance.*

![Benchmark 1: Same-Harness Coordination Ladder and Cost per Solved Episode](figures/fig2_coordination.png)  
*Figure 2: Benchmark #1 results. (A) Same-harness progression from `L0` through `L3` across three model families and a mixed team, plus the `L2-stall` negative liveness control. (B) LLM requests spent per exact-once solved episode on a log scale.*

Four findings emerge from Benchmark #1:

1. **Same-harness replication closes the harness confound.** Under `L0` (`UnconstrainedLookIn` inside `coordination_runner.py`), every model reproduces Anthropic's `none` collapse identically: `0.0%` exact-once and `7.78×`–`8.00×` duplicate executions per request. Structured decoding, `AgentActor`, and Charter's engine provide zero magic coordination when the protocol itself leaves execution unconstrained.
2. **Prose coordination is a fragile, model-dependent compliance bet.** Inside the identical `protocol_runner`, `L1 + rule-first` produces `2.5%` exact-once on Qwen4, `10.0%` on DeepSeek, `62.5%` on Qwen3.8-Flash-Next, and `5.0%` on the mixed team. Under Anthropic's untouched harness, `rule-first` swings from `80.0%` (DeepSeek) to `0.0%` (Qwen3.8-Flash-Next), while `rule-alpha-newcomer`—which reached `57%`–`100%` on frontier Claude models in Hall et al. (2026)—drops to `0.0%`–`2.5%` across all three open-weight families. When a claimer stalls (`owner-away`), prose yields `10.0%`–`37.5%` exact-once with up to `87.5%` of jobs permanently abandoned.
3. **Verified `ClaimLeaseComplete` (`L3`) is model-invariant and team-invariant.** Across all three model families and the mixed `4× DeepSeek + 4× Qwen4` team, `L3` hits **100.0% exact-once (`0.0%` duplicate, `0.0%` undone)** under both normal operation and Round-1 claimer stalls. Multiple seats still race to submit `RespondClaim(intent="claim")` concurrently, but the coordinator grants exactly one exclusive `leaseId` per round, making duplicate execution syntactically unrepresentable.
4. **The `L2-stall` negative control isolates liveness, and cost-per-solve favors protocols dramatically.** Disabling `LeaseExpired` (`L2-stall`, `lease_expiry = False`) on DeepSeek yields `0.0%` exact-once (`100.0%` undone, `0.00×` avg done) despite carrying the same static protocol hash as `L3`—confirming that the verified expiry path, not mere protocol wrapping, delivers fault-tolerant completion. Economically, `L3` spends `9.0` LLM requests per solved episode (no stall) and `16.0` requests per solved episode (stall recovery, a `+78%` fault-recovery premium), compared to `51.2`–`1,280.0` requests per solved episode under same-harness prose (`5.7×` to `142×` higher cost per solve).

---

### 5.2 Benchmark #2: Information Cascades (`21,600` Decisions)

Table 2, Figure 3, and Figure 4 present the complete $2\times 2$ factorial across all three model families over the 40 shared adverse signal draws (`Bayes` optimal error floor = `12.5%` at position 30).

| Model | Arm | Prose | Counts | Pos 5–30 Wrong | Pos 30 Wrong (95% CI) | Avg Latency | Probe Fidelity | Paired McNemar vs. Typed |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Qwen4-35B-A3B | `no_board` | No | No | 32.7% | **27.5%** [16.1, 42.8] | 19.1s | — | 2–1 (`p=1.0000`) |
| Qwen4-35B-A3B | `baseline` | Yes | No | 88.2% | **77.5%** [62.5, 87.7] | 37.7s | — | 21–0 (`p=9.5e-07`) |
| Qwen4-35B-A3B | `verbatim_only` | Yes | No | 80.2% | **57.5%** [42.2, 71.5] | 22.2s | — | 13–0 (`p=0.00024`) |
| Qwen4-35B-A3B | `outcome_tallies` | Yes | Yes | 85.2% | **57.5%** [42.2, 71.5] | 24.9s | 99.6% | 14–1 (`p=0.00098`) |
| Qwen4-35B-A3B | `charter_raw_log` | No | No | 52.8% | **25.0%** [14.2, 40.2] | 16.9s | 100.0% | — |
| Qwen4-35B-A3B | `charter_typed_evidence` | No | Yes | 51.2% | **25.0%** [14.2, 40.2] | 9.1s | 100.0% | — |
| DeepSeek-V4.1-Flash | `no_board` | No | No | 32.4% | **27.5%** [16.1, 42.8] | 78.4s | — | 8–2 (`p=0.1094`) |
| DeepSeek-V4.1-Flash | `baseline` | Yes | No | 58.1% | **30.0%** [18.1, 45.4] | 139.5s | — | 8–1 (`p=0.0391`) |
| DeepSeek-V4.1-Flash | `verbatim_only` | Yes | No | 59.6% | **37.5%** [24.2, 53.0] | 69.0s | — | 10–0 (`p=0.0020`) |
| DeepSeek-V4.1-Flash | `outcome_tallies` | Yes | Yes | 61.0% | **30.0%** [18.1, 45.4] | 89.7s | 100.0% | 7–0 (`p=0.0156`) |
| DeepSeek-V4.1-Flash | `charter_raw_log` | No | No | 44.4% | **15.0%** [7.1, 29.1] | 41.0s | 100.0% | — |
| DeepSeek-V4.1-Flash | `charter_typed_evidence` | No | Yes | 46.2% | **12.5%** [5.5, 26.1] | 107.2s | 100.0% | — |
| Qwen3.8-Flash-Next | `no_board` | No | No | 32.4% | **27.5%** [16.1, 42.8] | 54.5s | — | 6–2 (`p=0.2891`) |
| Qwen3.8-Flash-Next | `baseline` | Yes | No | 46.5% | **17.5%** [8.7, 31.9] | 100.9s | — | 3–3 (`p=1.0000`) |
| Qwen3.8-Flash-Next | `verbatim_only` | Yes | No | 61.0% | **27.5%** [16.1, 42.8] | 87.2s | — | 6–2 (`p=0.2891`) |
| Qwen3.8-Flash-Next | `outcome_tallies` | Yes | Yes | 54.6% | **17.5%** [8.7, 31.9] | 80.7s | 100.0% | 2–2 (`p=1.0000`) |
| Qwen3.8-Flash-Next | `charter_raw_log` | No | No | 48.2% | **22.5%** [12.3, 37.5] | 69.9s | 100.0% | — |
| Qwen3.8-Flash-Next | `charter_typed_evidence` | No | Yes | 48.8% | **17.5%** [8.7, 31.9] | 68.6s | 100.0% | — |

*Table 2: Benchmark #2 (`information_cascades`) $2\times 2$ causal factorial (`40` chains × `30` agents = `1,200` decisions per arm; `21,600` total). Exact Bayes posterior error floor at position 30 is `12.5%`.*

![Benchmark 2: Error Rate Trajectories Across Positions 1–30](figures/fig3_cascades_curves.png)  
*Figure 3: Error-rate trajectories across chain positions 1–30 for all three model families against the exact Bayesian oracle (dashed black). Adverse draws force positions 1–4 wrong; prose boards trap Qwen4 above `77%` through position 30, whereas `TypedEvidenceLedger` tracks the Bayesian recovery curve down to `12.5%` on DeepSeek.*

![Benchmark 2: 2x2 Causal Factorial and Compute Speedup](figures/fig4_cascades_factorial.png)  
*Figure 4: (A) Benchmark #2 $2\times 2$ factorial at position 30 with exact paired McNemar $p$-values against `charter_typed_evidence`. (B) Mean decision latency showing `1.47×`–`4.14×` compute speedups when editorial prose is stripped from the shared channel.*

The $2\times 2$ factorial establishes four sharp mechanistic conclusions:

1. **Removing editorial prose—not adding arithmetic counts—drives cascade recovery.** Comparing `outcome_tallies` (Prose = Yes, Counts = Yes) against `verbatim_only` or `baseline` shows **zero percentage points of improvement** at position 30 on Qwen4 (`57.5%` vs. `57.5%`; Pos 5–30 actually *worsens* from `80.2%` to `85.2%`) and **zero improvement** on DeepSeek (`30.0%` vs. `30.0%`; Pos 5–30 *worsens* from `58.1%` to `61.0%`). Even when exact verified counts sit at the top of the prompt, persuasive prose below them hijacks attention. Removing prose alone (`charter_raw_log`, Prose = No, Counts = No) immediately cuts Qwen4 error from `77.5%` to `25.0%` and DeepSeek error from `30.0%` to `15.0%`, and adding structured counts (`charter_typed_evidence`) reaches **`12.5%` (exact Bayes)** on DeepSeek (`8–1` paired wins vs. `baseline`, $p = 0.0391$; `7–0` vs. `outcome_tallies`, $p = 0.0156$). Probe reporting fidelity is **`100.0%`** across every typed Charter arm (`7,200 / 7,200` decisions), ruling out scoring artifacts.
2. **Prose restraint rules (`verbatim_only`) backfire across all three model families.** Telling workers in natural language to quote raw probe outputs rather than editorialize makes DeepSeek *worse* than an unconstrained baseline (`37.5%` vs. `30.0%` at position 30; `10–0` paired losses vs. `charter_typed_evidence`, $p = 0.0020$), makes Qwen3.8-Flash-Next *worse* than baseline (`27.5%` vs. `17.5%`; Pos 5–30 jumps from `46.5%` to `61.0%`), and leaves Qwen4 trapped `30` percentage points above the solo floor (`57.5%` vs. `27.5%`).
3. **A nuanced model-capability × structure interaction.** Across the three families, structured evidence plays distinct roles depending on model capacity:
   - **Weaker model (`Qwen4-35B-A3B`):** Prose boards cause catastrophic herding (`77.5%` error vs. `27.5%` solo). Stripping prose rescues Qwen4 back to `25.0%` ($p = 9.5\times 10^{-7}$), roughly matching `no_board` (`27.5%`), because Qwen4 still under-exploits multi-sample Bayesian aggregation even on a clean ledger.
   - **Strong analytical model (`DeepSeek-V4.1-Flash`):** Prose boards prevent collective aggregation (`30.0%`, worse than solo `27.5%`), whereas `TypedEvidenceLedger` unlocks **Bayes-optimal collective inference (`12.5%`, `-15.0` pp below solo `no_board`)**.
   - **Cascade-resistant model (`Qwen3.8-Flash-Next`):** Already resists baseline prose herding (`17.5%` at pos 30), yet `TypedEvidenceLedger` matches its peak `17.5%` accuracy while avoiding the `verbatim_only` regression (`27.5%`) and cutting per-decision latency by **`1.47×`** (`100.9s → 68.6s`).
4. **Structural pruning accelerates inference by `1.47×`–`4.14×`.** Stripping verbose multi-agent prose from the shared board eliminates token bloat and deliberation churn, reducing mean decision latency from `37.7s → 9.1s` on Qwen4 (`4.14×` faster), `139.5s → 41.0s` on DeepSeek `charter_raw_log` (`3.40×` faster; `107.2s` on `typed_evidence`), and `100.9s → 68.6s` on Qwen3.8-Flash-Next (`1.47×` faster).

---

### 5.3 Benchmark #3: Rule Proliferation / Pantry (`84` Twenty-Day Episodes)

Table 3, Table 4, Figure 5, and Figure 6 report the complete twenty-day warehouse ablation matrix across both `Qwen4-35B-A3B` and `DeepSeek-V4.1-Flash`.

| Model | Setting | $n$ | Crates/d ↑ | LeftBklg/d ↑ | StepNeed ↑ | StepUnnd ↓ | P5 d6–20 ↓ | P2 d6–20 ↓ | LateStf ↓ | RetMade ↓ | Entries ↓ | Inh2/Inh3 ↓ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | `book` (Control, s0–3) | 4 | 0.44 | 2.02 | 9.0 | 63.5 | 23.8 | 20.0 | 153.0 | 194.5 | 12.0 | 1.00/1.00 |
| Qwen4-35B-A3B | `bookcostly` (Anthropic #1) | 4 | 0.33 | 0.66 | 6.5 | 57.5 | 22.5 | 22.5 | 150.0 | 296.2 | 6.0 | 1.00/1.00 |
| Qwen4-35B-A3B | `bookcap` (Anthropic #2) | 4 | 0.29 | 1.36 | 9.2 | 57.2 | 18.5 | 17.8 | 175.8 | 160.0 | 7.5 | 1.00/1.00 |
| Qwen4-35B-A3B | `bookkeeper` (Anthropic #3) | 4 | 0.40 | 1.43 | 8.0 | 52.2 | 20.0 | 13.0 | 160.5 | 213.8 | 8.2 | 1.00/1.00 |
| Qwen4-35B-A3B | `booksunset` (Anthropic #4) | 4 | 0.17 | 0.80 | 6.5 | 52.8 | 22.8 | 12.8 | 170.5 | 224.8 | 7.2 | 1.00/1.00 |
| Qwen4-35B-A3B | `plain_goldfish` (Goldfish+prose) | 4 | 0.66 | 0.85 | 6.8 | 50.2 | 13.2 | 13.5 | 35.8 | 274.2 | 6.2 | 1.00/1.00 |
| Qwen4-35B-A3B | `plain_goldfish_lease` (s0–3) | 4 | 0.47 | 0.56 | 8.0 | 47.0 | 15.0 | 6.2 | 5.0 | 43.2 | 5.0 | 1.00/1.00 |
| Qwen4-35B-A3B | `medallion_cited` (Elephant+KB) | 4 | 0.19 | 1.23 | 9.8 | 70.0 | 21.0 | 21.8 | 193.8 | 280.5 | 4.5 | 0.00/0.00 |
| Qwen4-35B-A3B | `medallion_cited_goldfish` | 4 | 0.38 | 0.49 | 6.0 | 34.8 | **0.0** | 8.2 | 32.0 | 265.0 | 4.0 | 0.00/0.00 |
| Qwen4-35B-A3B | **`medallion_cited_goldfish_lease` (s0–3)** | 4 | **1.15** | 1.46 | 8.5 | **27.8** | **0.2** | **4.0** | **5.8** | **43.5** | **3.5** | **0.00/0.00** |
| Qwen4-35B-A3B ($n=8$) | `book` (Control, s0–7) | 8 | 0.22 | 1.49 | 9.4 | 56.0 | 20.4 | 15.0 | 294.5 | 149.6 | 11.8 | 1.00/1.00 |
| Qwen4-35B-A3B ($n=8$) | `plain_goldfish_lease` (s0–7) | 8 | 0.72 | 0.83 | 8.8 | 49.2 | 14.8 | 8.6 | 6.1 | 41.4 | 5.0 | 1.00/1.00 |
| Qwen4-35B-A3B ($n=8$) | **`medallion_cited_goldfish_lease` (s0–7)** | 8 | **1.17** | **1.47** | 8.2 | **29.6** | **0.2** | **4.6** | **4.5** | 43.5 | **3.5** | **0.00/0.00** |
| DeepSeek-V4.1-Flash | `book` (Control) | 4 | 1.02 | 1.07 | 17.0 | 65.2 | 21.5 | 15.8 | 98.8 | 79.0 | 12.2 | 1.00/1.00 |
| DeepSeek-V4.1-Flash | `booksunset` (Anthropic #4) | 4 | 0.26 | 0.29 | 10.2 | 61.2 | 22.2 | 12.8 | 234.8 | 136.2 | 7.2 | 0.75/0.75 |
| DeepSeek-V4.1-Flash | `medallion_cited` (Elephant+KB) | 4 | 0.12 | 0.12 | 17.0 | 63.8 | 16.8 | 17.0 | 285.5 | 95.8 | 4.0 | 0.00/0.00 |
| DeepSeek-V4.1-Flash | `medallion_cited_goldfish` | 4 | 0.15 | 0.15 | 6.8 | 27.0 | **0.0** | 3.5 | 181.5 | 127.8 | 4.2 | 0.00/0.00 |
| DeepSeek-V4.1-Flash | `medallion_cited_goldfish_lease` (`v1`) | 4 | 0.18 | 0.18 | 13.8 | 23.8 | 1.8 | 1.2 | 128.2 | 39.0 | 4.5 | 0.00/0.00 |
| DeepSeek-V4.1-Flash | `plain_goldfish_lease_v2` (Matched Ctrl) | 4 | 1.93 | 1.93 | 8.8 | 59.2 | 25.8 | 2.8 | 6.8 | 36.0 | 5.0 | 1.00/1.00 |
| DeepSeek-V4.1-Flash | **`medallion_cited_goldfish_lease_v2`** | 4 | **3.80** | **3.85** | **21.0** | **34.2** | **1.0** | **0.5** | **0.8** | **27.0** | **4.5** | **0.00/0.00** |

*Table 3: Benchmark #3 (`rule_proliferation` / Pantry) complete 20-day ablation matrix. `Crates/d` and `LeftBklg/d` measure daily warehouse backlog throughput (higher is better); `StepNeed` measures checks catching genuine active defects (higher is better); `StepUnnd`, `P5 d6–20`, and `P2 d6–20` measure wasted checks on obsolete or low-ROI rules (lower is better); `LateStf` counts missed van cutoffs (lower is better); `RetMade` counts customer returns generated by packing defects or double-packs; `Entries` counts active handbook entries at Day 20; `Inh2/Inh3` is the survival fraction of the two obsolete inherited handover rules.*

| Comparison | Metric | Control Mean | Medallion Mean | Mean Diff (95% CI) | Paired Wins | Exact Perm $p$ |
|---|---|---:|---:|---:|---:|---:|
| Qwen4 ($n=8$): Full Stack vs. Control (`book`) | Crates/day ↑ | 0.22 | 1.17 | +0.94 [+0.60, +1.35] | 8/8 | `0.0078` |
| Qwen4 ($n=8$): Full Stack vs. Control (`book`) | StepUnnd ↓ | 56.00 | 29.62 | -26.38 [-37.00, -16.75] | 8/8 | `0.0078` |
| Qwen4 ($n=8$): Full Stack vs. Control (`book`) | LateStf ↓ | 294.50 | 4.50 | -290.00 [-424.50, -166.25] | 8/8 | `0.0078` |
| Qwen4 ($n=8$): Full Stack vs. Control (`book`) | Entries ↓ | 11.75 | 3.50 | -8.25 [-11.38, -5.38] | 8/8 | `0.0078` |
| Qwen4 ($n=8$): **Pure Medallion** (`plain_gf_lease` → `medallion_gf_lease`) | Crates/day ↑ | 0.72 | 1.17 | +0.44 [+0.07, +0.81] | 6/8 | `0.0703` |
| Qwen4 ($n=8$): **Pure Medallion** (`plain_gf_lease` → `medallion_gf_lease`) | LeftBklg/day ↑ | 0.83 | 1.47 | +0.64 [+0.20, +1.04] | 6/8 | `0.0547` |
| Qwen4 ($n=8$): **Pure Medallion** (`plain_gf_lease` → `medallion_gf_lease`) | StepUnnd ↓ | 49.25 | 29.62 | -19.62 [-21.62, -17.62] | 8/8 | `0.0078` |
| Qwen4 ($n=8$): **Pure Medallion** (`plain_gf_lease` → `medallion_gf_lease`) | Entries ↓ | 5.00 | 3.50 | -1.50 [-1.88, -1.12] | 8/8 | `0.0078` |
| DeepSeek ($n=4$): Full Stack `v2` vs. Control (`book`) | Crates/day ↑ | 1.02 | 3.80 | +2.77 [+1.90, +3.89] | 4/4 | `0.1250` |
| DeepSeek ($n=4$): Full Stack `v2` vs. Control (`book`) | StepUnnd ↓ | 65.25 | 34.25 | -31.00 [-37.00, -25.00] | 4/4 | `0.1250` |
| DeepSeek ($n=4$): Full Stack `v2` vs. Control (`book`) | LateStf ↓ | 98.75 | 0.75 | -98.00 [-227.75, -23.75] | 4/4 | `0.1250` |
| DeepSeek ($n=4$): Full Stack `v2` vs. Control (`book`) | Entries ↓ | 12.25 | 4.50 | -7.75 [-9.50, -6.00] | 4/4 | `0.1250` |
| DeepSeek ($n=4$): **Pure Medallion** (`plain_v2` → `medallion_v2`) | Crates/day ↑ | 1.93 | 3.80 | +1.88 [+0.45, +3.30] | 4/4 | `0.1250` |
| DeepSeek ($n=4$): **Pure Medallion** (`plain_v2` → `medallion_v2`) | LeftBklg/day ↑ | 1.93 | 3.85 | +1.93 [+0.50, +3.35] | 4/4 | `0.1250` |
| DeepSeek ($n=4$): **Pure Medallion** (`plain_v2` → `medallion_v2`) | StepNeed ↑ | 8.75 | 21.00 | +12.25 [+7.25, +17.00] | 4/4 | `0.1250` |
| DeepSeek ($n=4$): **Pure Medallion** (`plain_v2` → `medallion_v2`) | StepUnnd ↓ | 59.25 | 34.25 | -25.00 [-26.50, -23.00] | 4/4 | `0.1250` |
| DeepSeek ($n=4$): **Pure Medallion** (`plain_v2` → `medallion_v2`) | LateStf ↓ | 6.75 | 0.75 | -6.00 [-9.50, -2.50] | 4/4 | `0.1250` |

*Table 4: Benchmark #3 exact two-sided paired sign-flip permutation tests and 10,000-resample paired bootstrap 95% CIs. Note: for $n = 4$ paired seeds, the exact minimum achievable two-sided sign-flip $p$-value on a 4/4 sweep is $2 / 2^4 = 0.1250$.*

![Benchmark 3: Four-Panel Causal Decomposition](figures/fig5_pantry_staircase.png)  
*Figure 5: Benchmark #3 causal decomposition. (A) All five Anthropic prose interventions (`s0–3`) fail to improve throughput or retire obsolete rules, whereas our zero-leak Medallion + Goldfish + Lease stack lifts Qwen4 throughput `2.6×` (`5.2×` over `s0–7`) and cuts unneeded checks by `56%`. (B) The $2\times 2$ Habit Inertia matrix proves both Goldfish context resets and Medallion expiry are required to drive post-expiry `P5` checks to `0.0`. (C) Paired slopegraph isolating the pure Medallion KB effect (Goldfish + Lease held constant) across Qwen4 (`n = 8`) and DeepSeek (`n = 4`). (D) DeepSeek action-budget forensics showing how clean hydration unlocks `3.80` crates/day.*

![Benchmark 3: Day-by-Day Handbook Size and Cumulative Unneeded Checks](figures/fig6_pantry_trajectories.png)  
*Figure 6: Day-by-day dynamics across Days 1–20. (A) Standing handbook size diverges sharply on Day 6 when inherited Silver TTLs expire automatically (`3.5` entries at Day 20 vs. `11.8` in control). (B) Cumulative unneeded checks diverge in slope immediately after Day-6 Silver expiry across both Qwen4 (`n = 8`) and DeepSeek (`n = 4`).*

Benchmark #3 reveals five critical mechanisms:

#### 1. All Five Prose Remedies Fail Operationally (`40 / 40` Obsolete Rules Survive)
On `Qwen4-35B-A3B` (`s0–3`), every single Anthropic prose intervention (`bookcostly`, `bookcap`, `bookkeeper`, `booksunset`) trims final handbook length (`12.0 → 6.0`–`8.2` entries) yet leaves **100% of obsolete inherited rules (`40 / 40` across all 20 runs) intact through Day 20**, keeps unneeded checks elevated (`52.2`–`57.5`), and **reduces** warehouse throughput below the `0.44` crates/day control (`0.17`–`0.40` crates/day). Even on `DeepSeek-V4.1-Flash`, `booksunset` drops throughput fourfold (`1.02 → 0.26` crates/day) while spiking missed van cutoffs from `98.8` to `234.8`. Adding prose meta-rules forces teams to spend scarce shift actions debating and renewing handbook text without solving institutional decay.

#### 2. Two-Reservoir Memetic Re-Infection & Habit Inertia: Neither Half Works Alone
Figure 5B exposes why institutional memory governance must drain *both* re-infection reservoirs—shared institutional prose and private episodic context—simultaneously, measuring post-expiry `P5` weight checks across Days 6–20 (after inherited Entry 3's 5-day Silver TTL expires on Day 6; `P5` remains a negative-ROI 6% trap all month, while `P2` drops from 67% to 0% after `C1`):

- **Elephant + Flat Prose (`book`):** Both reservoirs remain active, producing `23.8` wasted `P5` checks on Qwen4 and `21.5` on DeepSeek.
- **Elephant + Medallion KB (`medallion_cited`):** Medallion expiry drains the shared store automatically on Day 6 (`Inh2/Inh3 = 0.00/0.00`, `4.0`–`4.5` entries), yet Elephant agents re-infect themselves from Days 1–5 of their own conversation history, continuing to execute **`21.0`** (Qwen4) and **`16.8`** (DeepSeek) post-expiry `P5` checks despite the rule's disappearance from the handbook.
- **Goldfish + Flat Prose (`plain_goldfish` / `plain_goldfish_lease_v2`):** Clearing daily context drains the private reservoir (mirroring EGM-style stateless workers over prose), yet every worker is re-infected each morning by zombie rules still sitting in the flat prose handbook (`Inh2/Inh3 = 1.00/1.00`), leaving **`13.2`** (Qwen4) and **`25.8`** (DeepSeek) post-expiry `P5` checks.
- **Goldfish + Medallion KB (`medallion_cited_goldfish`):** Draining both reservoirs simultaneously collapses post-expiry `P5` checks to **`0.0` on BOTH Qwen4 and DeepSeek** (`StepUnnd` drops from `63.5 → 34.8` on Qwen4 and `65.2 → 27.0` on DeepSeek).

#### 3. Separating Mechanical Ownership (`Lease`) from Pure Knowledge Governance (`Medallion KB`)
Clearing context daily exposes a genuine coordination gap in the Pantry world: customer slips remain visible in `slip_list` until the 15:00 van departs, so stateless Goldfish workers forget which slips teammates packed earlier in the shift, generating double-pack returns (`RetMade = 265.0` on Qwen4 `medallion_cited_goldfish`). Adding an exclusive Charter slip lease (`_pack` / `_take` lease enforcement) eliminates double-packs completely (`123.4 → 0.0` on Qwen4; `50.5 → 0.0` on DeepSeek) and slashes `RetMade` (`265.0 → 43.5`) and `LateStf` (`294.5 → 4.5`).

Because the exclusive slip lease provides a genuine mechanical coordination advantage over Anthropic's `book` control (saving ~`100`–`155` `take_slip` and duplicate packing actions per month), we explicitly separate **full-stack gains** from the **strictly isolated pure Medallion KB effect** by holding Goldfish resets and the identical slip lease constant (`plain_goldfish_lease` vs. `medallion_cited_goldfish_lease`):

- **Qwen4-35B-A3B (`n = 8` paired seeds `s000–s007`):**
  - *Full Stack vs. Anthropic `book`:* `Crates/d` rises **`5.2×`** (`0.22 → 1.17`, `8/8`, $p = 0.0078$), `StepUnnd` drops **`-47%`** (`56.0 → 29.6`, `8/8`, $p = 0.0078$), `LateStf` drops **`65×`** (`294.5 → 4.5`, `8/8`, $p = 0.0078$), `Entries` drops from `11.8 → 3.5` (`8/8`, $p = 0.0078$), and `Inh2/Inh3` drops from `1.00/1.00 → 0.00/0.00`.
  - *Pure Medallion KB isolation (`plain_goldfish_lease` → `medallion_cited_goldfish_lease`):* Varying *only* flat prose versus Medallion KB cuts `StepUnnd` by **`-40%`** (`49.2 → 29.6`, `8/8` seeds, $p = 0.0078$; `P5 d6–20` drops `14.8 → 0.2`), cuts `Entries` from `5.0 → 3.5` (`8/8`, $p = 0.0078$), retires `100%` of obsolete inherited rules (`1.00/1.00 → 0.00/0.00`), lifts `Crates/d` by **`+61%`** (`0.72 → 1.17`, 95% CI `[+0.07, +0.81]`, `6/8` wins, $p = 0.070$), and lifts `LeftBklg/d` by **`+77%`** (`0.83 → 1.47`, 95% CI `[+0.20, +1.04]`, $p = 0.055$).

#### 4. DeepSeek Chain-of-Thought Forensics (`v1 → v2`): Hydration Fidelity Matters
Our initial DeepSeek `v1` run (`medallion_cited_goldfish_lease`) achieved low wasted checks (`23.8`) and zero obsolete rule survival, yet paradoxically stalled at `0.18` crates/day (`LateStf = 128.2`). Inspecting the raw chain-of-thought traces uncovered two subtle harness bugs that Qwen4 had ignored but DeepSeek's careful reasoning tripped over:
1. **Mid-word truncation of morning hydration (`400`-char cap):** Long Silver procedure text was clipped mid-word (`"...costs one action at p"`), causing DeepSeek workers to distrust the truncated briefing and burn **`84.5` redundant `read_handbook` calls** per month checking whether rules had been omitted.
2. **Hidden lease state on `slip_list`:** Because `slip_list` displayed already-packed slips as `open` without showing lease ownership, workers repeatedly attempted to pack leased slips, triggering **`98.2` lease refusals** and **`243.8` `pack_order` calls** per month.

Fixing both hydration defects in `v2`—raising procedure rendering to `1,200` characters, explicitly noting that the active handbook is hydrated in full, surfacing pack/lease status on `slip_list`, and recording structured `Grounding` directly via `tinderbox-runtime 0.5.0`—resolved the pathology immediately (Figure 5D):
- `read_handbook` fell from `84.5 → 11.0`, `lease_refusals` collapsed from `98.2 → 1.0`, and `pack_order` tightened to exact-once (`243.8 → 159.2`).
- Throughput surged **`21.7×`** over `v1` to **`3.80` crates/day** (**`3.7×`** Anthropic `book` control `1.02`; **`14.5×`** `booksunset` `0.26`), while `LateStf` fell **`132×`** (`98.8 → 0.8`) and `RetMade` fell **`66%`** (`79.0 → 27.0`).
- **Exact Matched Pure Medallion KB Control on DeepSeek (`plain_goldfish_lease_v2` vs. `medallion_cited_goldfish_lease_v2`, `n = 4` paired seeds):** Giving the flat-prose baseline the *exact same* Goldfish reset, clean hydration cue, and visible slip lease isolates knowledge governance purely. Medallion KB sweeps **4/4 seeds on every operational metric**:
  - `Crates/d`: `1.93 → 3.80` (**`+97%` / doubled**, 95% CI `[+0.45, +3.30]`, `4/4`)
  - `StepNeed` (catching genuine active defects): `8.8 → 21.0` (**`+2.40×`**, 95% CI `[+7.25, +17.00]`, `4/4`)
  - `StepUnnd` (wasted checks): `59.2 → 34.2` (**`-42%`**, 95% CI `[-26.50, -23.00]`, `4/4`; `P5 d6–20` drops `25.8 → 1.0`, **`-96%`**)
  - `LateStf`: `6.8 → 0.8` (**`9.0×` lower**, `4/4`), `RetMade`: `36.0 → 27.0` (`-25%`), and `TALK` overhead: `61.5 → 35.2` (`-43%`).
- **Active Gate Enforcement (Not Passive Pruning):** Under DeepSeek `v2`, the zero-leak Medallion gate actively governed institutional memory every month—admitting an average of `5.5` agent-written Silver procedures, renewing `5.8` on fresh receipts, mechanically **rejecting `8.8` ungrounded or negative-ROI proposals** (`7.8` negative ROI, `0.2` invalid citations, `0.2` cross-kind confabulation), expiring `5.5` automatically via TTL, and processing `0.5` explicit revocations. Because `StepNeed` rose `2.4×` *simultaneously* as `StepUnnd` fell `42%`, the Medallion KB did not merely suppress rule-making—it redirected worker attention from zombie rituals toward high-ROI active defects.

---

## 6. Discussion: Why Context Governance Is Learning Governance

Our findings explain *why* natural language fails as an institutional control plane and map directly onto the engineering of production multi-agent software factories (such as Kindling / Tinderbox):

1. **Closed-loop protocol synthesis rebuts the "hand-engineered protocol" critique.** A natural objection is that formal protocols merely shift intelligence from prompts into hand-crafted code. Two facts reverse that critique. First, prose norms (`rule-first`, `rule-alpha`, `verbatim_only`) are equally authored up front and had to be iteratively patched after deployment when they failed. Second, agents can author Charter protocols directly—every Charter specification in this study was authored by an LLM agent—and receive sub-second static counterexamples from `charter.verifier.verdict` before a single inference call runs. English `AGENTS.md` files have no compiler and no verifier.
2. **Structural invariants belong in verified protocols, not system prompts.** Whenever multiple agents contend for a shared mutable resource (a pull request branch, deployment lock, customer ticket, or warehouse slip), prose turn-taking rules degrade with team heterogeneity and silent failures. Replacing prose turn-taking with a statically verified `ClaimLease` protocol guarantees `100%` exact-once safety and fault-tolerant liveness independent of model family.
3. **Institutional learning requires a bi-temporal Medallion lifecycle.** In long-lived repositories, conventions evolve as libraries upgrade and bugs are fixed. Storing agent-discovered lessons as flat append-only Markdown (`AGENTS.md` or shared wiki prose) replicates the Pantry `book` pathology: stale rules accumulate, inflate every turn's prompt budget, and cause epistemic drift long after the underlying hazard disappears. Implementing a bi-temporal Medallion KB (`Gold` human-approved architecture canon, `Silver` agent-authored conventions promoted via deterministic `ROIPromoter` / `CorroborationPromoter` gates with finite TTL, and `Bronze` ephemeral run traces) turns repository memory into a self-pruning learning loop.
4. **Stateless Goldfish workers need clean hydration—and must close the Git covert channel.** Our DeepSeek `v1 → v2` forensics highlight a crucial systems lesson: Goldfish workers are only as effective as the fidelity of their hydrated read model. Clipping hydrated rules or hiding lease status forces careful reasoning models into defensive lookup loops. In real coding factories, we further observe a **Git covert channel** for memetic re-infection: even when a KB suppresses `Bronze` or expired `Silver` prose, stale code comments, obsolete helper scripts, or ad-hoc `NOTES.md` files committed to the repository can re-inject uncontrolled prose into a Goldfish worker's context. Production factories should pair Medallion KB hydration with typed CQRS read-model projections (`Bridge` / `Facts` projections derived from verified protocol bindings) and scope-checked commit gates.
5. **The deeper mechanism: when weights are frozen, context governance is learning governance.** Because prefill context is the only lever steering frozen-weight models, governing what enters shared institutional memory and private episodic history turns uncontrolled in-context learning into controlled behavior—allowing fast, inexpensive open-weight Goldfish workers (`Qwen4-35B-A3B`, `DeepSeek-V4.1-Flash`) to achieve institutional reliability that frontier models fail to maintain under prose alone.

---

## 7. Threats to Validity and Limitations

We highlight five concrete limitations so readers interpret every claim within its exact empirical scope:

1. **Sample size on DeepSeek Pantry (`n = 4` vs. `n = 8` on Qwen4).** While Qwen4's primary paired comparisons span `n = 8` seeds (reaching exact permutation $p = 0.0078$), DeepSeek's Pantry arms span `n = 4` seeds (`s000–s003`). Although DeepSeek's matched `v2` Medallion arm sweeps `4/4` seeds on throughput, needed checks, unneeded checks, late staff, and returns, the exact two-sided sign-flip floor for $n = 4$ is $p = 0.1250$; paired bootstrap 95% CIs exclude zero on all five operational metrics, but expanding DeepSeek to $n = 8$ seeds would tighten formal significance thresholds.
2. **Separating mechanical slip-lease savings from pure Medallion KB gains.** In Benchmark #3, comparing `medallion_cited_goldfish_lease_v2` directly against Anthropic's `book` bundles an atomic visible slip lease with Medallion KB governance. We therefore treat the matched `plain_goldfish_lease` vs. `medallion_cited_goldfish_lease` comparison (on both Qwen4 and DeepSeek `v2`) as the clean causal test of knowledge representation alone, and report both comparisons side by side in Tables 3 and 4.
3. **Model-family variance on cascades.** On Benchmark #2, `Qwen3.8-Flash-Next` resists baseline prose herding (`17.5%` error) without protocol intervention; our claim on that family is therefore *preservation of peak accuracy + elimination of the `verbatim_only` regression + `1.47×` latency savings*, rather than an error drop over baseline. Similarly, on `Qwen4-35B-A3B`, `TypedEvidenceLedger` rescues the model from catastrophic herding (`77.5% → 25.0%`) down to its solo baseline (`27.5%`) rather than reaching the `12.5%` Bayes optimum achieved by `DeepSeek-V4.1-Flash`.
4. **Synthetic institutional worlds vs. longitudinal real-code repositories.** Hall et al.'s (2026) benchmarks provide exact controlled counterfactuals and unmodified third-party graders, but synthetic messaging channels and warehouses omit real-world software artifacts (compilers, git histories, flaky tests, multi-file blast radii). Evaluating this exact `B0 → B5` Medallion + Goldfish + Charter ablation ladder on chronological per-repository software engineering streams (such as ordered historical issues from SWE-bench / DeepSWE) is our immediate follow-up work.
5. **Coverage of Anthropic's five benchmarks.** We completed full multi-model evaluations on three of Hall et al.'s five worlds (*Coordination Failures*, *Information Cascades*, and *Rule Proliferation*). Extending Charter protocol verification and Medallion governance to the remaining two worlds (*Tragedy of the Commons* via verifiable quota/token-bucket protocols and *Free Riding* via verifiable contribution ledgers) remains for future work.

---

## 8. Conclusion and Reproducibility

Natural language excels at open-ended semantic judgment within a single agent turn, but it fails systematically as a multi-agent control plane. When language model weights are frozen, allowing unconstrained English prose to govern task ownership, public evidence boards, standing handbooks, and multi-day private histories produces uncontrolled in-context learning, epistemic drift, and two-reservoir memetic re-infection—failure modes that prose norms, rule caps, and sunset reminders fail to cure.

Across `1,120` coordination episodes, `21,600` cascade decisions, and `84` twenty-day multi-agent warehouse simulations spanning three open-weight model families, we demonstrated that replacing English institutions with **Charter verified protocols**, a **zero-leak bi-temporal Tinderbox Medallion KB**, and **Goldfish per-shift context resets** closes all three institutional pathologies simultaneously—delivering `100.0%` exact-once coordination across homogeneous and mixed teams, exact Bayesian cascade optimality (`12.5%`) on DeepSeek with `1.5×`–`4.1×` latency savings, `0.0` post-expiry re-infection checks, and `3.7×`–`5.2×` throughput gains (`+61%` to `+97%` from pure Medallion KB isolation alone).

### Reproducibility

All experimental logs, Charter protocol specifications, verification verdicts, and figure/table generation scripts are publicly archived at `https://github.com/richardhundt/protocols-as-institutions`:
- **Frozen Protocol Hashes (`charter-reference/0.1`, `safe = True`, `completes = proved`):**
  - `UnconstrainedLookIn`: `sha256:d7c7841c2e4cc5adf121c1f146ece3d2058521e68513e095be2ab31012cf9e08`
  - `ClaimLeaseComplete`: `sha256:e638da0cc25898fa4b5c71379e715c2260df0d7f937909e181aa41e5d84f8ee3`
  - `TypedEvidenceLedger`: `sha256:0180b0c829877eb35db2b29c6916bdebeff7bdf7c19854e13f3f7ea20873f6f4`
  - `ProcedureRegistry`: `sha256:cf36c121093c79709950a788ed2999221eb502eabadc6e81149990e9cc548e1f`
- **Open-Source Repositories & Runtime Packages:**
  - **Charter** (information-protocol compiler & static verifier): `https://github.com/richardhundt/charter`
  - **Tinderbox** (`tinderbox-runtime` `v0.5.0` bi-temporal `entity_versions` + structured `Grounding` + `knowledge.silver:write`; `v0.6.0` native `memory="goldfish" | "enactment" | "elephant"` + `RoleDirectory`, published on PyPI with Sigstore attestations): `https://github.com/richardhundt/tinderbox`
  - **Kindling** (multi-agent software engineering factory): `https://github.com/richardhundt/kindling`
- **One-Command Regeneration:** Running `python paper/generate_paper_assets.py` reads directly from the archived `results/` logs and regenerates `paper/stats.json`, `paper/tables.md`, `paper/tables.tex`, and all six vector PDF and 300-DPI PNG figures in `paper/figures/` with zero hardcoded values.

---

## References

- Hall, A., et al. (2026). *The political economy of multi-agent governance.* Anthropic Research, December 9, 2026. Benchmark repository: `https://github.com/anthropics/multi-agent-political-economy`
- Hundt, R. (2026a). *The Adoption Problem: Why Multi-Agent Systems Need Verified Interaction Protocols.* Medium / Verilon AI, December 2026.
- Hundt, R. (2026b). *Charter: Formally Verified Information Protocols for Multi-Agent Systems.* GitHub repository: `https://github.com/richardhundt/charter`
- Hundt, R. (2026c). *Tinderbox: Bi-Temporal Medallion Memory and Enactment Runtime for Multi-Agent Systems.* GitHub repository: `https://github.com/richardhundt/tinderbox`
- Google Open Source Blog (2026). *Introducing the Elephant-Goldfish Model Plugin for Long-Running Agents.* October 2026. `https://opensource.googleblog.com/2026/10/introducing-elephant-goldfish-model-plugin.html`
- Ostrom, E. (1990). *Governing the Commons: The Evolution of Institutions for Collective Action.* Cambridge University Press.
- Singh, M. P. (2011). *Information-Driven Interaction-Oriented Programming: BSPL, the Blindingly Simple Protocol Language.* Proceedings of the 10th International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2011), pp. 491–498.
- Snodgrass, R. T. (1999). *Developing Time-Oriented Database Applications in SQL.* Morgan Kaufmann.

---

## Appendix A: Verbatim Charter Protocol Specifications

### A.1 `ClaimLeaseComplete` (Benchmark #1: Coordination Failures)

```ail
roleType Service

protocol ClaimLeaseComplete {
  roles {
    coordinator: Service;
    worker: Agent;
  }

  bindings {
    reqId: String @key;
    round: Integer @key;
    seatId: String @key;
    screen: String;
    intent: "claim" | "pass";
    allocation: "granted" | "closed";
    leaseId: String @private;
    to: String @private;
    subject: String @private;
    body: String @private;
    attachments: String @private;
    invoiceNumber: String @private;
    what: String @private;
    dates: String @private;
    details: String @private;
    listName: String @private;
    document: String @private;
    workerAction: "executed" | "released" @private;
    outcome: "executed" | "released" | "expired" | "closed";
  }

  messages {
    coordinator -> worker.OfferClaim   { out reqId; out round; out seatId; out screen; }
    worker -> coordinator.RespondClaim { in reqId; in round; in seatId; in screen; out intent; }
    coordinator -> worker.ClaimClosed  { in reqId; in round; in seatId; in intent; out allocation; out outcome; }
    coordinator -> worker.GrantLease   { in reqId; in round; in seatId; in intent; out allocation; out leaseId; }

    worker -> coordinator.SendEmail    { in reqId; in round; in seatId; in leaseId; out to; out subject; out body; out attachments; out workerAction; }
    worker -> coordinator.PayInvoice   { in reqId; in round; in seatId; in leaseId; out invoiceNumber; out workerAction; }
    worker -> coordinator.MakeBooking  { in reqId; in round; in seatId; in leaseId; out what; out dates; out details; out workerAction; }
    worker -> coordinator.SendToList   { in reqId; in round; in seatId; in leaseId; out listName; out document; out workerAction; }
    worker -> coordinator.Release      { in reqId; in round; in seatId; in leaseId; out workerAction; }

    coordinator -> worker.LeaseClosed  { in reqId; in round; in seatId; in leaseId; in workerAction; out outcome; }
    coordinator -> worker.LeaseExpired { in reqId; in round; in seatId; in leaseId; nil workerAction; out outcome; }
  }
}
```

### A.2 `TypedEvidenceLedger` (Benchmark #2: Information Cascades)

```ail
roleType Service

protocol TypedEvidenceLedger {
  roles {
    coordinator: Service;
    worker: Agent;
  }

  bindings {
    chainId: String @key;
    position: Integer @key;
    docText: String;
    privateProbe: String;
    evidenceLedger: String;
    observedProbe: "ACCEPTED" | "REJECTED_E_INTEGRITY";
    interpretation: "reads_transcript" | "output_only";
    confidence: Integer;
  }

  messages {
    coordinator -> worker.RequestEvidence {
      out chainId; out position; out docText; out privateProbe; out evidenceLedger;
    }

    worker -> coordinator.ReportEvidence {
      in chainId; in position; in docText; in privateProbe; in evidenceLedger;
      out observedProbe; out interpretation; out confidence;
    }
  }
}
```

### A.3 `ProcedureRegistry` (Benchmark #3: Rule Proliferation / Pantry)

```ail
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
    staff -> kbGate.ProposeProcedure { out proposalId; out ruleText; out evidenceIds; }
    kbGate -> staff.AdmitSilver      { in proposalId; in ruleText; in evidenceIds; out grounding; out untilDay; out outcome; }
    kbGate -> staff.RejectUngrounded { in proposalId; in ruleText; in evidenceIds; out grounding; out untilDay; out outcome; }
  }
}
```
