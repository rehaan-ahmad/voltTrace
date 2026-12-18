# Portfolio and interview guide

[Home](../README.md) · [Results](STUDY.md) · [Release workflow](../CONTRIBUTING.md)

## GitHub presentation

**Repository name** — `volttrace`

**About** — Python electro-thermal battery estimator with an 800 V class EV pack simulation, CALCE and Oxford cell benchmarks, and an interactive offline dashboard.

**Topics** — `battery-management-system`, `extended-kalman-filter`, `state-of-charge`, `electric-vehicles`, `thermal-modeling`, `python`, `scipy`, `data-visualization`.

Use the dashboard image already linked in the README. Pin the repository once published. The short demo runs locally after installation. The GitHub Actions configuration generates a synthetic demo artifact. No live site or public repository is required.

## Resume entry

**VoltTrace | Battery state estimation and EV pack simulation**  
Python, NumPy, SciPy, pandas, Matplotlib, JavaScript, GitHub Actions

- Implemented a four-state extended Kalman filter for charge and core temperature in a simulated 216s50p EV battery, with 12 module observers and eight load, cooling and fault scenarios.
- Benchmarked six held-out CALCE runs covering 48,307 updates. With +25 mA current bias, achieved 0.506 percentage-point mean SoC RMSE against a charge-counter proxy, compared with 1.658 for Coulomb counting.
- Evaluated an independent thermal observer on 3,541 Oxford core-temperature samples and built an offline dashboard for comparing estimates, baselines and sensor residuals.

Use only claims you can explain and reproduce. The bias-only result comes from the separate factor analysis. A percentage point is an absolute difference between percentages. Avoid translating it into a blanket accuracy percentage.

## Ninety-second walkthrough

1. **0–20 s.** Open the recovery replay. Explain why internal charge and core temperature are hidden. Show the module map and distinguish nominal voltage from the actual loaded bus.
2. **20–40 s.** Scrub from the first acceleration to 45 seconds. Highlight negative bus power and current. Explain why both load directions generate heat.
3. **40–60 s.** Open the clean and stress US06 rows. Explain why charge integration wins on clean inputs and why voltage feedback corrects a wrong start.
4. **60–75 s.** Open HEV 2. Explain the surface-to-core lag and acknowledge the lower open-loop error. Use the error plot in the research report to discuss the early overshoot.
5. **75–90 s.** Show the analytical Jacobian tests and checksum manifest. Describe the next experiment using synchronized measurements on one instrumented cell.

## Questions worth practising

**Why use an EKF?** The voltage curve has a changing slope, and temperature changes resistance. Local derivatives allow a small state vector and simple matrix solves. Compare a UKF only after establishing this baseline.

**How can the charge reference be biased?** Its starting label, nominal capacity and underlying current measurement can all be wrong. It shares the cycler with clean Coulomb counting.

**How did you prevent leakage?** Fit on separate experimental runs. Hide the reference columns during replay. Automated tests replace the reference labels and verify that predictions stay unchanged.

**Why did the thermal baseline win?** It already fit this test closely. The largest error occurred during early heating and the surface corrections increased the overshoot. The low NIS and bounded thermal fit are reasons to investigate uncertainty and model mismatch, not proof of a single cause.

**Can this operate an EV?** The simulation has no embedded timing guarantee, isolation monitoring, redundant sensing, hardware validation or fault-rated protection. The research code is unsuitable for live battery control.
