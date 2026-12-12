# paritycap: design

Date: 12 December 2026, written before the code; updated where the build changed it.

## Intent

A tool that takes a site's weather and answers a design question for a small PV inverter: how much faster do
its transistors age here than at a mild reference site, and what AC power limit would make them age no faster?

## What exists already (checked 12 December 2026)

- Single-site mission-profile lifetime studies, several of them Indian. The closest is Kshatri et al., PLoS ONE
  2026 (10.1371/journal.pone.0346925): 3 kW inverter at Narsapur, Foster network, rainflow, Bayerer model,
  Monte Carlo, B10. It names a comparison across climatic zones as future work.
- Public code that chains losses, a thermal network, rainflow and a lifetime model:
  venu131995/power-module-thermal-lifetime (Swiss weather, one site) and
  AnirudhKatoch/Electro-Thermal-Lifetime-Assessment-for-Inverter-Semiconductors-IGBTs-and-Diodes.
  So the pipeline itself is not new.
- No tool or paper found that inverts the model to give a power limit matching a reference site. A few web and GitHub
  searches, so "not found", not "does not exist".

## Approaches

1. Multi-zone lifetime table only. Smallest, but it repeats a known method on more sites.
2. Table plus a parity cap (chosen): for each site, the largest AC power limit at which yearly damage is no
   higher than at the reference site, and the energy that limit costs. It rests on damage ratios, which are far
   less uncertain than absolute lifetimes.
3. A controller that curtails only when damage accrues too fast. More inventive, but it needs much more
   validation, and mission-profile-based power limiting is already published (Sangwongwanich et al., IEEE TIA,
   10.1109/TIA.2019.2947227, listing only). Not chosen.

## Model

| Part | Choice | Source |
|---|---|---|
| Weather | ERA5 reanalysis (0.25 degree) from the Open-Meteo archive API, 2019 to 2023, UTC: GHI, DNI, diffuse, air temperature, 10 m wind taken to 2 m | Irradiance is the mean of the hour before each stamp, temperature and wind are values at the stamp (Open-Meteo documentation); wind by FAO-56 eq. 47. Checked: the March GHI centroid for Delhi is 6.95 h UTC against 7.00 h from the sun's position |
| Sites | Jaisalmer, Ahmedabad (hot and dry); Chennai, Mumbai (warm and humid); New Delhi, Hyderabad (composite); Bengaluru (temperate, reference); Leh, Shillong (cold) | ECBC 2017, Table 11-1 |
| Plane of array | pvlib, isotropic sky, tilt = latitude, facing south, albedo 0.2 | assumption |
| PV array | PVWatts DC with Faiman cell temperature, DC/AC 1.25, -0.4 %/K, efficiency 0.97 to AC | assumptions |
| Inverter | 3 kW single-phase full bridge, 230 V, 400 V DC link, 8 kHz, unity power factor | assumptions; 400 V matches the datasheet test voltage |
| Device | Infineon IKW30N60H3 (IGBT and diode in one TO-247) | datasheet Rev. 2.2 |
| Conduction | 125 degC: IGBT 1.04 V + 39 mOhm x i; diode 1.14 V + 35 mOhm x i | datasheet Fig. 8 (15 and 30 A), diode table (15 A) and Fig. 28 (30 A) |
| Switching | Eon + Eoff 1.61 mJ at 30 A, 400 V, 125 degC; diode recovery Qrr x V / 4 with Qrr 0.83 uC at 15 A | datasheet tables at 25 and 175 degC, interpolated |
| Junction-case | Rth 0.8 K/W (IGBT), 1.9 K/W (diode), 4- and 6-stage Foster tables | datasheet Figs. 21 and 22 |
| Sink | case to sink 0.5 K/W per package; shared sink sized so the IGBT is at 120 degC at rated power and 45 degC air | pad value assumed; sizing rule from Sangwongwanich et al. 2018 |
| Junction temperature | quasi-steady each hour; 50 Hz ripple from the Foster network | sink time constants are under an hour |
| Cycles | ASTM E1049 rainflow (rainflow 3.3.0) on the hourly series, plus 50 Hz cycles counted separately | |
| Lifetime model A | Semikron Danfoss AN 21-001 rev. 02 (2024), baseplate constants, with its low-swing extension | note's Table 1 |
| Lifetime model B | SKiM63-type form as tabulated by Sangwongwanich et al. 2018 (10.1109/TPEL.2017.2678169) | paper's Table III |
| Bond-wire aspect ratio | 0.31. The paper does not print it; it is chosen inside the stated 0.19 to 0.42 | V2 and V8 show what it changes |
| Diode thickness factor | 0.65 on the diode's cycles in model A. It cancels in site ratios and only moves B10 | AN 21-001, section 2.5 |
| Damage | Miner's rule; years = 1 / yearly damage | |
| Spread | 10,000 samples, normal variation on model constants and stresses, same draws for every site; two-parameter Weibull fit; B10 for one device and for 4 IGBTs + 4 diodes in series | published practice (both papers above) |
| Parity cap | largest cap c in [0.05, 1] at which neither the IGBT nor the diode takes more damage than at the reference at full power; "not reachable" if even 0.05 is above | bisection |

## Validation, pass rules fixed before any code

- V1. Model A reproduces the note's two examples: 880,000 cycles for 40 to 100 degC and 260,000 for 90 to
  150 degC, within 2 %.
- V2. Model B with the paper's static values: with the aspect ratio solved from the Denmark row (yearly damage
  0.0073), the Arizona row is predicted within 5 % of 0.0356.
- V3. Series rule: component B10 and B1 give a Weibull shape whose 4-device B10 matches the paper's system
  values (66, 53, 13, 6 years) within 1 year.
- V4. Monte Carlo on the paper's Denmark static values: report which meaning of "5 % variation" reproduces
  B10 = 91 and B1 = 52 years; the tool uses that meaning.
- V5. Averaged loss formulas against a switch-level simulation of one grid period, within 0.5 %.
- V6. Sub-hour clouds (stress test, reported, no pass rule): split each daylight hour into clear and cloudy
  stretches with the same mean sunlight and report the change in damage.

Added while building:

- Open-Meteo moves ERA5 air temperature from the grid cell's height to the site's with a 90 m terrain model. V7
  compares the result with station normals.
- V8 repeats the ratios under other design choices, and V9 reports each site's full range over every run. V10 shows what the
  unprinted aspect ratio changes.
- V11 takes each site's array power 10 % lower and 10 % higher, because an error in one site's sunlight data carries
  straight into its ratio.

## Limits known in advance

Hourly weather misses fast cloud cycles. Losses are taken at 125 degC with no electro-thermal loop. Only the
transistor and diode are modelled; capacitors often fail first. The lifetime models were fitted on power
modules, not on a discrete TO-247. No hardware data. Absolute years are indicative; ratios are the result.

## Code layout

`paritycap/`: `weather.py` (fetch, cache), `inverter.py` (array, losses, junction temperature),
`lifetime.py` (both models, rainflow, ripple), `spread.py` (Monte Carlo, Weibull), `study.py` (sites, parity
cap), `cli.py`, `plots.py`. `tests/`, `validation/`, `data/` (the fetched weather), `examples/` (results).
