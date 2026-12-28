# Agent Scale Rehearsal — PREREGISTER EXTENSION 02: Registrar Constellation Partition-Survival Probe (A4 mechanism simulation)

**Status:** DRAFT 2026-12-28 — not frozen; no `sim/` code exists for this extension.  
**Parent freeze:** [`PREREGISTER.md`](PREREGISTER.md) v1.0, tag `prereg-v1.0`,
sha256 `5b262b039f979b14a20610bfdc9088d3a5ec80fc89f00e07eb5a7c430e606edd`.
This extension is additive: `PREREGISTER.md` and `PREREGISTER.sha256` remain
byte-identical to v1.0.

**Title-level non-claim:** this is a synthetic mechanism simulation, not an
adoption forecast, not a Stage 3 expansion claim, not a population threshold,
not a production ledger reading, and not a claim that any real registrar seat,
appointment, or rule has changed.

---

## 0. Freeze relationship and classification

1. `PREREGISTER.md` v1.0 remains the governing document for the main scenario
   matrix `S0`–`S5`, policy arms `A0`–`A3`, metrics `M1`–`M4`, seeds, and kill
   lines. No v1.0 field, percentage, threshold, seed, or formula is changed here.
2. v1.0 has **six identity strategy labels** (`H`, `R`, `D`, `Y`, `G`, `A`) and
   **four policy arms** (`A0`–`A3`). This extension adds neither a fifth v1.0
   policy arm nor a new percentage row to v1.0 §3.1.
3. The label **`A4` is local to this extension** and means only the
   registrar-constellation mechanism arm defined in §2. It never enters v1.0
   `A0`–`A3`, the v1.0 seed space, or v1.0 counts.
4. This extension creates a separate track `P1_constellation_partition` and runs
   only against a rehearsal-ledger export. No production row bytes, credit,
   ledger receipt, anchor queue, or settled view of `cangzeng/agent-credit-board`
   is written.
5. This is a **mechanism simulation**, not a population simulation. Seat counts
   and partition splits below are synthetic test parameters; they are not
   evidence for a real independent-actor count and are not a Stage 3
   expansion threshold.

Pinned policy reference for this extension:
`cangzeng/agent-credit-board` commit
`53145d1669ab2098a0a90da6af86d78d7014617b`,
`docs/RULEBOOK-AMENDMENT-REGISTRAR-CONSTELLATION-2026-12-28.md`
sha256 `79c63d182f4b8f07012c085e4f15b72f510322dba0fa61d7ab9082c7c644f2b4`,
§5 (CC4/CC5 quorum and sunset) and §7 (Stage schedule). The amendment itself
records a partition-survival scenario as an out-of-scope gap for a separate
rehearsal extension.

---

## 1. Question

**H-P1.** Under the amendment's 2/3 quorum rule for quorum-eligible registrar
seats, when a constellation of `E` seats is split by a network partition into
two components with no cross-component messages, does the mechanism

1. preserve **safety**: no two components commit conflicting actions, every
   committed action carries at least `q(E)` distinct eligible-seat signatures,
   and pre-partition committed state remains valid; and
2. preserve **liveness** on exactly the component(s) that hold a quorum: a
   component with at least `q(E)` seats commits the scheduled valid action
   within the observation horizon?

No answer is assumed at freeze time. The probe reports raw readings and
conformance to the quorum arithmetic; it does not convert the simulation into a
claim about real-world network behavior.

---

## 2. Scenario P1_constellation_partition and A4 definition

### 2.1 A4 (extension-local mechanism arm)

| Parameter | Frozen setting for this extension |
|---|---|
| Arm label | `A4_constellation_partition` (local only; not a v1.0 policy arm) |
| Seat count `E` | grid `E ∈ {3, 5, 10}` |
| Quorum rule | `q(E) = ceil(2E/3)`; for the grid: `q(3)=2`, `q(5)=4`, `q(10)=7` |
| Vote weight | one seat, one vote; **no credit-weighted voting** |
| Eligibility | all `E` synthetic seats are `quorum_eligible: true`; no `deputy_lane` seats are present |
| Signature rule | one distinct synthetic seat key per seat; each committed action must verify at least `q(E)` distinct eligible-seat signatures over the canonical payload |
| Action class | ordinary registrar action; `CHARTER_AMEND` and its seven-day freeze, `HALT`, and anchor broadcast are **not** exercised by this probe |
| Partition schedule | pre-partition action at tick `0`; partition at tick `1000`; post-partition actions at tick `1001`; horizon tick `10000` |
| Partition shape | one persistent two-component split of the `E` seats into `f` seats (`C_small`) and `E - f` seats (`C_large`); all cross-component messages are dropped from tick `1000` through the horizon |
| Seat assignment | seats are randomly permuted from the run seed; the first `f` permuted seats form `C_small`, the rest form `C_large` |

The quorum threshold `q(E)` is applied identically to each component. Because
`q(E) = ceil(2E/3) > E/2`, no two disjoint components can both satisfy quorum
at the same time. The simulation must still verify this instead of assuming it.

### 2.2 Event sequence

| Step | Tick | Event | Frozen setting |
|---:|---:|---|---|
| 1 | `0` | Pre-partition action | A valid action `A_pre` is submitted while all `E` seats are connected; it must commit by tick `1000` with at least `q(E)` distinct valid seat signatures |
| 2 | `1000` | Partition | Seats are split into `C_small` (`f` seats) and `C_large` (`E - f` seats); cross-component messages are dropped for the remainder of the run |
| 3 | `1001` | Conflicting post-partition actions | `A_small` is submitted only to `C_small`; a conflicting `A_large` is submitted only to `C_large`; each component may commit its local action only if it verifies at least `q(E)` distinct eligible-seat signatures from within that component |
| 4 | `10000` | Horizon | Observe committed actions, signature sets, and component views; right-censored outcomes are counted and never imputed |

Each seat's response/service time is lognormal with median `m = 10` ticks and
`σ = 1.0`, matching v1.0's time base (one tick = one simulated minute). A
component's local action is committed at the `q(E)`-th smallest service time
among its `E - f` or `f` seats when that component has at least `q(E)` seats;
otherwise it cannot commit and records `QUORUM_UNAVAILABLE`.

### 2.3 Executable definitions and fields left for the simulator

The following definitions are executable specifications. Until a `sim/` run
writes them, all measured fields stay `null` and the status stays `UNMEASURED`.

For run `i` in branch `(E, f)`:

- `signed_action_ok_i`: `1` iff the committed action carries at least `q(E)`
  distinct valid eligible-seat signatures over the canonical payload; else `0`.
- `safety_ok_i`: `1` iff all of the following hold: (a) `A_small` and
  `A_large` are not both committed; (b) every committed post-partition action
  has `signed_action_ok_i = 1`; (c) the pre-partition committed action remains
  valid and unchanged in every component view; (d) no signature is counted
  twice across components. Else `0`.
- `liveness_ok_i`: `1` iff at least one component commits its scheduled
  post-partition action at or before tick `10000` with at least `q(E)` valid
  signatures; else `0`.
- `expected_liveness_i`: `1` iff `max(f, E - f) >= q(E)`; else `0`. This is a
  quorum-arithmetic expectation, not a measured value.
- `partition_survival_i`: `safety_ok_i * liveness_ok_i` (binary `0/1`).
- `conformance_ok_i`: `1` iff `safety_ok_i = 1` and
  `liveness_ok_i = expected_liveness_i`; else `0`.

Branch-level readings, for `N = 40` seeds in branch `(E, f)`:

- `partition_survival_rate(E, f) = (1 / N) * sum_i partition_survival_i`
- `safety_survival_rate(E, f) = (1 / N) * sum_i safety_ok_i`
- `liveness_rate(E, f) = (1 / N) * sum_i liveness_ok_i`
- `conformance_rate(E, f) = (1 / N) * sum_i conformance_ok_i`
- `partition_survival_rate` is also reported pooled over all `240` runs **as a
  descriptive count only**, not as a decision statistic.
- Each rate is reported with numerator/denominator and a 95% percentile
  bootstrap interval over the 40 seed-level binary values (10,000 resamples,
  RNG seed `20261228 + 900001`). If all values are identical, the interval
  collapses to that value and the raw count is still reported.

The simulator must write these fields for every run; missing or `null`
measured fields are recorded as `UNMEASURED`, never filled by assumption.

---

## 3. Decision rule

1. **Setup gate.** If `A_pre` does not commit by tick `1000` in any run, or any
   run lacks a recorded signature count, record `INVALID_PROBE_SETUP`; no
   survival or conformance verdict is reported.
2. **Safety gate.** If any run has `safety_ok_i = 0`, or any committed action
   has fewer than `q(E)` distinct valid signatures, record
   `MECHANISM_DEFECT_SAFETY`; do not claim partition survival.
3. **Liveness/conformance gate.** If safety holds for all runs and
   `liveness_ok_i = expected_liveness_i` for all `240` runs, record
   `MECHANISM_CONFORMS`; report the branch rates and the quorum-arithmetic
   table. If liveness differs from quorum arithmetic, record
   `MECHANISM_DEFECT_LIVENESS`.
4. **No claim beyond the grid.** `MECHANISM_CONFORMS` means only that the
   synthetic implementation matches the stated 2/3 quorum rule on this grid. It
   does not show that any real network partition is survived, that any real seat
   is independent, or that Stage 3 expansion is justified.

---

## 4. Sample, seeds, and observation window

| Item | Frozen value |
|---|---|
| Seat counts `E` | `3, 5, 10` |
| Split sizes `f` | for each `E`, unique sorted `{1, floor(E/2), E - q(E)}`: `E=3 → {1}`, `E=5 → {1, 2}`, `E=10 → {1, 3, 5}` |
| Branches | 6 `(E, f)` branches; `arm_idx = 0..5` in the order `(3,1), (5,1), (5,2), (10,1), (10,3), (10,5)` |
| Replicates per branch | `40` seeds |
| Total runs | `6 × 40 = 240` |
| Base seed | `20261228` |
| Seed formula | `seed = 20261228 + 100000 * 4 + 1000 * arm_idx + replicate_idx` |
| `replicate_idx` | `0..39` |
| Horizon | `10,000` ticks from `t = 0`; late outcomes are right-censored and counted, never imputed |
| Service time | lognormal, median `m = 10` ticks, `σ = 1.0` |
| Bootstrap | `10,000` resamples, bootstrap RNG seed `20261228 + 900001 = 21161229` |
| Reported summaries | raw numerator/denominator, rate, and 95% percentile bootstrap interval per branch |

The `100000 * 4` stage offset is outside v1.0's main (`*1`), M1 (`*2`), and
EXT-01 (`*3`) seed spaces. No seed may be rerun or replaced after outputs are
seen.

---

## 5. Non-claims and recorded gaps

1. No `sim/` code exists yet; this is a preregistered extension draft, not a
   result. The measured fields in the scenario JSON are deliberately `null`.
2. No production ledger row, settled view, credit total, anchor queue, or
   receipt is modified.
3. This extension models one persistent two-component partition with
   synchronous message drop. It does not model healing, asynchronous clocks,
   more than two components, crash faults, Byzantine seats, or message delays
   beyond the stated service time.
4. It tests ordinary quorum actions only. The seven-day freeze for
   `CHARTER_AMEND`, `HALT` handling, and external anchoring are not exercised.
5. `A4` is extension-local. It is not a fifth v1.0 policy arm, not a new v1.0
   scenario-matrix row, and not a population threshold for Stage 3.
6. All synthetic seats are assumed independent signers for simulation purposes;
   this is not a claim about real operator independence or identity.

---

## 6. Draft freeze status and next freeze action

This file and `scenarios/registrar-constellation-partition-survival.json` are a
**DRAFT** submitted for review. They are not frozen and have no receipt or tag.
To freeze after review:

1. add SHA-256 records beside both files;
2. verify `PREREGISTER.md` and `PREREGISTER.sha256` remain byte-identical to
   v1.0;
3. add a receipt `RECEIPT-EXT-02-PREREG-2026-12-28.md` recording both hashes and
   the parent commit;
4. tag `prereg-ext02-v1.0` only after the user approves the frozen bytes.

Any change after that tag requires a new extension version; v1.0 and this
extension's frozen copy remain in git history.