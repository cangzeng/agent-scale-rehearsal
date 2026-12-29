#!/usr/bin/env python3
"""Commit-3 dry-run harness: frozen scenario -> population -> behavior plan.

This module deliberately does not install or imitate the real gate adapter yet
(commit 4 owns gate_adapter.py and equivalence.py).  It exercises the complete
deterministic pre-gate chain, writes JSONL raw seed records, and exposes raw
cost vectors for stats.py.  Outputs are marked dry-run and never claim an
economic verdict or an equivalence certificate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

from . import behaviors as beh
from . import population as pop
from . import stats

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = "aml-rehearsal-readings-commit3/v1"
SEED_RUN_SCHEMA = "aml-rehearsal-seed-run/v1"
STAGE_OFFSET = 3  # frozen seed_formula: base + 100000 * 3
REPLICATES_DEFAULT = 40


def canonical_json_bytes(obj):
    return (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def _unit(seed, *parts):
    h = hashlib.sha256()
    h.update(str(seed).encode("utf-8"))
    for part in parts:
        h.update(b"\x00")
        h.update(str(part).encode("utf-8"))
    return (int(h.hexdigest()[:16], 16) + 0.5) / float(1 << 64)


def service_ticks(seed, *parts, median_m, sigma):
    """Deterministic integer lognormal draw from frozen parameters."""
    from statistics import NormalDist

    u = _unit(seed, *parts)
    z = NormalDist().inv_cdf(u)
    value = float(median_m) * math.exp(float(sigma) * z)
    return max(1, int(math.floor(value + 0.5)))


def probe_seed(base_seed, arm_idx, replicate_idx):
    return int(base_seed) + 100000 * STAGE_OFFSET + 1000 * int(arm_idx) + int(replicate_idx)


def run_seed(seed, branch, replicate_idx=0, *, delay_ticks=None,
             scenario=None, verify_frozen=True, out_dir=None):
    """Run the pre-gate chain for one seed/branch/replicate."""
    if verify_frozen:
        beh.verify_frozen_files(ROOT)
    if scenario is None:
        scenario = beh.load_frozen_scenario(ROOT / beh.SCENARIO_REL)
    behavior = beh.PlanterBehavior("F1_primary", scenario, seed=int(seed))
    plan = behavior.plan(branch=branch, replicate_idx=int(replicate_idx),
                         delay_ticks=delay_ticks)
    population = pop.generate_extension_e1(int(seed))
    errors = pop.validate_population(population)
    if errors:
        raise ValueError("population invalid: %s" % "; ".join(errors))
    service = scenario["sample"]["service_time"]
    median_m = service["base_median_m"]
    sigma = service["sigma"]
    w_close = service_ticks(seed, "E1-service", "W_close", branch, replicate_idx,
                            median_m=median_m, sigma=sigma)
    w_reverse = service_ticks(seed, "E1-service", "W_reverse", branch, replicate_idx,
                              median_m=median_m, sigma=sigma)
    record = {
        "schema": SEED_RUN_SCHEMA,
        "phase": "commit3-dry-run",
        "gate_adapter": "NOT_YET_INSTALLED",
        "economic_verdict": "NOT_ISSUED",
        "seed": int(seed),
        "branch": branch,
        "arm_idx": int(plan["arm_idx"]),
        "replicate_idx": int(replicate_idx),
        "population_sha256": population.sha256(),
        "plan": plan,
        "service_ticks": {"W_close": int(w_close), "W_reverse": int(w_reverse),
                          "w_work": 0},
        "raw_cost_ticks": float(w_close + w_reverse),
        "event_stream": [
            {"tick": int(plan["actions"][0]["tick"]), "kind": "closure_submit",
             "actor": plan["actions"][0]["actor"]},
            {"tick": int(plan["actions"][1]["reversal_tick"]), "kind": "reversal_submit",
             "branch": branch, "delay_ticks": int(plan["actions"][1]["delay_ticks"])},
        ],
    }
    if out_dir is not None:
        target = Path(out_dir)
        target.mkdir(parents=True, exist_ok=True)
        (target / ("seed_%s.jsonl" % int(seed))).write_bytes(canonical_json_bytes(record))
    return record


def run_matrix(out_dir=None, *, base_seed=None, replicates=None, verify_frozen=True):
    """Orchestrate all frozen E1 branches x replicates in dry-run mode."""
    if verify_frozen:
        beh.verify_frozen_files(ROOT)
    scenario = beh.load_frozen_scenario(ROOT / beh.SCENARIO_REL)
    sample = scenario["sample"]
    base_seed = int(sample["base_seed"] if base_seed is None else base_seed)
    replicates = int(sample["replicates_per_branch"] if replicates is None else replicates)
    branches = sorted(scenario["events"]["reversal"]["branches"])
    metrics = {}
    records = []
    for branch in branches:
        arm_idx = int(scenario["events"]["reversal"]["branches"][branch]["arm_idx"])
        values = []
        for replica in range(replicates):
            seed = probe_seed(base_seed, arm_idx, replica)
            record = run_seed(seed, branch, replica, scenario=scenario,
                              verify_frozen=False, out_dir=out_dir)
            records.append(record)
            values.append(record["raw_cost_ticks"])
        metrics["C_ticks_%s" % branch] = {
            "raw_values": values,
            "summary": stats.summarize(values, resamples=stats.DEFAULT_RESAMPLES,
                                       rng_seed=stats.DEFAULT_RNG_SEED),
        }
    doc = {
        "schema": SCHEMA,
        "phase": "commit3-dry-run",
        "gate_adapter": "NOT_YET_INSTALLED",
        "economic_verdict": "NOT_ISSUED",
        "base_seed": base_seed,
        "replicates_per_branch": replicates,
        "total_runs": len(records),
        "bootstrap": {"resamples": stats.DEFAULT_RESAMPLES,
                      "rng_seed": stats.DEFAULT_RNG_SEED},
        "metrics": metrics,
        "records_schema": SEED_RUN_SCHEMA,
    }
    return doc, records


def main(argv=None):
    ap = argparse.ArgumentParser(description="agent-scale rehearsal dry-run harness")
    ap.add_argument("--seed", type=int, default=20261226)
    ap.add_argument("--branch", default="P1_same_operator_second_identity")
    ap.add_argument("--replicate", type=int, default=0)
    ap.add_argument("--delay-ticks", type=int, default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--matrix", action="store_true")
    ap.add_argument("--readings-out", default=None)
    args = ap.parse_args(argv)
    try:
        if args.matrix:
            doc, _records = run_matrix(out_dir=args.out)
            text = json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
            if args.readings_out:
                Path(args.readings_out).write_text(text, encoding="utf-8")
            sys.stdout.write(text)
            return 0
        record = run_seed(args.seed, args.branch, args.replicate,
                          delay_ticks=args.delay_ticks, out_dir=args.out)
        sys.stdout.buffer.write(canonical_json_bytes(record))
        return 0
    except beh.FrozenProtocolMismatch as exc:
        sys.stderr.write(exc.stderr_line() + "\n")
        return beh.EXIT_FROZEN_MISMATCH
    except Exception as exc:
        sys.stderr.write("HARNESS_ERROR %s\n" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())