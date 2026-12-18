# Research sources and data rights

[Home](../README.md) · [Methods](MODEL.md) · [Study](STUDY.md) · [Dataset manifest](../volttrace/sources.json)

## Experimental records

1. **CALCE, University of Maryland.** [Battery Data II](https://calce.umd.edu/data%20II) lists the INR 18650-20R, a nominal 2 Ah LNMC/graphite cylindrical cell, the 25 °C SP2 datasets, protocol starts and citation expectations. The reference runs use the dynamic test archives. Cite the relevant experimental articles in publications.
2. **F. Zheng, J. Jiang, B. Sun, Y. Xing, J. Kim and M. Pecht (2016).** [Influence of different open circuit voltage tests on state of charge online estimation for lithium-ion batteries](https://doi.org/10.1016/j.apenergy.2016.09.010). Applied Energy 183, 513–525. The paper motivates careful treatment of the relationship between voltage and charge. VoltTrace fits an effective curve from loaded data.
3. **R. R. Richardson and D. A. Howey (2015).** [Sensorless Battery Internal Temperature Estimation Using a Kalman Filter With Impedance Measurement](https://doi.org/10.1109/TSTE.2015.2420375). IEEE Transactions on Sustainable Energy 6(4), 1190–1199. [Open manuscript](https://arxiv.org/abs/1501.06160) · [Oxford experiment archive, pinned revision](https://github.com/robert-richardson/EKF-Battery-Impedance-Temperature/tree/194919b94b45f66309475bc88aa8e8826eb603bb). This project reads the experimental channels and implements its own surface-based thermal observer. The numerical results are independent of the impedance filter in the paper. See the [Oxford notice](OXFORD-NOTICE.txt).

## Methods

| Reference | How to use it |
|---|---|
| G. L. Plett (2004), [Part 2, modeling and identification](https://doi.org/10.1016/j.jpowsour.2004.02.032) | Relate circuit parameters and measured load response. |
| G. L. Plett (2004), [Part 3, state and parameter estimation](https://doi.org/10.1016/j.jpowsour.2004.02.033) | Understand the role of initialization and covariance in battery observers. |
| C. Forgez et al. (2010), [Thermal modeling of a cylindrical LiFePO₄/graphite lithium-ion battery](https://doi.org/10.1016/j.jpowsour.2009.10.105) | Examine the case for two thermal masses and separate surface and internal sensing. |
| X. Lin et al. (2014), [A lumped-parameter electro-thermal model for cylindrical batteries](https://doi.org/10.1016/j.jpowsour.2014.01.097) | Study two-way coupling through heat generation and temperature-dependent electrical properties. |

## Implementation references

- [NumPy linear solves](https://numpy.org/doc/stable/reference/generated/numpy.linalg.solve.html)
- [SciPy bounded linear least squares](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.lsq_linear.html)
- [SciPy nonlinear least squares](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html)
- [Kalman and Bayesian Filters in Python](https://github.com/rlabbe/Kalman-and-Bayesian-Filters-in-Python) by Roger Labbe

## Distribution

This repository contains code, fitted parameters, aggregate results and generated figures. It excludes raw source archives. The fetch command retrieves them from the identified sources. Follow their terms for publication or redistribution. The generated standalone dashboard includes sampled experimental records. Review upstream data terms before hosting it publicly. No general open-source license has been selected for the new project code. The third-party notice applies to its own material.
