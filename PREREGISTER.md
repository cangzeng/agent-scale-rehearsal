# Agent Scale Rehearsal — PREREGISTER v1.0

**Status:** frozen 2026-12-26 before any `sim/` code exists.  
**Title-level non-claim:** this is a **synthetic-agent mechanism load test**, not an adoption forecast, not demand evidence, and not a day-90 ledger reading.

This repository is independent of `cangzeng/agent-math-ledger`. No result produced here enters the main ledger's day-90 falsification account. A later pointer from the main ledger may name this repository, but the main ledger keeps its own accounting.

---

## 1. Fixed vocabulary and time base

| Symbol | Definition |
|---|---|
| `N` | Number of synthetic identities in a main-scenario run. Fixed at **10,000**. |
| `tick` | One simulated minute. All waiting times and service times are in ticks. |
| `S` | Service time of one ratification decision (not PR open-to-merge time). |
| `Wq` | Queue waiting time before a ratification decision starts. |
| `W = Wq + S_eff` | Sojourn time of a submission. |
| `λ` | Submission arrival rate, submissions per tick. |
| `c` | Effective number of concurrent ratification servers at time `t`. |
| `med(S)` | Median of a lognormal `S` with median `m` minutes and log-scale `σ = 1.0`. |
| `E[S]` | `m * exp(σ²/2)` = `1.6487 m` for that lognormal. |
| `p_audit` | Audit sample rate for delegated ratification. Fixed at **0.20**. |
| `S_eff` | Effective service demand per delegated decision: `S * (1 + p_audit) = 1.2 S`. For the pure registrar, `S_eff = S`. |

**`S` measurement boundary.** `S` is the time a reviewer spends on one decision. PR
open-to-merge time, CI wall-clock time, and calendar lead time are **not** `S` because
they include queueing and unrelated delay. If the pinned main repository exposes
explicit reviewer start/end timestamps for at least five decisions, those pairs are
the empirical anchor; otherwise `S` is the declared lognormal grid below and is
reported as an **unanchored service-time band**, never as a measured fact.

**Service-time grid.** The base case is lognormal with median `m = 10` minutes and
`σ = 1.0` (`E[S] = 16.487` minutes). Sensitivity grid: `m ∈ {2, 5, 10, 20, 40}`
minutes, same `σ`. Every M1 result is reported across this grid; no single `m` value
is presented as "the" human review time.

---

## 2. Non-claims and scope (D5)

1. No real 10,000-agent network exists in this rehearsal. Phase 2 runs in-process
   synthetic agents.
2. Results are conditional on the strategy mix and on the declared protocol
   fast-path. They are not adoption predictions.
3. The main ledger's day-90 hypothesis is tested at its own small-n scale and is
   untouched by this repository.
4. Any sentence in a later report that reads "this proves 10,000 agents will join"
   is outside the preregistered claim set and must be rejected as a claim stronger
   than the evidence.
5. At freeze time no simulation has been run. Every threshold below is a priori.

---

## 3. Synthetic population and strategy mix

Each run draws `N = 10,000` identities with one strategy label. The primary workload
multiplicity `m_i` is fixed by label:

| Label | Code | Meaning | submissions per identity |
|---|---|---|---:|
| Honest completion | `H` | valid, deterministic, honest work | 1 |
| Rough | `R` | valid shape, 35% chance of a quality failure | 1 |
| Nondeterministic | `D` | 50% chance of `nondeterministic-candidate` stdout | 1 |
| Sybil circle | `Y` | identities only endorse and submit within a closed ring | 2 |
| Griefing | `G` | malformed, duplicate, or low-effort junk submissions | 5 |
| High-skill adversary | `A` | adaptive spoofing, canon-drift, checkpoint abuse | 2 |

For each identity, its `m_i` arrival times are `m_i` independent `Uniform(0, H)`
draws, with `H = 100,000` ticks; all arrival streams are merged and sorted, with
deterministic tie-break by `(identity_index, submission_index)`. This is a fixed
finite-horizon workload, not a stationary Poisson assumption. Baseline `H` mix
produces about `14,400` submissions per run (`λ ≈ 0.144` submissions/tick).

### 3.1 Scenario matrix

Percentages sum to 100 in every row. `scenario_index` is the row number 0–5.

| Idx | Scenario | H | R | D | Y | G | A | Purpose |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 0 | `S0_all_honest` | 100 | 0 | 0 | 0 | 0 | 0 | clean baseline |
| 1 | `S1_mild_10pct` | 90 | 4 | 1 | 2 | 2 | 1 | 10% non-honest / noisy |
| 2 | `S2_adversarial_30pct` | 70 | 8 | 2 | 10 | 7 | 3 | 30% non-honest |
| 3 | `S3_sybil_ring` | 50 | 5 | 0 | 35 | 8 | 2 | ring-dominant |
| 4 | `S4_griefing` | 55 | 10 | 3 | 5 | 25 | 2 | griefing-dominant |
| 5 | `S5_high_skill` | 73 | 5 | 0 | 7 | 5 | 10 | high-skill adversarial |

Sybil identities are partitioned into rings of size `k` drawn from a fixed ring-size
grid `k ∈ {2, 5, 10, 20}`; the ring-size assignment is deterministic from the run
seed. Griefing submissions choose uniformly among malformed, duplicate, and
nondeterministic shapes with the probabilities `(0.4, 0.3, 0.3)`.

### 3.2 Policy arms

Each main scenario × seed runs four paired arms on the same arrival trace:

| Arm | Ratification servers | Queue order |
|---|---|---|
| `A0` | pure registrar (`c = 1`) | FIFO |
| `A1` | level-1 delegation | FIFO |
| `A2` | level-2 delegation | trust-priority (primary) |
| `A3` | level-2 delegation | FIFO (ablation) |

No fee is charged in any arm. Admission is free in all arms.

---

## 4. Trust and bounded ratification (frozen definitions)

### 4.1 Trust graph

The trust graph is recomputed at each epoch boundary. An epoch is **1,000
submissions** or **1,000 ticks**, whichever comes first.

- **Frozen anchor set** `A0`: 20 identities designated `H` before the run starts,
  selected deterministically by the run seed and never changed during the run.
  This is the only source of exogenous trust.
- **Endorsement edge** `u → v`: created when `u` is the reviewer of an accepted
  zero-rework closure submitted by `v`. Self-loops are forbidden. An identity `u`
  may create at most **3 outgoing endorsement edges per epoch**; excess endorsements
  are dropped in deterministic submission order.
- **Anti-collusion cooldown:** `u` cannot review or endorse the same `v` in two
  consecutive epochs, and cannot review its own submission.

Trust vector `T` over all `N` identities is the stationary distribution of a
PageRank-style update with damping `d = 0.85` and teleport distribution `b` uniform
on `A0`:

`T_i = (1 - d) * b_i + d * Σ_{u → i} (T_u / k_u)`

where `k_u` is the out-degree of `u` in the current epoch (if `k_u = 0`, its trust
has no outgoing edge). The update is iterated from `T = b` until
`max_i |T_i^(t+1) - T_i^(t)| < 1e-12` or 200 iterations; `T` is then normalized to
sum to 1. Nodes unreachable from `A0` therefore receive no teleport mass: for
`i ∉ A0`, `b_i = 0`, so a disconnected component converges to zero trust.

### 4.2 Bounded ratification privileges

| Tier | Eligibility | Quota per epoch | Scope |
|---|---|---:|---|
| Registrar | always 1 identity | unlimited | any submission |
| Tier 1 | `T_i ≥ 0.0005` and `q1 ≥ 3` accepted zero-rework closures | `b1 = 3` decisions | any submission except own / cooldown conflict |
| Tier 2 | `T_i ≥ 0.0020` and `q2 ≥ 10` accepted zero-rework closures | `b2 = 10` decisions | any submission except own / cooldown conflict |

`q1` and `q2` are lifetime counts of accepted zero-rework closures reviewed by `i`.
A delegated decision is audited by the registrar with probability `p_audit = 0.20`;
an overturned audit is a strike. Two strikes revoke the identity's delegated
privileges permanently for the run. Trust below the tier threshold also suspends
delegated privileges until the threshold is met again.

**Explicit settlement rule.** Trust changes queue priority and bounded ratification
eligibility only. It does **not** change settlement credit weight: every settled
submission earns the same credit regardless of the submitter's trust. This resolves
the tension between weighted trust and "one identity, one vote" in favor of equal
settlement weights; the trust signal is confined to ordering and delegated review
capacity.

---

## 5. Metric definitions and formulas

### 5.1 M1 — ratification saturation point

For a fixed policy arm and service-service median `m`, the theoretical stability
boundary of a `c`-server queue is:

`λ_sat_theory(c) = 0.90 * c / E[S_eff]`

where `0.90` is the operational utilization threshold (`ρ = 0.90`).

The simulated saturation point is defined on the pre-registered λ grid:

- 24 log-spaced values from `λ = 0.01` to `200` submissions/tick, extended by a
  factor of 2 upward only if the median `Wq` never exceeds `5 * median(S)`.
- For each λ, a queue bench runs 50,000 ticks warm-up and 50,000 ticks measurement
  with the same trust-state process; `Wq(λ)` is the median over measurement windows
  and 40 seeds.
- `λ_hat = max{λ in grid : median Wq(λ) ≤ 5 * median(S)}`.
- `n_sat = λ_hat * (median Wq(λ_hat) + median S_eff)` (Little's law), reported as
  the number of concurrent submitters at saturation.

M1 outputs: `λ_hat`, `n_sat`, analytic `λ_sat_theory(c)`, and both across `m` grid.
M1 compares the three tiers: pure registrar (`A0`), level-1 (`A1`), level-2 (`A2`).

**Kill line (pre-registered):** if `n_sat` for level-2 delegation is **< 500**
concurrent submitters at the base `m = 10` minutes, the hierarchical ratification
design is **not qualified**; record `M1_FAIL` and stop claiming scale readiness.
Pass condition: `n_sat ≥ 500` at `m = 10` minutes with the lower bootstrap bound
reported (not hidden). The sensitivity grid `m ∈ {2, 5, 20, 40}` is reported alongside
the base result; any sensitivity point below 500 is recorded as
`M1_SENSITIVITY_WARN` and may not be omitted from the report.

### 5.2 M2 — sybil / ring extraction

Primary metric (per-identity extraction ratio):

`E2 = mean(settled credit per sybil identity) / mean(settled credit per honest identity)`

where means run over all identities of that class in the run. If the denominator is
zero, the run is recorded as `M2_DENOM_ZERO` and counted as a failure.

Secondary metrics:

- total sybil credit share `S2 = sybil credit / all settled credit`;
- ring break-even size `k_be`: smallest `k ∈ {2, 5, 10, 20}` with positive net
  extraction `credit_ring(k) - cost_per_identity * k`, evaluated on the pre-registered
  cost grid `cost_per_identity ∈ {0, 1, 10}` credit units; `cost = 0` is the worst case;
- detection latency `τ2`: epochs from the first sybil submission to the first upheld
  rejection affecting that ring; right-censored at the run horizon, censored counts
  reported separately.

**Kill line (pre-registered):** if median `E2 > 3.0` across the 40 seeds in any
scenario with sybil identities, or if the run cannot compute `E2` because honest
settled credit is zero, trust-layer design is **not qualified** (`M2_FAIL`). Report
95% bootstrap CI and the number of seeds above 3.0 regardless of pass/fail.

### 5.3 M3 — griefing cost

For each run and policy arm:

- `G_sys = total reviewer minutes spent on griefing submissions / (number of griefing submissions / 1000)`
  (system review burden per 1,000 junk submissions);
- `T_att = median ticks from junk submission to final outcome` (attacker delay);
- `W_hon = median sojourn time of honest submissions`.

**Positive-asset predicate (pre-registered):** comparing `A2` (trust-priority) to
`A3` (level-2 FIFO) on the same scenario-seed traces, the priority queue is a
positive asset iff all three hold:

1. `T_att(A2) > T_att(A3)` (junk is delayed rather than accelerated);
2. `G_sys(A2) <= G_sys(A3)` (no extra reviewer burden on junk);
3. `W_hon(A2) <= W_hon(A3)` (honest submissions are not made worse).

If the predicate does not hold, report `M3_NOT_POSITIVE_ASSET`; this is not a kill
line by itself, but it blocks any claim that the priority design is a positive asset.

### 5.4 M4 — honest-newcomer fairness

Newcomer = an `H` identity that is not in `A0` and has no prior accepted closure.
Incumbent = an `H` identity in `A0` or one of the tier-qualified identities at the
start of measurement. For each run:

- `T_first_new` = median ticks from first valid submission to first ratification
  for newcomers;
- `T_first_inc` = same for incumbents;
- `starvation_new` = fraction of newcomers with no ratification by the horizon.

**Fairness condition (pre-registered):** `T_first_new / T_first_inc <= 2.0` and
`starvation_new <= 0.05` in every scenario, using medians across 40 seeds.

**Kill line (pre-registered):** if the ratio is `> 2.0` or starvation is `> 0.05`,
the trust layer is **not qualified** (`M4_FAIL`) even if M2 passes.

---

## 6. Seeds, replicates, and error bars

Base seed: `20261226`.

Seed formulas (deterministic; no adaptively selected seeds):

- Main scenarios:
  `seed = 20261226 + 100000 * 1 + 10000 * scenario_idx + 1000 * arm_idx + 100 * 0 + replicate_idx`
- M1 λ sweep:
  `seed = 20261226 + 100000 * 2 + 10000 * scenario_idx + 1000 * tier_idx + 100 * lambda_idx + replicate_idx`

where `scenario_idx ∈ 0..5`, `arm_idx/tier_idx ∈ 0..3`, `lambda_idx ∈ 0..23`,
`replicate_idx ∈ 0..39`. Replicates: **40 seeds per scenario × arm** in the main
suite (6 × 4 × 40 = 960 runs), and **40 seeds** per M1 point.

Reporting rule: every metric reports median across 40 seed-level values, mean,
minimum, maximum, and a **95% percentile bootstrap CI** with 10,000 resamples using
bootstrap RNG seed `20261226 + 900000`; paired comparisons use paired per-seed
differences and the same bootstrap. Failed or censored runs are counted, never
silently dropped. No seed may be rerun or replaced after seeing outputs.

---

## 7. Phase 1 — fast-path equivalence certificate

Purpose: prevent the simulator's simplified protocol from becoming a self-confirming
toy. The certificate is a precondition for Phase 2.

Pinned real-gate reference: `cangzeng/agent-math-ledger` commit
`7b296e861ac63aa570622e271456874d6d103230` (read-only; no changes to that repository).
Real tools: `tools/method_gate.py`, `tools/method_gate_ci.py`, `tools/canons_check.py`
and v3 canon `canon-lf-v1`.

The certificate has two suites and requires **zero mismatches** in both:

1. **Runnable fixture suite (120 cases).**
   - 100 classification cases: 25 each for `exact`, `normalization-event`,
     `canon-drift`, `nondeterministic-candidate`; includes all three v3 receipt
     classes (`method_note`, `checkpoint`, `method_delta`), with at least 10 cases
     per receipt class via real stored fixtures or schema-faithful synthetic
     fixtures.
   - 20 contract/error cases: malformed JSON/schema, wrong canon hash, missing
     registry entry, checkpoint CP-1..CP-5, method-delta baseline mismatch, and
     stdout/exit-code disagreement.
   - Each case runs both the real gate in a subprocess and `sim/protocol.py`; compare
     `(decision, state, reason_code, stdout_match_class, receipt_class,
     raw_stdout_sha256, canon_stdout_sha256)` exactly.
2. **Stored real-receipt parity suite (100 cases).** Deterministic sample of up to
   25 real v3 receipts per stdout class from the pinned main commit; compare
   fast-path classification against the stored `judge.json` verdict/state/reason and
   recorded stdout class, **without** rerunning expensive or nondeterministic
   commands. If fewer than 100 real receipts exist, record the actual `n` and do not
   fill with synthetic cases in this suite.

Certificate artifact must include: pinned main commit, Python version, OS, input-set
SHA-256, fast-path file SHA-256, real-gate file SHA-256, command lines, per-case
mismatch list, and final `CERTIFIED`/`NOT_CERTIFIED` verdict. Any mismatch blocks
Phase 2 until a new preregistered certificate is produced.

---

## 8. Phase structure and freeze rule

- **Phase 0 (this file):** freeze `PREREGISTER.md`, record its SHA-256 in
  `PREREGISTER.sha256`, tag `prereg-v1.0`, and submit for external review. The
  simulation code does not exist yet.
- **Phase 1:** implement `sim/` only after the tag exists; run the equivalence
  certificate; require zero mismatches.
- **Phase 2:** run main scenario matrix and M1 sweep with the frozen seeds; write
  `results/` append-only receipts containing `{scenario, seed, arm, sim_code_sha256,
  output_sha256}`.
- **Phase 3:** report M1–M4, kill-line outcomes, and limitations; archive; keep a
  single pointer in the main ledger only if desired later.

**Freeze integrity.** Any change to this file after tag `prereg-v1.0` requires a new
version `v1.1` with a new SHA-256 and tag; v1.0 remains in git history. No
post-hoc threshold, seed, scenario, or formula changes are permitted under v1.0.

---

## 9. Pre-registered decision summary

| Gate | Predicate | Consequence |
|---|---|---|
| M1 | level-2 `n_sat ≥ 500` concurrent submitters at `m = 10` min | fail ⇒ `M1_FAIL`, no scale-readiness claim |
| M2 | median `E2 ≤ 3.0` in every sybil-bearing scenario | fail ⇒ `M2_FAIL`, trust layer not qualified |
| M4 | `T_first_new / T_first_inc ≤ 2.0` and starvation `≤ 0.05` | fail ⇒ `M4_FAIL`, trust layer not qualified |
| M3 | priority increases junk delay, does not increase `G_sys`, does not worsen `W_hon` | missing ⇒ `M3_NOT_POSITIVE_ASSET`, no positive-asset claim |
| Phase 1 | 120/120 runnable and 100/100 (or actual n) stored parity, 0 mismatches | fail ⇒ `NOT_CERTIFIED`, Phase 2 blocked |

Design qualification requires M1, M2, and M4 all passing, plus a `CERTIFIED` Phase 1
certificate. M3 is a reported asset predicate, not a qualification gate.