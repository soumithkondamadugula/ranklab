"""Benchmark a target checkout in fresh Linux processes.

Usage: python validation/benchmark.py --checkout PATH --output results.json
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import time

CASES = [
    [8, 4, 2000], [8, 4, 20000], [8, 24, 20000],
    [24, 24, 20000], [48, 24, 20000], [96, 4, 2000],
]
PAIRWISE_CASES = [[n, 1, 1500] for n in (8, 24, 48, 96, 192, 384)]
SEED = 217


def run_one(case, uncertainty, pairwise_only):
    import numpy as np
    from ranklab import evaluate

    alternatives, criteria, draws = case
    rng = np.random.default_rng(SEED)
    if pairwise_only:
        scores = rng.random((draws, alternatives))
        totals = np.zeros((alternatives, alternatives))
        started = time.perf_counter()
        for s in scores:
            # Isolate the dense pairwise update used by evaluate.
            diff = s[:, None] - s[None, :]
            totals += (diff > 1e-12) + 0.5 * (np.abs(diff) <= 1e-12)
        elapsed = time.perf_counter() - started
        assert np.array_equal(np.diag(totals), np.full(alternatives, draws / 2))
        return {"seconds": elapsed, "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                "numpy": np.__version__}
    values = rng.random((alternatives, criteria))
    weights = rng.uniform(0.5, 1.5, criteria)
    options = {}
    if "uncertainty" in evaluate.__kwdefaults__:
        options["uncertainty"] = uncertainty
    elif uncertainty:
        raise ValueError("target checkout does not support uncertainty")
    started = time.perf_counter()
    report = evaluate(values, weights, draws=draws, seed=SEED,
                      method="anchored_topsis", **options)
    return {
        "seconds": time.perf_counter() - started,
        "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "numpy": np.__version__,
        "winner_share": report["nominal_winner_mass"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--uncertainty", action="store_true")
    parser.add_argument("--pairwise-only", action="store_true")
    parser.add_argument("--one", type=int, nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if sys.platform != "linux":
        parser.error("peak RSS units in this harness are Linux-specific")
    if args.one:
        print(json.dumps(run_one(args.one, args.uncertainty, args.pairwise_only)))
        return
    if not args.output or args.repeats < 1:
        parser.error("provide --output and a positive --repeats")
    checkout = args.checkout.resolve()
    revision = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    core = checkout / "src" / "ranklab" / "core.py"
    payload = {
        "revision": revision,
        "core_sha256": hashlib.sha256(core.read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu": next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                     if line.startswith("model name")), platform.processor()),
        "affinity_cpus": len(os.sched_getaffinity(0)),
        "method": "pairwise kernel" if args.pairwise_only else "anchored_topsis",
        "rng_seed": SEED,
        "concentration": 30,
        "noise": 0.05,
        "uncertainty": args.uncertainty,
        "cases": [],
    }
    env = {**os.environ, "PYTHONPATH": str(checkout / "src"), "OPENBLAS_NUM_THREADS": "1"}
    for case in PAIRWISE_CASES if args.pairwise_only else CASES:
        command = [sys.executable, str(Path(__file__).resolve()), "--one", *map(str, case)]
        if args.uncertainty:
            command.append("--uncertainty")
        if args.pairwise_only:
            command.append("--pairwise-only")
        runs = [json.loads(subprocess.check_output(command, env=env, text=True))
                for _ in range(args.repeats)]
        row = dict(zip(("alternatives", "criteria", "draws"), case))
        row.update(runs=runs, median_seconds=statistics.median(r["seconds"] for r in runs),
                   median_peak_mib=statistics.median(r["peak_mib"] for r in runs))
        payload["cases"].append(row)
        print(case, round(row["median_seconds"], 3), round(row["median_peak_mib"], 1), flush=True)
        args.output.write_text(json.dumps(payload, indent=2) + "\n")


if __name__ == "__main__":
    main()
