# When does voltage feedback improve an EV battery gauge?

**VoltTrace research report · v1.0.0 · 18 December 2026**

[Summary](#summary) · [Design](#design) · [Charge](#charge) · [Thermal](#thermal) · [Pack](#pack) · [Limitations](#limitations) · [Reproduction](REPRODUCE.md) · [References](SOURCES.md)

## Summary

A current integrator can be extremely accurate when initial charge and capacity are known. What happens when they are uncertain? We compare a first-order equivalent circuit EKF against numerical integration on six held-out CALCE drive records. With clean inputs the counter tracks the laboratory charge proxy more closely. With a +25 mA input bias the EKF has lower mean run error. With a deliberately wrong start, voltage feedback corrects most of the initial offset.

A separate core-sensor experiment tests thermal estimation. The thermal EKF achieved 0.402 °C RMSE and the simpler open-loop model achieved 0.343 °C. Finally, a synthetic power profile exercises the joint observer across a simulated 216s50p pack. Each result has a different reference and scope.

## Design

| Question | Fit | Check or test | Reference |
|---|---|---|---|
| Can voltage correct integrated charge? | CALCE DST 80%, 25 °C | DST 50% for checking. FUDS, US06, BJDST at two starts for testing | Cycler Ah counters and protocol start |
| Can a surface sensor recover the core transient? | Oxford HEV 1 | Oxford HEV 2 | Core thermocouple |
| What happens when a pack hits current or cooling constraints? | CALCE electrical fit plus assumed thermal parameters | Eight synthetic profiles, seed 42 | Simulated module states |

The CALCE experiments use the same SP2 specimen across profiles. Holding out whole runs avoids mixing adjacent samples across splits, but does not demonstrate transfer to a new cell. The only cross-cell step here is a separate Oxford thermal experiment with its own fit. Its parameters never enter the CALCE-based pack.

The scoring interval starts at the first update after initialization. The entire transient after that point counts. For each trace $e_k=\hat{x}_k-x_k^{ref}$, $\mathrm{RMSE}=\sqrt{\sum_k e_k^2/N}$. The scorecard also reports mean absolute error, maximum absolute error and signed bias. Charge errors use percentage points. Aggregation gives every run the same weight. There is no pooling of repeated clean and faulted samples as independent evidence.

## Charge

The nonlinear voltage map and resistance values were fitted to loaded DST observations. They form an effective Thevenin model for 5–80% nominal charge at 25 °C. The fitted parameters are $R_0=73.087$ mΩ, $R_1=18.585$ mΩ and $\tau=24$ s, corresponding to about 1,291 F of effective polarisation capacitance at 25 °C. The clean mean one-step voltage RMSE was 3.045 mV. A free simulation from the same initial state yielded 4.615 mV. The former benefits from past voltage corrections.

### Fault separation

![Independent effects of input bias and initial offset across six CALCE runs](assets/ablation.png)

| Initial charge error | Input current bias | EKF RMSE, pp | Coulomb RMSE, pp |
|---:|---:|---:|---:|
| 0 pp | 0 mA | 0.409 | **0.081** |
| 0 pp | +25 mA | **0.506** | 1.658 |
| −10 pp | 0 mA | **0.417** | 9.846 |
| −10 pp | +25 mA | **0.511** | 11.029 |

Both estimators see the same corrupted current and start. Neither sees the reference counters during inference. The counter integrates continuously and its reported value is limited to 0–100%. Without reporting limits its combined-fault mean RMSE was 11.471 pp. The EKF projects to the narrower 5–80% model domain, a source of asymmetry near the bounds.

A bias-only run is a more useful test of drift than the combined figure alone. At 2 Ah, +25 mA creates a −1.25 pp error per hour before clipping. With an offset alone integration cannot correct its initial error. The counter also shares its underlying measurement process with the reference, making good clean performance unsurprising. The deliberate −10 pp start explains much of the large difference in the last row.

### Per-run results

Each of the following six traces is replayed twice in the main study and four ways in the separate fault analysis. The sample count is **48,307 updates per condition**.

| Run | Updates | Clean EKF / CC, pp | Both faults EKF / CC, pp | Both faults, settled by |
|---|---:|---:|---:|---:|
| FUDS 80 | 10,352 | 0.432 / 0.099 | 0.607 / 11.385 | 1.02 s |
| FUDS 50 | 6,167 | 0.440 / 0.070 | 0.589 / 10.691 | 2.02 s |
| US06 80 | 9,726 | 0.375 / 0.183 | 0.481 / 11.472 | 1.02 s |
| US06 50 | 5,810 | 0.398 / 0.055 | 0.421 / 10.599 | 15.12 s |
| BJDST 80 | 10,235 | 0.415 / 0.008 | 0.521 / 11.376 | 1.00 s |
| BJDST 50 | 6,017 | 0.394 / 0.072 | 0.446 / 10.653 | 16.17 s |

Settling is a retrospective diagnostic. It reports the first update from which absolute error stays within 2 pp through the end. The known profile start, large prior uncertainty and voltage map are favourable to fast correction. This is not a guarantee for an arbitrary vehicle start.

![US06 current, charge, error and residual from the combined-fault replay](assets/electrical.png)

## Thermal

The Oxford heat law uses current and estimated temperature. A two-state observer corrects on surface temperature. The target core sensor is used in fitting HEV 1 and in evaluating HEV 2. There are 3,541 held-out updates at one-second intervals.

| HEV 2 method | RMSE | MAE | Maximum absolute error | Signed bias |
|---|---:|---:|---:|---:|
| Thermal EKF | 0.402 °C | 0.310 °C | 1.356 °C | +0.095 °C |
| Open loop | **0.343 °C** | **0.291 °C** | **0.873 °C** | −0.100 °C |

![Oxford HEV 2 core and skin measurements, state estimates and error traces](assets/thermal.png)

At 1,204 s, measured core and surface were 24.77 °C and 18.22 °C. The EKF estimated 24.49 °C. A surface reading alone would miss a 6.54 °C gradient. At 195 s, the EKF predicted 15.24 °C against 13.88 °C measured. The open-loop estimate was 14.60 °C. This early overshoot illustrates how correcting the surface can worsen core error when the heat model or covariance weighting is imperfect.

The fit placed core heat capacity at the permitted upper bound, 75 J/K, with 9.4 J/K left for the surface. This warns against physical interpretation of the split. Mean normalized innovation squared was 0.095 versus an idealized single-channel expectation near one. The selected uncertainty model is conservative or otherwise mismatched. Neither the bound nor the NIS alone establishes the cause of the error. Preserve the held-out record when investigating other settings.

## Pack

The synthetic experiment has a repeating two-minute power request and 1,200 updates per module. Each run contains 12 four-state observers. Voltage noise is 8 mV RMS per representative cell, skin noise is 0.15 °C and current noise is 10 mA per representative cell. The current error is shared. All scenarios except nominal include the two injected charge faults. Module variation remains present in nominal.

![Simulated nominal traction, charging, charge state and thermal response](assets/pack.png)

| Scenario | Mean-state charge RMSE, pp | Core EKF / open RMSE, °C | Hottest core, °C | Limited seconds | Bus energy returned, kWh |
|---|---:|---:|---:|---:|---:|
| Nominal | 0.023 | 0.059 / 0.179 | 32.67 | 44 | 5.861 |
| Recovery | 0.142 | 0.063 / 0.150 | 32.67 | 44 | 5.861 |
| Cold, 0 °C | 0.244 | 0.094 / 0.240 | 11.84 | 153 | 5.858 |
| Hot, 45 °C | 0.084 | 0.043 / 0.101 | 49.54 | 144 | 5.698 |
| Sensor loss | 0.146 | 0.060 / 0.150 | 32.67 | 44 | 5.861 |
| Capacity at 86% | 1.060 | 0.066 / 0.151 | 32.71 | 60 | 5.861 |
| Cooling resistance doubled | 0.122 | 0.442 / 1.933 | 35.61 | 25 | 5.861 |
| Demand ×2.5 | 0.128 | 0.092 / 0.239 | 36.47 | 500 | 7.668 |

Core scores compare the mean estimate with the mean simulated core. Positive and negative module errors can cancel. In recovery the mean-core score is 0.063 °C, while pooling squared errors across every module and time gives 0.099 °C. The latter is stored as `module_rmse_c`. The open-loop reference is a single nominal module. The energy column measures returned electrical energy at the bus. It excludes losses downstream of the terminals.

## Limitations

1. Charge is a proxy anchored at a nominal start and 2 Ah capacity. Independently characterized capacity, uncertainty in the initial rest state and a separate current standard would strengthen the reference.
2. The coupled pack shares its equations and voltage curve with the observer. Its results test software behaviour under controlled mismatch. They cannot establish real pack performance.
3. The Oxford data test a separate model. A claim of experimental joint estimation would require synchronized current, voltage, core, surface, ambient and charge references on the same cell.
4. The 25 °C fit and fixed RC time constant limit extrapolation. Cooling is lumped, there is no thermal propagation model, and the synthetic extremes have no claim to hardware accuracy.
5. Auto-correlated samples do not provide thousands of independent replicates. Report the individual records. Future work should hold out cells and temperatures, repeat noise seeds and calibrate innovation statistics on separate validation data.

[Full scores](../results/scores.csv) · [Fault analysis](../results/ablation.csv) · [Model equations](MODEL.md)
