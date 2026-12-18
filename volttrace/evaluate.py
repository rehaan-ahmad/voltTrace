"""Replay, metrics and experiment manifest. Metrics are always computed at full resolution."""

import json

import numpy as np
import pandas as pd

from .calibrate import heat_observer, parameters
from .data import calce, oxford
from .model import Observer
from .pack import SCENARIOS, simulate


def replay(d, cell, start, stress, *, offset=None, bias=None):
    if offset is None:
        offset = -0.1 if stress else 0.0
    if bias is None:
        bias = 0.025 if stress else 0.0
    initial = start / 100 + offset
    ekf = Observer(cell, initial, 25.0)
    cc = initial
    free = ekf.x.copy()
    last = d.time.iloc[0]
    rows = []
    for t, i, v in (
        d[["time", "current", "voltage"]].iloc[1:].itertuples(index=False, name=None)
    ):
        dt = t - last
        last = t
        im = i + bias
        cc -= im * dt / (cell.ah * 3600)
        row = ekf.update(dt, im, 25.0, v)
        for col in ["core", "skin"]:
            row.pop(col)
        free, _ = cell.step(free, im, 25.0, dt)
        row.update(
            time=t, current=im, voltage=v, cc=cc, free_v=cell.observe(free, im)[0][0]
        )
        rows.append(row)
    out = pd.DataFrame(rows)
    out["reference"] = d.reference.to_numpy()[1:]
    return out


def errors(deltas):
    x = np.asarray(deltas)
    x = x[np.isfinite(x)]
    if not len(x):
        return {}
    return {
        "rmse": float(np.sqrt(np.mean(x * x))),
        "mae": float(np.mean(abs(x))),
        "max": float(np.max(abs(x))),
        "bias": float(np.mean(x)),
    }


def summarize(d):
    result = {"n": len(d), "duration_s": float(d.time.iloc[-1])}
    for field, ref, scale, key in [
        ("soc", "reference", 100, "soc_pp"),
        ("cc", "reference", 100, "cc_pp"),
        ("cc_raw", "reference", 100, "raw_cc_pp"),
        ("free_v", "voltage", 1000, "free_mv"),
        ("core", "target", 1, "core_c"),
        ("open_core", "target", 1, "open_c"),
        ("pred_v", "voltage", 1000, "voltage_mv"),
    ]:
        if field in d and ref in d:
            result[key] = errors((d[field] - d[ref]) * scale)
    if "soc" in d:
        # First point after which the error stays inside 2 pp through run end.
        mask = (
            np.maximum.accumulate(abs(d.soc - d.reference).to_numpy()[::-1])[::-1]
            <= 0.02
        )
        result["settled_s"] = float(d.time[mask].iloc[0]) if mask.any() else None
    if "kw" in d:
        result.update(
            regen_kwh=float(-d.kw.clip(upper=0).sum() / 3600),
            peak_c=float(d.peak.max()),
            limited=int((abs(d.kw - d.demand) > 1.0e-6).sum()),
            module_rmse_c=float(np.mean(d.module_rmse**2) ** 0.5),
        )
    result["nis_mean"] = float(d.nis.mean()) if d.nis.notna().any() else None
    return result


def run(out, folder=None, fit=None, scenarios=None, seconds=1200, seed=42):
    out.mkdir(parents=True, exist_ok=True)
    cell, thermal = parameters(fit)
    results = {}

    def save(key, d, split):
        print(key, flush=True)
        if "cc" in d:
            d["cc_raw"] = d.cc
            d["cc"] = d.cc.clip(0, 1)
        d.to_csv(out / (key + ".csv"), index=False, float_format="%.10g")
        results[key] = dict(split=split, **summarize(d))

    for name in scenarios or SCENARIOS:
        save(
            "pack-" + name, simulate(cell, SCENARIOS[name], seconds, seed), "simulation"
        )
    if folder is not None:
        for profile in ["DST", "FUDS", "US06", "BJDST"]:
            for start in [80, 50]:
                d = calce(folder, profile, start)
                split = (
                    ("fit" if start == 80 else "check") if profile == "DST" else "test"
                )
                for mode in ["clean", "stress"]:
                    save(
                        f"{profile}-{start}-{mode}",
                        replay(d, cell, start, mode == "stress"),
                        split,
                    )
        for cycle in [1, 2]:
            save(
                f"HEV-{cycle}",
                heat_observer(oxford(folder, cycle), thermal),
                "fit" if cycle == 1 else "test",
            )
    from dataclasses import asdict

    manifest = {
        "seed": seed,
        "seconds": seconds,
        "cell": asdict(cell),
        "thermal": asdict(thermal),
        "results": results,
    }
    (out / "summary.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n"
    )
    return manifest
