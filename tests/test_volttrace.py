"""Offline tests, with optional verified lab replay when data/ is populated."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from volttrace.calibrate import heat_observer, parameters
from volttrace.data import calce, oxford, verify
from volttrace.evaluate import errors, replay, run
from volttrace.model import Observer
from volttrace.pack import SCENARIOS, dispatch, simulate
from volttrace.report import build

base, heat = parameters()
p = replace(base, beta=0.018)
state = np.array([0.535, 0.028, 30.0, 27.0])


def numerical(fn, x):
    eps = 1e-6
    return np.column_stack(
        [(fn(x + e) - fn(x - e)) / (2 * eps) for e in np.eye(len(x)) * eps]
    )


class Physics(unittest.TestCase):
    def test_jacobians(self):
        for i in (-2.0, 0.0, 4.0):
            for f in (
                lambda x, i=i: p.step(x, i, 25, 0.8),
                lambda x, i=i: p.observe(x, i),
            ):
                np.testing.assert_allclose(
                    f(state)[1], numerical(lambda x, f=f: f(x)[0], state), atol=2e-8
                )

    def test_heat_jacobian(self):
        def f(x):
            return heat.step(*x, 10, 8)

        j = heat.jacobian(f(state[2:])[2])
        np.testing.assert_allclose(
            j, numerical(lambda x: np.array(f(x)[:2]), state[2:]), atol=2e-8
        )

    def test_heat_balance(self):
        y, _ = p.step(state, -2, 25, 1)
        r0, r1 = p.resistance(state[2])
        self.assertAlmostEqual(
            np.dot((y - state)[2:], [p.cc, p.cs]),
            4 * r0 + state[1] ** 2 / r1 - (state[3] - 25) / p.rsa,
        )

    def test_rest(self):
        x = np.array([0.5, 0.0, 25.0, 25.0])
        np.testing.assert_allclose(p.step(x, 0, 25, 1)[0], x)

    def test_charge(self):
        self.assertAlmostEqual(p.step(state, -2, 25, 1)[0][0] - state[0], 1 / 3600)
        self.assertGreater(p.observe(state, -1)[0][0], p.observe(state, 1)[0][0])

    def test_ocv(self):
        for z, v in zip(p.knots, p.volts):
            self.assertAlmostEqual(p.ocv(z)[0], v)
        self.assertEqual(p.ocv(1)[1], 0)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            replace(p, ah=-1)
        with self.assertRaises(ValueError):
            replace(p, volts=[1, 1])
        for dt in [0, -1, 200]:
            with self.assertRaises(ValueError):
                p.step(state, 1, 25, dt)

    def test_relaxation(self):
        self.assertAlmostEqual(
            p.step(state, 0, 25, 1)[0][1], state[1] * np.exp(-1 / p.tau)
        )


class Estimation(unittest.TestCase):
    def test_covariance(self):
        ekf = Observer(p, 0.55, 25)
        for j in range(200):
            row = ekf.update(
                0.8, 2, 25, 3.55 if j % 2 else np.nan, 26 if j % 3 else np.nan
            )
            np.testing.assert_allclose(ekf.p, ekf.p.T, atol=1e-12)
            self.assertGreater(np.linalg.eigvalsh(ekf.p).min(), 0)
            self.assertEqual(row["channels"], int(j % 2 != 0) + int(j % 3 != 0))

    def test_prediction_only(self):
        e = Observer(p, 0.5, 25)
        x, _ = p.step(e.x, 1, 25, 1)
        row = e.update(1, 1, 25)
        self.assertTrue(np.isnan(row["nis"]))
        np.testing.assert_allclose(x, e.x)

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            Observer(p, 0.55, 25).update(1, np.nan, 25)

    def test_no_soc_target_leak(self):
        d = pd.DataFrame(
            {
                "time": [0, 1, 2.1],
                "current": [1.0, 2.0, 1.0],
                "voltage": [3.7, 3.55, 3.6],
                "reference": [0.5, 0.5, 0.49],
            }
        )

        def estimate(d):
            return replay(d, p, 50, False).soc

        np.testing.assert_equal(
            estimate(d).values, estimate(d.assign(reference=0.0)).values
        )

    def test_no_core_target_leak(self):
        d = pd.DataFrame(
            {
                "time": [0, 1, 2],
                "ambient": [8] * 3,
                "current": [0, 8, 3],
                "surface": [8.0, 8.1, 8.12],
                "target": [8.0, 8.2, 8.3],
            }
        )
        np.testing.assert_equal(
            heat_observer(d, heat).core.values,
            heat_observer(d.assign(target=999), heat).core.values,
        )

    def test_scores(self):
        self.assertEqual(errors([-1, 1]), {"rmse": 1, "mae": 1, "max": 1, "bias": 0})

    def test_offset_recovery(self):
        d = simulate(p, seconds=120)
        self.assertLess(abs(d.soc.iloc[-1] - d.reference.iloc[-1]), 0.02)
        self.assertGreater(abs(d.cc.iloc[-1] - d.reference.iloc[-1]), 0.08)


class Pack(unittest.TestCase):
    def test_power(self):
        for demand in [-50, 0, 45]:
            i, v = dispatch([p] * 12, [state] * 12, demand)
            self.assertAlmostEqual(i * v * 50 / 1000, demand)

    def test_clipping(self):
        for demand in [-10000, 10000]:
            i, v = dispatch([p] * 12, [state] * 12, demand)
            self.assertTrue(-3 <= i <= 7)
            self.assertTrue(2.8 <= v / 216 <= 4.15)

    def test_no_overcharge(self):
        self.assertEqual(dispatch([p] * 12, [[0.8, 0.0, 25.0, 25.0]] * 12, -90)[0], 0.0)

    def test_dropout(self):
        d = simulate(p, SCENARIOS["dropout"], seconds=421)
        self.assertEqual(d.nis.isna().sum(), 120)
        self.assertEqual(d.channels.iloc[-1], 2)
        self.assertTrue(np.isfinite(d.soc).all())

    def test_determinism(self):
        pd.testing.assert_frame_equal(simulate(p, seconds=10), simulate(p, seconds=10))

    def test_recovery_energy(self):
        d = simulate(p, seconds=60)
        self.assertTrue((d.kw < 0).any())
        self.assertGreater(d.reference.iloc[49], d.reference.iloc[39])


class Workflow(unittest.TestCase):
    def test_bad_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "oxford.zip"
            archive.write_bytes(b"not-a-record")
            with self.assertRaises(ValueError):
                verify(archive)

    def test_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run(out, scenarios=["hot"], seconds=10)
            build(out)
            html = (out / "dashboard.html").read_text()
            self.assertNotIn("/*PAYLOAD*/", html)
            self.assertIn("pack-hot", html)
            self.assertTrue((out / "scores.csv").is_file())

    @unittest.skipUnless(
        Path("data/oxford.zip").exists(), "Run fetch to enable archive integration"
    )
    def test_laboratory_formats(self):
        self.assertEqual(len(calce(Path("data"), "US06", 80)), 9727)
        self.assertEqual(len(oxford(Path("data"), 2)), 3542)
