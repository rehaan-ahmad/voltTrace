# Reproduce and extend VoltTrace

[Home](../README.md) · [Install](#install) · [Workflow](#workflow) · [Input records](#input-records) · [Output dictionary](#output-dictionary) · [Extension example](#extension-example) · [Troubleshooting](#troubleshooting)

## Install

Python 3.12 is the reference environment. The package declares Python 3.11 or newer. Use a virtual environment. The Linux commands work on Fedora with Python and pip installed.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints-py312.txt .
python -m volttrace demo
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1`. If the local Python version differs, install with `python -m pip install .` to resolve compatible releases. The five primary dependencies are pinned for 3.12. Numerical results may vary across platforms. For development, install with `python -m pip install -e .`.

## Workflow

| Command after `python -m volttrace` | What it does |
|---|---|
| `demo` | Runs recovery using the shipped fit, entirely offline after installation |
| `fetch` | Downloads and verifies the five source archives under `data/` |
| `fit` | Rebuilds both parameter sets into `runs/study/fit.json` |
| `study` | Uses the shipped fit for all real replays and eight simulated cases |
| `study --refit` | Rebuilds parameters before rerunning all cases |
| `report --out runs/study` | Regenerates plots, scorecard and HTML from full CSVs and summary |

```bash
python -m volttrace fetch
python -m volttrace study --refit
python -m volttrace.ablation
python -m unittest discover -s tests -v
python scripts/check_results.py
```

The last check compares every numeric entry in the scorecard and factor analysis to the release values. The study and ablation are separate commands. The latter always uses the shipped cell fit. For the release, its values match the fresh fit. A second installation in an isolated Python 3.12 environment reproduced `scores.csv`, `summary.json` and `ablation.csv` byte for byte on the same platform.

```bash
python -m volttrace demo --scenario overload --scenario aging --seconds 600 --seed 17 --out runs/short
python -m volttrace study --data data --params volttrace/fit.json --out runs/replica
```

Use a different `--out` for each study. Generated filenames in a reused directory can be overwritten. The output manifest lists the current run. Pack durations are integer seconds from 1 to 7,200. A short run might end before a fault or braking event. The optional scenario flags select simulated cases only. Full lab records still run with `study`. The default study uses seed 42 and 1,200 simulated seconds.

### What to look at

1. Open `runs/study/dashboard.html` in a modern browser. The page embeds its data and needs no server. Change run in the dropdown, then scrub time or click a chart. Playback advances through stored samples faster than wall time.
2. Inspect **Benchmarks**. Filter to **test** to exclude fits, checks and simulations. Click an experiment name to return to its traces. Scores CSV exports the displayed metrics for all runs.
3. Inspect **Model lab**. Vary the charge, pulse length and sensor uncertainty. The lab shows local equations. Rerun Python to create new timed experiments.
4. Check the CSVs for exact analysis. The browser samples up to 1,200 evenly spaced row indices plus the first ten updates, rounded to seven decimals. Short transients can disappear. The dashboard trace export is this preview plus derived plot fields. Full-resolution CSVs use ten significant digits. Metrics use in-memory arrays before CSV rounding.

## Input records

[Source manifest](../volttrace/sources.json) · [Paper list and attribution](SOURCES.md)

### CALCE

Four archives cover DST, FUDS, US06 and BJDST at 25 °C. Each contains runs starting nominally at 80% and 50%. Although the filenames end in `.xls` the verified members contain Office Open XML. The second worksheet holds the channels. Keep steps 7 and 8, which include the dynamic profile and interspersed recorded pauses. Exclude preparation and anchor time at the first retained row. Retain the original nonuniform intervals. Negate the cycler current to make discharge positive.

Let $D$ and $C$ be cumulative discharge and charge capacities in Ah. The reference is

$$z_{ref,k}=z_{start}-[(D_k-C_k)-(D_0-C_0)]/2.$$

Stop before the first reference below 5%. Using the reference to define this evaluation window does not supply it to the observer. The first retained row initializes time. For each later row, assume the recorded current applies over the preceding interval. Integrating recorded samples this way can differ slightly from cycler counters. Stress offsets are added only to the estimator inputs, after the proxy has been constructed.

**Identification.** For each candidate time constant in {2, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128} s, propagate the RC response for a unit resistance. Regress measured voltage on an intercept, 16 clipped ramps over 17 charge knots, negative current and negative unit response. SciPy bounded least squares constrains each voltage increment to 1–320 mV and each resistance to 1–150 mΩ. Select the minimum squared residual on DST 80. This method estimates a loaded-data equilibrium surrogate. It is not a relaxed OCV test. The model has no laboratory temperature channel for this dataset.

### Oxford

The [pinned source archive](../volttrace/sources.json) contains `Temperature_data.mat` and `Voltage_current_data.mat`. Read the time, surface, core and ambient columns in the temperature records and the time, current and voltage columns in the electrical records. Ignore the extra fifth temperature column in cycle 2. The repository's MATLAB comment says mA but its heat calculation uses the numerical current directly with volts to obtain watts. The supplied amplitudes reach 30. We follow the numerical convention of that calculation and interpret them as amperes. The quadratic heat law is sign invariant. Interpolate both records onto one-second timestamps within their common overlap. This is offline alignment and uses the neighbouring recorded points.

Fit HEV 1 with bounded nonlinear least squares on the joint open-loop core and surface errors. Fix total heat capacity at 84.4 J/K, approximately density × cell volume × specific heat using the source experiment's parameters. Otherwise heat input scale, thermal masses and resistances can compensate for one another. The fit estimates core capacity, two thermal resistances, effective electrical heating resistance at 20 °C and its temperature coefficient. See [calibrate.py](../volttrace/calibrate.py) for bounds. Only the fitted heat law and surface channel enter HEV 2 estimation. The observer does not implement the paper's impedance algorithm.

## Output dictionary

Blank fields denote missing or inapplicable data. Raw lab archives and generated CSV traces are excluded from Git. Reference scores are tracked under `results/`.

| Fields | Units and timing |
|---|---|
| `time`, `current` | Elapsed seconds, per-cell A seen by the observer |
| `voltage`, `pred_v`, `free_v` | Measured voltage, one-step forecast, free simulation in V |
| `reference`, `soc`, `prior` | Counter proxy or simulated charge, posterior and prior as fractions |
| `cc`, `cc_raw` | Counter output bounded to [0,1] and unbounded integrator |
| `vp`, `innovation`, `gain`, `sigma` | RC V, residual V, SoC gain per V, charge standard deviation as fraction |
| `nis`, `channels` | Normalized innovation squared and count of available measurement rows |
| `target`, `core`, `open_core` | Reference, corrected and free-running core in °C |
| `surface`, `skin`, `ambient` | Reference or measured surface, estimated skin and environment in °C |
| `heat`, `peak`, `m1`–`m12` | W per representative cell, hottest true module °C, estimated module cores °C |
| `pack_a`, `pack_v`, `demand`, `kw` | Actual string A, dispatch bus V, requested and delivered kW |
| `module_rmse` | Cross-module root mean square core error at each second in °C |

Pack rows aggregate estimates across modules. `surface` is the simulated mean true surface for display. The EKFs receive separate noisy measurements. Diagnostic columns such as gain and NIS are means across observers. The bus voltage and power refer to the beginning of the interval and updated states to the end. Pack current has one shared sensor error. Samples 301 through 420 in the dropout case have no measurement correction.

## Extension example

The API supports custom synthetic scenarios without editing the benchmark definitions.

```python
from volttrace.calibrate import parameters
from volttrace.evaluate import summarize
from volttrace.pack import Scenario, simulate

cell, _ = parameters()
profile = Scenario(ambient=35, load=1.25, bias=0.010, offset=-0.05)
trace = simulate(cell, profile, seconds=600, seed=91)
print(summarize(trace))
trace.to_csv("custom.csv", index=False)
```

For new real data, write a loader that explicitly checks units, current polarity, time ordering and sensor locations. Pass actual interval lengths to `Observer.update`. Refit the voltage and heat laws for the cell. Keep separate raw files for identification and evaluation. Use a missing value for a genuinely absent measurement. Record any interpolation, saturation and out-of-range decisions in the data manifest.

## Troubleshooting

- **Missing archive** — Run `fetch` using the same `--data` path as the study. An already verified cache works offline.
- **Hash changed** — Compare the source archive with the pinned acquisition. Review workbook schema and test boundaries before accepting a new hash. Preserve the old data for reproduction.
- **Blank dashboard in a file preview** — Open the generated HTML directly in a browser that allows local JavaScript. The source `template.html` is a build input with no payload.
- **Unexpected results** — Check the active interpreter, dependency versions, seed, scenario, current sign and charge units. Only compare reference scores for the default run.
- **New dependency versions** — Run the integration check and compare the numerical outputs before changing the version constraints.
