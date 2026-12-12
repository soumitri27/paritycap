import numpy as np
import pytest
from scipy.optimize import brentq

from paritycap import lifetime as life


def test_model_a_reproduces_the_application_note_examples():
    # AN 21-001 rev. 02, section 2.3: 60 K swing, 40 to 100 degC and 90 to 150 degC.
    low = life.danfoss2024(60.0, 70.0, 2.0)
    high = life.danfoss2024(60.0, 120.0, 2.0)
    assert low == pytest.approx(880e3, rel=0.02)
    assert high == pytest.approx(260e3, rel=0.02)


def test_model_a_stops_gaining_below_40_ms_and_survives_tiny_swings():
    assert life.danfoss2024(30.0, 70.0, 0.01) == life.danfoss2024(30.0, 70.0, 0.04)
    assert life.danfoss2024(0.5, 40.0, 2.0) > 1e20
    assert np.isinf(life.danfoss2024(0.0, 40.0, 2.0))


def yearly_damage_static(ar, swing, mean):
    params = dict(life.SKIM63, ar=ar)
    return 365 * 24 * 3600 * 50 / life.skim63(swing, mean, 0.01, params)


def test_model_b_reproduces_the_arizona_row_once_the_denmark_row_fixes_the_aspect_ratio():
    # Sangwongwanich et al. 2018, Table IV (with panel degradation). The paper does not print the aspect ratio.
    ar = brentq(lambda a: yearly_damage_static(a, 5.69, 13.45) - 0.0073, 0.005, 1.0)
    assert yearly_damage_static(ar, 7.67, 31.55) == pytest.approx(0.0356, rel=0.05)


def test_rainflow_matches_the_astm_example():
    series = np.array([-2, 1, -3, 5, -1, 3, -4, 4, -2], dtype=float)
    swing, _, count, _ = life.cycles(series, 1.0)
    totals = {}
    for s, c in zip(swing, count):
        totals[s] = totals.get(s, 0) + c
    assert totals == {3: 0.5, 4: 1.5, 6: 0.5, 8: 1.0, 9: 0.5}


def test_cycle_mean_and_heating_time():
    swing, mean, count, heating = life.cycles(np.array([20.0, 50.0, 80.0, 20.0]), 3600.0)
    assert swing.max() == 60 and mean[swing.argmax()] == 50
    assert heating[swing.argmax()] > 0 and count.sum() == 1


def test_damage_is_cycles_over_cycles_to_failure():
    one = life.damage("danfoss2024", np.array([60.0]), np.array([70.0]), np.array([1.0]), np.array([2.0]))
    assert one == pytest.approx(1 / life.danfoss2024(60.0, 70.0, 2.0))
    assert life.damage("skim63", np.array([0.0]), np.array([70.0]), np.array([5.0]), np.array([2.0])) == 0
