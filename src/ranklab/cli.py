"""Command-line JSON report generator."""
import argparse
import json
from pathlib import Path
from .core import evaluate


def main():
    parser = argparse.ArgumentParser(description="Audit a ranking under assumed uncertainty")
    parser.add_argument("input", type=Path, help="JSON with values, weights and optional names")
    parser.add_argument("--method", choices=["weighted_sum", "anchored_topsis"], default="weighted_sum")
    parser.add_argument("--draws", type=int, default=5000)
    parser.add_argument("--concentration", type=float, default=30.0)
    parser.add_argument("--noise", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--no-uncertainty", action="store_true", help="omit Monte Carlo uncertainty fields")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text())
        if not isinstance(data, dict):
            raise ValueError("input JSON must be an object")
        result = evaluate(data["values"], data["weights"], names=data.get("names"),
                          method=args.method, draws=args.draws, concentration=args.concentration,
                          noise=args.noise, seed=args.seed, uncertainty=not args.no_uncertainty)
        result["criteria"] = data.get("criteria")
        payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
        if args.out:
            args.out.write_text(payload)
        else:
            print(payload, end="")
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
