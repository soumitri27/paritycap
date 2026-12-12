import numpy as np
import pandas as pd
import pvlib
import pytest

from paritycap import inverter as inv

D, I = inv.Device(), inv.Inverter()


def switch_level_losses(p_ac, n=4_000_000):
    """Brute force over one grid period: compare a sine reference with the triangle carrier, integrate the
    conduction loss and charge every switching edge where it happens."""
    theta = (np.arange(n) + 0.5) / n * 2 * np.pi
    current = np.sqrt(2) * p_ac / I.v_rms * np.sin(theta)
    m = np.sqrt(2) * I.v_rms / I.v_dc
    phase = (theta / (2 * np.pi) * I.f_sw / I.f_grid) % 1
    upper_on = m * np.sin(theta) > 4 * np.abs(phase - 0.5) - 1
    a = np.abs(current)
    igbt = np.mean(upper_on * (current > 0) * (D.vce0 + D.rce * a) * a)
    diode = np.mean(upper_on * (current < 0) * (D.vf0 + D.rf * a) * a)
    edge = np.diff(upper_on.astype(np.int8), append=np.int8(upper_on[0]))
    # the IGBT pays half of Eon + Eoff at each of its edges; the diode pays its recovery energy when the
    # other switch turns on and forces it off
    igbt_events = a[(edge != 0) & (current > 0)].sum() * D.e_sw / 2 / D.i_sw
    diode_events = a[(edge == -1) & (current < 0)].sum() * D.qrr * D.v_ref / 4 / D.i_rr
    per_second = I.v_dc / D.v_ref * I.f_grid
    return igbt + igbt_events * per_second, diode + diode_events * per_second


@pytest.mark.parametrize("p_ac", [600.0, 3000.0])
def test_averaged_losses_match_switch_level_simulation(p_ac):
    averaged = inv.device_losses(p_ac, I, D)
    simulated = switch_level_losses(p_ac)
    assert averaged[0] == pytest.approx(simulated[0], rel=5e-3)
    assert averaged[1] == pytest.approx(simulated[1], rel=5e-3)


def test_no_power_no_loss_and_junction_at_air_temperature():
    igbt, diode = inv.junction_temperatures(np.array([0.0]), np.array([31.0]), I, D)
    assert igbt[0] == pytest.approx(31.0) and diode[0] == pytest.approx(31.0)


def test_sink_is_sized_for_the_design_point():
    igbt, diode = inv.junction_temperatures(np.array([I.rated_w]), np.array([I.ta_design]), I, D)
    assert igbt[0] == pytest.approx(I.tj_design)
    assert diode[0] < igbt[0]
    assert 0.3 < inv.sink_resistance(I, D) < 3.0


def test_foster_tables_add_up_to_the_datasheet_resistance():
    assert sum(D.r_igbt) == pytest.approx(0.80, abs=1e-3)
    assert sum(D.r_diode) == pytest.approx(1.90, abs=2e-3)


def test_ac_power_is_clipped_at_the_cap():
    dc = np.array([0.0, 500.0, 10_000.0])
    out = inv.ac_power(dc, I, cap=0.8)
    assert out.tolist() == [0.0, pytest.approx(500 * I.efficiency), pytest.approx(0.8 * I.rated_w)]


def test_ripple_is_positive_under_load_and_zero_at_rest():
    igbt, diode = inv.ripple(np.array([0.0, 1500.0, 3000.0]), I, D)
    assert igbt[0] == 0 and diode[0] == 0
    assert 0 < igbt[1] < igbt[2] < 20


def test_solar_noon_at_delhi_matches_the_time_stamp_check():
    times = pd.date_range("2023-03-10 05:00", "2023-03-10 09:00", freq="1min", tz="UTC")
    zenith = pvlib.solarposition.get_solarposition(times, 28.61, 77.21)["apparent_zenith"]
    noon = zenith.idxmin()
    assert noon.hour == 7 and noon.minute <= 8


def test_plane_of_array_power_peaks_near_noon():
    times = pd.date_range("2023-03-10", periods=24, freq="1h", tz="UTC")
    frame = pd.DataFrame({"ghi": 0.0, "dni": 0.0, "dhi": 0.0, "temp_air": 25.0, "wind": 2.0}, index=times)
    frame.loc[times[1:12], ["ghi", "dni", "dhi"]] = [500.0, 600.0, 100.0]
    dc = inv.array_power(frame, 28.61, 77.21, I)
    assert int(np.argmax(dc)) in (6, 7)
    assert dc[20] == 0


def test_periodic_swing_matches_a_long_brute_force_run():
    steps, period = 200, 0.02
    power = 30 * np.clip(np.sin((np.arange(steps) + 0.5) / steps * 2 * np.pi), 0, None)
    resistances, taus = (0.1, 0.4), (0.002, 0.05)
    a, state, last = np.exp(-period / steps / np.array(taus)), np.zeros(2), []
    for cycle in range(200):
        for k in range(steps):
            state = a * state + np.array(resistances) * (1 - a) * power[k]
            if cycle == 199:
                last.append(state.sum())
    swing = inv._periodic_swing(power[None, :], resistances, taus, period)[0]
    assert swing == pytest.approx(max(last) - min(last), rel=1e-6)
