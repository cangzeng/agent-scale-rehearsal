#!/usr/bin/env python3
"""Deterministic percentile bootstrap and readings assertion checks.

Exit codes follow the 2026-12-28 fixture contract:
  0 = ok
  1 = generic failure
  2 = usage error
  4 = statistics assertion failure

The bootstrap RNG is a SHA-256 counter stream seeded by the pre-registered
integer seed (20261226 + 900001 = 21161227 for EXT-01).  No process-global RNG
is used, so repeated runs on the same inputs are byte-deterministic.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2
EXIT_STATS_ASSERTION = 4

DEFAULT_RESAMPLES = 10000
DEFAULT_RNG_SEED = 21161227


class StatisticsAssertionError(Exception):
    """Raised when reported statistics do not match their raw values."""


def canonical_json_bytes(obj):
    return (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def percentile(sorted_values, q):
    """Linear-interpolated percentile of a non-empty sorted sequence.

    Position is q * (n - 1), matching the common numpy ``linear`` method.
    """
    if not sorted_values:
        raise ValueError("percentile requires a non-empty sequence")
    if q < 0.0 or q > 1.0:
        raise ValueError("q must be in [0, 1]")
    n = len(sorted_values)
    if n == 1:
        return float(sorted_values[0])
    pos = float(q) * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_values[lo])
    frac = pos - lo
    return float(sorted_values[lo]) * (1.0 - frac) + float(sorted_values[hi]) * frac


def _index_from_hash(rng_seed, stream_id, counter, n):
    raw = ("%s|%s|%d" % (rng_seed, stream_id, counter)).encode("utf-8")
    digest = hashlib.sha256(raw).digest()
    return int.from_bytes(digest[:16], "big") % n


def _statistic(sample, statistic):
    ordered = sorted(sample)
    if statistic == "mean":
        return sum(sample) / float(len(sample))
    if statistic == "median":
        n = len(ordered)
        mid = n // 2
        if n % 2:
            return float(ordered[mid])
        return (float(ordered[mid - 1]) + float(ordered[mid])) / 2.0
    raise ValueError("unknown statistic %r" % statistic)


def bootstrap_distribution(values, resamples=DEFAULT_RESAMPLES,
                           rng_seed=DEFAULT_RNG_SEED,
                           statistic="mean", stream_id="boot"):
    """Return the deterministic list of bootstrap replicate statistics."""
    vals = [float(v) for v in values]
    if not vals:
        raise ValueError("bootstrap requires non-empty values")
    n = len(vals)
    reps = []
    for i in range(int(resamples)):
        total = 0.0
        indices = []
        for j in range(n):
            # One SHA-256 counter per element draw keeps the stream simple and
            # independent of Python's random module implementation.
            idx = _index_from_hash(rng_seed, "%s:%s:%d" % (stream_id, statistic, i), j, n)
            indices.append(idx)
            total += vals[idx]
        if statistic == "mean":
            reps.append(total / float(n))
        elif statistic == "median":
            ordered = sorted(vals[idx] for idx in indices)
            mid = n // 2
            if n % 2:
                reps.append(float(ordered[mid]))
            else:
                reps.append((float(ordered[mid - 1]) + float(ordered[mid])) / 2.0)
        else:
            raise ValueError("unknown statistic %r" % statistic)
    return reps


def bootstrap_ci(values, resamples=DEFAULT_RESAMPLES, rng_seed=DEFAULT_RNG_SEED,
                 statistic="mean", alpha=0.05):
    reps = bootstrap_distribution(values, resamples=resamples, rng_seed=rng_seed,
                                  statistic=statistic)
    ordered = sorted(reps)
    lo = percentile(ordered, alpha / 2.0)
    hi = percentile(ordered, 1.0 - alpha / 2.0)
    return {"low": lo, "high": hi, "resamples": int(resamples),
            "rng_seed": int(rng_seed), "statistic": statistic}


def summarize(values, resamples=DEFAULT_RESAMPLES, rng_seed=DEFAULT_RNG_SEED):
    vals = [float(v) for v in values]
    if not vals:
        raise ValueError("summarize requires non-empty values")
    ordered = sorted(vals)
    n = len(ordered)
    mid = n // 2
    median = float(ordered[mid]) if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2.0
    return {
        "n": n,
        "median": median,
        "mean": sum(vals) / float(n),
        "min": ordered[0],
        "max": ordered[-1],
        "bootstrap": {
            "resamples": int(resamples),
            "rng_seed": int(rng_seed),
            "mean_95ci": bootstrap_ci(vals, resamples=resamples,
                                      rng_seed=rng_seed, statistic="mean"),
            "median_95ci": bootstrap_ci(vals, resamples=resamples,
                                        rng_seed=rng_seed, statistic="median"),
        },
    }


def _close(a, b, tol=1e-12):
    return abs(float(a) - float(b)) <= tol


def validate_reading_document(doc):
    """Recompute every summary from raw_values; raise StatisticsAssertionError."""
    if not isinstance(doc, dict):
        raise StatisticsAssertionError("readings document must be an object")
    boot = doc.get("bootstrap") or {}
    resamples = int(boot.get("resamples", DEFAULT_RESAMPLES))
    rng_seed = int(boot.get("rng_seed", DEFAULT_RNG_SEED))
    metrics = doc.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        raise StatisticsAssertionError("readings document has no metrics")
    for name, metric in sorted(metrics.items()):
        if not isinstance(metric, dict) or "raw_values" not in metric:
            raise StatisticsAssertionError("metric %s missing raw_values" % name)
        raw = metric["raw_values"]
        if not isinstance(raw, list) or not raw:
            raise StatisticsAssertionError("metric %s has empty raw_values" % name)
        expected = summarize(raw, resamples=resamples, rng_seed=rng_seed)
        reported = metric.get("summary")
        if not isinstance(reported, dict):
            raise StatisticsAssertionError("metric %s missing summary" % name)
        for field in ("n", "median", "mean", "min", "max"):
            if field not in reported or not _close(reported[field], expected[field]):
                raise StatisticsAssertionError(
                    "metric %s field %s mismatch: reported=%r expected=%r"
                    % (name, field, reported.get(field), expected[field]))
        for ci_name in ("mean_95ci", "median_95ci"):
            got = (reported.get("bootstrap") or {}).get(ci_name) or {}
            want = expected["bootstrap"][ci_name]
            if not _close(got.get("low", float("nan")), want["low"]) or \
                    not _close(got.get("high", float("nan")), want["high"]):
                raise StatisticsAssertionError(
                    "metric %s %s mismatch: reported=%r expected=%r"
                    % (name, ci_name, got, want))
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="deterministic bootstrap statistics")
    ap.add_argument("--check", default=None, help="validate a readings JSON document")
    ap.add_argument("--resamples", type=int, default=DEFAULT_RESAMPLES)
    ap.add_argument("--seed", type=int, default=DEFAULT_RNG_SEED)
    args = ap.parse_args(argv)
    try:
        if args.check:
            doc = json.loads(Path(args.check).read_text(encoding="utf-8"))
            validate_reading_document(doc)
            print("STATISTICS CHECK OK")
            return EXIT_OK
        ap.print_usage(sys.stderr)
        return EXIT_USAGE
    except StatisticsAssertionError as exc:
        sys.stderr.write("STATISTICS_ASSERTION_FAILED %s\n" % exc)
        return EXIT_STATS_ASSERTION
    except Exception as exc:
        sys.stderr.write("STATISTICS_ERROR %s\n" % exc)
        return EXIT_FAILURE


if __name__ == "__main__":
    sys.exit(main())