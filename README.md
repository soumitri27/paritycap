# paritycap

paritycap estimates how much faster the transistors in a small solar inverter wear out from heating and cooling at one Indian site than at another, and finds the AC power limit that would even them out. It takes five years of hourly ERA5 weather for a point, from the Open-Meteo archive, runs it through a 3 kW single-phase inverter built around one datasheet transistor, counts the thermal cycles and applies two published lifetime models.

Chaining weather, losses, a thermal network, cycle counting and a lifetime model is established practice, and public code already does it. What I did not find elsewhere, in a few web and GitHub searches on 12 December 2026, is the last step: a comparison across India's climate zones and, for each site, the power cap that brings its wear rate back to that of a mild reference site, Bengaluru, with the energy that cap costs.

## What it found

The wear ratio is how much faster the worse of the inverter's two kinds of die, IGBT or diode, ages at a site than in Bengaluru. The parity cap is the largest AC power limit at which that ratio is not above one. The table gives the lowest and highest value over both lifetime models and every variation tried: other heat sinks, array sizes, switching frequency, case-to-sink resistance, bond-wire shape and shortest pulse length, leaving out the 50 Hz cycles, a partly cloudy stress test, and air temperature matched to station records. "No cap" means the site needs none.

| site | wear ratio | against Bengaluru | parity cap | yearly energy given up |
|---|---|---|---|---|
| Jaisalmer | 1.24 to 1.78 | faster in every run | 73% to 96% | 1.8% to 4.4% |
| Ahmedabad | 1.11 to 1.41 | faster in every run | 78% to 98% | 0.8% to 2.0% |
| Chennai | 0.70 to 1.02 | depends on the assumptions | about 100% to no cap | 0.0% to 0.1% |
| Mumbai | 0.89 to 1.04 | depends on the assumptions | 98% to no cap | 0.0% to 0.2% |
| New Delhi | 1.15 to 1.34 | faster in every run | 78% to 97% | 0.7% to 1.9% |
| Hyderabad | 0.94 to 1.13 | depends on the assumptions | 96% to no cap | 0.0% to 0.7% |
| Leh | 0.61 to 2.36 | depends on the assumptions | 76% to no cap | 0.0% to 7.0% |
| Shillong | 0.48 to 0.84 | slower in every run | no cap | none |

These ranges take the weather data's sunlight as correct, and the ratio is sensitive to it. Taking one site's array power 10 % lower, as a stand-in for a sunlight error of that size, lowers its ratio by 20 to 40 %; taking it 10 % higher raises the ratio by 10 to 40 %. An error at Bengaluru would move every ratio the other way. Allowing for such an error, only Jaisalmer is still faster than Bengaluru in every run (1.08 to 1.99) and only Shillong still slower (0.33 to 0.89).

- Jaisalmer, Ahmedabad and New Delhi wear the transistors faster than Bengaluru in every design variation, the cloud split and the temperature check, by 1.1 to 1.8 times. Capping the inverter to even that out costs 0.7 to 4.4 % of the year's energy. In the base case the cap is 88 % of rating at Jaisalmer and 92 to 93 % at Ahmedabad and New Delhi. Over all these runs it ranges from 73 to 98 %, so work it out for your own design.
- Shillong ages slower than Bengaluru in every run.
- Chennai, Mumbai and Hyderabad stay between 0.70 and 1.13, and which side of Bengaluru they fall on depends on the assumptions. Leh ranges from 0.61 to 2.36 times.

In the base case the two lifetime models agree to within 9 % at the seven warmer sites. They part at the two cold ones: Leh comes out at 0.87 with the Danfoss model and 1.57 with SKiM63, Shillong at 0.55 and 0.70. The Danfoss model depends far more on mean temperature (activation energy 0.28 eV against 0.066 eV), while SKiM63 puts 44 to 55 % of its damage on the small 50 Hz cycles (Danfoss: 1 to 3 %).

![Die ageing rate against Bengaluru, and the energy given up at the parity cap, for each site and both lifetime models, base case](examples/study.png)

Weather data by [Open-Meteo.com](https://open-meteo.com/).

The absolute lifetimes are not the result. In Bengaluru the B10 life of four IGBTs and four diodes in series comes out at 190 years with the Danfoss model and 93 with SKiM63, and the second drops to 5 years with the aspect ratio that reproduces the published study. Neither counts cloud cycles shorter than an hour, and capacitors, which often fail first, are not modelled.

## Install

Python 3.11 or later (tested with 3.13). From a clone of the repository:

```
python -m venv .venv
.venv\Scripts\activate            # Windows; on Linux or macOS: source .venv/bin/activate
pip install -e ".[test]"
python -m pytest -q
```

## Use

```
paritycap study                                  # nine sites, both models, a few minutes: examples/
paritycap site Jaisalmer                         # one study site: a verdict and out/jaisalmer.png
paritycap site Pune --lat 18.52 --lon 73.86      # any point; downloads its weather once into data/
python validation/run.py                         # every check, several minutes: validation/results.md
```

The nine sites' weather is committed in `data/`, so the study and the validation run offline. A new site is downloaded from Open-Meteo's free API, which is for non-commercial use.

## How it works

| Step | What is used |
|---|---|
| Weather | ERA5 reanalysis, hourly, 2019 to 2023, from the Open-Meteo archive: sunlight, air temperature moved to the site's height with a 90 m terrain model, and wind brought from 10 m to 2 m with the FAO-56 formula |
| Array | pvlib with an isotropic sky, facing south at a tilt equal to the latitude, Faiman cell temperature, PVWatts DC, array 1.25 times the inverter rating |
| Inverter | 3 kW, 230 V, 400 V DC link, 8 kHz sine-PWM full bridge, unity power factor |
| Transistor and diode | Infineon IKW30N60H3 datasheet: conduction and switching losses at 125 degC and the junction-to-case Foster networks |
| Heat sink | One shared sink, sized so the IGBT reaches 120 degC at rated power in 45 degC air |
| Cycles | Rainflow counting (ASTM E1049) of the hourly junction temperature, plus one cycle in every 50 Hz period |
| Lifetime | Semikron Danfoss application note AN 21-001 rev. 02, and the SKiM63 model as tabulated by Sangwongwanich et al.; Miner's rule |
| Spread | 10,000 draws with every fitted model constant and every stress varied (5 % taken as three standard deviations), Weibull fit |

The design and the reasons for each choice are in [docs/design.md](docs/design.md).

## Validation

| Check | Result |
|---|---|
| Danfoss model against the application note's two worked examples | within 1 % |
| SKiM63 model: the Arizona row of a published table predicted from its Denmark row | within 1 %, but only with an aspect ratio of 0.049, outside the model's stated range. The paper does not print the value it used, and this tool uses 0.31 |
| Four devices in series against the published system B10 | within 1 year |
| Which reading of "5 % variation" comes closest to the published B10 and B1, at the aspect ratio of 0.049 | three standard deviations: 92.8 and 55.1 years against 91 and 52 |
| Loss formulas against a simulation that charges every switching edge | within 0.01 %. This checks the averaging, not the datasheet switching energies |

Full output, including the two stress tests (partly cloudy hours and a sunlight error), the temperature check and the design variations, is in [validation/results.md](validation/results.md). Nothing has been compared with hardware.

## Limits

- Hourly weather misses fast clouds. When every daylight hour is split into a sunny and a cloudy half, damage in Bengaluru rises 2.2 to 2.4 times and some ratios move a lot: Chennai goes from 0.87 to 1.02 with the Danfoss model, Leh from 1.57 to 1.05 with SKiM63.
- The weather is a reanalysis on a 0.25 degree grid, not a measurement at the site. Its mean air temperature is 0.2 to 0.8 K below the station normal at eight sites and 7.5 K below it at Leh; shifting Leh to match moves its Danfoss ratio from 0.87 to 1.08.
- Sunlight was not checked at these nine places. Against 27 India Meteorological Department stations over 1985 to 2020, ERA5 has a mean bias of -0.8 % and a root-mean-square error of 20.8 W/m2 ([Jadhav et al. 2025](https://doi.org/10.3390/atmos16080957)), and a national figure says little about one town.
- Both lifetime models are extrapolated here. They were fitted on power modules, not on a discrete TO-247 package, with heating pulses of about a minute at most, not cycles that last hours. The 50 Hz ripple, 13 K at most, is far below the swings they were fitted on, yet it makes about half of the damage in SKiM63.
- Losses are taken at 125 degC, with no electro-thermal loop.
- The SKiM63 model needs the bond-wire aspect ratio, which the paper does not print. The 0.049 that reproduces its numbers shortens B10 about 17 times but moves the site ratios by at most 5.3 %.
- Only the IGBT and diode dies are modelled. Capacitors, fans and the solder under the package are not.
- The 0.65 thickness factor for the diode in the Danfoss model is the note's figure for its own diodes, applied here to another maker's. It cancels in the site ratios.
- The Danfoss cycle numbers are a 15 % failure point. The B10 this tool prints adds parameter spread on top of that, so it is not a calibrated B10.
- One transistor and one inverter design. The design variations moved the ratios by at most 19 %, except at Leh, where they moved by up to 50 %. Another transistor was not tried.

## Related work

- Kshatri et al., "Reliability-oriented performance evaluation of PV inverters using wide bandgap semiconductors", PLoS ONE 2026, [10.1371/journal.pone.0346925](https://doi.org/10.1371/journal.pone.0346925). The closest study: one site in Telangana with one-minute data. It names other sites and climate zones as future work.
- Sangwongwanich, Yang, Sera and Blaabjerg, "Lifetime Evaluation of Grid-Connected PV Inverters Considering Panel Degradation Rates and Installation Sites", IEEE Transactions on Power Electronics 2018, [10.1109/TPEL.2017.2678169](https://doi.org/10.1109/TPEL.2017.2678169). The mission-profile method and the SKiM63 constants used here.
- Sangwongwanich, Yang, Sera and Blaabjerg, "Mission Profile-Oriented Control for Reliability and Lifetime of Photovoltaic Inverters", IEEE Transactions on Industry Applications, [10.1109/TIA.2019.2947227](https://doi.org/10.1109/TIA.2019.2947227). Limiting power for lifetime inside the controller; I saw its listing only.
- [venu131995/power-module-thermal-lifetime](https://github.com/venu131995/power-module-thermal-lifetime): the same kind of chain for a liquid-cooled inverter on six years of Swiss weather. It reports that published lifetime models differ by about 2,400 times on the same design.
- [AnirudhKatoch/Electro-Thermal-Lifetime-Assessment-for-Inverter-Semiconductors-IGBTs-and-Diodes](https://github.com/AnirudhKatoch/Electro-Thermal-Lifetime-Assessment-for-Inverter-Semiconductors-IGBTs-and-Diodes): electro-thermal lifetime code from the Technical University of Munich.

No code was copied from either repository.

## Licence and data

The code is under the MIT licence.

Weather data by [Open-Meteo.com](https://open-meteo.com/) ([Zippenfenig 2023](https://doi.org/10.5281/zenodo.7970649)), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The files in `data/` were downloaded on 13 December 2026 and modified: each hour takes its sunlight from the time stamp that closes it, temperature and wind are averaged over the hour, wind is brought to 2 m, and values are rounded. The underlying data is ERA5 reanalysis, © European Centre for Medium-Range Weather Forecasts (ECMWF), 2026, licensed under CC BY 4.0 ([Hersbach et al. 2023](https://doi.org/10.24381/cds.adbb2d47)). Neither ECMWF nor Open-Meteo endorses this work.

Climate types are from the Energy Conservation Building Code 2017 (Bureau of Energy Efficiency, India), Table 11-1.
