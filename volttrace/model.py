"""One RC pair, irreversible heat and two thermal masses. Positive current discharges."""

from dataclasses import dataclass
from math import exp

import numpy as np


@dataclass(frozen=True)
class Cell:
    knots: tuple
    volts: tuple
    r0: float
    r1: float
    tau: float
    ah: float = 2.0
    beta: float = 0.0
    cc: float = 35.0
    cs: float = 12.0
    rcs: float = 1.5
    rsa: float = 7.0

    def __post_init__(self):
        if (
            len(self.volts) != len(self.knots)
            or len(self.knots) < 2
            or not np.isfinite([*self.knots, *self.volts, self.beta]).all()
            or not (np.diff(self.knots) > 0).all()
            or not (np.diff(self.volts) > 0).all()
        ):
            raise ValueError("Expected finite, strictly increasing OCV knots")
        for v in (
            self.r0,
            self.r1,
            self.tau,
            self.ah,
            self.cc,
            self.cs,
            self.rcs,
            self.rsa,
        ):
            if not 0 < v < np.inf:
                raise ValueError("Cell parameters must be finite and positive")
        if not 0 <= self.knots[0] < self.knots[-1] <= 1:
            raise ValueError("Invalid SoC range")

    def ocv(self, z):
        """Return piecewise linear voltage and local slope. Saturate outside fit."""
        from bisect import bisect_right

        if z < self.knots[0]:
            return self.volts[0], 0.0
        if z > self.knots[-1]:
            return self.volts[-1], 0.0
        j = min(bisect_right(self.knots, z), len(self.knots) - 1)
        m = (self.volts[j] - self.volts[j - 1]) / (self.knots[j] - self.knots[j - 1])
        return self.volts[j] + m * (z - self.knots[j]), m

    def resistance(self, tc):
        factor = exp(-self.beta * (tc - 25))
        return self.r0 * factor, self.r1 * factor

    def observe(self, x, i):
        z, vp, tc, ts = x
        v, m = self.ocv(z)
        r, _ = self.resistance(tc)
        return np.array([v - vp - i * r, ts]), np.array(
            [[m, -1, i * self.beta * r, 0], [0, 0, 0, 1.0]]
        )

    def step(self, x, i, ta, dt):
        """Exact RC with fixed time constant, forward Euler heat balance and Jacobian."""
        if (
            not 0
            < dt
            <= min(self.cc * self.rcs, self.cs / (1 / self.rcs + 1 / self.rsa))
        ):
            raise ValueError("Invalid or overly large thermal time step")
        z, vp, tc, ts = x
        r0, r1 = self.resistance(tc)
        a = exp(-dt / self.tau)
        q0 = i * i * r0
        qp = vp * vp / r1
        transfer = (tc - ts) / self.rcs
        y = np.array(
            [
                z - i * dt / (3600 * self.ah),
                a * vp + (1 - a) * i * r1,
                tc + dt / self.cc * (q0 + qp - transfer),
                ts + dt / self.cs * (transfer - (ts - ta) / self.rsa),
            ]
        )
        f = np.array(
            [
                [1.0, 0, 0, 0],
                [0, a, -(1 - a) * i * r1 * self.beta, 0],
                [
                    0,
                    2 * dt * vp / (r1 * self.cc),
                    1 + dt / self.cc * (self.beta * (qp - q0) - 1 / self.rcs),
                    dt / (self.cc * self.rcs),
                ],
                [
                    0,
                    0,
                    dt / (self.cs * self.rcs),
                    1 - dt / self.cs * (1 / self.rcs + 1 / self.rsa),
                ],
            ]
        )
        return y, f


def correct(x, p, residual, h, r):
    """Joseph update. A missing channel is excluded by the caller."""
    s = h @ p @ h.T + r
    gain = np.linalg.solve(s, h @ p).T
    a = np.eye(len(x)) - gain @ h
    post = a @ p @ a.T + gain @ r @ gain.T
    nis = float(residual @ np.linalg.solve(s, residual))
    return x + gain @ residual, (post + post.T) * 0.5, nis, gain


class Observer:
    """State [charge fraction, RC volts, core °C, skin °C]. No truth inputs."""

    def __init__(self, cell, soc, temp, sigma_v=0.012, sigma_t=0.15):
        if not 0 <= soc <= 1 or min(sigma_v, sigma_t) <= 0:
            raise ValueError("Check initialization")
        self.cell = cell
        self.x = np.array([soc, 0.0, temp, temp])
        self.p = np.diag(np.square([0.12, 0.025, 2.0, 0.4]))
        self.q = np.diag(np.square([0.00008, 0.001, 0.025, 0.02]))
        self.r = np.diag(np.square([sigma_v, sigma_t]))

    def update(self, dt, i, ta, voltage=np.nan, surface=np.nan):
        if not np.isfinite([i, ta, dt]).all():
            raise ValueError("Missing input")
        xp, f = self.cell.step(self.x, i, ta, dt)
        p = f @ self.p @ f.T + self.q * dt
        yp, h = self.cell.observe(xp, i)
        residual = np.array([voltage, surface]) - yp
        valid = np.isfinite(residual)
        self.x, self.p = xp, p
        nis, kg = np.nan, 0.0
        if valid.any():
            self.x, self.p, nis, k = correct(
                xp, p, residual[valid], h[valid], self.r[np.ix_(valid, valid)]
            )
            if valid[0]:
                kg = k[0, 0]
        self.x[0] = np.clip(self.x[0], self.cell.knots[0], self.cell.knots[-1])
        if not np.isfinite(self.x).all():
            raise ArithmeticError("Invalid filter state")
        return {
            "soc": self.x[0],
            "vp": self.x[1],
            "core": self.x[2],
            "skin": self.x[3],
            "prior": xp[0],
            "pred_v": yp[0],
            "innovation": residual[0],
            "gain": kg,
            "nis": nis,
            "sigma": np.sqrt(self.p[0, 0]),
            "channels": int(valid.sum()),
        }
