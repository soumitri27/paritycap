import io
import json

import pandas as pd
import pytest

from paritycap import weather


def document(stamps=("2019-01-01T00:00", "2019-01-01T01:00", "2019-01-01T02:00"), gap=False):
    hourly = {name: [10.0 * i for i in range(len(stamps))] for name in weather.VARIABLES}
    hourly["time"] = list(stamps)
    if gap:
        hourly["wind_speed_10m"][1] = None
    return {"elevation": 3411.0, "hourly": hourly}


def test_hours_are_utc_starts_with_irradiance_from_the_closing_stamp():
    frame = weather.parse(document())
    assert str(frame.index.tz) == "UTC" and [stamp.hour for stamp in frame.index] == [0, 1]
    assert frame["ghi"].tolist() == [10.0, 20.0]  # the API gives the mean of the hour before each stamp
    assert frame["temp_air"].tolist() == [5.0, 15.0]  # mean of the hour's two ends
    assert frame["wind"].tolist() == pytest.approx([5.0 * 0.748, 15.0 * 0.748], rel=1e-3)  # 10 m to 2 m
    assert set(frame["elevation_m"]) == {3411.0}


def test_hours_with_missing_values_are_refused():
    with pytest.raises(ValueError, match="1 hours"):
        weather.parse(document(gap=True))


def test_fetch_asks_for_era5_and_stops_at_the_end_of_the_last_year(monkeypatch):
    asked = []

    def reply(url, timeout):
        asked.append(url)
        stamps = ("2019-12-31T22:00", "2019-12-31T23:00", "2020-01-01T00:00", "2020-01-01T01:00")
        return io.BytesIO(json.dumps(document(stamps)).encode())

    monkeypatch.setattr(weather.urllib.request, "urlopen", reply)
    frame = weather.fetch(34.15, 77.58, 2019, 2019)
    assert all(part in asked[0] for part in ("models=era5&", "start_date=2019-01-01", "end_date=2020-01-01"))
    assert frame.index[-1] == pd.Timestamp("2019-12-31 23:00", tz="UTC") and len(frame) == 2


def test_saved_weather_reads_back_unchanged(tmp_path):
    frame = weather.parse(document())
    weather.save(frame, tmp_path / "site.csv.gz")
    pd.testing.assert_frame_equal(weather.load(tmp_path / "site.csv.gz"), frame, check_freq=False, check_index_type=False)
