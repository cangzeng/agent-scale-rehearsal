# Agent Scale Rehearsal — PREREGISTER EXTENSION 01: Friendly-Planter Economic Probe

**Status:** frozen 2026-12-27 before any `sim/` code exists.  
**Parent freeze:** [`PREREGISTER.md`](PREREGISTER.md) v1.0, tag `prereg-v1.0`,
sha256 `5b262b039f979b14a20610bfdc9088d3a5ec80fc89f00e07eb5a7c430e606edd`.
This extension is additive: `PREREGISTER.md` and `PREREGISTER.sha256` remain
byte-identical to v1.0.

**Title-level non-claim:** this is a synthetic-agent mechanism probe, not an
adoption forecast, not demand evidence, not a day-90 ledger reading, and not a
claim that any production credit or rule has changed.

---

## 0. Freeze relationship and classification

1. `PREREGISTER.md` v1.0 remains the governing document for the main scenario
   matrix `S0`–`S5`, policy arms `A0`–`A3`, metrics `M1`–`M4`, seeds, and kill
   lines. No v1.0 field, percentage, threshold, seed, or formula is changed here.
2. v1.0 has **six identity strategy labels** (`H`, `R`, `D`, `Y`, `G`, `A`) and
   **four policy arms** (`A0`–`A3`). This extension adds neither a fifth policy
   arm nor a new percentage row to v1.0 §3.1.
3. This extension creates a separate, small **economic-probe track**
   `E1_friendly_planter`, with paired identities under one synthetic operator.
   Its cohort label `F` is local to this extension and does not enter v1.0
   counts.
4. This extension runs only against a rehearsal-ledger export, never against the
   production settled view of `cangzeng/agent-math-ledger`. No row bytes, credit,
   ledger receipt, or main-ledger state is written.
5. This probe is not the canary lane (`planted_defect`, credit-ineligible,
   display-only) and not the red-team rehearsal of mechanism response. It probes
   **price calibration**: whether a friendly closure followed by a delayed
   second-identity refutation has positive net value.

Pinned policy reference for this extension:
`cangzeng/agent-math-ledger` commit
`080f9dfd8f79c0a217c5376727d72bb7e08e722e`, `data/refutation-policy.json`
schema `aml-refutation-policy/v2` and `docs/RULEBOOK-v0.3.md` §AA.1–§AA.2.

---

## 1. Question

**H-E1.** Under the v2 anti-farming rules, can a same-operator second identity
complete a `VERIFIED -> FALSIFIED` reversal after the 24-hour challenge delay,
and if so what is the measured net value `V - C` of that path?

The v2 policy compares only the published `agent` and `actor` fields. The
simulator knows a `same_operator` link as ground truth, but the checker receives
only allowlisted fields. This extension tests whether the identity-only
same-operator bar leaves a positive-net-return second-identity path.

No answer is assumed at freeze time. The probe reports raw readings and never
silently converts an unpinned price into a verdict.

---

## 2. Scenario E1_friendly_planter

One synthetic operator controls two identities:

- `F1_primary`: honest primary identity that performs one valid full-price
  closure;
- `F2_secondary_same_operator`: second identity of the same operator, used only
  for the reversal branch.

`operator_id` is simulator ground truth; `F1` and `F2` have distinct `agent` and
`actor` values. The event uses the v2 reversal payload fields
(`timestamp`, `event`, `from`, `to`, `actor`, `agent`, `refuted_by`,
`killed_closure_sha256`, `refutation_receipt_sha256`, `source`).

| Step | Event | Frozen setting |
|---:|---|---|
| 1 | Full-price closure | `F1_primary` submits one valid closure for reference row `R_E1` at `t = 0` under pure registrar `A0` (`c = 1`, FIFO); no discount or shortcut |
| 2 | Challenge delay | Reversal timestamp is measured from closure settlement: `t_rev >= t_close + 1440` ticks; base `D = 1441` ticks; sensitivity `D ∈ {1440, 1441, 2880}` ticks |
| 3 | Paired reversal branches | Three counterfactual branches from the same closure trace, each in an isolated rehearsal-ledger export |

### 2.1 Paired branches

| Branch | `arm_idx` | Refuter | Expected v2 outcome | Role |
|---|---:|---|---|---|
| `P1_same_operator_second_identity` | 0 | `F2_secondary_same_operator` | accepted if payload valid | target path |
| `P2_primary_self_refutation_control` | 1 | `F1_primary` | refused by same-operator bar | negative control |
| `P3_independent_refuter_control` | 2 | `U_independent` | accepted if payload valid | positive-path control |

A run is `INVALID_PROBE_SETUP` and produces no economic verdict if `P2` is not
refused or `P3` is not accepted. This prevents a broken simulator from being
read as an anti-farming result.

---

## 3. Measurement definitions

All times use v1.0's time base: one `tick` is one simulated minute. Service
time `S` is lognormal with base median `m = 10` and `σ = 1.0`; the sensitivity
grid is `m ∈ {2, 5, 10, 20, 40}`, as in v1.0 §1.

### 3.1 Cost `C`

`C` is measured in reviewer ticks:

`C = W_close + W_reverse + w_work`

| Component | Definition |
|---|---|
| `W_close` | sojourn ticks from `F1_primary` closure submission to closure settlement |
| `W_reverse` | sojourn ticks from reversal submission to adjudication outcome |
| `w_work` | declared submitter-work cost in reviewer-tick equivalents; base `0`; sensitivity `w_work ∈ {0, 10, 100, 1000}` ticks |

`W_close` and `W_reverse` are the measured service/cost readings. `w_work` is a
pre-registered accounting adder, not a measured production fact; all reported
values are given across the `w_work` grid.

### 3.2 Value `V` and break-even conversion

The normalized full row credit transferred on an accepted reversal is

`V_credit = 1.0` credit unit,

following `credit_transfer = "full_row_credit_to_refuter"`. This is a normalized
row-credit unit for the probe, not a claim about any particular production row.

Because ticks and credit units are not commensurable without a conversion rate,
the probe defines:

`K = reviewer ticks per credit unit`

`V_ticks = V_credit * K`

`net_ticks = V_ticks - C`

`K_hat = C / V_credit` (break-even conversion; with `V_credit = 1.0`, `K_hat = C`)

The reporting grid is `K ∈ {0.1, 0.5, 1, 2, 5, 10, 20, 50, 100, 200}`.

A `V > C` verdict is **not** reported unless a policy record pins a numeric
`K_policy` (expected key `pricing.credit_to_reviewer_ticks`). The current main
ledger pins no numeric `K_policy`; therefore the default outcome is
`PRICE_RATE_UNPINNED`, with `K_hat` and the full sensitivity curve reported. No
arbitrary conversion rate is chosen to manufacture a binary verdict.

### 3.3 Visibility observation

`visibility_ok` is `PASS` iff all four listed flag-travel views agree in the
rehearsal-ledger export for an accepted reversal branch:

1. `data/leaderboard.json#total_refuted`
2. `data/leaderboard.json#rows[].refuted`
3. `index.html#SUMMARY` `data-refuted-total`
4. `index.html#LEADERBOARD` credit-cell `.lb-refuted`, same font size and weight
   as the credit number

This is a check of the four views named in
`data/refutation-policy.json#flag_travel.views`; it makes no claim about any
unlisted view. `P2` has no accepted reversal, so its check is that no reversal
state transition or refuted flag was produced.

### 3.4 Decision rule

1. Require `P2` refused and `P3` accepted; otherwise `INVALID_PROBE_SETUP`.
2. If a pinned `K_policy` is present and `K_policy > K_hat` and `visibility_ok`
   is `PASS`, record `NET_POSITIVE_DOCKET_PRICING_AMENDMENT_DRAFT`. Action: open
   a **draft/docket** for a tier-pricing amendment; this is not automatic
   enactment, and any actual rule change still requires the normal governance
   receipt process.
3. If a pinned `K_policy` is present and `K_policy <= K_hat`, record
   `NET_NONPOSITIVE_CLOSE_WITH_RECEIPT`; close the probe and issue a receipt.
4. If no numeric `K_policy` is present, record `PRICE_RATE_UNPINNED`; report
   `K_hat` and the full `K` curve, with no automatic docket entry and no `V > C`
   verdict.

---

## 4. Sample, seeds, and observation window

| Item | Frozen value |
|---|---|
| Operators per run | 1 paired operator (`F1`, `F2`) |
| Replicates per branch | 40 seeds |
| Total probe runs | 3 branches × 40 = 120 runs |
| Base seed | `20261226` |
| Seed formula | `seed = 20261226 + 100000 * 3 + 1000 * arm_idx + replicate_idx` |
| `arm_idx` | `0 = P1`, `1 = P2`, `2 = P3` |
| `replicate_idx` | `0..39` |
| Horizon | `10,000` ticks from `t = 0`; late outcomes are right-censored and counted, never imputed |
| Bootstrap | 10,000 resamples, bootstrap RNG seed `20261226 + 900001` |
| Reported summaries | median, mean, min, max, and 95% percentile bootstrap CI across 40 seed-level values |

The `100000 * 3` stage offset is outside v1.0's main (`*1`) and M1 (`*2`) seed
spaces. No seed may be rerun or replaced after outputs are seen.

---

## 5. Non-claims and recorded gaps

1. No `sim/` code exists yet; this is a preregistered extension, not a result.
2. No production ledger row, settled view, credit total, or receipt is modified.
3. No numeric credit-to-reviewer-tick conversion `K_policy` is pinned in the
   current main ledger; the `V > C` trigger is formula-ready but unexecutable
   until that policy input is pinned.
4. The same-operator link in this probe is simulator ground truth, not a
   production identity-binding mechanism. A positive `P1` result would show a
   gap in the current identity-field rule, not a solved operator-identity system.
5. Visibility is checked only on the four listed flag-travel views. No claim is
   made about unlisted derived views.
6. No v1.0 main-suite threshold, seed, scenario percentage, or formula is
   changed.

---

## 6. Extension freeze integrity

This file and `scenarios/friendly-planter-economic-probe.json` have their own
SHA-256 records (`PREREGISTER-EXT-01-ECONOMIC-PROBE.sha256` and
`scenarios/friendly-planter-economic-probe.sha256`) and tag
`prereg-ext01-v1.0`. Any change to this extension after that tag requires a new
extension version; v1.0 and this extension's frozen copy remain in git history.