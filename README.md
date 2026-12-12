# Cincinnati Crime Report

An interactive dashboard showing where, when and what crime is reported in Cincinnati (2020–2025), and how often reports end in an arrest.

**Live:** https://cincy-crime.netlify.app

Built by Alisha Rana · Zarvio Labs. Personal project.

## Features

- Filters for period, crime type and neighborhood that update every chart
- 24-hour crime clock
- Hot-spot map
- Neighborhood rankings
- Build-your-own comparison chart
- Light and dark mode
- CSV export of the filtered data

## Data

- **Crime reports:** CPD Reported Crime Dataset from the City of Cincinnati open data portal, [data.cincinnati-oh.gov](https://data.cincinnati-oh.gov).
- **Population:** 2020 Census neighborhood populations, used for per-resident rates.

The city shifts each published location slightly to protect privacy, and the shift changes with every download. A small share of reports can land in a neighboring area, so neighborhood and map counts can change slightly between downloads.

The dashboard describes patterns in *reported* crime. It does not explain causes and is not a measure of risk or a safety rating.

## How it works

```
raw city export (CSV)
   │  clean_raw.py
   ▼
data/Cincinnati_Crime_2020_2025_dashboard_data.csv  +  data/meta.json
   │  build_data.py
   ▼
data/data.json
   │  fetched by
   ▼
index.html
```

- **`clean_raw.py`** turns the raw city export into a clean CSV (one row per report) and writes `data/meta.json` (raw row count and download date).
- **`build_data.py`** turns the clean CSV into `data/data.json`, the compact file the dashboard reads.
- **`index.html`** loads `data/data.json` and draws everything in the browser. It uses [D3](https://d3js.org) v7.9.0 for charts, and [Leaflet](https://leafletjs.com) 1.9.4 with [Leaflet.heat](https://github.com/Leaflet/Leaflet.heat) 1.0.1 for the map. These libraries are included inside `index.html`, so there is no build step.

The scripts need Python 3 and pandas. The CSV files in `data/` are large and are not committed (see `.gitignore`).

## Refresh the data

1. Download the CSV export of the CPD Reported Crime Dataset from data.cincinnati-oh.gov and save it in `data/`.
2. Clean it and rebuild the dashboard data:
   ```
   python3 clean_raw.py data/<the downloaded file>.csv
   python3 build_data.py
   ```
3. Check it locally:
   ```
   python3 -m http.server 8000
   ```
   Then open http://localhost:8000. Opening `index.html` directly from the folder will not load the data.
4. Commit and push. Netlify redeploys the site automatically.
   ```
   git add data/data.json data/meta.json
   git commit -m "Refresh data"
   git push
   ```

## Screenshot

![Cincinnati Crime Report dashboard overview, dark mode](screenshot.png)
