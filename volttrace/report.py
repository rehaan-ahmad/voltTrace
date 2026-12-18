"""Self-contained trace explorer, publication figures and a machine-readable scorecard."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

TEAL = "#00786c"
ORANGE = "#d85a24"
NAVY = "#1b304a"


def figure(d, plots, path, title):
    with plt.rc_context(
        {
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.edgecolor": "#bbcad0",
            "font.size": 10,
            "text.color": NAVY,
            "axes.labelcolor": NAVY,
            "xtick.color": "#496171",
            "ytick.color": "#496171",
            "axes.titleweight": "bold",
        }
    ):
        fig, axs = plt.subplots(
            len(plots),
            1,
            figsize=(11, 2.2 * len(plots) + 0.8),
            sharex=True,
            layout="constrained",
        )
        for ax, (label, scale, lines) in zip(np.atleast_1d(axs), plots):
            ax.grid(axis="y", color="#e0e9e8")
            for j, (col, name) in enumerate(lines.items()):
                ax.plot(
                    d.time / 60,
                    d[col] * scale,
                    color=[NAVY, ORANGE, TEAL, "#9983c0"][j],
                    label=name,
                    lw=1.5 if j != 0 else 2.3,
                    ls="--" if j == 2 else "-",
                )
            ax.set_ylabel(label)
            ax.legend(loc="upper left", bbox_to_anchor=(0, 1.24), frameon=False, ncol=4)
            ax.margins(x=0.01, y=0.1)
        np.atleast_1d(axs)[-1].set_xlabel("Elapsed time (min)")
        fig.suptitle(title, fontsize=16, fontweight="bold", x=0.055, ha="left")
        fig.savefig(path, dpi=145)
        plt.close(fig)


def build(out):
    summary = json.loads((out / "summary.json").read_text())
    stats = summary["results"]
    scores = pd.json_normalize([dict(run=k, **v) for k, v in stats.items()])
    scores.to_csv(out / "scores.csv", index=False)
    traces = {}
    pack = next((k for k in stats if k.startswith("pack-")), None)
    for key in stats:
        if not key.replace("-", "").isalnum() or not key.isascii():
            raise ValueError("Unexpected run name")
        d = pd.read_csv(out / (key + ".csv"))
        if len(d) != stats[key]["n"]:
            raise ValueError("Trace length mismatch")
        # Keep the first ten samples and include both endpoints on long experimental runs.
        indices = np.unique(
            np.r_[
                np.arange(min(len(d), 10)),
                np.linspace(0, len(d) - 1, min(1200, len(d)), dtype=int),
            ]
        )
        traces[key] = json.loads(
            d.iloc[indices].T.to_json(orient="values", double_precision=7)
        )
        traces[key] = dict(zip(d.columns, traces[key]))
        if key == pack:
            figure(
                d,
                [
                    ("Power (kW)", 1, {"demand": "Requested", "kw": "Delivered"}),
                    (
                        "Charge (%)",
                        100,
                        {
                            "reference": "Simulated mean",
                            "cc": "Coulomb counting",
                            "soc": "EKF",
                        },
                    ),
                    (
                        "Temperature (°C)",
                        1,
                        {
                            "target": "Simulated mean core",
                            "surface": "Mean surface",
                            "core": "EKF core",
                            "peak": "Hottest core",
                        },
                    ),
                ],
                out / "pack.png",
                f"216s50p  /  {key} · simulation",
            )
        if key == "HEV-2":
            d["err"] = d.core - d.target
            d["baseline"] = d.open_core - d.target
            figure(
                d,
                [
                    (
                        "Temperature (°C)",
                        1,
                        {
                            "target": "Core sensor",
                            "surface": "Surface sensor",
                            "core": "EKF",
                        },
                    ),
                    ("Error (°C)", 1, {"baseline": "Open loop", "err": "EKF"}),
                ],
                out / "thermal.png",
                "Oxford  /  HEV 2 · held-out thermal experiment",
            )
        if key == "US06-80-stress":
            d["err"] = d.soc - d.reference
            d["base"] = d.cc - d.reference
            figure(
                d,
                [
                    ("Cell current (A)", 1, {"current": "Injected bias included"}),
                    (
                        "Charge (%)",
                        100,
                        {
                            "reference": "Counter proxy",
                            "cc": "Coulomb counting",
                            "soc": "EKF",
                        },
                    ),
                    ("Error (pp)", 100, {"base": "Coulomb counting", "err": "EKF"}),
                    ("Residual (mV)", 1000, {"innovation": "Measured minus forecast"}),
                ],
                out / "electrical.png",
                "CALCE  /  US06 · 80% start · offset and bias",
            )
    template = Path(__file__).with_name("template.html").read_text()
    payload = json.dumps(
        dict(summary, series=traces), separators=(",", ":"), allow_nan=False
    ).replace("<", r"\u003c")
    (out / "dashboard.html").write_text(
        template.replace("/*PAYLOAD*/ null", payload), encoding="utf-8"
    )
