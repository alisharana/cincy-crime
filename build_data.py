"""
build_data.py
Turns the clean crime CSV into data/data.json, the file the dashboard loads.

Run it from the project folder:
    python3 build_data.py

What it reads
  data/Cincinnati_Crime_2020_2025_dashboard_data.csv   one row per police report
  data/meta.json (from clean_raw.py, optional)          raw record count, download date
  data/data.json (the previous version)                 map tiles, map-square labels, and
                                                        fallback raw count / download date

What it writes
  data/data.json   a fresh copy, in exactly the shape index.html expects

The dashboard text still assumes the years 2020 to 2025, so the year range is
fixed here. Widening it is a separate step (the page has to stop hard-coding
those years first).
"""

import json
import math
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------- settings
CSV_PATH = Path("data/Cincinnati_Crime_2020_2025_dashboard_data.csv")
JSON_PATH = Path("data/data.json")
META_PATH = Path("data/meta.json")   # written by clean_raw.py: raw row count, download date
FIRST_YEAR, LAST_YEAR = 2020, 2025

# Crime categories in the order the dashboard uses (index = position).
CATS = ["Personal/Other Theft", "Theft from Auto", "Auto Theft", "Burglary/BE",
        "Robbery", "Aggravated Assault", "Rape", "Strangulation", "Homicide", "Part 2"]
TYPES = ["P", "P", "P", "P", "V", "V", "V", "V", "V", "O"]  # Property, Violent, Other
CSV_NAME_FOR = {"Part 2": "Lower-level offenses (Part 2)"}   # CSV label -> dashboard label
HOUR_MAP_CATS = 6  # the hour-by-square map (CH) covers the first 6 categories

# Map grid: squares of 0.005 degrees (about 500 m), counted from this corner.
GRID = {"S": 0.005, "lon0": -84.75, "lat0": 39.0}
GRID_MAX_X, GRID_MAX_Y = 80, 50  # squares beyond this are outside the city map

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def rows(frame, columns):
    """Count reports for each combination of columns -> [[...columns, count], ...]."""
    counted = frame.groupby(columns).size().reset_index(name="n")
    return counted.astype(int).values.tolist()


def main():
    if not CSV_PATH.exists():
        sys.exit(f"Missing {CSV_PATH}. Put the clean CSV in the data folder first.")

    old = json.loads(JSON_PATH.read_text()) if JSON_PATH.exists() else {}
    meta = json.loads(META_PATH.read_text()) if META_PATH.exists() else {}

    df = pd.read_csv(CSV_PATH)
    df = df[df["Year"].between(FIRST_YEAR, LAST_YEAR)].copy()

    # Look-ups: name -> position in the dashboard's lists.
    neighborhoods = sorted(df["Neighborhood"].dropna().unique())
    nb_index = {name: i for i, name in enumerate(neighborhoods)}
    cat_index = {CSV_NAME_FOR.get(c, c): i for i, c in enumerate(CATS)}

    unknown_cats = set(df["CrimeCategory"]) - set(cat_index)
    if unknown_cats:
        sys.exit(f"New crime categories in the CSV, update CATS first: {unknown_cats}")

    df["nb"] = df["Neighborhood"].map(nb_index)
    df["cat"] = df["CrimeCategory"].map(cat_index)
    df["m0"] = df["Month"] - 1                       # months 0-11
    df["arrest"] = (df["ClearedByArrest"] == "Yes").astype(int)

    # A: neighborhood x year x month x category -> reports, arrests
    A = (df.groupby(["nb", "Year", "m0", "cat"])
           .agg(n=("arrest", "size"), a=("arrest", "sum"))
           .reset_index().astype(int).values.tolist())

    # B: neighborhood x category x weekday x hour -> reports (known times only)
    timed = df[df["Hour"].notna()].copy()
    timed["dow"] = timed["Weekday"].map({d: i for i, d in enumerate(WEEKDAYS)})
    timed["h"] = timed["Hour"].astype(int)
    B = rows(timed, ["nb", "cat", "dow", "h"])

    # Map squares
    geo = df[df["Latitude"].notna() & df["Longitude"].notna()].copy()
    geo["gx"] = ((geo["Longitude"] - GRID["lon0"]) / GRID["S"]).apply(math.floor)
    geo["gy"] = ((geo["Latitude"] - GRID["lat0"]) / GRID["S"]).apply(math.floor)
    geo = geo[(geo["gx"].between(0, GRID_MAX_X - 1)) & (geo["gy"].between(0, GRID_MAX_Y - 1))]

    # Each square is labelled with a neighborhood. Squares that already exist keep
    # their old label so the map stays stable between refreshes; new squares take
    # the neighborhood with the most reports there (ties: first alphabetically).
    old_labels = {}
    if old.get("cells") and old.get("nb"):
        old_labels = {(x, y): old["nb"][n] for x, y, n in old["cells"]}
    cells = []
    for (x, y), group in geo.groupby(["gx", "gy"])["nb"]:
        label = old_labels.get((x, y))
        if label in nb_index:
            n = nb_index[label]
        else:
            counts = Counter(group)
            top = max(counts.values())
            n = min(k for k, v in counts.items() if v == top)
        cells.append([int(x), int(y), int(n)])
    cell_index = {(x, y): i for i, (x, y, _) in enumerate(cells)}
    geo["ci"] = [cell_index[(x, y)] for x, y in zip(geo["gx"], geo["gy"])]

    # M: square x year x month x category -> reports
    M = rows(geo, ["ci", "Year", "m0", "cat"])

    # CH: square x hour x category -> reports (known times, first 6 categories)
    geo_timed = geo[geo["Hour"].notna() & (geo["cat"] < HOUR_MAP_CATS)].copy()
    geo_timed["h"] = geo_timed["Hour"].astype(int)
    CH = rows(geo_timed, ["ci", "h", "cat"])

    data = {
        "nb": neighborhoods,
        "cats": CATS,
        "type": TYPES,
        "years": list(range(FIRST_YEAR, LAST_YEAR + 1)),
        "A": A,
        "B": B,
        "cells": cells,
        "grid": GRID,
        "M": M,
        "unkShare": round(float((df["TimeKnown"] == "No").mean()), 2),
        "total": int(len(df)),
        "raw": int(meta.get("raw", old.get("raw", len(df)))),
        "downloaded": meta.get("downloaded", old.get("downloaded", "Dec 2, 2026")),
        "CH": CH,
        "TILES": old.get("TILES", {}),
    }

    JSON_PATH.write_text(json.dumps(data, separators=(",", ":")))
    print(f"Wrote {JSON_PATH}: {data['total']:,} reports, {len(neighborhoods)} neighborhoods, "
          f"{len(cells)} map squares, years {FIRST_YEAR}-{LAST_YEAR}.")


if __name__ == "__main__":
    main()
