"""
clean_raw.py
Turns the city's raw crime export into the clean CSV that build_data.py reads.

Run it from the project folder:
    python3 clean_raw.py data/<the raw export>.csv

What it reads
  the raw export of "Cincinnati Police Department Reported Crime Dataset"
  from data.cincinnati-oh.gov (one row per offense)
  data/Cincinnati_Neighborhood_Population_2020.csv

What it writes
  data/Cincinnati_Crime_2020_2025_dashboard_data.csv   one row per report, 18 columns
  data/meta.json   rows in the raw export and today's date (the download date)

Rules (each one matches the original cleaned file):
  - keep rows whose EventDate falls in FIRST_YEAR..LAST_YEAR
  - a time of exactly 12:00 AM means the time is unknown (no Hour)
  - "Part 2" is shown as "Lower-level offenses (Part 2)"
  - a report counts as an arrest when its status says "CLEARED BY ARREST"
  - population comes from the 2020 census file; combined or unknown areas get none
"""

import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

FIRST_YEAR, LAST_YEAR = 2020, 2025
OUT_PATH = Path("data/Cincinnati_Crime_2020_2025_dashboard_data.csv")
META_PATH = Path("data/meta.json")   # raw row count + download date, read by build_data.py
POP_PATH = Path("data/Cincinnati_Neighborhood_Population_2020.csv")

CATEGORY_NAMES = {"Part 2": "Lower-level offenses (Part 2)"}
GROUP_NAMES = {"Violent Crime": "Violent crime", "Property Crime": "Property crime",
               "Part 2": "Lower-level offenses"}
DATE_FORMAT = "%Y %b %d %I:%M:%S %p"   # e.g. "2025 Aug 31 12:00:00 AM"


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 clean_raw.py data/<raw export>.csv")
    raw = pd.read_csv(sys.argv[1], dtype=str)
    raw_rows = len(raw)
    pop = pd.read_csv(POP_PATH)

    when = pd.to_datetime(raw["EventDate"], format=DATE_FORMAT, errors="coerce")
    bad = when.isna().sum()
    if bad:
        print(f"Warning: {bad} rows have an unreadable EventDate and are skipped.")
    raw = raw[when.dt.year.between(FIRST_YEAR, LAST_YEAR)].copy()
    when = when[raw.index]

    time_known = ~((when.dt.hour == 0) & (when.dt.minute == 0))
    status = raw["ReportStatus"].fillna("").str.upper().str.replace("_", " ")

    clean = pd.DataFrame({
        "ReportNumber": raw["ReportNumber"],
        "EventDate": when.dt.strftime("%Y-%m-%d %H:%M"),
        "Year": when.dt.year,
        "Month": when.dt.month,
        "MonthName": when.dt.strftime("%b"),
        "Weekday": when.dt.day_name(),
        "Hour": when.dt.hour.where(time_known),
        "TimeKnown": time_known.map({True: "Yes", False: "No"}),
        "Neighborhood": raw["SNANeighborhood"],
        "Population2020": raw["SNANeighborhood"].map(
            dict(zip(pop["Neighborhood"], pop["Population2020"]))),
        "CrimeCategory": raw["StarsCategory"].replace(CATEGORY_NAMES),
        "CrimeGroup": raw["StarsCategoryType"].replace(GROUP_NAMES),
        "PoliceDistrict": raw["PoliceDistrct"],
        "ReportStatus": raw["ReportStatus"],
        "ClearedByArrest": status.str.contains("CLEARED BY ARREST").map({True: "Yes", False: "No"}),
        "Latitude": pd.to_numeric(raw["Lat_X"], errors="coerce"),
        "Longitude": pd.to_numeric(raw["Lon_X"], errors="coerce"),
        "BlockAddress": raw["AddressX"],
    })
    clean = clean.sort_values("EventDate", kind="stable")
    clean.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(clean):,} reports, {FIRST_YEAR}-{LAST_YEAR}, "
          f"latest event {clean['EventDate'].max()}.")

    today = date.today()
    meta = {"raw": raw_rows, "downloaded": f"{today:%b} {today.day}, {today.year}"}
    META_PATH.write_text(json.dumps(meta, indent=2) + "\n")
    print(f"Wrote {META_PATH}: {meta['raw']:,} raw rows, downloaded {meta['downloaded']}.")


if __name__ == "__main__":
    main()
