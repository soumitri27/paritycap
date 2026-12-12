"""PV array, inverter losses and transistor junction temperature.

Device values are for the Infineon IKW30N60H3 (datasheet Rev. 2.2), taken at 125 degC.
"""
from dataclasses import dataclass

import numpy as np
import pvlib


@dataclass(frozen=True)
class Device:
    vce0: float = 1.04          # V,   IGBT, from Fig. 8 at 15 A (1.63 V) and 30 A (2.22 V)
    rce: float = 0.0393         # ohm
    vf0: float = 1.14           # V,   diode, 1.67 V at 15 A (table) and 2.20 V at 30 A (Fig. 28)
    rf: float = 0.0353          # ohm
    e_sw: float = 1.607e-3      # J,   Eon + Eoff at i_sw and v_ref, interpolated 25 to 175 degC
    i_sw: float = 30.0          # A
    qrr: float = 0.827e-6       # C,   diode recovery charge at i_rr, interpolated
    i_rr: float = 15.0          # A
    v_ref: float = 400.0        # V
    # Junction-to-case Foster networks, datasheet Figs. 21 and 22 (K/W and s).
    r_igbt: tuple = (0.05279329, 0.1938242, 0.2577884, 0.2956575)
    tau_igbt: tuple = (6.5e-5, 4.7e-4, 6.1e-3, 0.06477749)
    r_diode: tuple = (0.03699993, 0.2369531, 0.5871755, 0.5383902, 0.4303575, 0.06991293)
    tau_diode: tuple = (7.4e-6, 7.2e-5, 4.9e-4, 3.9e-3, 0.02552312, 0.1109614)
    r_case_sink: float = 0.5    # K/W per package, insulating pad (assumed)


@dataclass(frozen=True)
class Inverter:
    rated_w: float = 3000.0
    v_rms: float = 230.0
    v_dc: float = 400.0
    f_sw: float = 8000.0
    f_grid: float = 50.0
    dc_ac: float = 1.25         # PV array watts per inverter watt
    efficiency: float = 0.97    # DC to AC
    tj_design: float = 120.0    # IGBT junction at rated power and ta_design; sizes the heat sink
    ta_design: float = 45.0
    switches: int = 4           # IGBT and diode packages sharing the sink


def array_power(weather, latitude, longitude, inverter, tilt=None):
    """DC power of a south-facing array, hour by hour (W)."""
    tilt = abs(latitude) if tilt is None else tilt
    middle = weather.index + (weather.index[1] - weather.index[0]) / 2
    sun = pvlib.solarposition.get_solarposition(middle, latitude, longitude)
    irradiance = pvlib.irradiance.get_total_irradiance(
        tilt, 180 if latitude >= 0 else 0,
        sun["apparent_zenith"].to_numpy(), sun["azimuth"].to_numpy(),
        weather["dni"].to_numpy(), weather["ghi"].to_numpy(), weather["dhi"].to_numpy(),
        albedo=0.2, model="isotropic",
    )
    poa = np.nan_to_num(np.asarray(irradiance["poa_global"], dtype=float)).clip(0)
    cell = pvlib.temperature.faiman(poa, weather["temp_air"].to_numpy(), weather["wind"].to_numpy())
    return pvlib.pvsystem.pvwatts_dc(poa, cell, inverter.dc_ac * inverter.rated_w, -0.004).clip(0)


def ac_power(dc, inverter, cap=1.0):
    """AC output after efficiency and clipping at cap x rating (W)."""
    return np.minimum(np.asarray(dc) * inverter.efficiency, cap * inverter.rated_w)


def device_losses(p_ac, inverter, device):
    """Mean loss of one IGBT and one diode in a sine-PWM full bridge at unity power factor (W)."""
    peak = np.sqrt(2) * np.asarray(p_ac, dtype=float) / inverter.v_rms
    m = np.sqrt(2) * inverter.v_rms / inverter.v_dc
    scale = inverter.f_sw * inverter.v_dc / device.v_ref * peak / np.pi
    igbt = (device.vce0 * peak * (1 / (2 * np.pi) + m / 8)
            + device.rce * peak**2 * (1 / 8 + m / (3 * np.pi))
            + scale * device.e_sw / device.i_sw)
    diode = (device.vf0 * peak * (1 / (2 * np.pi) - m / 8)
             + device.rf * peak**2 * (1 / 8 - m / (3 * np.pi))
             + scale * device.qrr * device.v_ref / 4 / device.i_rr)
    return igbt, diode


def sink_resistance(inverter, device):
    """Shared sink resistance that puts the IGBT at tj_design at rated power (K/W)."""
    igbt, diode = device_losses(inverter.rated_w, inverter, device)
    spare = (inverter.tj_design - inverter.ta_design
             - igbt * sum(device.r_igbt) - (igbt + diode) * device.r_case_sink)
    return float(spare / (inverter.switches * (igbt + diode)))


def junction_temperatures(p_ac, t_air, inverter, device):
    """Steady IGBT and diode junction temperatures for each hour (degC)."""
    igbt, diode = device_losses(p_ac, inverter, device)
    sink = np.asarray(t_air) + inverter.switches * (igbt + diode) * sink_resistance(inverter, device)
    case = sink + (igbt + diode) * device.r_case_sink
    return case + igbt * sum(device.r_igbt), case + diode * sum(device.r_diode)


def _periodic_swing(power, resistances, taus, period):
    """Peak-to-peak junction temperature of a Foster network under a repeating power waveform."""
    steps = power.shape[-1]
    total = np.zeros_like(power)
    for r, tau in zip(resistances, taus):
        a = np.exp(-period / steps / tau)
        drive = r * (1 - a) * power
        # value at the start of the period once the response repeats
        state = drive @ (a ** np.arange(steps - 1, -1, -1)) / (1 - a**steps)
        for k in range(steps):
            state = a * state + drive[..., k]
            total[..., k] += state
    return total.max(axis=-1) - total.min(axis=-1)


def ripple(p_ac, inverter, device, steps=400, levels=61):
    """Junction temperature swing at grid frequency for the IGBT and the diode (K)."""
    p_ac = np.asarray(p_ac, dtype=float)
    top = max(float(p_ac.max(initial=0.0)), 1.0)
    grid = np.linspace(0.0, top, levels)
    peak = (np.sqrt(2) * grid / inverter.v_rms)[:, None]
    theta = (np.arange(steps) + 0.5) / steps * 2 * np.pi
    sine = np.where(theta < np.pi, np.sin(theta), 0.0)  # each device carries current for half a period
    m = np.sqrt(2) * inverter.v_rms / inverter.v_dc
    current = peak * sine
    switching = inverter.f_sw * inverter.v_dc / device.v_ref * current
    igbt = (0.5 * (1 + m * sine) * (device.vce0 + device.rce * current) * current
            + switching * device.e_sw / device.i_sw)
    diode = (0.5 * (1 - m * sine) * (device.vf0 + device.rf * current) * current
             + switching * device.qrr * device.v_ref / 4 / device.i_rr)
    period = 1 / inverter.f_grid
    swing_igbt = _periodic_swing(igbt, device.r_igbt, device.tau_igbt, period)
    swing_diode = _periodic_swing(diode, device.r_diode, device.tau_diode, period)
    return np.interp(p_ac, grid, swing_igbt), np.interp(p_ac, grid, swing_diode)
