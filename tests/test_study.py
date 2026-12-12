import numpy as np
import pytest

from paritycap import inverter as inv
from paritycap import study

D, I = inv.Device(), inv.Inverter()


def toy(days=30, night=20.0, day=30.0, peak=3600.0):
    """Identical clear days: a half-sine of DC power and air temperature."""
    hour = np.arange(24 * days) % 24
    sun = np.clip(np.sin((hour - 1) / 12 * np.pi), 0, None)
    return peak * sun, night + (day - night) * sun


def years(series):
    return len(series[0]) / study.HOURS_PER_YEAR


def damage_of(series, cap=1.0):
    return study.yearly_damage("danfoss2024", study.thermal_cycles(*series, I, D, cap), years(series))


def cap_of(series, reference):
    return study.parity_cap("danfoss2024", *series, reference, I, D, years(series))


def test_a_site_compared_with_itself_has_wear_one_and_needs_no_cap():
    reference = damage_of(toy())
    assert study.wear_ratio(reference, reference) == 1.0
    assert cap_of(toy(), reference) == 1.0


def test_a_hotter_site_gets_a_cap_that_restores_parity():
    reference = damage_of(toy())
    hot = toy(night=24.0, day=42.0)
    assert study.wear_ratio(damage_of(hot), reference) > 1
    cap = cap_of(hot, reference)
    assert 0.05 < cap < 1
    assert study.wear_ratio(damage_of(hot, cap), reference) <= 1
    assert study.wear_ratio(damage_of(hot, cap + 0.005), reference) > 1


def test_parity_is_unreachable_when_the_weather_alone_is_harsher():
    reference = damage_of(toy(night=25.0, day=25.0, peak=1500.0))
    assert cap_of(toy(night=-30.0, day=45.0), reference) is None


def test_capping_loses_energy_only_when_it_clips():
    series = toy(peak=2000.0)
    assert study.energy_kwh(series[0], I, 0.9, years(series)) == study.energy_kwh(series[0], I, 1.0, years(series))
    assert study.energy_kwh(series[0], I, 0.5, years(series)) < study.energy_kwh(series[0], I, 1.0, years(series))


def test_grid_frequency_cycles_are_counted_once_per_period():
    dc, t_air = toy(days=1)
    _, fast = study.thermal_cycles(dc, t_air, I, D)["igbt"]
    assert fast[2].sum() == (dc > 0).sum() * 3600 * 50
    assert set(fast[3]) == {0.01}


def test_a_series_string_fails_sooner_than_one_device():
    series = toy()
    drawn = study.damage_samples("danfoss2024", study.thermal_cycles(*series, I, D), years(series), samples=400)
    single, system = study.b10_years(drawn, I.switches)
    assert 0 < system < single
