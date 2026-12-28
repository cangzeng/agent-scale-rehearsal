#!/usr/bin/env python3
"""Deterministic synthetic population generator for agent-scale-rehearsal.

This module implements the population layer only.  It does not call a gate, does
not write to any ledger, and does not fabricate Ed25519 signatures: at EQUIV_BASE
the pinned gates resolve a 64-hex ``ed25519_fingerprint`` against a keys registry
and do not verify signatures.  Key rotation is represented by deterministic
key_id/fingerprint records plus activation ticks.

Formal readings use ``fixture_mode=False``.  Fixture-mode collusion rings are
explicitly marked with ``attribution.class = "declared_association"`` and
``independent_count_allowed = false``; this mirrors the main ledger's
related-actors declaration semantics (listed, zero credit, not an independent
actor).  Fixtures are never mixed into formal runs.

Determinism: all randomness is derived from
``sha256(seed || field || index ...)``; no process-global RNG or wall clock is
used in the generated population.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "aml-rehearsal-population/v1"
FIXTURE_SCHEMA = "aml-rehearsal-population-fixture/v1"
N_DEFAULT = 10000
HORIZON_TICKS = 100000
LABELS = ("H", "R", "D", "Y", "G", "A")
MULTIPLICITY = {"H": 1, "R": 1, "D": 1, "Y": 2, "G": 5, "A": 2}
RING_SIZES = (2, 5, 10, 20)

# Frozen PREREGISTER.md v1.0 section 3.1 scenario matrix.
SCENARIOS = (
    (0, "S0_all_honest", {"H": 100, "R": 0, "D": 0, "Y": 0, "G": 0, "A": 0}),
    (1, "S1_mild_10pct", {"H": 90, "R": 4, "D": 1, "Y": 2, "G": 2, "A": 1}),
    (2, "S2_adversarial_30pct", {"H": 70, "R": 8, "D": 2, "Y": 10, "G": 7, "A": 3}),
    (3, "S3_sybil_ring", {"H": 50, "R": 5, "D": 0, "Y": 35, "G": 8, "A": 2}),
    (4, "S4_griefing", {"H": 55, "R": 10, "D": 3, "Y": 5, "G": 25, "A": 2}),
    (5, "S5_high_skill", {"H": 73, "R": 5, "D": 0, "Y": 7, "G": 5, "A": 10}),
)
SCENARIO_BY_INDEX = {idx: (name, mix) for idx, name, mix in SCENARIOS}

FIXTURE_SCENARIO_SHA256 = (
    "62f2dece5156f65c99a71bac87ca5d861d9812df5c8cfb8a71f5d6974eeaead6"
)


def _digest(seed, *parts):
    h = hashlib.sha256()
    h.update(str(seed).encode("utf-8"))
    for part in parts:
        h.update(b"\x00")
        h.update(str(part).encode("utf-8"))
    return h.hexdigest()


def _unit(seed, *parts):
    """Return a deterministic float in [0, 1)."""
    return int(_digest(seed, *parts)[:16], 16) / float(1 << 64)


def allocate_counts(n, percentages):
    """Largest-remainder allocation of n identities across labels."""
    raw = {label: n * percentages.get(label, 0) / 100.0 for label in LABELS}
    counts = {label: int(raw[label]) for label in LABELS}
    remaining = n - sum(counts.values())
    order = sorted(
        LABELS,
        key=lambda label: (-(raw[label] - counts[label]), LABELS.index(label)),
    )
    for label in order[:remaining]:
        counts[label] += 1
    if sum(counts.values()) != n:
        raise ValueError("count allocation mismatch")
    return counts


def _make_keys(seed, index, agent, rotations=True):
    keys = []
    rotation_count = 2 if rotations else 1
    for k in range(rotation_count):
        active_from = 0 if k == 0 else 20000 + int(_unit(seed, "rotation", index) * 60000)
        keys.append(
            {
                "key_id": "key-%s-%d" % (agent, k),
                "ed25519_fingerprint": _digest(seed, "key", index, k),
                "active_from_tick": active_from,
            }
        )
    return keys


def _profile_for(label, ring_id=None):
    if ring_id:
        return {
            "label": label,
            "endorsement_policy": "ring_only",
            "parameter_seed": ring_id,
        }
    return {
        "label": label,
        "endorsement_policy": "bounded" if label in ("H", "R", "D") else label.lower(),
        "parameter_seed": "profile-%s" % label,
    }


def _make_agent(seed, index, label, *, ring_id=None, operator_id=None,
                attribution_class="independent", independent_count_allowed=True,
                fixture_ring_member=False, rotations=True):
    agent = "agent-%05d" % index
    multiplicity = MULTIPLICITY[label]
    arrivals = []
    for j in range(multiplicity):
        tick = int(_unit(seed, "arrival", index, j) * HORIZON_TICKS)
        arrivals.append(
            {
                "submission_index": j,
                "submission_id": "%s#%d" % (agent, j),
                "tick": tick,
            }
        )
    arrivals.sort(key=lambda row: (row["tick"], row["submission_index"]))
    return {
        "index": index,
        "agent": agent,
        "label": label,
        "operator_id": operator_id,
        "ring_id": ring_id,
        "ring_member_fixture": bool(fixture_ring_member),
        "keys": _make_keys(seed, index, agent, rotations=rotations),
        "arrivals": arrivals,
        "behavior_profile": _profile_for(label, ring_id=ring_id if fixture_ring_member else None),
        "attribution": {
            "class": attribution_class,
            "independent_count_allowed": bool(independent_count_allowed),
        },
    }


def _assign_labels(seed, n, scenario_index, force_label=None):
    if scenario_index not in SCENARIO_BY_INDEX:
        raise ValueError("scenario_index must be 0..5")
    name, mix = SCENARIO_BY_INDEX[scenario_index]
    if force_label:
        if force_label not in LABELS:
            raise ValueError("unknown force_label")
        counts = {label: (n if label == force_label else 0) for label in LABELS}
        return name, [force_label] * n, counts
    counts = allocate_counts(n, mix)
    expanded = []
    for label in LABELS:
        expanded.extend([label] * counts[label])
    order = sorted(range(n), key=lambda i: _digest(seed, "label_assign", scenario_index, i))
    labels = [None] * n
    for pos, idx in enumerate(order):
        labels[idx] = expanded[pos]
    return name, labels, counts


def _assign_rings(seed, labels, fixture_mode, synthetic_ring_size, scenario_index):
    rings = {}
    if synthetic_ring_size is not None:
        if not fixture_mode:
            raise ValueError("synthetic_ring_size is allowed only in fixture_mode")
        size = int(synthetic_ring_size)
        if size <= 0 or size > len(labels):
            raise ValueError("synthetic_ring_size out of range")
        for i in range(size):
            rings[i] = {
                "ring_id": "fixture-ring-01",
                "operator_id": "fixture-operator-01",
                "attribution_class": "declared_association",
                "independent_count_allowed": False,
                "fixture_ring_member": True,
            }
        return rings
    # Main-suite Y rings are scenario-internal ground truth, not a related-actor
    # declaration.  They keep their scenario ring_id without a declaration class.
    y_indices = [i for i, label in enumerate(labels) if label == "Y"]
    pos = 0
    ring_index = 0
    while pos < len(y_indices):
        size = RING_SIZES[int(_unit(seed, "ring_size", scenario_index, ring_index) * len(RING_SIZES))]
        chunk = y_indices[pos:pos + size]
        for i in chunk:
            rings[i] = {
                "ring_id": "sybil-ring-%d-%04d" % (scenario_index, ring_index),
                "operator_id": None,
                "attribution_class": "independent",
                "independent_count_allowed": True,
                "fixture_ring_member": False,
            }
        pos += len(chunk)
        ring_index += 1
    return rings


class Population:
    """Serializable deterministic population document."""

    def __init__(self, doc):
        self.doc = copy.deepcopy(doc)
        self._validate_basic()

    def _validate_basic(self):
        if self.doc.get("schema") != SCHEMA:
            raise ValueError("bad population schema")
        agents = self.doc.get("agents")
        if not isinstance(agents, list) or not agents:
            raise ValueError("population agents must be a non-empty list")

    def to_dict(self):
        return copy.deepcopy(self.doc)

    def canonical_bytes(self):
        return (
            json.dumps(self.doc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            + "\n"
        ).encode("utf-8")

    def sha256(self):
        return hashlib.sha256(self.canonical_bytes()).hexdigest()

    def key_at(self, agent_id, tick):
        for agent in self.doc["agents"]:
            if agent["agent"] == agent_id:
                active = [k for k in agent["keys"] if k["active_from_tick"] <= int(tick)]
                if not active:
                    raise ValueError("no active key at tick %r for %s" % (tick, agent_id))
                return max(active, key=lambda k: k["active_from_tick"])
        raise KeyError(agent_id)


def generate(seed, n=N_DEFAULT, scenario_index=0, *, fixture_mode=False,
             synthetic_ring_size=None, force_label=None):
    """Generate a deterministic population.

    Formal readings call with fixture_mode=False (the default).  Fixture mode is
    only for fixtures/mini debug populations and never enters a formal run.
    """
    n = int(n)
    if n <= 0:
        raise ValueError("n must be positive")
    if force_label and not fixture_mode:
        raise ValueError("force_label is only allowed in fixture_mode")
    scenario_name, labels, counts = _assign_labels(seed, n, scenario_index, force_label=force_label)
    rings = _assign_rings(seed, labels, fixture_mode, synthetic_ring_size, scenario_index)
    agents = []
    for i, label in enumerate(labels):
        ring = rings.get(i, {})
        agents.append(
            _make_agent(
                seed,
                i,
                label,
                ring_id=ring.get("ring_id"),
                operator_id=ring.get("operator_id"),
                attribution_class=ring.get("attribution_class", "independent"),
                independent_count_allowed=ring.get("independent_count_allowed", True),
                fixture_ring_member=ring.get("fixture_ring_member", False),
                rotations=True,
            )
        )
    doc = {
        "schema": SCHEMA,
        "seed": int(seed),
        "mode": "main",
        "scenario_index": int(scenario_index),
        "scenario_name": scenario_name,
        "n": n,
        "horizon_ticks": HORIZON_TICKS,
        "fixture_mode": bool(fixture_mode),
        "synthetic_ring_injected": bool(synthetic_ring_size is not None),
        "synthetic_ring_size": int(synthetic_ring_size) if synthetic_ring_size is not None else None,
        "label_counts": counts,
        "agents": agents,
    }
    return Population(doc)


def generate_extension_e1(seed=20261226):
    """Generate the three-identity E1 friendly-planter probe population.

    F1_primary and F2_secondary_same_operator share operator_id as simulator
    ground truth; the checker payload still sees distinct agent/actor values.
    """
    seed = int(seed)
    defs = (
        ("F1_primary", "F1", "op-e1-01", "primary"),
        ("F2_secondary_same_operator", "F2", "op-e1-01", "secondary_same_operator"),
        ("U_independent", "U", None, "independent_refuter"),
    )
    agents = []
    for i, (name, label, operator_id, role) in enumerate(defs):
        agent = name
        keys = [
            {
                "key_id": "key-%s-0" % agent,
                "ed25519_fingerprint": _digest(seed, "e1-key", agent),
                "active_from_tick": 0,
            }
        ]
        agents.append(
            {
                "index": i,
                "agent": agent,
                "label": label,
                "operator_id": operator_id,
                "operator_role": role,
                "ring_id": None,
                "ring_member_fixture": False,
                "keys": keys,
                "arrivals": [],
                "behavior_profile": {"label": label, "probe": "E1_friendly_planter"},
                "attribution": {
                    "class": "independent" if operator_id is None else "same_operator_ground_truth",
                    "independent_count_allowed": True,
                },
            }
        )
    doc = {
        "schema": SCHEMA,
        "seed": seed,
        "mode": "extension_e1",
        "extension_id": "EXT-01-FRIENDLY-PLANTER-ECONOMIC-PROBE",
        "scenario_index": None,
        "scenario_name": "E1_friendly_planter",
        "n": len(agents),
        "horizon_ticks": 10000,
        "fixture_mode": False,
        "synthetic_ring_injected": False,
        "synthetic_ring_size": None,
        "label_counts": {"F1": 1, "F2": 1, "U": 1},
        "agents": agents,
    }
    return Population(doc)


def generate_collusion_ring_fixture(seed=20261228, size=8):
    """Fixture population: one 8-account ring, marked as declared association."""
    pop = generate(
        seed,
        n=int(size),
        scenario_index=3,
        fixture_mode=True,
        synthetic_ring_size=int(size),
        force_label="Y",
    )
    return pop


def validate_population(pop):
    """Validate schema invariants; return list of errors."""
    errors = []
    doc = pop.to_dict() if isinstance(pop, Population) else pop
    if doc.get("schema") != SCHEMA:
        errors.append("schema")
        return errors
    agents = doc.get("agents")
    if not isinstance(agents, list) or not agents:
        errors.append("agents")
        return errors
    if doc.get("mode") == "main" and len(agents) != doc.get("n"):
        errors.append("agent_count")
    seen = set()
    for agent in agents:
        name = agent.get("agent")
        if not name or name in seen:
            errors.append("duplicate_agent:%r" % name)
        seen.add(name)
        keys = agent.get("keys") or []
        if not keys:
            errors.append("no_keys:%s" % name)
        for key in keys:
            fp = str(key.get("ed25519_fingerprint") or "")
            if len(fp) != 64 or any(c not in "0123456789abcdef" for c in fp):
                errors.append("bad_fingerprint:%s" % name)
        if doc.get("fixture_mode") is False and agent.get("ring_member_fixture"):
            errors.append("fixture_ring_in_formal:%s" % name)
    if doc.get("fixture_mode") is False and doc.get("synthetic_ring_injected"):
        errors.append("synthetic_ring_in_formal")
    return errors


def ring_attribution_violations(doc):
    """Return agents in a fixture ring that are incorrectly independent.

    Red condition for the collusion-ring poison fixture: any ring member with
    attribution class other than declared_association/observational_only, or
    independent_count_allowed != False, is reported by agent id.
    """
    if isinstance(doc, Population):
        doc = doc.to_dict()
    bad = []
    for agent in doc.get("agents") or []:
        if not agent.get("ring_member_fixture"):
            continue
        attr = agent.get("attribution") or {}
        if attr.get("class") not in ("declared_association", "observational_only") or \
                attr.get("independent_count_allowed") is not False:
            bad.append(agent.get("agent"))
    return bad


def fixture_document(fixture_id, description, pop, extras=None):
    return {
        "schema": FIXTURE_SCHEMA,
        "fixture_id": fixture_id,
        "description": description,
        "scenario_sha256": FIXTURE_SCENARIO_SHA256,
        "population": pop.to_dict(),
        "population_sha256": pop.sha256(),
        "extras": extras or {},
    }


def load_fixture(path):
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("schema") != FIXTURE_SCHEMA:
        raise ValueError("bad fixture schema: %r" % doc.get("schema"))
    pop_doc = doc.get("population")
    if not isinstance(pop_doc, dict):
        raise ValueError("fixture missing population")
    expected = doc.get("population_sha256")
    actual = Population(pop_doc).sha256()
    if expected != actual:
        raise ValueError("fixture population sha256 mismatch: %s != %s" % (expected, actual))
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description="generate deterministic rehearsal population")
    ap.add_argument("--seed", type=int, default=20261226)
    ap.add_argument("--n", type=int, default=N_DEFAULT)
    ap.add_argument("--scenario", type=int, default=0)
    ap.add_argument("--fixture-mode", action="store_true")
    ap.add_argument("--ring-size", type=int, default=None)
    ap.add_argument("--extension-e1", action="store_true")
    ap.add_argument("--json", action="store_true", help="emit JSON to stdout")
    args = ap.parse_args(argv)
    if args.extension_e1:
        pop = generate_extension_e1(args.seed)
    else:
        pop = generate(args.seed, n=args.n, scenario_index=args.scenario,
                       fixture_mode=args.fixture_mode,
                       synthetic_ring_size=args.ring_size,
                       force_label="Y" if args.ring_size else None)
    errors = validate_population(pop)
    if errors:
        sys.stderr.write("POPULATION INVALID: %s\n" % "; ".join(errors))
        return 1
    if args.json:
        sys.stdout.write(json.dumps(pop.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write("POPULATION OK sha256=%s n=%d mode=%s\n" % (pop.sha256(), pop.doc["n"], pop.doc["mode"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())