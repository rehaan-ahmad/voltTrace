"""Simulated 12-module string. Envelope values are scenario assumptions only."""

from dataclasses import dataclass, replace
from math import sqrt

import numpy as np
import pandas as pd

from .model import Observer

MODULES = 12
SERIES = 18
PARALLEL = 50


@dataclass(frozen=True)
class Scenario:
    ambient: float = 25.0
    bias: float = 0.025
    offset: float = -0.1
    load: float = 1.0
    gap: bool = False
    cooling: float = 1.0
    capacity: float = 1.0


SCENARIOS = {
    "nominal": Scenario(bias=0, offset=0),
    "recovery": Scenario(),
    "cold": Scenario(ambient=0),
    "hot": Scenario(ambient=45),
    "dropout": Scenario(gap=True),
    "aging": Scenario(capacity=0.86),
    "cooling": Scenario(cooling=2.0),
    "overload": Scenario(load=2.5),
}


def request(t):
    """Synthetic traction and braking power in kW, repeating every 120 seconds."""
    return (245, 58, -115, 10, 195, 38, -80, 0)[
        np.searchsorted([15, 40, 50, 65, 78, 94, 106], t % 120, side="right")
    ]


def dispatch(cells, states, kw):
    """Solve P = (E - I_cell R) Np I_cell. Restrict each module for the next 1 s."""
    e = r = 0.0
    low, high = -3.0, 7.0
    for p, (z, vp, tc, ts) in zip(cells, states, strict=True):
        r0, _r1 = p.resistance(tc)
        v = p.ocv(z)[0] - vp
        e += SERIES * v
        r += SERIES * r0
        # Linear current derating above 48 C. These are illustrative limits.
        factor = np.clip((55 - tc) / 7, 0, 1)
        low = max(low, -3 * factor, (v - 4.15) / r0, (z - p.knots[-1]) * 3600 * p.ah)
        high = min(high, 7 * factor, (v - 2.8) / r0, (z - p.knots[0]) * 3600 * p.ah)
    if low > high:
        raise ValueError("Infeasible envelope")
    w = kw * 1000 / PARALLEL
    upper = min(high, e / (2 * r))
    desired = (
        2 * w / (e + sqrt(max(0, e * e - 4 * r * w)))
        if 4 * r * w <= e * e
        else e / (2 * r)
    )
    i = float(np.clip(desired, low, upper))
    return i, e - i * r


def simulate(base, scenario=Scenario(), seconds=1200, seed=42):
    if not 1 <= seconds <= 7200:
        raise ValueError("Use 1 to 7200 seconds")
    rng = np.random.default_rng(seed)
    nominal = replace(base, beta=0.018)
    # Introduce fixed capacity, ohmic and cooling variations across modules.
    plant = [
        replace(
            nominal,
            ah=base.ah * scenario.capacity * (1 + 0.018 * np.sin(j)),
            r0=base.r0 * (1 + 0.04 * np.cos(j)),
            cc=37.0,
            rsa=(6.5 + 2 * np.sin(j * 0.28)) * scenario.cooling,
        )
        for j in range(MODULES)
    ]
    ta = scenario.ambient
    states = [np.array([0.76 + 0.006 * np.cos(j), 0.0, ta, ta]) for j in range(MODULES)]
    obs = [Observer(nominal, 0.76 + scenario.offset, ta) for _ in plant]
    cc = 0.76 + scenario.offset
    thermal = np.array([cc, 0.0, ta, ta])
    rows = []
    for k in range(seconds):
        demand = request(k) * scenario.load
        i, v = dispatch(plant, states, demand)
        im = i + scenario.bias + rng.normal(0, 0.01)
        cc -= im / (3600 * nominal.ah)
        thermal, _ = nominal.step(thermal, im, ta, 1)
        preds = []
        heat = []
        for j, (p, x, ekf) in enumerate(zip(plant, states, obs, strict=True)):
            r0, r1 = p.resistance(x[2])
            heat.append(i * i * r0 + x[1] ** 2 / r1)
            states[j], _ = p.step(x, i, ta, 1)
            vm, sm = p.observe(states[j], i)[0] + rng.normal(0, [0.008, 0.15])
            if scenario.gap and 300 <= k < 420:
                vm = sm = np.nan
            preds.append(ekf.update(1, im, ta, vm, sm))
        row = {name: np.mean([a[name] for a in preds]) for name in preds[0]}
        row.update(
            time=k + 1,
            current=im,
            pack_a=i * PARALLEL,
            pack_v=v,
            kw=v * i * PARALLEL / 1000,
            demand=demand,
            heat=np.mean(heat),
            reference=np.mean([x[0] for x in states]),
            cc=cc,
            target=np.mean([x[2] for x in states]),
            open_core=thermal[2],
            ambient=ta,
            surface=np.mean([x[3] for x in states]),
            peak=max(x[2] for x in states),
            module_rmse=np.sqrt(
                np.mean([(a["core"] - x[2]) ** 2 for a, x in zip(preds, states)])
            ),
        )
        row.update({f"m{j + 1}": a["core"] for j, a in enumerate(preds)})
        rows.append(row)
    return pd.DataFrame(rows)
