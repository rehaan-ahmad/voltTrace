"""Separate initialization error from current bias on six held-out CALCE records."""

import argparse
from pathlib import Path

import pandas as pd

from .calibrate import parameters
from .data import calce
from .evaluate import errors, replay
from .report import ORANGE, TEAL, plt


def study(folder, out):
    cell, _ = parameters()
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    cases = {
        "Clean": (0.0, 0.0),
        "Bias only": (0.0, 0.025),
        "Offset only": (-0.1, 0.0),
        "Both": (-0.1, 0.025),
    }
    for profile in ["FUDS", "US06", "BJDST"]:
        for start in [80, 50]:
            d = calce(folder, profile, start)
            for case, (offset, bias) in cases.items():
                trace = replay(d, cell, start, False, offset=offset, bias=bias)
                row = {"profile": profile, "start": start, "case": case}
                for name, x in [("EKF", trace.soc), ("Coulomb", trace.cc.clip(0, 1))]:
                    row[name] = errors(100 * (x - trace.reference))["rmse"]
                rows.append(row)
    scores = pd.DataFrame(rows)
    scores.to_csv(out / "ablation.csv", index=False)
    avg = scores.groupby("case")[["EKF", "Coulomb"]].mean().loc[list(cases)]
    print(avg)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for ax, start in zip(axes, [0, 2]):
        part = avg.iloc[start : start + 2]
        part.plot.bar(ax=ax, color=[TEAL, ORANGE], rot=0, width=0.65, legend=False)
        for bars in ax.containers:
            ax.bar_label(bars, fmt="%.3f", padding=3)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.set_ylim(0, part.max().max() * 1.26)
        ax.set_xlabel("")
        ax.set_ylabel("Mean run RMSE (pp)")
        ax.set_title(
            "Correct start" if start == 0 else "Initial charge 10 pp low", loc="left"
        )
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.25)
    axes[1].legend(loc="upper left", frameon=False, ncol=2)
    fig.suptitle(
        "CALCE  /  Six held-out runs · independent axis scales",
        fontweight="bold",
        fontsize=15,
    )
    fig.savefig(out / "ablation.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--out", type=Path, default=Path("runs/study"))
    args = cli.parse_args()
    study(args.data, args.out)
