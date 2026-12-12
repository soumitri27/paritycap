import numpy as np
import pandas as pd
import pytest

from paritycap import cli, plots, weather


def toy_weather(name, latitude, longitude, directory="data"):
    """A month of clear days, hotter the further north the point is."""
    index = pd.date_range("2023-04-01", periods=24 * 30, freq="1h", tz="UTC", name="time")
    sun = np.clip(np.sin((index.hour.to_numpy() - 1) / 12 * np.pi), 0, None)
    return pd.DataFrame({"ghi": 900 * sun, "dni": 800 * sun, "dhi": 100 * sun,
                         "temp_air": latitude + 8 * sun, "wind": 2.0, "elevation_m": 100.0}, index=index)


def test_site_command_prints_the_cap_and_saves_a_chart(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(weather, "cached", toy_weather)
    cli.main(["site", "Somewhere", "--lat", "28.6", "--lon", "77.2", "--samples", "200", "--out", str(tmp_path)])
    printed = capsys.readouterr().out
    assert "parity cap" in printed and "B10" in printed
    assert (tmp_path / "somewhere.png").stat().st_size > 10_000


def test_an_unknown_site_without_coordinates_is_rejected():
    with pytest.raises(SystemExit):
        cli.main(["site", "Atlantis"])


def test_study_chart_is_written(tmp_path):
    table = pd.DataFrame([
        {"site": site, "model": model, "wear_ratio": ratio, "parity_cap": cap, "energy_lost": lost}
        for model in ("danfoss2024", "skim63")
        for site, ratio, cap, lost in [("Hot", 1.6, 0.87, 0.03), ("Mild", 1.0, 1.0, 0.0), ("Far", 9.0, None, None)]
    ])
    plots.study_chart(table, tmp_path / "study.png", "Mild")
    assert (tmp_path / "study.png").stat().st_size > 10_000


def test_a_site_name_cannot_leave_the_data_folder(tmp_path):
    frame = toy_weather("x", 10.0, 70.0)
    weather.save(frame, tmp_path / "data" / "a_b.csv.gz")
    assert len(weather.cached("../a b", 0, 0, tmp_path / "data")) == len(frame)


def test_a_lone_coordinate_is_rejected_instead_of_ignored(monkeypatch):
    monkeypatch.setattr(weather, "cached", toy_weather)
    with pytest.raises(SystemExit):
        cli.main(["site", "Mumbai", "--lat", "10", "--samples", "50"])


def test_a_slash_in_the_name_stays_inside_the_output_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(weather, "cached", toy_weather)
    cli.main(["site", "A/B", "--lat", "28.6", "--lon", "77.2", "--samples", "50", "--out", str(tmp_path)])
    assert (tmp_path / "a_b.png").exists()
