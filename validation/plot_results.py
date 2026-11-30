"""Render vector figures from recorded JSON. Matplotlib is optional."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np

HERE = Path(__file__).resolve().parent
COLORS = ["#007589", "#ad4d22", "#66569a"]
METHODS = {"weighted_sum": "Weighted Sum", "anchored_topsis": "Anchored TOPSIS"}
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 11,
    "axes.titleweight": "semibold", "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#647078", "text.color": "#1e2930",
    "axes.labelcolor": "#1e2930", "axes.grid": True, "axes.axisbelow": True,
    "grid.color": "#e0e5e7", "grid.linewidth": 0.65, "legend.frameon": False,
    "svg.fonttype": "none", "svg.hashsalt": "ranklab-validation",
})


def save(fig, destination):
    fig.savefig(destination, metadata={"Date": None})
    plt.close(fig)
    destination.write_text("\n".join(line.rstrip() for line in destination.read_text().splitlines()) + "\n")


def convergence(data, out):
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.4), layout="constrained", sharey=True)
    for (method, result), ax in zip(data["convergence"].items(), axes):
        rows = result["by_draw_count"]
        draws = np.asarray([r["draws"] for r in rows])
        rmse = np.asarray([r["rmse"] for r in rows])
        ax.loglog(draws, 100 * rmse, color=COLORS[0], marker="o", label=f'RMSE across {len(rows[0]["runs"])} seeds')
        ax.loglog(draws, 100 * np.asarray([r["mean_reported_se"] for r in rows]),
                  color=COLORS[1], marker="s", linestyle="--", label="Mean reported SE")
        ax.loglog(draws, 100 * rmse[0] * np.sqrt(draws[0] / draws),
                  color="#738086", linestyle=":", label="Reference: 1/√draws")
        ax.set(xticks=draws, xlabel="Draws per run", title=METHODS[method])
        ax.set_xticklabels([f"{n:,}" for n in draws], rotation=30, ha="right")
        ax.set_yticks([0.2, 0.5, 1, 2, 4], labels=["0.2", "0.5", "1", "2", "4"])
    axes[0].set_ylabel("Error (percentage points)")
    axes[1].legend(loc="upper right", fontsize=8)
    save(fig, out / "monte-carlo-convergence.svg")


def noise_models(data, out):
    models = data["uncertainty_models"]
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.7), layout="constrained")
    u = models["nominal_utilities"]
    for row, color, marker in zip(models["endpoint"], COLORS, ("o", "s", "^")):
        axes[0].plot(u, 100 * np.asarray(row["bias"]), marker=marker, markersize=3.6,
                     color=color, label=row["model"])
    axes[0].axhline(0, color="#738086", linewidth=0.8)
    axes[0].set(xlabel="Nominal utility", ylabel="Mean minus nominal (pp)",
                title="Bias across the utility scale")
    axes[0].legend(fontsize=8)
    selected = [row for row in models["measurement_rankings"] if row["case"] == "sponsors"]
    x = np.arange(len(selected))
    for index, (method, label) in enumerate(METHODS.items()):
        y = [row["methods"][method]["winner_stability"] for row in selected]
        axes[1].bar(x + (index - 0.5)*0.34, y, width=0.32, color=COLORS[index], label=label)
    axes[1].set(xticks=x, xticklabels=["Clipped\nGaussian", "Truncated\nGaussian", "Mean-preserving\nbeta"],
                ylabel="Nominal winner share", ylim=(0, 0.65), title="Sponsorship case, fixed preferences")
    axes[1].yaxis.set_major_formatter(PercentFormatter(1))
    axes[1].legend(fontsize=8)
    save(fig, out / "bounded-uncertainty.svg")


def benchmarks(root, out):
    versions = ["before", "after", "with-intervals"]
    labels = ["Audit baseline", "Batched, same report", "Batched, with intervals"]
    data = [json.loads((root / f"benchmark-{key}.json").read_text())["cases"] for key in versions]
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.1), layout="constrained")
    x = np.arange(len(data[0]))
    layouts = [f'{r["alternatives"]}×{r["criteria"]}\n{r["draws"]//1000}k draws' for r in data[0]]
    for ax, key, title, unit in zip(axes, ["median_seconds", "median_peak_mib"],
                                   ["Runtime", "Peak resident memory"], ["Seconds", "MiB"]):
        for i, (rows, label) in enumerate(zip(data, labels)):
            ax.scatter(x + (i - 1)*0.19, [r[key] for r in rows], s=35,
                       marker=("o", "s", "^")[i], color=COLORS[i], label=label, zorder=3)
        ax.set(xticks=x, xticklabels=layouts, xlabel="Alternatives × criteria",
               ylabel=unit, title=title, yscale="log")
        ticks = [0.05, 0.1, 0.2, 0.5, 1, 2, 5] if key == "median_seconds" else [25, 50, 100, 200, 500]
        ax.set_yticks(ticks, labels=[f"{tick:g}" for tick in ticks])
    axes[0].legend(fontsize=8, loc="upper left")
    save(fig, out / "performance.svg")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=HERE)
    parser.add_argument("--output-dir", type=Path, default=HERE / "figures")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = json.loads((args.results_dir / "experiment-results.json").read_text())
    convergence(data, args.output_dir)
    noise_models(data, args.output_dir)
    benchmarks(args.results_dir, args.output_dir)
