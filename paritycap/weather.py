"""Hourly ERA5 weather from the Open-Meteo archive API, cached as gzipped CSV.

Time stamps are UTC and mark the start of each hour. The API gives irradiance as the mean of the hour before
each stamp, and temperature and wind as values at the stamp, so an hour takes its irradiance from the next
stamp and its temperature and wind from the mean of its two ends.

The API moves air temperature from the grid cell's mean height to the site's, using a 90 m terrain model.
"""
import json
import math
import re
import urllib.request
from pathlib import Path

import pandas as pd

URL = "https://archive-api.open-meteo.com/v1/archive"
# FAO Irrigation and Drainage Paper 56, eq. 47: wind speed at 10 m to wind speed at 2 m.
WIND_2M = 4.87 / math.log(67.8 * 10 - 5.42)
# API name -> column name
VARIABLES = {
    "shortwave_radiation": "ghi",
    "direct_normal_irradiance": "dni",
    "diffuse_radiation": "dhi",
    "temperature_2m": "temp_air",
    "wind_speed_10m": "wind",
}


def parse(document):
    """Turn an Open-Meteo hourly JSON document into a DataFrame indexed by the UTC start of each hour."""
    values = document["hourly"]
    stamps = pd.to_datetime(values["time"], utc=True)
    frame = pd.DataFrame({new: values[old] for old, new in VARIABLES.items()}, index=stamps, dtype=float)
    frame.index.name = "time"
    missing = int(frame.isna().any(axis=1).sum())
    if missing:
        raise ValueError(f"{missing} hours have missing values; choose other years")
    closing = frame.shift(-1)  # the stamp that ends each hour
    frame[["ghi", "dni", "dhi"]] = closing[["ghi", "dni", "dhi"]]
    frame["temp_air"] = (frame["temp_air"] + closing["temp_air"]) / 2
    frame["wind"] = (frame["wind"] + closing["wind"]) / 2 * WIND_2M
    frame = frame.iloc[:-1].round(3)  # the last stamp only closes the hour before it
    frame["elevation_m"] = float(document["elevation"])
    return frame


def fetch(latitude, longitude, first_year=2019, last_year=2023, timeout=300):
    """Download hourly weather for one point."""
    query = (
        f"{URL}?latitude={latitude}&longitude={longitude}&start_date={first_year}-01-01"
        f"&end_date={last_year + 1}-01-01&hourly={','.join(VARIABLES)}&models=era5&wind_speed_unit=ms"
    )
    with urllib.request.urlopen(query, timeout=timeout) as response:
        return parse(json.load(response)).loc[: f"{last_year}-12-31"]


def load(path):
    frame = pd.read_csv(path, index_col="time")
    frame.index = pd.to_datetime(frame.index, utc=True)
    return frame


def save(frame, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    # mtime 0 keeps the file byte-identical between runs.
    frame.to_csv(path, compression={"method": "gzip", "mtime": 0})


def file_stem(name):
    """A plain file name for a site label, which may come from the command line."""
    return re.sub(r"[^a-z0-9.-]+", "_", name.lower()).strip("_.")


def cached(name, latitude, longitude, directory="data"):
    """Weather for a named site, fetched once and then read from disk."""
    path = Path(directory) / f"{file_stem(name)}.csv.gz"
    if not path.exists():
        save(fetch(latitude, longitude), path)
    return load(path)
