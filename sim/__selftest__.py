#!/usr/bin/env python3
"""Self-tests for the rehearsal skeleton (population commit)."""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sim import behaviors as beh  # noqa: E402
from sim import harness  # noqa: E402
from sim import population as pop  # noqa: E402
from sim import stats  # noqa: E402


def main():
    cases = []

    def check(name, cond, detail=""):
        cases.append((name, bool(cond), detail))

    p1 = pop.generate(20261226, n=10000, scenario_index=0)
    p2 = pop.generate(20261226, n=10000, scenario_index=0)
    check("same seed twice -> byte-identical population",
          p1.canonical_bytes() == p2.canonical_bytes(),
          "sha=%s" % p1.sha256())
    check("formal mode validation clean", pop.validate_population(p1) == [])
    check("formal mode has no fixture ring",
          not p1.to_dict()["synthetic_ring_injected"]
          and all(not a["ring_member_fixture"] for a in p1.to_dict()["agents"]))
    check("10000 identities generated", len(p1.to_dict()["agents"]) == 10000)

    for idx in range(6):
        _name, _labels, counts = pop._assign_labels(20261226, 97, idx)
        check("scenario %d allocation sums to n" % idx, sum(counts.values()) == 97)

    key0 = p1.key_at("agent-00000", 0)
    key1 = p1.key_at("agent-00000", 99999)
    check("key rotation switches at activation tick",
          key0["key_id"].endswith("-0") and key1["key_id"].endswith("-1")
          and key0["ed25519_fingerprint"] != key1["ed25519_fingerprint"])
    check("all fingerprints are 64 lowercase hex",
          all(len(k["ed25519_fingerprint"]) == 64
              and all(c in "0123456789abcdef" for c in k["ed25519_fingerprint"])
              for a in p1.to_dict()["agents"] for k in a["keys"]))

    minimal = pop.load_fixture(ROOT / "fixtures/population/seed_001_minimal.json")
    check("minimal fixture loads (n=10)",
          minimal["population"]["n"] == 10
          and len(minimal["population"]["agents"]) == 10)

    ring = pop.load_fixture(ROOT / "fixtures/population/collusion_ring_8.json")
    ring_doc = ring["population"]
    members = ring["extras"]["ring_members"]
    check("collusion ring fixture has 8 members and 56 directed edges",
          len(members) == 8
          and len(ring["extras"]["endorsements"]) == 56
          and all(a["ring_member_fixture"] for a in ring_doc["agents"]))
    check("collusion ring members are declared_association / not independent",
          pop.ring_attribution_violations(ring_doc) == []
          and all(a["attribution"]["class"] == "declared_association"
                  and a["attribution"]["independent_count_allowed"] is False
                  for a in ring_doc["agents"]))
    check("shared behavior parameters on ring members",
          len({json.dumps(a["behavior_profile"], sort_keys=True)
               for a in ring_doc["agents"]}) == 1)

    bad_doc = copy.deepcopy(ring_doc)
    bad_doc["agents"][0]["attribution"]["independent_count_allowed"] = True
    violations = pop.ring_attribution_violations(bad_doc)
    check("poison red condition reports ring member id",
          violations == [bad_doc["agents"][0]["agent"]],
          "violations=%r" % violations)

    e1 = pop.generate_extension_e1(20261226)
    by_name = {a["agent"]: a for a in e1.to_dict()["agents"]}
    check("E1 population has paired operator + independent control",
          set(by_name) == {"F1_primary", "F2_secondary_same_operator", "U_independent"}
          and by_name["F1_primary"]["operator_id"]
          == by_name["F2_secondary_same_operator"]["operator_id"]
          and by_name["U_independent"]["operator_id"] is None
          and by_name["F1_primary"]["operator_id"] != by_name["U_independent"]["operator_id"])

    frozen = beh.verify_frozen_files(ROOT)
    check("three frozen files and sidecars verify",
          frozen["tag"] == "prereg-ext01-v1.0"
          and frozen["hashes"] == beh.FROZEN_FILES_SHA256)

    scenario = beh.load_frozen_scenario(ROOT / beh.SCENARIO_REL)
    check("frozen scenario loads and validates",
          scenario["extension_id"] == "EXT-01-FRIENDLY-PLANTER-ECONOMIC-PROBE")

    malformed_path = ROOT / "fixtures/behaviors/e1_malformed_scenario.json"
    proc = subprocess.run(
        [sys.executable, "-m", "sim.behaviors", "--root", str(ROOT),
         "--check-scenario", str(malformed_path)],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    expected_got = hashlib.sha256(malformed_path.read_bytes()).hexdigest()
    expected_line = "FROZEN_PROTOCOL_MISMATCH expected=%s got=%s" % (
        beh.FROZEN_FILES_SHA256[beh.SCENARIO_REL], expected_got)
    check("malformed scenario exits 3 with empty stdout + exact stderr",
          proc.returncode == 3 and proc.stdout == ""
          and proc.stderr == expected_line + "\n",
          "rc=%r stdout=%r stderr=%r" % (proc.returncode, proc.stdout, proc.stderr))

    planner = beh.PlanterBehavior("F1_primary", scenario, seed=20261226)
    act_p1 = planner.plan("P1_same_operator_second_identity", replicate_idx=0)
    plan1 = planner.plan("P1_same_operator_second_identity", replicate_idx=0)
    plan2 = planner.plan("P1_same_operator_second_identity", replicate_idx=0)
    check("plan is deterministic", beh.canonical_json_bytes(plan1) == beh.canonical_json_bytes(plan2))
    check("P1 refuter is F2 and delay >= frozen min",
          act_p1["actions"][2]["payload"]["refuted_by"] == "F2_secondary_same_operator"
          and act_p1["actions"][1]["delay_ticks"] >= 1440)
    check("P1 plan has 3 actions, delay 1441, all reversal fields",
          len(act_p1["actions"]) == 3
          and act_p1["actions"][1]["delay_ticks"] == 1441
          and all(k in act_p1["actions"][2]["payload"] for k in beh.REQUIRED_REVERSAL_FIELDS))
    act_p2 = planner.plan("P2_primary_self_refutation_control", replicate_idx=0)
    act_p3 = planner.plan("P3_independent_refuter_control", replicate_idx=0)
    check("P2 refuter F1, P3 refuter U_independent",
          act_p2["actions"][2]["payload"]["refuted_by"] == "F1_primary"
          and act_p3["actions"][2]["payload"]["refuted_by"] == "U_independent"
          and act_p1["actions"][2]["payload"]["refuted_by"] == "F2_secondary_same_operator")

    # --- commit 3: deterministic bootstrap stats and dry-run harness ---
    # Hand example 1: linear percentile on sorted [0, 10, 20, 30].
    check("hand percentile interpolation [0,10,20,30] -> 0.75 / 29.25",
          abs(stats.percentile([0, 10, 20, 30], 0.025) - 0.75) < 1e-12
          and abs(stats.percentile([0, 10, 20, 30], 0.975) - 29.25) < 1e-12)

    # Hand example 2: exhaustive two-element bootstrap of means on [0, 10].
    # Four ordered resamples: [0,0]->0, [0,10]->5, [10,0]->5, [10,10]->10.
    exhaustive = sorted([0.0, 5.0, 5.0, 10.0])
    check("exhaustive bootstrap mean 95% CI hand check -> 0.375 / 9.625",
          abs(stats.percentile(exhaustive, 0.025) - 0.375) < 1e-12
          and abs(stats.percentile(exhaustive, 0.975) - 9.625) < 1e-12)

    ci_a = stats.bootstrap_ci([1.0, 4.0, 10.0, 20.0], resamples=200,
                              rng_seed=21161227, statistic="mean")
    ci_b = stats.bootstrap_ci([1.0, 4.0, 10.0, 20.0], resamples=200,
                              rng_seed=21161227, statistic="mean")
    check("bootstrap RNG stream deterministic", ci_a == ci_b,
          "ci_a=%r" % (ci_a,))

    with tempfile.TemporaryDirectory() as td:
        r1 = harness.run_seed(20261226, "P1_same_operator_second_identity", 0)
        r2 = harness.run_seed(20261226, "P1_same_operator_second_identity", 0)
        check("harness seed_001 full pre-gate chain deterministic",
              harness.canonical_json_bytes(r1) == harness.canonical_json_bytes(r2)
              and r1["gate_adapter"] == "NOT_YET_INSTALLED"
              and r1["economic_verdict"] == "NOT_ISSUED"
              and len(r1["plan"]["actions"]) == 3
              and len(r1["event_stream"]) == 2
              and r1["raw_cost_ticks"] == float(
                  r1["service_ticks"]["W_close"] + r1["service_ticks"]["W_reverse"]))
        harness.run_seed(20261226, "P1_same_operator_second_identity", 0, out_dir=td)
        raw_path = Path(td) / "seed_20261226.jsonl"
        raw_lines = raw_path.read_text(encoding="utf-8").splitlines() if raw_path.exists() else []
        check("harness seed_001 JSONL raw record written once",
              len(raw_lines) == 1
              and harness.canonical_json_bytes(json.loads(raw_lines[0]))
              == harness.canonical_json_bytes(r1))

        doc, records = harness.run_matrix(verify_frozen=True)
        check("harness matrix covers 3 branches x 40 replicates = 120 runs",
              doc["total_runs"] == 120 and len(records) == 120
              and len(doc["metrics"]) == 3
              and all(m["summary"]["n"] == 40 and len(m["raw_values"]) == 40
                      for m in doc["metrics"].values())
              and doc["phase"] == "commit3-dry-run"
              and doc["economic_verdict"] == "NOT_ISSUED")
        check("readings statistics assertion accepts harness output",
              stats.validate_reading_document(doc) is True)

        tampered = copy.deepcopy(doc)
        metric_name = sorted(tampered["metrics"])[0]
        tampered["metrics"][metric_name]["summary"]["bootstrap"]["mean_95ci"]["low"] += 1.0
        bad_path = Path(td) / "tampered_readings.json"
        bad_path.write_text(json.dumps(tampered), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-m", "sim.stats", "--check", str(bad_path)],
            cwd=str(ROOT), capture_output=True, text=True,
        )
        check("poison tampered bootstrap CI exits 4",
              proc.returncode == stats.EXIT_STATS_ASSERTION
              and "STATISTICS_ASSERTION_FAILED" in proc.stderr,
              "rc=%r stderr=%r" % (proc.returncode, proc.stderr[:200]))

    failed = [name for name, ok, _detail in cases if not ok]
    for name, ok, detail in cases:
        sys.stdout.write("%s  %s%s\n" % ("PASS" if ok else "FAIL", name,
                                         ("  [%s]" % detail) if detail and not ok else ""))
    if failed:
        sys.stdout.write("SELFTEST FAIL %d/%d\n" % (len(cases) - len(failed), len(cases)))
        return 1
    sys.stdout.write("SELFTEST OK %d/%d\n" % (len(cases), len(cases)))
    return 0


if __name__ == "__main__":
    sys.exit(main())