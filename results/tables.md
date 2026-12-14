**Table 1: The six Pecan Street homes. July means are hourly averages of consumption (grid plus solar in Austin; grid only in Ithaca, where none of the three homes has solar). Home 5982 has no AC circuit.**

| Home | City | Type | Sq ft | Built | Solar | July AC (kW) | July total (kW) |
|---|---|---|---|---|---|---|---|
| 661 | Austin | Single-Family Home | 1,850 | 2007 | yes | 1.26 | 2.63 |
| 3039 | Austin | Single-Family Home | 3,250 | 2010 | yes | 1.74 | 3.32 |
| 8565 | Austin | Town Home | 2,000 | 2009 | no | 1.22 | 2.13 |
| 558 | Ithaca | Single-Family Home | 2,350 | 1990 | no | 0.46 | 1.03 |
| 1417 | Ithaca | Single-Family Home | 1,875 | 1962 | no | 0.36 | 0.86 |
| 5982 | Ithaca | Single-Family Home | 2,700 | 1857 | no | 0.00 | 1.58 |

**Table 2: The six runs. The cap basis is 75% of the homes' average daily peak of combined load over the named period. Austin trains on Apr–Jun and Aug–Sep 2018; Ithaca uses leave-one-month-out cross-validation over Jun–Aug 2019. No-DR columns are the 'never offer' rule.**

| Run | City | Test month(s) | Cap (kW) | Cap basis | Price scale | No-DR kWh over / violated h | Tests |
|---|---|---|---|---|---|---|---|
| A1 | Austin | July 2018 | 7.00 | 7 kW as stated | ×1 | 1,630 / 430 | direct reproduction |
| A2 | Austin | July 2018 | 8.79 | 75% rule, Apr–Sep | ×1 | 943 / 322 | the stated 75% rule |
| A3 | Austin | July 2018 | 7.00 | 7 kW as stated | ×10 | 1,630 / 430 | incentive units |
| A4 | Austin | July 2018 | 8.79 | 75% rule, Apr–Sep | ×10 | 943 / 322 | rule + units |
| I1 | Ithaca | Jun, Jul, Aug 2019 (each in turn) | 5.03 | 75% rule, July | ×1 | 167 / 106 | port to Ithaca |
| I2 | Ithaca | Jun, Jul, Aug 2019 (each in turn) | 5.03 | 75% rule, July | ×10 | 167 / 106 | port + units |

**Table 3: Violated hours / unfixable hours (infeasible + unreachable) / fixable hours left, per test month. At ×1 (A1, A2, I1) almost every violated hour is unfixable, so every method nearly ties.**

| Method | A1 | A2 | A3 | A4 | I1 | I2 |
|---|---|---|---|---|---|---|
| Never offer | 430 / 336 / 94 | 322 / 200 / 122 | 430 / 21 / 409 | 322 / 1 / 321 | 106 / 54 / 52 | 106 / 14 / 92 |
| Always max | 343 / 343 / 0 | 213 / 213 / 0 | 35 / 35 / 0 | 6 / 6 / 0 | 79 / 79 / 0 | 48 / 48 / 0 |
| Max if over cap | 342 / 342 / 0 | 212 / 212 / 0 | 34 / 34 / 0 | 4 / 4 / 0 | 75 / 75 / 0 | 43 / 43 / 0 |
| Soft penalty | 346 / 338 / 8 | 230 / 211 / 19 | 79 / 37 / 42 | 30 / 6 / 24 | 84 / 72 / 13 | 59 / 44 / 15 |
| Full penalty Φ | 349 / 336 / 13 | 229 / 211 / 18 | 69 / 37 / 33 | 29 / 4 / 25 | 82 / 68 / 14 | 53 / 37 / 16 |
| Lagrangian | 347 / 338 / 9 | 224 / 212 / 12 | 58 / 37 / 21 | 25 / 6 / 19 | 85 / 71 / 14 | 57 / 44 / 14 |
| Action mask | 343 / 338 / 5 | 219 / 213 / 6 | 40 / 37 / 3 | 7 / 6 / 1 | 78 / 75 / 3 | 46 / 45 / 1 |
| Mask + lookahead | 343 / 337 / 6 | 219 / 210 / 9 | 44 / 37 / 7 | 10 / 5 / 5 | 78 / 65 / 12 | 48 / 39 / 9 |

**Table 4: Reproduction check against Abband Pashaki et al. (2026, Table 6). Combined load of homes 661, 3039 and 8565. PAR is the daily peak divided by the daily mean, averaged over days.**

| Load | Period | Avg daily peak (kW) | Mean load (kW) | PAR |
|---|---|---|---|---|
| Base paper, No DR | July 2018 (stated) | 11.89 | 6.46 | 1.84 |
| Base paper, CCRL-DR | July 2018 (stated) | 7.60 | 5.34 | 1.42 |
| This paper, no DR | Apr–Sep 2018 | 11.72 | 6.48 | 1.84 |
| This paper, no DR | July 2018 | 13.89 | 8.08 | 1.74 |
| A1, Action mask | July 2018 | 12.10 | 6.86 | 1.78 |
| A1, Soft penalty | July 2018 | 12.23 | 6.88 | 1.80 |
| A1, Full penalty Φ | July 2018 | 12.24 | 7.09 | 1.74 |
| A1, Max if over cap | July 2018 | 12.08 | 6.98 | 1.74 |
| A3, Action mask | July 2018 | 7.52 | 4.32 | 1.74 |
| A3, Soft penalty | July 2018 | 8.34 | 4.48 | 1.87 |
| A3, Full penalty Φ | July 2018 | 8.23 | 4.84 | 1.70 |
| A3, Max if over cap | July 2018 | 7.53 | 4.69 | 1.60 |

**Table 5a (Austin): kWh over the cap, violated hours and objective (SP profit + household gain, ¢; at ×10, in scaled ¢) per test month.**

| Method | A1 (×1): kWh over | A1 (×1): Violated h | A1 (×1): Objective | A2 (×1): kWh over | A2 (×1): Violated h | A2 (×1): Objective | A3 (×10): kWh over | A3 (×10): Violated h | A3 (×10): Objective | A4 (×10): kWh over | A4 (×10): Violated h | A4 (×10): Objective |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Never offer | 1,629.8 | 430.0 | 0 | 942.8 | 322.0 | 0 | 1,629.8 | 430.0 | 0 | 942.8 | 322.0 | 0 |
| Always max | 911.6 | 343.0 | 8,747 | 417.8 | 212.7 | 8,747 | 39.5 | 34.7 | 140,814 | 9.3 | 6.0 | 140,814 |
| Max if over cap | 910.8 | 341.7 | 7,881 | 414.9 | 212.3 | 7,526 | 38.8 | 33.7 | 126,646 | 8.0 | 4.3 | 117,363 |
| Soft penalty | 975.0 | 346.3 | 8,344 | 476.1 | 230.0 | 8,406 | 96.0 | 79.0 | 137,572 | 31.5 | 30.0 | 137,292 |
| Full penalty Φ | 988.2 | 349.3 | 7,601 | 480.0 | 229.3 | 7,286 | 81.0 | 69.3 | 128,852 | 29.4 | 29.0 | 120,719 |
| Lagrangian | 1,011.2 | 347.0 | 7,632 | 463.4 | 224.3 | 8,315 | 61.4 | 57.7 | 139,874 | 24.7 | 24.7 | 137,450 |
| Action mask | 939.9 | 343.0 | 8,374 | 443.4 | 218.7 | 8,283 | 40.0 | 39.7 | 138,131 | 7.9 | 7.0 | 138,338 |
| Mask + lookahead | 943.8 | 343.3 | 8,432 | 445.0 | 219.0 | 8,285 | 40.8 | 43.7 | 139,362 | 11.5 | 10.3 | 137,471 |

**Table 5b (Ithaca): kWh over the cap, violated hours and objective (SP profit + household gain, ¢; at ×10, in scaled ¢) per test month.**

| Method | I1 (×1): kWh over | I1 (×1): Violated h | I1 (×1): Objective | I2 (×10): kWh over | I2 (×10): Violated h | I2 (×10): Objective |
|---|---|---|---|---|---|---|
| Never offer | 166.7 | 105.7 | 0 | 166.7 | 105.7 | 0 |
| Always max | 113.2 | 79.4 | 397 | 48.4 | 48.0 | 9,371 |
| Max if over cap | 110.3 | 75.4 | 215 | 45.4 | 42.6 | 5,464 |
| Soft penalty | 119.2 | 84.4 | 338 | 61.3 | 58.6 | 8,173 |
| Full penalty Φ | 117.4 | 81.8 | 200 | 58.7 | 53.2 | 5,069 |
| Lagrangian | 122.0 | 84.8 | 312 | 59.8 | 57.4 | 8,158 |
| Action mask | 110.9 | 77.7 | 362 | 47.1 | 46.3 | 8,609 |
| Mask + lookahead | 106.7 | 77.9 | 357 | 45.4 | 48.3 | 8,331 |

**Table 6: Benefit-split ratio, SP profit ÷ household gain (0.41 = the SP keeps 41¢ per $1 of household gain; negative = the SP loses money). 'Never offer' has no gain to split.**

| Method | A1 | A2 | A3 | A4 | I1 | I2 |
|---|---|---|---|---|---|---|
| Never offer | – | – | – | – | – | – |
| Always max | 0.05 | 0.05 | 0.05 | 0.05 | -0.31 | -0.08 |
| Max if over cap | 0.05 | 0.06 | 0.05 | 0.06 | -0.43 | -0.20 |
| Soft penalty | 0.16 | 0.29 | 0.51 | 0.44 | -0.14 | 0.36 |
| Full penalty Φ | 0.30 | 0.21 | 0.49 | 0.44 | -0.26 | 0.24 |
| Lagrangian | 0.21 | 0.24 | 0.44 | 0.35 | -0.13 | 0.33 |
| Action mask | 0.42 | 0.41 | 0.41 | 0.43 | -0.12 | 0.24 |
| Mask + lookahead | 0.40 | 0.33 | 0.42 | 0.59 | -0.03 | 0.32 |

**Table 6 (detail): SP profit and household gain (¢; at ×10, scaled ¢) per test month.**

| Method | A1: SP profit | A1: HH gain | A2: SP profit | A2: HH gain | A3: SP profit | A3: HH gain | A4: SP profit | A4: HH gain | I1: SP profit | I1: HH gain | I2: SP profit | I2: HH gain |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Never offer | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Always max | 415 | 8,332 | 415 | 8,332 | 6,910 | 133,904 | 6,910 | 133,904 | -178 | 575 | -817 | 10,188 |
| Max if over cap | 374 | 7,507 | 413 | 7,113 | 6,406 | 120,239 | 6,478 | 110,885 | -164 | 378 | -1,349 | 6,813 |
| Soft penalty | 1,143 | 7,200 | 1,904 | 6,501 | 46,336 | 91,236 | 41,641 | 95,651 | -56 | 395 | 2,152 | 6,022 |
| Full penalty Φ | 1,739 | 5,863 | 1,266 | 6,020 | 42,613 | 86,239 | 37,158 | 83,561 | -69 | 270 | 968 | 4,101 |
| Lagrangian | 1,325 | 6,307 | 1,598 | 6,717 | 42,508 | 97,366 | 35,695 | 101,754 | -45 | 357 | 2,020 | 6,138 |
| Action mask | 2,480 | 5,894 | 2,414 | 5,869 | 40,397 | 97,734 | 41,797 | 96,541 | -49 | 410 | 1,680 | 6,929 |
| Mask + lookahead | 2,406 | 6,026 | 2,046 | 6,238 | 41,005 | 98,357 | 51,211 | 86,260 | -11 | 368 | 2,041 | 6,289 |

**Table A1: Accuracy of the masks' β estimates on the test month, 3 seeds. A home-day is estimated once the home has cut AC in response to an offer. The prior β̂ = 3.5 alone has a median error of about 1.35.**

| Run, method | Home-days estimated | |β̂ − β| median (mean) | Within 0.5 / 1.0 | AC cut predicted exactly | Mean cut error (kWh) |
|---|---|---|---|---|---|
| A3, action mask | 279/279 | 0.21 (0.55) | 70% / 83% | 92.8% of 5,744 | 0.043 |
| A3, mask + lookahead | 279/279 | 0.18 (0.53) | 72% / 83% | 92.5% of 5,716 | 0.044 |
| I2, action mask | 306/828 | 0.48 (0.84) | 51% / 70% | 96.2% of 6,719 | 0.015 |
| I2, mask + lookahead | 306/828 | 0.47 (0.81) | 53% / 71% | 95.9% of 6,379 | 0.016 |
