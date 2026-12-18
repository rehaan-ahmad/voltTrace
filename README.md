# VoltTrace

**Battery state estimation for an 800 V class EV simulation**  
Python · NumPy · SciPy · Extended Kalman filtering · Experimental cell data

How quickly can voltage measurements correct a battery gauge that starts ten percentage points low? VoltTrace compares a physics-based observer with Coulomb counting, checks core temperature against a separate laboratory dataset and replays high-power acceleration and regenerative braking in a simulated 12-module pack.

![VoltTrace showing the charge estimate, module temperatures, bus power and synchronised plots](docs/assets/dashboard.png)

[Run the project](#quick-start) · [Research results](docs/STUDY.md) · [Model equations](docs/MODEL.md) · [Data and reproduction](docs/REPRODUCE.md) · [Portfolio notes](docs/PORTFOLIO.md)

## What the measurements show

| Evaluation | EKF RMSE | Baseline RMSE |
|---|---:|---:|
| CALCE, clean start and current | 0.409 pp | 0.081 pp · Coulomb |
| CALCE, initial −10 pp and +25 mA | 0.511 pp | 11.029 pp · Coulomb |
| Oxford HEV 2, core thermocouple | 0.402 °C | 0.343 °C · open loop |

The charge scores average six held-out run RMSEs equally. The CALCE reference is a charge-counter proxy, so clean integration has a built-in advantage. The EKF recovered from the injected faults. Surface feedback made the Oxford thermal estimate less accurate on this test. See the [error analysis](docs/STUDY.md) for the conditions behind each number.

**Evidence boundary.** CALCE and Oxford are separate cell experiments. The joint four-state observer runs on a simulated 216s50p pack. No physical high-voltage pack was tested. This project is for research and teaching only.

## Quick start

Use Python 3.12. Run from the project root.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints-py312.txt .
python -m volttrace demo
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. After installation the demo needs no network. Open `runs/demo/dashboard.html` in a browser. Press **Play**, choose a point in a chart, then open **Model lab** to change current and inspect the RC voltage drop.

## Reproduce the research run

```bash
python -m volttrace fetch
python -m volttrace study --refit
python -m volttrace.ablation
python -m unittest discover -s tests -v
```

The fetch command downloads five SHA-256-verified archives (~29 MiB). The study writes the 26-run dashboard, full CSV traces, figures and scores under `runs/study/`. The ablation command independently varies current bias and initial error using the bundled fit. The [reference scores](results/scores.csv) and [fitted parameters](volttrace/fit.json) are tracked. Raw data stay local.

## How it works

```mermaid
flowchart TD
  A["CALCE DST 80"] --> B["Fit 1-RC voltage model"]
  B --> C["Replay held-out cell runs"]
  B --> D["Simulate 12 modules"]
  E["Power requests and limits"] --> D
  D --> F["Joint EKF per module"]
  G["Oxford HEV 1"] --> H["Fit separate heat model"]
  H --> I["HEV 2 thermal EKF"]
  C --> J["Compare against charge counters"]
  F --> K["Compare against simulated states"]
  I --> L["Compare against core sensor"]
  J --> M["Scores and offline dashboard"]
  K --> M
  L --> M
```

| Component | Implementation |
|---|---|
| Electrical and thermal dynamics, analytic Jacobians, Joseph update | [model.py](volttrace/model.py) |
| Archive verification and time alignment | [data.py](volttrace/data.py) |
| Parameter identification and independent thermal observer | [calibrate.py](volttrace/calibrate.py) |
| Power dispatch, regenerative braking, ageing and sensor loss | [pack.py](volttrace/pack.py) |
| Baselines, metrics and controlled experiments | [evaluate.py](volttrace/evaluate.py) · [ablation.py](volttrace/ablation.py) |
| Scientific figures and standalone browser app | [report.py](volttrace/report.py) · [template.html](volttrace/template.html) |

## Explore a failure case

```bash
python -m volttrace demo --scenario nominal --scenario cooling --scenario dropout --out runs/faults
```

In **cooling**, compare the estimated core with the open-loop model as heat rejection slows. In **dropout**, inspect 301–420 seconds. The filter propagates the model while innovations are unavailable. A blank innovation is different from a perfect prediction.

## Attribution

The electrical experiments use [University of Maryland CALCE](https://calce.umd.edu/data%20II), described by [Zheng et al.](https://doi.org/10.1016/j.apenergy.2016.09.010). Thermal records come from [Richardson and Howey](https://doi.org/10.1109/TSTE.2015.2420375). See [sources and notices](docs/SOURCES.md) before redistributing work. [Contributing](CONTRIBUTING.md) explains verification and release conventions.
