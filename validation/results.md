# Validation results

Produced by `python validation/run.py`. The pass rules of V1, V2, V3 and V5 were written into the design before the code.

## V1. Danfoss model against the application note's two examples
| junction cycle | note | this code | difference | within 2 % |
|---|---|---|---|---|
| 40 to 100 degC | 880,000 | 877,689 | -0.3% | pass |
| 90 to 150 degC | 260,000 | 262,107 | +0.8% | pass |

## V2. SKiM63 model against Sangwongwanich et al. 2018, Table IV
The paper does not print the bond-wire aspect ratio. Solving it from their Denmark row (yearly damage 0.0073) gives 0.049; with that, the Arizona row is 0.0353 against a published 0.0356 (-0.9%, pass).

Caveat: 0.049 is outside the model's stated range (0.19 to 0.42). With the 0.31 this tool uses, the same Denmark row gives 0.00023, 32 times less damage than published. The tool does not reproduce that paper's absolute lifetimes; V8 shows what the choice does to the ratios.

## V3. Series-system rule against the paper's four-device B10 (Table V)
| case | published | this code | within 1 year |
|---|---|---|---|
| Denmark, degradation | 66 | 65.4 | pass |
| Denmark, none | 53 | 53.0 | pass |
| Arizona, degradation | 13 | 12.7 | pass |
| Arizona, none | 6 | 6.1 | pass |

## V4. What the paper's "5 % variation" means
| 5 % read as | B10 (published 91) | B1 (published 52) |
|---|---|---|
| three standard deviations | 92.8 | 55.1 |
| 95 % interval | 75.5 | 34.1 |
| one standard deviation | 42.8 | 9.0 |

The tool uses the first reading, the only one close to the published pair.

## V5. Averaged loss formulas against a switch-by-switch simulation of one grid period
The simulation integrates conduction and charges each switching edge where it happens. It checks the averaging, not the datasheet switching energies, which both sides take as given.
| AC power | IGBT loss W, formula / simulation | diode loss W, formula / simulation | worst gap | within 0.5 % |
|---|---|---|---|---|
| 600 W | 1.617 / 1.617 | 0.312 / 0.312 | 0.01% | pass |
| 1500 W | 4.466 / 4.466 | 0.850 / 0.851 | 0.01% | pass |
| 3000 W | 10.345 / 10.345 | 1.933 / 1.934 | 0.01% | pass |

## V6. Stress test: what hourly data may hide
Every daylight hour is split into half an hour at 150 % and half at 50 % of its DC power, as if each hour were partly cloudy. This exaggerates on purpose.

| site | danfoss2024: ratio hourly / split | skim63: ratio hourly / split | danfoss2024: cap hourly / split | skim63: cap hourly / split |
|---|---|---|---|---|
| Jaisalmer | 1.68 / 1.34 | 1.54 / 1.24 | 88% / 96% | 88% / 96% |
| Ahmedabad | 1.34 / 1.21 | 1.24 / 1.11 | 92% / 97% | 93% / 98% |
| Chennai | 0.87 / 1.02 | 0.85 / 0.97 | no cap / 100% | no cap / no cap |
| Mumbai | 1.03 / 1.00 | 1.00 / 0.96 | 99% / no cap | 100% / no cap |
| New Delhi | 1.27 / 1.22 | 1.24 / 1.15 | 93% / 97% | 92% / 97% |
| Hyderabad | 1.09 / 1.12 | 1.03 / 1.04 | 97% / 98% | 99% / 99% |
| Leh | 0.87 / 0.61 | 1.57 / 1.05 | no cap / no cap | 90% / 99% |
| Shillong | 0.55 / 0.70 | 0.70 / 0.84 | no cap / no cap | no cap / no cap |

At Bengaluru itself, danfoss2024 damage rises by a factor of 2.4.
At Bengaluru itself, skim63 damage rises by a factor of 2.2.

## V7. Air temperature against station normals
The weather data is ERA5 reanalysis on a 0.25 degree grid, with air temperature moved to each site's height by Open-Meteo's 90 m terrain model. A second run shifts every site so its annual mean equals the station normal.

| site | mean used, degC | station normal | gap, K | danfoss2024: ratio as used / matched | skim63: ratio as used / matched |
|---|---|---|---|---|---|
| Jaisalmer | 26.9 | 27.5 | -0.6 | 1.68 / 1.67 | 1.54 / 1.54 |
| Ahmedabad | 27.4 | 27.8 | -0.4 | 1.34 / 1.33 | 1.24 / 1.24 |
| Chennai | 28.5 | 29.1 | -0.6 | 0.87 / 0.86 | 0.85 / 0.84 |
| Mumbai | 27.1 | 27.7 | -0.6 | 1.03 / 1.02 | 1.00 / 1.00 |
| New Delhi | 24.9 | 25.3 | -0.4 | 1.27 / 1.26 | 1.24 / 1.24 |
| Hyderabad | 26.6 | 27.0 | -0.4 | 1.09 / 1.07 | 1.03 / 1.03 |
| Bengaluru | 23.8 | 24.6 | -0.8 | 1.00 / 1.00 | 1.00 / 1.00 |
| Leh | 0.9 | 8.4 | -7.5 | 0.87 / 1.08 | 1.57 / 1.65 |
| Shillong | 16.9 | 17.1 | -0.2 | 0.55 / 0.54 | 0.70 / 0.70 |

## V8. Other design choices
Two variations, for skim63 only, test the 50 Hz cycles, which lie outside what it was fitted on: one stops the heating-time term at 0.07 s, its shortest fitted pulse, and one drops those cycles altogether (their swing is at most 13 K, far below the 64 K it was fitted from). The base case follows the published study in using 0.01 s.
Changes tried: heat sink for 100 degC, heat sink for 135 degC, array/inverter 1.0, array/inverter 1.4, 16 kHz switching, case-to-sink 1.0 K/W, aspect ratio 0.190, aspect ratio 0.420, aspect ratio 0.049, heating floor 0.07 s, no 50 Hz cycles (those after the case-to-sink change apply to skim63 only). Range of wear ratio over the base case and these changes:

| site | danfoss2024 range | skim63 range |
|---|---|---|
| Jaisalmer | 1.60 to 1.78 | 1.47 to 1.60 |
| Ahmedabad | 1.21 to 1.41 | 1.15 to 1.28 |
| Chennai | 0.70 to 0.95 | 0.71 to 0.92 |
| Mumbai | 0.90 to 1.04 | 0.89 to 1.04 |
| New Delhi | 1.17 to 1.34 | 1.18 to 1.28 |
| Hyderabad | 0.97 to 1.13 | 0.94 to 1.05 |
| Leh | 0.75 to 1.30 | 1.36 to 2.36 |
| Shillong | 0.48 to 0.60 | 0.63 to 0.75 |

## V9. Design choices and stress tests together
Lowest and highest value over both lifetime models and every run in V6, V7 and V8.

| site | wear ratio | against Bengaluru | parity cap | yearly energy given up |
|---|---|---|---|---|
| Jaisalmer | 1.24 to 1.78 | faster in every run | 73% to 96% | 1.8% to 4.4% |
| Ahmedabad | 1.11 to 1.41 | faster in every run | 78% to 98% | 0.8% to 2.0% |
| Chennai | 0.70 to 1.02 | depends on the assumptions | 100% to no cap | 0.0% to 0.1% |
| Mumbai | 0.89 to 1.04 | depends on the assumptions | 98% to no cap | 0.0% to 0.2% |
| New Delhi | 1.15 to 1.34 | faster in every run | 78% to 97% | 0.7% to 1.9% |
| Hyderabad | 0.94 to 1.13 | depends on the assumptions | 96% to no cap | 0.0% to 0.7% |
| Leh | 0.61 to 2.36 | depends on the assumptions | 76% to no cap | 0.0% to 7.0% |
| Shillong | 0.48 to 0.84 | slower in every run | no cap | none |

Runs per site: 23.

## V10. What the unprinted aspect ratio changes
| aspect ratio | skim63 B10 at Bengaluru, years |
|---|---|
| 0.310 | 93.1 |
| 0.049 | 5.4 |

Between the two, no site ratio moves by more than 5.3%.

## V11. What a sunlight error would change
The wear ratio compares two sites, so an error in one site's sunlight data carries straight into it. Each site's array power is taken 10 % lower and 10 % higher while Bengaluru is left as it is. Ten percent is a round stress value: against 27 India Meteorological Department stations ERA5 sunlight has a mean bias of -0.8 % and a root-mean-square error of 20.8 W/m2 (Jadhav et al., Atmosphere 2025, 10.3390/atmos16080957).

| site | ratio with 10 % less sunlight | with 10 % more | every run, V6 to V11 | against Bengaluru |
|---|---|---|---|---|
| Jaisalmer | 1.08 to 1.09 | 1.91 to 1.99 | 1.08 to 1.99 | faster in every run |
| Ahmedabad | 0.82 to 0.83 | 1.54 to 1.62 | 0.82 to 1.62 | not settled |
| Chennai | 0.50 to 0.50 | 1.17 to 1.18 | 0.50 to 1.18 | not settled |
| Mumbai | 0.63 to 0.63 | 1.26 to 1.30 | 0.63 to 1.30 | not settled |
| New Delhi | 0.79 to 0.84 | 1.54 to 1.60 | 0.79 to 1.60 | not settled |
| Hyderabad | 0.67 to 0.68 | 1.31 to 1.38 | 0.67 to 1.38 | not settled |
| Leh | 0.69 to 1.25 | 0.95 to 1.79 | 0.61 to 2.36 | not settled |
| Shillong | 0.33 to 0.46 | 0.73 to 0.89 | 0.33 to 0.89 | slower in every run |

