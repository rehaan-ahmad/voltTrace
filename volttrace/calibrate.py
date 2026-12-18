"""Identify an effective cell map from DST and an independent Oxford heat model."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares, lsq_linear

from .data import calce, oxford
from .model import Cell, correct


def fit_cell(d):
    """For each time constant, regress positive voltage increments and resistances."""
    z = d.reference.to_numpy()
    i = d.current.to_numpy()
    t = d.time.to_numpy()
    knots = np.array(
        [
            0.05,
            0.075,
            0.1,
            0.15,
            0.2,
            0.25,
            0.3,
            0.35,
            0.4,
            0.45,
            0.5,
            0.55,
            0.6,
            0.65,
            0.7,
            0.75,
            0.8,
        ]
    )
    ramps = np.clip((z[:, None] - knots[:-1]) / np.diff(knots), 0, 1)
    best = np.inf
    for tau in [2, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128]:
        a = np.exp(-np.diff(t) / tau)
        u = np.zeros(len(t))
        for k, b in enumerate(a, 1):
            u[k] = b * u[k - 1] + (1 - b) * i[k]
        design = np.column_stack([np.ones(len(z)), ramps, -i, -u])
        res = lsq_linear(
            design,
            d.voltage.to_numpy(),
            bounds=(
                [2.5] + [0.001] * ramps.shape[1] + [0.001, 0.001],
                [3.8] + [0.32] * ramps.shape[1] + [0.15, 0.15],
            ),
        )
        if res.success and res.cost < best:
            best = res.cost
            cell = Cell(tuple(knots), tuple(np.cumsum(res.x[:-2])), *res.x[-2:], tau)
    if not np.isfinite(best):
        raise RuntimeError("No feasible electrical fit")
    return cell


@dataclass(frozen=True)
class Thermal:
    cc: float
    rcs: float
    rsa: float
    resistance: float
    beta: float

    def step(self, c, s, i, ta):
        # Fix total heat capacity to remove the global scale ambiguity.
        from math import exp

        q = i * i * self.resistance * exp(-self.beta * (c - 20))
        flow = (c - s) / self.rcs
        return (
            c + (q - flow) / self.cc,
            s + (flow - (s - ta) / self.rsa) / (84.4 - self.cc),
            q,
        )

    def jacobian(self, q):
        cs = 84.4 - self.cc
        return np.array(
            [
                [
                    1 - (self.beta * q + 1 / self.rcs) / self.cc,
                    1 / (self.rcs * self.cc),
                ],
                [1 / (cs * self.rcs), 1 - (1 / self.rcs + 1 / self.rsa) / cs],
            ]
        )


def fit_heat(d):
    u = list(zip(d.current[1:], d.ambient[1:]))

    def error(theta):
        p = Thermal(*theta)
        c = s = d.surface.iloc[0]
        y = []
        for i, ta in u:
            c, s, _ = p.step(c, s, i, ta)
            y.append((c, s))
        return (np.array(y) - target).ravel()

    target = d[["target", "surface"]].to_numpy()[1:]
    result = least_squares(
        error,
        [55, 2.0, 4.0, 0.015, 0.02],
        bounds=([20, 0.4, 1, 0.003, 0], [75, 10, 15, 0.05, 0.07]),
        x_scale="jac",
    )
    if not result.success:
        raise RuntimeError(result.message)
    return Thermal(*result.x)


def heat_observer(d, thermal):
    """Two-state nonlinear observer. Only ambient, current and skin enter the loop."""
    import pandas as pd

    x = np.repeat(d.surface.iloc[0], 2)
    c, s = x
    p = np.diag([1.0, 0.04])
    rows = []
    for t, i, ta, skin in d[["time", "current", "ambient", "surface"]].itertuples(
        index=False, name=None
    ):
        if t == 0:
            continue
        c, s, _ = thermal.step(c, s, i, ta)
        cp, sp, q = thermal.step(*x, i, ta)
        f = thermal.jacobian(q)
        pp = f @ p @ f.T + np.diag([0.025**2, 0.01**2])
        x, p, nis, _ = correct(
            np.array([cp, sp]),
            pp,
            np.array([skin - sp]),
            np.array([[0.0, 1.0]]),
            np.array([[0.12**2]]),
        )
        rows.append(
            {
                "time": t,
                "current": i,
                "ambient": ta,
                "surface": skin,
                "core": x[0],
                "skin": x[1],
                "heat": q,
                "open_core": c,
                "nis": nis,
            }
        )
    out = pd.DataFrame(rows)
    out["target"] = d.target.to_numpy()[1:]
    return out


def fit(folder):
    cell = fit_cell(calce(folder, "DST", 80))
    heat = fit_heat(oxford(folder, 1))
    return {"cell": asdict(cell), "thermal": asdict(heat)}


def parameters(path=None):
    if path is None:
        path = Path(__file__).with_name("fit.json")
    obj = json.loads(path.read_text())
    return Cell(**obj["cell"]), Thermal(**obj["thermal"])
