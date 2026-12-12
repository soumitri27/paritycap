import numpy as np
import pytest
from scipy.optimize import brentq

from paritycap import lifetime as life
from paritycap import spread

PER_YEAR = 365 * 24 * 3600 * 50  # grid cycles in a year


def test_default_spread_reproduces_the_published_b10_and_b1(monkeypatch):
    # Sangwongwanich et al. 2018, Denmark with panel degradation: B10 91 years, B1 52 years.
    static = lambda ar: PER_YEAR / life.skim63(5.69, 13.45, 0.01, dict(life.SKIM63, ar=ar))
    ar = brentq(lambda a: static(a) - 0.0073, 0.005, 1.0)
    monkeypatch.setitem(life.MODELS, "skim63", (life.MODELS["skim63"][0], dict(life.SKIM63, ar=ar)))
    damage = spread.sample_damage("skim63", np.array([5.69]), np.array([13.45]),
                                  np.array([float(PER_YEAR)]), np.array([0.01]))
    shape, scale = spread.weibull(1 / damage)
    assert spread.bx(shape, scale) == pytest.approx(91, rel=0.03)
    assert spread.bx(shape, scale, 0.01) == pytest.approx(52, rel=0.07)


@pytest.mark.parametrize("b10, b1, system", [(91, 52, 66), (74, 42, 53), (18, 10, 13), (8, 5, 6)])
def test_series_rule_matches_the_published_four_device_values(b10, b1, system):
    shape = np.log(np.log(0.9) / np.log(0.99)) / np.log(b10 / b1)
    scale = b10 / (-np.log(0.9)) ** (1 / shape)
    assert spread.series_bx([(shape, scale, 4)]) == pytest.approx(system, abs=1)


def test_compressing_cycles_keeps_the_count_and_the_damage():
    rng = np.random.default_rng(0)
    n = 20_000
    cycles = (rng.uniform(40, 60, n), rng.uniform(40, 100, n), rng.choice([0.5, 1.0], n),
              rng.choice([0.01, 3600.0, 21600.0], n))
    small = spread.compress(*cycles)
    assert len(small[0]) < n / 3
    assert small[2].sum() == pytest.approx(cycles[2].sum())
    for model in life.MODELS:
        assert life.damage(model, *small) == pytest.approx(life.damage(model, *cycles), rel=0.01)


def test_zero_spread_gives_the_point_estimate_and_no_cycles_gives_no_damage():
    cycles = (np.array([60.0]), np.array([70.0]), np.array([1000.0]), np.array([2.0]))
    drawn = spread.sample_damage("danfoss2024", *cycles, samples=3, sigma=0.0)
    assert drawn == pytest.approx(np.full(3, life.damage("danfoss2024", *cycles)))
    assert not spread.sample_damage("danfoss2024", *(np.empty(0),) * 4, samples=3).any()
