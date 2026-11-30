"""Reproduce a controlled comparison on fictional data (not sponsor outcomes)."""
import json
from pathlib import Path
from ranklab import evaluate

root = Path(__file__).resolve().parent
case = json.loads((root / "sponsors.json").read_text())
results = []
for method in ["weighted_sum", "anchored_topsis"]:
    for concentration, noise in [(300, 0.01), (30, 0.05), (5, 0.12)]:
        report = evaluate(case["values"], case["weights"], names=case["names"],
                          method=method, draws=10000, concentration=concentration,
                          noise=noise, seed=42, uncertainty=False)
        results.append(report)
        print(f"{method:16s} concentration={concentration:3d} noise={noise:.2f}: "
              f"nominal winner mass={report['nominal_winner_mass']:.3f}")
(root / "experiment_results.json").write_text(json.dumps(results, indent=2) + "\n")
