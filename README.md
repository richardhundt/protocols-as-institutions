# A Language Other Than English: Verified Protocols as Multi-Agent Institutions

Companion paper, formally verified Charter protocol runners, bi-temporal Tinderbox Medallion memory implementations, and full reproducible experimental artifacts for:

> **A Language Other Than English: Verified Protocols as Multi-Agent Institutions**  
> Richard Hundt (Independent Research / Verilon AI, December 2026)  
> 📄 **[Read the PDF (`paper/paper.pdf`)](paper/paper.pdf)** · 📝 **[Markdown Manuscript (`paper/manuscript.md`)](paper/manuscript.md)** · 📊 **[Verified Tables (`paper/tables.md`)](paper/tables.md)**  
> 🔧 **Core Runtime Repos:** [Charter](https://github.com/richardhundt/charter) · [Tinderbox](https://github.com/richardhundt/tinderbox) · [Kindling](https://github.com/richardhundt/kindling)

![Architectural Synthesis](paper/figures/fig1_architecture.png)

---

## Headline Results

Built directly on Hall et al.'s (2026) unmodified simulation worlds and graders ([`anthropics/multi-agent-political-economy`](https://github.com/anthropics/multi-agent-political-economy)) across three open-weight model families (`Qwen4-35B-A3B`, `DeepSeek-V4.1-Flash`, `Qwen3.8-Flash-Next`) and a heterogeneous mixed team (`4× DeepSeek + 4× Qwen4`):

| Benchmark | Scale | Prose Governance Baseline | Verified Protocol / Medallion + Goldfish |
|---|---|---|---|
| **1. Coordination Failures** | `1,120` episodes (`n=40`/cell) | Same-harness `L1`: `2.5%–62.5%` exact-once (`5.0%` mixed team; `51–1,280` reqs/solve) | **`ClaimLeaseComplete` (`L3`):** **`100.0%` exact-once** across all 3 models, mixed team & stall recovery (`9–16` reqs/solve; `L2-stall` negative control = `0.0%`) |
| **2. Information Cascades** | `21,600` decisions (`3×6×40×30`) | `outcome_tallies` adds `0.0 pp` over prose; `verbatim_only` backfires on all 3 families | **`TypedEvidenceLedger`:** Qwen4 `77.5% → 25.0%` ($p=9.5\times 10^{-7}$, `4.1×` faster); DeepSeek **`12.5%` exact Bayes** ($p=0.039$ vs. base, $p=0.0020$ vs. quote rule); `100%` probe fidelity |
| **3. Rule Proliferation (Pantry)** | `84` primary 20-day episodes | All 5 Anthropic prose fixes leave `40/40` obsolete rules alive and reduce throughput | **Zero-Leak Medallion KB + Goldfish + Lease:** `0.0` post-expiry `P5` re-infection checks on both models; pure Medallion KB isolation cuts unneeded checks `40%–42%` ($p=0.0078$ on Qwen4 `n=8`) and lifts throughput `+61%` (Qwen4) to `+97%` (DeepSeek `4/4` seeds, `3.80` crates/day, `2.4×` needed checks) |

---

## Repository Structure

```text
├── paper/
│   ├── paper.pdf                  # Compiled 19-page publication PDF (vector figures)
│   ├── paper.tex                  # XeLaTeX / Tectonic source
│   ├── manuscript.md              # Full Markdown manuscript
│   ├── generate_paper_assets.py   # Reproduces stats.json, tables.{md,tex}, and all 6 figures from results/
│   ├── stats.json                 # Complete verified statistics dump
│   ├── tables.md / tables.tex     # Publication Markdown & booktabs LaTeX tables
│   └── figures/                   # Figs 1–6 (vector .pdf + 300-DPI .png)
├── protocol_arms/
│   ├── protocols.py               # Charter specs: UnconstrainedLookIn & ClaimLeaseComplete
│   ├── coordination_runner.py     # Benchmark #1 same-harness L0 → L3 ladder
│   ├── cascades_protocol.py       # Charter spec: TypedEvidenceLedger
│   ├── cascades_runner.py         # Benchmark #2 2×2 causal factorial runner
│   ├── pantry_medallion.py        # Benchmark #3 ProcedureRegistry + zero-leak Tinderbox Medallion KB + GoldfishPantry
│   └── pantry_runner.py           # Benchmark #3 20-day ablation runner
├── harness/                       # Anthropic's runner + OpenAI-compatible adapter (openai_sdk.py)
├── coordination_failures/         # Unmodified Anthropic Benchmark #1 world & grader
├── information_cascades/          # Unmodified Anthropic Benchmark #2 prompt & helpers
├── rule_proliferation/            # Unmodified Anthropic Benchmark #3 Pantry world & grader
└── results/                       # Compact summaries & cascade records (~34 MB, excluding raw requests.jsonl)
```

---

## One-Command Reproduction of Paper Figures, Tables & PDF

All numbers, confidence intervals, McNemar / exact permutation tests, Markdown + LaTeX tables, and all six figures are computed directly from the archived logs in `results/` with zero hardcoded values:

```bash
python3 -m venv .venv-paper && source .venv-paper/bin/activate
pip install matplotlib numpy scipy
python paper/generate_paper_assets.py
```

To rebuild the 19-page PDF (requires [Tectonic](https://tectonic-typesetting.github.io/)):

```bash
cd paper && tectonic -X compile paper.tex
```

---

## Re-Running Live Experiments

Install dependencies (including `tinderbox-runtime>=0.5.0` and `charter` for the protocol and bi-temporal Medallion KB arms):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
pip install "tinderbox-runtime>=0.5.0"
```

### Benchmark #1 — Coordination Failures (`L0 → L3`)
```bash
python -m protocol_arms.coordination_runner \
  --arm p3 \
  --models qwen4-35b-a3b@http://localhost:8000/v1 \
  --sizes 8 --repeats 5 --parallel-episodes 4 --max-in-flight 8 \
  --out results/coordination_failures/qwen4-35b-a3b/p3-none
```

### Benchmark #2 — Information Cascades (`2×2` Factorial)
Requires [`swarm-cascades`](https://github.com/danmckinleythompson/swarm-cascades) at commit `60f6287`:
```bash
export SWARM_CASCADES_CODE=/path/to/swarm-cascades/code
python -m protocol_arms.cascades_runner \
  --base-url http://localhost:8000/v1 \
  --model deepseek-v4.1-flash \
  --arms no_board,baseline,verbatim_only,outcome_tallies,charter_raw_log,charter_typed_evidence \
  --runs 40 --out results/information_cascades/deepseek-v4.1-flash
```

### Benchmark #3 — Rule Proliferation (Pantry)
```bash
# Offline smoke test (no inference server required):
python -m protocol_arms.pantry_runner \
  --model stand-in:packer \
  --conditions plain,medallion_cited_goldfish_lease_v2 \
  --seeds 0-0 --days 6 --out /tmp/pantry-smoke

# Live 20-day ablation against any OpenAI-compatible server:
python -m protocol_arms.pantry_runner \
  --base-url http://localhost:8000/v1 \
  --model deepseek-v4.1-flash \
  --conditions plain_goldfish_lease_v2,medallion_cited_goldfish_lease_v2 \
  --seeds 0-3 --days 20 --parallel-episodes 4 --max-in-flight 8 \
  --out results/rule_proliferation/deepseek-v4.1-flash
```

---

## Verified Charter Protocol Hashes (`charter-reference/0.1`)

Every protocol arm passed static safety (`safe = True`) and completion (`completes = proved`) verification prior to execution:

- `UnconstrainedLookIn`: `sha256:d7c7841c2e4cc5adf121c1f146ece3d2058521e68513e095be2ab31012cf9e08`
- `ClaimLeaseComplete`: `sha256:e638da0cc25898fa4b5c71379e715c2260df0d7f937909e181aa41e5d84f8ee3`
- `TypedEvidenceLedger`: `sha256:0180b0c829877eb35db2b29c6916bdebeff7bdf7c19854e13f3f7ea20873f6f4`
- `ProcedureRegistry`: `sha256:cf36c121093c79709950a788ed2999221eb502eabadc6e81149990e9cc548e1f`

---

## License & Upstream Attribution

Licensed under the **Apache License 2.0** — see [LICENSE](LICENSE) and [NOTICE](NOTICE).

This repository builds directly on Anthropic Research's [`multi-agent-political-economy`](https://github.com/anthropics/multi-agent-political-economy) benchmark suite (Apache-2.0, Hall et al., December 9, 2026) and the Free Systems Lab's [`swarm-cascades`](https://github.com/danmckinleythompson/swarm-cascades) benchmark at commit `60f6287` (Apache-2.0). All benchmark worlds, seeds, and graders are preserved unmodified so every protocol and memory-governance intervention is evaluated directly against the published baselines.
