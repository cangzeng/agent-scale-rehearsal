#!/usr/bin/env python3
"""Self-tests for the rehearsal skeleton (population commit)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sim import population as pop  # noqa: E402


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