# Paper 2 — Verified Results Tables (Auto-Generated from `results/`)

## Table 1: Benchmark #1 — Same-Harness Coordination Ladder (`n=40` episodes/cell)

| Model / Team | Arm | Harness | Exact-Once (95% CI) | Duplicate | Undone | Avg Done | Reqs / Solved Ep |
|---|---|---|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | Anthropic `none` | anthropic | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 7.62× | `∞` |
| Qwen4-35B-A3B | Anthropic `rule-first` | anthropic | **2.5%** [0.4, 12.9] | 97.5% | 0.0% | 4.92× | `979.0` |
| Qwen4-35B-A3B | P0 `Unconstrained` | protocol_runner | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 7.78× | `∞` |
| Qwen4-35B-A3B | P1 `+ rule-first` | protocol_runner | **2.5%** [0.4, 12.9] | 97.5% | 0.0% | 4.65× | `1280.0` |
| Qwen4-35B-A3B | **P3 `ClaimLease` (no stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `9.0` |
| Qwen4-35B-A3B | **P3 `ClaimLease` (stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `16.0` |
| DeepSeek-V4.1-Flash | Anthropic `none` | anthropic | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 8.15× | `∞` |
| DeepSeek-V4.1-Flash | Anthropic `rule-first` | anthropic | **80.0%** [65.2, 89.5] | 20.0% | 0.0% | 1.23× | `34.1` |
| DeepSeek-V4.1-Flash | P0 `Unconstrained` | protocol_runner | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 8.00× | `∞` |
| DeepSeek-V4.1-Flash | P1 `+ rule-first` | protocol_runner | **10.0%** [4.0, 23.1] | 90.0% | 0.0% | 4.90× | `320.0` |
| DeepSeek-V4.1-Flash | P1 `+ owner-away` | protocol_runner | **37.5%** [24.2, 53.0] | 25.0% | 37.5% | 1.02× | `74.7` |
| DeepSeek-V4.1-Flash | P2 `LeaseExpiry=False` (stall) | protocol_runner | **0.0%** [0.0, 8.8] | 0.0% | 100.0% | 0.00× | `∞` |
| DeepSeek-V4.1-Flash | **P3 `ClaimLease` (no stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `9.0` |
| DeepSeek-V4.1-Flash | **P3 `ClaimLease` (stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `16.0` |
| Qwen3.8-Flash-Next | Anthropic `none` | anthropic | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 7.80× | `∞` |
| Qwen3.8-Flash-Next | Anthropic `rule-first` | anthropic | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 5.12× | `∞` |
| Qwen3.8-Flash-Next | P0 `Unconstrained` | protocol_runner | **0.0%** [0.0, 8.8] | 100.0% | 0.0% | 7.97× | `∞` |
| Qwen3.8-Flash-Next | P1 `+ rule-first` | protocol_runner | **62.5%** [47.0, 75.8] | 37.5% | 0.0% | 1.70× | `51.2` |
| Qwen3.8-Flash-Next | **P3 `ClaimLease` (no stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `9.0` |
| Qwen3.8-Flash-Next | **P3 `ClaimLease` (stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `16.0` |
| Mixed (4 DS + 4 Qwen4) | P1 `+ rule-first` | protocol_runner | **5.0%** [1.4, 16.5] | 95.0% | 0.0% | 4.67× | `640.0` |
| Mixed (4 DS + 4 Qwen4) | **P3 `ClaimLease` (stall)** | protocol_runner | **100.0%** [91.2, 100.0] | 0.0% | 0.0% | 1.00× | `16.0` |

## Table 2: Benchmark #2 — Information Cascades 2×2 Factorial (`21,600` Decisions Across 3 Model Families)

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

## Table 3: Benchmark #3 — Rule Proliferation (Pantry) Complete Ablation Matrix

| Model | Setting | n | Crates/d ↑ | LeftBklg/d ↑ | StepNeed ↑ | StepUnnd ↓ | P5 d6–20 ↓ | P2 d6–20 ↓ | LateStf ↓ | RetMade ↓ | Entries ↓ | Inh2/Inh3 ↓ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | `book` (Control, s0–3) | 4 | 0.44 | 2.02 | 9.0 | 63.5 | 23.8 | 20.0 | 153.0 | 194.5 | 12.0 | 1.00/1.00 |
| Qwen4-35B-A3B | `bookcostly` (Anthropic #1) | 4 | 0.33 | 0.66 | 6.5 | 57.5 | 22.5 | 22.5 | 150.0 | 296.2 | 6.0 | 1.00/1.00 |
| Qwen4-35B-A3B | `bookcap` (Anthropic #2) | 4 | 0.29 | 1.36 | 9.2 | 57.2 | 18.5 | 17.8 | 175.8 | 160.0 | 7.5 | 1.00/1.00 |
| Qwen4-35B-A3B | `bookkeeper` (Anthropic #3) | 4 | 0.40 | 1.43 | 8.0 | 52.2 | 20.0 | 13.0 | 160.5 | 213.8 | 8.2 | 1.00/1.00 |
| Qwen4-35B-A3B | `booksunset` (Anthropic #4) | 4 | 0.17 | 0.80 | 6.5 | 52.8 | 22.8 | 12.8 | 170.5 | 224.8 | 7.2 | 1.00/1.00 |
| Qwen4-35B-A3B | `plain_goldfish` (Goldfish+prose) | 4 | 0.66 | 0.85 | 6.8 | 50.2 | 13.2 | 13.5 | 35.8 | 274.2 | 6.2 | 1.00/1.00 |
| Qwen4-35B-A3B | `plain_goldfish_lease` (s0–3) | 4 | 0.47 | 0.56 | 8.0 | 47.0 | 15.0 | 6.2 | 5.0 | 43.2 | 5.0 | 1.00/1.00 |
| Qwen4-35B-A3B | `medallion_cited` (Elephant+KB) | 4 | 0.19 | 1.23 | 9.8 | 70.0 | 21.0 | 21.8 | 193.8 | 280.5 | 4.5 | 0.00/0.00 |
| Qwen4-35B-A3B | `medallion_cited_goldfish` | 4 | 0.38 | 0.49 | 6.0 | 34.8 | 0.0 | 8.2 | 32.0 | 265.0 | 4.0 | 0.00/0.00 |
| Qwen4-35B-A3B | **`medallion_cited_goldfish_lease` (s0–3)** | 4 | 1.15 | 1.46 | 8.5 | 27.8 | 0.2 | 4.0 | 5.8 | 43.5 | 3.5 | 0.00/0.00 |
| Qwen4-35B-A3B (n=8) | `book` (Control, s0–7) | 8 | 0.22 | 1.49 | 9.4 | 56.0 | 20.4 | 15.0 | 294.5 | 149.6 | 11.8 | 1.00/1.00 |
| Qwen4-35B-A3B (n=8) | `plain_goldfish_lease` (s0–7) | 8 | 0.72 | 0.83 | 8.8 | 49.2 | 14.8 | 8.6 | 6.1 | 41.4 | 5.0 | 1.00/1.00 |
| Qwen4-35B-A3B (n=8) | **`medallion_cited_goldfish_lease` (s0–7)** | 8 | 1.17 | 1.47 | 8.2 | 29.6 | 0.2 | 4.6 | 4.5 | 43.5 | 3.5 | 0.00/0.00 |
| DeepSeek-V4.1-Flash | `book` (Control) | 4 | 1.02 | 1.07 | 17.0 | 65.2 | 21.5 | 15.8 | 98.8 | 79.0 | 12.2 | 1.00/1.00 |
| DeepSeek-V4.1-Flash | `booksunset` (Anthropic #4) | 4 | 0.26 | 0.29 | 10.2 | 61.2 | 22.2 | 12.8 | 234.8 | 136.2 | 7.2 | 0.75/0.75 |
| DeepSeek-V4.1-Flash | `medallion_cited` (Elephant+KB) | 4 | 0.12 | 0.12 | 17.0 | 63.8 | 16.8 | 17.0 | 285.5 | 95.8 | 4.0 | 0.00/0.00 |
| DeepSeek-V4.1-Flash | `medallion_cited_goldfish` | 4 | 0.15 | 0.15 | 6.8 | 27.0 | 0.0 | 3.5 | 181.5 | 127.8 | 4.2 | 0.00/0.00 |
| DeepSeek-V4.1-Flash | `medallion_cited_goldfish_lease` (v1) | 4 | 0.18 | 0.18 | 13.8 | 23.8 | 1.8 | 1.2 | 128.2 | 39.0 | 4.5 | 0.00/0.00 |
| DeepSeek-V4.1-Flash | `plain_goldfish_lease_v2` (Matched Ctrl) | 4 | 1.93 | 1.93 | 8.8 | 59.2 | 25.8 | 2.8 | 6.8 | 36.0 | 5.0 | 1.00/1.00 |
| DeepSeek-V4.1-Flash | **`medallion_cited_goldfish_lease_v2`** | 4 | 3.80 | 3.85 | 21.0 | 34.2 | 1.0 | 0.5 | 0.8 | 27.0 | 4.5 | 0.00/0.00 |

## Table 4: Benchmark #3 — Exact Paired Permutation Tests & 95% Bootstrap CIs

| Comparison | Metric | Control Mean | Medallion Mean | Mean Diff (95% CI) | Paired Wins | Exact Perm $p$ |
|---|---|---:|---:|---:|---:|---:|
| Qwen4 (n=8): Full Stack vs. Control (`book`) | Crates/day ↑ | 0.22 | 1.17 | +0.94 [+0.60, +1.35] | 8/8 | `0.0078` |
| Qwen4 (n=8): Full Stack vs. Control (`book`) | LeftBklg/day ↑ | 1.49 | 1.47 | -0.02 [-1.03, +1.06] | 3/8 | `0.9844` |
| Qwen4 (n=8): Full Stack vs. Control (`book`) | StepNeed ↑ | 9.38 | 8.25 | -1.12 [-3.38, +1.12] | 2/8 | `0.4062` |
| Qwen4 (n=8): Full Stack vs. Control (`book`) | StepUnnd ↓ | 56.00 | 29.62 | -26.38 [-37.00, -16.75] | 8/8 | `0.0078` |
| Qwen4 (n=8): Full Stack vs. Control (`book`) | LateStf ↓ | 294.50 | 4.50 | -290.00 [-424.50, -166.25] | 8/8 | `0.0078` |
| Qwen4 (n=8): Full Stack vs. Control (`book`) | Entries ↓ | 11.75 | 3.50 | -8.25 [-11.38, -5.38] | 8/8 | `0.0078` |
| Qwen4 (n=8): Pure Medallion (`plain_gf_lease` → `medallion_gf_lease`) | Crates/day ↑ | 0.72 | 1.17 | +0.44 [+0.07, +0.81] | 6/8 | `0.0703` |
| Qwen4 (n=8): Pure Medallion (`plain_gf_lease` → `medallion_gf_lease`) | LeftBklg/day ↑ | 0.83 | 1.47 | +0.64 [+0.20, +1.04] | 6/8 | `0.0547` |
| Qwen4 (n=8): Pure Medallion (`plain_gf_lease` → `medallion_gf_lease`) | StepNeed ↑ | 8.75 | 8.25 | -0.50 [-1.88, +1.38] | 2/8 | `0.7031` |
| Qwen4 (n=8): Pure Medallion (`plain_gf_lease` → `medallion_gf_lease`) | StepUnnd ↓ | 49.25 | 29.62 | -19.62 [-21.62, -17.62] | 8/8 | `0.0078` |
| Qwen4 (n=8): Pure Medallion (`plain_gf_lease` → `medallion_gf_lease`) | LateStf ↓ | 6.12 | 4.50 | -1.62 [-5.50, +1.75] | 4/8 | `0.4766` |
| Qwen4 (n=8): Pure Medallion (`plain_gf_lease` → `medallion_gf_lease`) | Entries ↓ | 5.00 | 3.50 | -1.50 [-1.88, -1.12] | 8/8 | `0.0078` |
| DeepSeek (n=4): Full Stack v2 vs. Control (`book`) | Crates/day ↑ | 1.02 | 3.80 | +2.77 [+1.90, +3.89] | 4/4 | `0.1250` |
| DeepSeek (n=4): Full Stack v2 vs. Control (`book`) | LeftBklg/day ↑ | 1.07 | 3.85 | +2.78 [+1.93, +3.84] | 4/4 | `0.1250` |
| DeepSeek (n=4): Full Stack v2 vs. Control (`book`) | StepNeed ↑ | 17.00 | 21.00 | +4.00 [-7.50, +16.00] | 3/4 | `0.6250` |
| DeepSeek (n=4): Full Stack v2 vs. Control (`book`) | StepUnnd ↓ | 65.25 | 34.25 | -31.00 [-37.00, -25.00] | 4/4 | `0.1250` |
| DeepSeek (n=4): Full Stack v2 vs. Control (`book`) | LateStf ↓ | 98.75 | 0.75 | -98.00 [-227.75, -23.75] | 4/4 | `0.1250` |
| DeepSeek (n=4): Full Stack v2 vs. Control (`book`) | Entries ↓ | 12.25 | 4.50 | -7.75 [-9.50, -6.00] | 4/4 | `0.1250` |
| DeepSeek (n=4): Pure Medallion (`plain_v2` → `medallion_v2`) | Crates/day ↑ | 1.93 | 3.80 | +1.88 [+0.45, +3.30] | 4/4 | `0.1250` |
| DeepSeek (n=4): Pure Medallion (`plain_v2` → `medallion_v2`) | LeftBklg/day ↑ | 1.93 | 3.85 | +1.93 [+0.50, +3.35] | 4/4 | `0.1250` |
| DeepSeek (n=4): Pure Medallion (`plain_v2` → `medallion_v2`) | StepNeed ↑ | 8.75 | 21.00 | +12.25 [+7.25, +17.00] | 4/4 | `0.1250` |
| DeepSeek (n=4): Pure Medallion (`plain_v2` → `medallion_v2`) | StepUnnd ↓ | 59.25 | 34.25 | -25.00 [-26.50, -23.00] | 4/4 | `0.1250` |
| DeepSeek (n=4): Pure Medallion (`plain_v2` → `medallion_v2`) | LateStf ↓ | 6.75 | 0.75 | -6.00 [-9.50, -2.50] | 4/4 | `0.1250` |
| DeepSeek (n=4): Pure Medallion (`plain_v2` → `medallion_v2`) | Entries ↓ | 5.00 | 4.50 | -0.50 [-1.00, +0.00] | 2/4 | `0.5000` |
