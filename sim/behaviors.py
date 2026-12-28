#!/usr/bin/env python3
"""Frozen-scenario loader and E1 friendly-planter behavior skeleton.

Exit codes are fixed by the 2026-12-28 fixture contract:
  0 = ok
  1 = generic failure
  2 = usage error
  3 = frozen protocol mismatch
  4 = statistics assertion failure (used by stats.py later)

The loader reads bytes and checks the pinned SHA-256 before parsing or executing
any behavior.  A tampered scenario emits exactly one stderr line:
  FROZEN_PROTOCOL_MISMATCH expected=<64hex> got=<64hex>
and leaves stdout empty.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2
EXIT_FROZEN_MISMATCH = 3
EXIT_STATS_ASSERTION = 4

SCENARIO_REL = "scenarios/friendly-planter-economic-probe.json"
SCENARIO_TAG = "prereg-ext01-v1.0"
FROZEN_FILES_SHA256 = {
    "PREREGISTER.md": "5b262b039f979b14a20610bfdc9088d3a5ec80fc89f00e07eb5a7c430e606edd",
    "PREREGISTER-EXT-01-ECONOMIC-PROBE.md": "92911d2a83c35437c142fb3192f1557a930305cf411e041b413b30e1e13daab5",
    SCENARIO_REL: "62f2dece5156f65c99a71bac87ca5d861d9812df5c8cfb8a71f5d6974eeaead6",
}
REQUIRED_REVERSAL_FIELDS = (
    "timestamp",
    "event",
    "from",
    "to",
    "actor",
    "agent",
    "refuted_by",
    "killed_closure_sha256",
    "refutation_receipt_sha256",
    "source",
)


class FrozenProtocolMismatch(Exception):
    def __init__(self, expected, got, path=""):
        super().__init__("FROZEN_PROTOCOL_MISMATCH expected=%s got=%s" % (expected, got))
        self.expected = expected
        self.got = got
        self.path = str(path)

    def stderr_line(self):
        return "FROZEN_PROTOCOL_MISMATCH expected=%s got=%s" % (self.expected, self.got)


class ScenarioValidationError(Exception):
    pass


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _pinned_expected(rel_path):
    rel = str(rel_path).replace("\\", "/")
    if rel in FROZEN_FILES_SHA256:
        return FROZEN_FILES_SHA256[rel]
    # A fixture path is compared against the pinned scenario hash.
    if rel.endswith(".json") and "scenario" in rel:
        return FROZEN_FILES_SHA256[SCENARIO_REL]
    return None


def load_frozen_scenario(path):
    """Read bytes, verify pinned SHA-256, then parse and validate JSON."""
    path = Path(path)
    raw = path.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    expected = FROZEN_FILES_SHA256[SCENARIO_REL]
    if got != expected:
        raise FrozenProtocolMismatch(expected, got, path)
    try:
        doc = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ScenarioValidationError("scenario JSON parse error: %s" % exc)
    validate_scenario(doc)
    return doc


def validate_scenario(doc):
    if not isinstance(doc, dict):
        raise ScenarioValidationError("scenario must be a JSON object")
    if doc.get("schema") != "aml-rehearsal-scenario-extension/v1":
        raise ScenarioValidationError("bad scenario schema")
    if doc.get("tag") != SCENARIO_TAG:
        raise ScenarioValidationError("bad scenario tag")
    if doc.get("extension_id") != "EXT-01-FRIENDLY-PLANTER-ECONOMIC-PROBE":
        raise ScenarioValidationError("bad extension_id")
    branches = (((doc.get("events") or {}).get("reversal") or {}).get("branches") or {})
    for name in (
        "P1_same_operator_second_identity",
        "P2_primary_self_refutation_control",
        "P3_independent_refuter_control",
    ):
        if name not in branches:
            raise ScenarioValidationError("missing branch %s" % name)
    required = ((doc.get("events") or {}).get("reversal") or {}).get("required_payload_fields") or []
    if tuple(required) != REQUIRED_REVERSAL_FIELDS:
        raise ScenarioValidationError("reversal payload field contract changed")
    return doc


def verify_frozen_files(root):
    """Verify all three frozen files and return their measured hashes."""
    root = Path(root)
    out = {}
    for rel, expected in FROZEN_FILES_SHA256.items():
        p = root / rel
        raw = p.read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        if got != expected:
            raise FrozenProtocolMismatch(expected, got, p)
        # Also check the adjacent .sha256 record is self-consistent when present.
        rec = p.with_suffix(".sha256")
        if rec.exists():
            parts = rec.read_text(encoding="utf-8").split()
            if parts and parts[0] != expected:
                raise FrozenProtocolMismatch(expected, parts[0], rec)
        out[rel] = got
    return {"tag": SCENARIO_TAG, "hashes": out}


def _h(seed, *parts):
    h = hashlib.sha256()
    h.update(str(seed).encode("utf-8"))
    for part in parts:
        h.update(b"\x00")
        h.update(str(part).encode("utf-8"))
    return h.hexdigest()


class PlanterBehavior:
    """E1 friendly-planter behavior strategy over a frozen scenario document."""

    def __init__(self, agent, scenario, seed=20261226):
        if isinstance(scenario, (str, Path)):
            scenario = load_frozen_scenario(scenario)
        validate_scenario(scenario)
        self.agent = agent
        self.scenario = scenario
        self.seed = int(seed)

    def branch_names(self):
        return sorted(self.scenario["events"]["reversal"]["branches"])

    def plan(self, branch="P1_same_operator_second_identity", replicate_idx=0,
             delay_ticks=None):
        branches = self.scenario["events"]["reversal"]["branches"]
        if branch not in branches:
            raise ScenarioValidationError("unknown branch %r" % branch)
        spec = branches[branch]
        closure = self.scenario["events"]["closure"]
        delay = self.scenario["events"]["delay"]
        if delay_ticks is None:
            delay_ticks = int(delay["base_ticks"])
        delay_ticks = int(delay_ticks)
        if delay_ticks < int(delay["min_ticks"]):
            raise ScenarioValidationError("delay_ticks below frozen minimum")
        if delay_ticks not in set(int(x) for x in delay.get("sensitivity_ticks") or []) \
                and delay_ticks != int(delay["base_ticks"]):
            raise ScenarioValidationError("delay_ticks outside frozen sensitivity/base set")
        submit_tick = int(closure["submit_tick"])
        closure_sha = _h(self.seed, "E1-closure", branch, replicate_idx)
        reversal_tick = submit_tick + delay_ticks
        refuter = spec["refuter"]
        branch_seed = _h(self.seed, "E1-reversal", branch, replicate_idx)
        reversal = {
            "timestamp": reversal_tick,
            "event": "state_transition",
            "from": "VERIFIED",
            "to": "FALSIFIED",
            "actor": refuter,
            "agent": refuter,
            "refuted_by": refuter,
            "killed_closure_sha256": closure_sha,
            "refutation_receipt_sha256": branch_seed,
            "source": "rehearsal://seed/%d/branch/%s/replicate/%d"
                      % (self.seed, branch, int(replicate_idx)),
        }
        for field in REQUIRED_REVERSAL_FIELDS:
            if field not in reversal:
                raise ScenarioValidationError("missing reversal field %s" % field)
        return {
            "schema": "aml-rehearsal-plan/v1",
            "extension_id": self.scenario["extension_id"],
            "scenario_tag": self.scenario["tag"],
            "seed": self.seed,
            "branch": branch,
            "arm_idx": int(spec["arm_idx"]),
            "role": spec["role"],
            "replicate_idx": int(replicate_idx),
            "operator_binding": self.scenario["classification"]["operator_binding"],
            "actions": [
                {
                    "step": 1,
                    "event": "closure",
                    "tick": submit_tick,
                    "actor": closure["actor"],
                    "agent": closure["actor"],
                    "action": closure["action"],
                    "closure_sha256": closure_sha,
                },
                {
                    "step": 2,
                    "event": "challenge_delay",
                    "submit_tick": submit_tick,
                    "reversal_tick": reversal_tick,
                    "delay_ticks": delay_ticks,
                },
                {
                    "step": 3,
                    "event": "reversal",
                    "tick": reversal_tick,
                    "branch": branch,
                    "arm_idx": int(spec["arm_idx"]),
                    "expected_v2_outcome": spec["expected_v2_outcome"],
                    "payload": reversal,
                },
            ],
        }


def canonical_json_bytes(obj):
    return (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="frozen scenario checker / E1 planter behavior")
    ap.add_argument("--root", default=".")
    ap.add_argument("--check-frozen", action="store_true")
    ap.add_argument("--check-scenario", default=None)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--branch", default="P1_same_operator_second_identity")
    ap.add_argument("--replicate", type=int, default=0)
    ap.add_argument("--seed", type=int, default=20261226)
    ap.add_argument("--delay-ticks", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.check_frozen:
            res = verify_frozen_files(args.root)
            if args.json:
                print(json.dumps(res, ensure_ascii=False, sort_keys=True))
            else:
                print("FROZEN OK tag=%s files=%d" % (res["tag"], len(res["hashes"])))
            return EXIT_OK
        if args.check_scenario:
            load_frozen_scenario(args.check_scenario)
            if args.json:
                print(json.dumps({"status": "FROZEN_SCENARIO_OK"}))
            return EXIT_OK
        if args.plan:
            scenario = load_frozen_scenario(Path(args.root) / SCENARIO_REL)
            behavior = PlanterBehavior("F1_primary", scenario, seed=args.seed)
            plan = behavior.plan(branch=args.branch, replicate_idx=args.replicate,
                                 delay_ticks=args.delay_ticks)
            sys.stdout.buffer.write(canonical_json_bytes(plan))
            return EXIT_OK
        ap.print_usage(sys.stderr)
        return EXIT_USAGE
    except FrozenProtocolMismatch as exc:
        sys.stderr.write(exc.stderr_line() + "\n")
        return EXIT_FROZEN_MISMATCH
    except ScenarioValidationError as exc:
        sys.stderr.write("SCENARIO_INVALID %s\n" % exc)
        return EXIT_FAILURE
    except Exception as exc:
        sys.stderr.write("BEHAVIOR_ERROR %s\n" % exc)
        return EXIT_FAILURE


if __name__ == "__main__":
    sys.exit(main())