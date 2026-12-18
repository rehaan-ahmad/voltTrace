<div align="center">

# VoltTrace

**Battery state estimation for a simulated 800 V electric vehicle**

[**Launch live simulator ↗**](https://rehaan-ahmad.github.io/voltTrace/simulator.html#recovery) · [Explore all eight scenarios](https://rehaan-ahmad.github.io/voltTrace/#runs)

[Run the demo](#run-the-demo) · [Compare the results](#compare-the-results) · [Read the study](docs/STUDY.md) · [See the equations](docs/MODEL.md)

</div>

## Both gauges start at 66%. What happens in one second?

The simulated battery has about **76%** charge. Both gauges start 10 percentage points too low.

| First second of the demo | State of charge |
|:---|---:|
| Simulated battery | **75.89%** |
| Gauge with voltage feedback | **75.46%** |
| Coulomb counter | **65.91%** |

The battery supplies 245 kW during this second. Why does one gauge show an increase in charge?

![VoltTrace dashboard with charge estimates, temperatures for 12 modules, and power during acceleration and braking](docs/assets/dashboard.png)

**The gauge corrects its initial error.** The Coulomb counter uses current to calculate the change in charge. It has no independent measurement to correct its starting value.

The extended Kalman filter (EKF) also predicts the battery voltage. The measured voltage is higher than the prediction. The EKF uses this difference to increase its charge estimate.

> [!NOTE]
> These values come from the recovery simulation. The time necessary to correct an error depends on the test conditions.

## Run the demo

Use Python 3.12. Open a terminal in the project directory.

1. Create a virtual environment.

   ```bash
   python3.12 -m venv .venv
   ```

2. Activate the virtual environment.

   ```bash
   source .venv/bin/activate
   ```

   On Windows, use `py -3.12` in step 1. In PowerShell, use `.venv\Scripts\Activate.ps1` in step 2.

3. Install VoltTrace and its dependencies.

   ```bash
   python -m pip install -c constraints-py312.txt .
   ```

4. Start the simulation.

   ```bash
   python -m volttrace demo
   ```

5. Open `runs/demo/dashboard.html` in a browser.

The dashboard works offline. To check the first second, open `runs/demo/pack-recovery.csv`. Multiply the values in `reference`, `soc`, and `cc` by 100.

### Try a sensor failure

1. Run the three simulations.

   ```bash
   python -m volttrace demo --scenario nominal --scenario cooling --scenario dropout --out runs/faults
   ```

2. Open `runs/faults/dashboard.html`.
3. Select **Pack · dropout**.
4. Examine the interval from 301 to 420 seconds.

The filter still uses the measured current. It receives no voltage or surface temperature measurements during this interval. The innovation field stays blank because the filter cannot compare measured values with predictions.

## Compare the results

**Which gauge gives the smaller error?** With correct inputs, the Coulomb counter does. With either fault, the EKF does.

The table gives the mean root mean square error (RMSE) for six CALCE test runs. Each run has the same weight. Charge errors are in percentage points. **Bold values** indicate the smaller error in each test.

| Initial charge error | Current sensor bias | EKF | Coulomb counter |
|---:|---:|---:|---:|
| 0 | 0 mA | 0.409 | **0.081** |
| 0 | +25 mA | **0.506** | 1.658 |
| −10 | 0 mA | **0.417** | 9.846 |
| −10 | +25 mA | **0.511** | 11.029 |

The laboratory charge reference also uses current measurements. This gives the Coulomb counter an advantage when the inputs are correct.

### Does feedback also improve the temperature estimate?

In the separate Oxford HEV 2 test, surface temperature feedback increased the error. The open-loop model had an RMSE of **0.343 °C**. The thermal EKF had an RMSE of **0.402 °C**. A thermocouple measured the cell core temperature for this comparison.

> [!IMPORTANT]
> CALCE and Oxford used different cells. The 12-module battery pack exists only in the simulation. No physical pack tests took place. Use VoltTrace for research and training only.

## Reproduce the study

Use the virtual environment from the demo. The first command downloads five archives (approximately 29 MiB). VoltTrace checks the SHA-256 value of each archive.

```bash
python -m volttrace fetch
python -m volttrace study --refit
python -m volttrace.ablation
python -m unittest discover -s tests -v
python scripts/check_results.py
```

Open `runs/study/dashboard.html` to examine all 26 runs. Use the CSV files in the same directory for exact sample times.

| To examine | Open |
|---|---|
| Test conditions and limits | [Research report](docs/STUDY.md) · [Reproduction guide](docs/REPRODUCE.md) |
| Reference errors | [26 runs](results/scores.csv) · [24 fault comparisons](results/ablation.csv) |
| Cell model and filter | [Equations](docs/MODEL.md) · [Model code](volttrace/model.py) · [Calibration](volttrace/calibrate.py) |
| Pack simulation and tests | [Power and temperature](volttrace/pack.py) · [Error calculations](volttrace/evaluate.py) · [Fault tests](volttrace/ablation.py) |
| Dashboard | [Report generator](volttrace/report.py) · [Browser interface](volttrace/template.html) |

### Data sources

The electrical data come from [University of Maryland CALCE](https://calce.umd.edu/data%20II). [Zheng et al.](https://doi.org/10.1016/j.apenergy.2016.09.010) describe the experiments. [Richardson and Howey](https://doi.org/10.1109/TSTE.2015.2420375) provide the thermal data.

Read the [source notices](docs/SOURCES.md) before you distribute data. See the [contribution guide](CONTRIBUTING.md) for project checks.
