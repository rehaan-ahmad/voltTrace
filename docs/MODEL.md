# From battery physics to the filter

[Home](../README.md) · [Cell](#cell) · [Heat](#heat) · [Kalman filter](#kalman-filter) · [Pack](#pack) · [Laboratory observers](#laboratory-observers) · [Exercises](#exercises)

## Cell

A lithium-ion cell transfers charge through reversible reactions. Its **state of charge** $z$ is remaining charge divided by usable capacity. We use a fraction internally and percentage points (pp) for error. A fall from 70% to 65% is five pp. SoC differs from stored energy, which also depends on voltage. **Capacity** is measured in ampere-hours. One Ah is 3,600 coulombs. **C-rate** is current magnitude divided by rated capacity. A 4 A discharge of this 2 Ah model is 2C. Capacity loss is one dimension of state of health. The ageing scenario imposes a capacity change without estimating SoH.

In the code, positive current supplies the load and negative current represents charging. The first-order Thevenin circuit has an equilibrium source $U(z)$, a series resistance $R_0$ and a parallel resistor-capacitor branch carrying a polarisation voltage $v_p$. Open **Model lab → 01 and 02** for the circuit, effective voltage curve and sliders.

$$
z^+ = z-\frac{I\Delta t}{3600Q_{\rm Ah}},\quad a=e^{-\Delta t/\tau},\quad v_p^+=a v_p+(1-a)IR_1
$$

$$
V=U(z)-IR_0-v_p,\qquad \tau=R_1C_1
$$

A current step makes the terminal voltage jump through $IR_0$. The capacitor voltage evolves more slowly. During rest it decays by a factor $1/e$ in one time constant. The RC update is exact for constant input and frozen parameters over an interval. Efficiency is one in both directions. A real cell can exhibit hysteresis, efficiency loss and multiple relaxation times.

**Worked example.** A 2 A discharge for 60 seconds consumes 0.0333 Ah, or 1.667 pp from a 2 Ah cell. Starting at zero polarisation with the fitted 25 °C parameters, the instantaneous drop is 146.2 mV. The additional RC drop after 24 s is about 23.5 mV. A direct lookup from terminal voltage would confound these drops with depleted charge.

## Heat

```mermaid
flowchart LR
  A["Current and RC state"] -->|"Joule heat"| B["Core, Cc"]
  B <-->|"Rcs"| C["Surface, Cs"]
  C <-->|"Rsa"| D["Ambient"]
  B --> E["R0 and R1"]
  E --> A
```

Thermal capacitance is energy needed per degree (J/K). Thermal resistance is temperature difference per watt (K/W). The model assumes one temperature per mass. Temperature differences have the same numerical value in kelvin and degrees Celsius.

$$
q=I^2R_0+v_p^2/R_1,\qquad g=(T_c-T_s)/R_{cs},\qquad l=(T_s-T_a)/R_{sa}
$$

$$
T_c^+=T_c+\Delta t(q-g)/C_c,\qquad T_s^+=T_s+\Delta t(g-l)/C_s
$$

Both directions of current dissipate heat. The RC resistor dissipates $v_p^2/R_1$ even during relaxation. Reversible entropy heat and inter-module thermal conduction are omitted. Adding the two balances cancels internal flow $g$. This gives the conservation test in [test_volttrace.py](../tests/test_volttrace.py).

In the simulated pack $R_j(T_c)=R_j(25)\exp[-0.018(T_c-25)]$ for both resistors. The coefficient is illustrative. The fixed 24 s time constant implies a changing effective $C_1$. In CALCE replay the temperature coefficient is zero. For the explicit heat step the code requires $\Delta t\le\min(C_cR_{cs}, C_s/(1/R_{cs}+1/R_{sa}))$ so passive thermal mixing weights remain nonnegative. This guard alone cannot certify accuracy for arbitrary nonlinear inputs.

## Kalman filter

The four states are $x=[z,v_p,T_c,T_s]^T$. Inputs are cell current and ambient temperature. Measurements are terminal voltage and surface temperature. The hidden core influences surface temperature through heat flow, and charge affects terminal voltage through the fitted voltage curve.

```mermaid
flowchart TD
 A["Previous state and covariance"] --> B["Predict with current and ambient"]
 B --> C{"Valid sensor rows?"}
 C -->|"None"| D["Carry prediction forward"]
 C -->|"One or both"| E["Predict sensor readings"]
 E --> F["Calculate residual and gain"]
 F --> G["Correct state and covariance"]
 G --> H["Bound charge and log diagnostics"]
 D --> H
 H --> A
```

At each sample the EKF linearises dynamics $f$ at the previous posterior and the measurement function $h$ at the new prior. A Jacobian is a table of partial derivatives that describes local sensitivity. Let $b$ denote the thermal coefficient, $d=\Delta t/C_c$, $e=\Delta t/C_s$ and $w=b(v_p^2/R_1-I^2R_0)$. The code evaluates

$$
F=\begin{bmatrix}
1&0&0&0\\
0&a&-(1-a)IbR_1&0\\
0&2d v_p/R_1&1+d(w-1/R_{cs})&d/R_{cs}\\
0&0&e/R_{cs}&1-e(1/R_{cs}+1/R_{sa})
\end{bmatrix}
$$

$$
H=\begin{bmatrix}
U'(z)&-1&IbR_0&0\\
0&0&0&1
\end{bmatrix}.
$$

Use the slope on the right at an interior knot and the final segment at the upper bound. Outside the fitted interval the voltage map saturates with zero slope. Numerical differentiation tests avoid the knots where derivatives are discontinuous.

| Quantity | Dimensions with two sensors | Meaning |
|---|---|---|
| $P,Q$ | 4 × 4 | State uncertainty and process covariance |
| $H$ | 2 × 4 | Local sensor sensitivity |
| $R,S$ | 2 × 2 | Sensor and residual covariance |
| $K$ | 4 × 2 | State corrections per unit residual |

$$
x^-=f(x,u),\quad P^-=FPF^T+Q\Delta t
$$

$$
r=y-h(x^-,u),\quad S=HP^-H^T+R,\quad K=P^-H^TS^{-1}
$$

$$
x^+=x^-+Kr,\quad A=I-KH,\quad P^+=AP^-A^T+KRK^T
$$

The implementation solves a linear system for the gain. The Joseph form and explicit symmetrisation reduce numerical drift. Missing sensor rows are removed from $r,H,R$. With no sensor, the model predicts only. A missing input current raises an error. Clipping charge to the fitted 5–80% range leaves the covariance unchanged, an approximate treatment near the bounds.

### Uncertainty and diagnostics

The following vectors give standard deviations. Square each entry and place it on the diagonal to obtain the corresponding covariance. These are design settings. No claim of sensor calibration is made.

| Setting | Values in state or sensor order |
|---|---|
| Initial uncertainty | 0.12 fraction, 0.025 V, 2 °C, 0.4 °C |
| Process per square root second | 0.00008 fraction, 0.001 V, 0.025 °C, 0.02 °C |
| Measurement | 0.012 V, 0.15 °C |

The normalised innovation squared is $r^T S^{-1}r$. For a consistent Gaussian model its expected value is approximately the number of active measurement channels. Strong temporal correlations and model mismatch complicate interpretation. Low NIS can reflect generous uncertainty. High NIS may flag model or sensor mismatch. The **1σ** trace in the dashboard is an estimated marginal scale. It is not a validated confidence interval. The pack shows mean module statistics.

**Observability.** Where the voltage curve is flat, $U'(z)$ is small and voltage supplies weaker charge information. When current changes, the instantaneous response helps distinguish $R_0$ from RC relaxation. A temperature gradient transfers core information to the skin after a delay. Identical outputs can still occur for multiple combinations of parameters and hidden states. Numerical convergence alone cannot establish identifiability.

## Pack

The simulation represents 12 series modules. Each represents 18 series groups with 50 ideal parallel cells per group. This is 216s50p or 10,800 equivalent cells, with only 12 independent state vectors. Nominal arithmetic at 3.7 V per cell gives 799.2 V, 100 Ah and 79.92 kWh. The terminal voltage varies. The fitted charge interval covers only part of that nominal energy.

$$
E=\sum_m18(U_m-v_{p,m}),\qquad R=\sum_m18R_{0,m}
$$

$$
V_{\rm bus}=E-iR,\qquad P=50i(E-iR)
$$

Here $i$ is current per cell. For a feasible request in watts, $w=P/50$ and the lower-current root is $i=2w/(E+\sqrt{E^2-4Rw})$. The algorithm caps infeasible requests at the maximum-power point, then applies the intersection of per-module constraints. The current used for dispatch comes from the simulated plant. Each observer receives noisy current, voltage and surface temperature only.

| Seconds in every 120 s block | Requested bus power |
|---|---:|
| 0–14 | +245 kW |
| 15–39 | +58 kW |
| 40–49 | −115 kW |
| 50–64 | +10 kW |
| 65–77 | +195 kW |
| 78–93 | +38 kW |
| 94–105 | −80 kW |
| 106–119 | Rest |

The simulated envelope uses −3 to +7 A per cell, instantaneous 2.8–4.15 V, a next-step SoC guard and linear current derating from 48 to 55 °C. These are numerical assumptions for this exercise. They cannot be used as hardware ratings or protective controls. Braking is prescribed battery-side power. There is no vehicle mass, road grade, mechanical brake blending or drivetrain loss calculation. Returned bus energy integrates the negative delivered power, before cell losses.

## Laboratory observers

- **CALCE.** The four-state code receives voltage only and uses fixed resistances. The electrical states decouple from the thermal states. The report omits the latter because no thermal measurement constrains them.
- **Oxford.** A separate two-state EKF uses $q=I^2R_{20}\exp[-b(T_c-20)]$, the same two-node balance and a surface observation $H=[0,1]$. At a 1 s step its core derivative includes $-bq/C_c$. The initial states both equal the first surface reading. Standard deviations are 1 and 0.2 °C initially, 0.025 and 0.01 °C per step and 0.12 °C for surface measurements. Open loop uses the same initial state and heat law without correction.

## Exercises

1. Set the RC pulse to 0 s, then 24 s and 120 s. Separate the immediate and delayed voltage losses.
2. Set the core below the surface. Check the direction of heat flow and both rates.
3. Double parallel count at fixed series count. Explain why voltage stays fixed and capacity doubles.
4. Set the current error to 25 mA for four hours. Integration drifts by −5 pp for a 2 Ah cell.
5. Compare the **dropout** and **cooling** runs. A blank innovation indicates missing feedback. A sustained core bias can persist despite complete measurements.

[Research results](STUDY.md) · [Sources](SOURCES.md)
