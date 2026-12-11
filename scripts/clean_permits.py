"""
clean_permits.py

Turns the four raw San Francisco permit exports into two clean files
that the map can read.

  data/clean/permits_points.csv      one row per green permit, with lat and lon
  data/clean/permits_by_zip_year.csv counts of permits per ZIP code, year and feature

Run it from the top folder of the repo with:  python scripts/clean_permits.py
"""

from pathlib import Path
import pandas as pd

# 1. Where the raw files live. We look in data/raw first, then the top folder.
RAW_FILES = {
    # file name                          : (feature,   source dataset)
    "sf_solar_permits.csv":                ("solar",     "building"),
    "sf_solar_electrical_permits.csv":     ("solar",     "electrical"),
    "sf_heatpump_permits.csv":             ("heat pump", "building"),
    "sf_heatpump_electrical_permits.csv":  ("heat pump", "electrical"),
}
SEARCH_FOLDERS = [Path("data/raw"), Path(".")]
OUT_FOLDER = Path("data/clean")

# Only keep permits where work was approved or finished.
KEEP_STATUSES = {"complete", "issued"}

# Uses that mean the building is a home.
HOME_USES = {"1 family dwelling", "2 family dwelling", "apartments", "residential hotel"}


def find_file(name):
    """Return the path of a raw file, wherever it was uploaded."""
    for folder in SEARCH_FOLDERS:
        path = folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f"Could not find {name} in data/raw or the top folder")


def load_one(name, feature, source):
    """Read one raw file and rename its columns to a shared set of names."""
    df = pd.read_csv(find_file(name), dtype=str).fillna("")

    # The building and electrical exports use different column names
    # for the same thing. This lines them up.
    df = df.rename(columns={
        "Current Status": "status",
        "Status": "status",
        "Zipcode": "zip",
        "ZIP Code": "zip",
        "neighborhoods_analysis_boundaries": "neighborhood",
        "Neighborhoods - Analysis Boundaries": "neighborhood",
        "Filed Date": "filed_date",
        "Description": "description",
        "Permit Number": "permit_number",
        "Existing Use": "existing_use",
    })

    # The electrical data has no building use column, so we mark it unknown.
    if "existing_use" not in df.columns:
        df["existing_use"] = ""

    # Build one address line from its pieces, for removing duplicates later.
    df["address"] = (
        df["Street Number"] + " " + df["Street Name"] + " " + df["Street Suffix"]
    ).str.upper().str.split().str.join(" ")

    df["feature"] = feature
    df["source"] = source
    return df


def main():
    # 2. Load all four files and stack them into one table.
    frames = [load_one(name, feat, src) for name, (feat, src) in RAW_FILES.items()]
    df = pd.concat(frames, ignore_index=True)
    print(f"Loaded {len(df):,} permits from {len(frames)} files")

    # 3. Keep only approved or finished work.
    df = df[df["status"].str.lower().isin(KEEP_STATUSES)]
    print(f"{len(df):,} are complete or issued")

    # 4. Turn the date text into a real date and pull out the year.
    df["filed_date"] = pd.to_datetime(df["filed_date"], errors="coerce", format="mixed")
    df["year"] = df["filed_date"].dt.year

    # 5. Location looks like "POINT (-122.39 37.76)". Split it into lon and lat.
    coords = df["Location"].str.extract(r"POINT \(([-\d.]+) ([-\d.]+)\)")
    df["lon"] = pd.to_numeric(coords[0], errors="coerce")
    df["lat"] = pd.to_numeric(coords[1], errors="coerce")
    df = df.dropna(subset=["lat", "lon", "year"])

    # 6. Drop obvious non homes. Electrical permits have no use info, so they stay.
    use = df["existing_use"].str.lower()
    df = df[(use == "") | use.isin(HOME_USES)]
    print(f"{len(df):,} are homes or unknown use, with a location and date")

    # 7. One project often has both a building and an electrical permit.
    #    Count each address, feature and year only once.
    df = df.sort_values("source").drop_duplicates(subset=["address", "feature", "year"])
    print(f"{len(df):,} after removing duplicates")

    # 8. Save the clean files.
    OUT_FOLDER.mkdir(parents=True, exist_ok=True)
    df["year"] = df["year"].astype(int)
    points = df[["permit_number", "feature", "source", "year", "zip",
                 "neighborhood", "lat", "lon", "description"]]
    points.to_csv(OUT_FOLDER / "permits_points.csv", index=False)

    counts = (df.groupby(["zip", "year", "feature"]).size()
                .reset_index(name="permits"))
    counts.to_csv(OUT_FOLDER / "permits_by_zip_year.csv", index=False)

    print("Saved data/clean/permits_points.csv and data/clean/permits_by_zip_year.csv")
    print(points.groupby("feature").size().to_string())


if __name__ == "__main__":
    main()
