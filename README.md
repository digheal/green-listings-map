# Green homes in San Francisco

Permit data and cleaning script behind the interactive map at [alhaddighe.com/projects/sf-green-homes-map/](https://alhaddighe.com/projects/sf-green-homes-map/).

## Data sources

Four public permit exports from [DataSF](https://data.sfgov.org) (permits filed through December 9, 2026), searched for `"solar"` and `"heat pump"`:

- `sf_solar_permits.csv` and `sf_heatpump_permits.csv` — San Francisco Building Permits
- `sf_solar_electrical_permits.csv` and `sf_heatpump_electrical_permits.csv` — San Francisco Electrical Permits

Building permits alone miss nearly 9 in 10 solar installations because most rooftop solar is filed as electrical work.

## How to run

Run from the root of this repository using Python 3 (only standard-library modules are required — no packages to install):

```bash
python3 scripts/clean_permits.py
```

The script reads the four raw CSVs from `data/raw/` or the repository root and writes three clean files into `data/clean/` (ignored by git):

- `data/clean/permits_points.csv` — one row per green permit with coordinates, neighborhood, ZIP code, year, and description
- `data/clean/permits_by_zip_year.csv` — permit counts grouped by ZIP code, year, and feature
- `data/clean/map_points.csv` — trimmed 5-column CSV (`feature`, `year`, `neighborhood`, `lat`, `lon`) copied into [`alhaddighe-com/public/maps/sf-green-homes/`](https://github.com/digheal/alhaddighe-com/tree/main/public/maps/sf-green-homes) for the interactive Leaflet map

## What the cleaning script does (and its limits)

- Keeps only permits with status `complete` or `issued` and a valid filed date and map location.
- Drops known non-residential building uses (offices, retail, etc.), keeping homes (`1 family dwelling`, `2 family dwelling`, `apartments`, `residential hotel`) and electrical permits (which do not list building use).
- Cross-references electrical permits against the building permit exports and drops electrical permits at addresses or parcels tagged strictly as non-residential in the building data.
- Deduplicates projects that filed both a building and an electrical permit at the same address for the same feature and year.

**Caveats:**
- A permit shows approved or completed work, not whether equipment is still installed, and unpermitted installations are missing.
- Electrical permits that do not share an address or parcel with a building permit in these exports still lack building-type metadata, so a handful of downtown dots may still represent large commercial buildings.
- San Francisco is moving solar permits to a new permitting system on December 16, 2026, so future updates will require pulling from the new source.