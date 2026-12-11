"""
clean_permits.py

Turns the four raw San Francisco permit exports into clean files
that the analysis and map can read.

  data/clean/permits_points.csv       one row per green permit, with lat and lon
  data/clean/permits_by_zip_year.csv  counts of permits per ZIP code, year and feature
  data/clean/map_points.csv           smaller file used by the interactive Leaflet map

Run it from the top folder of the repo with:  python3 scripts/clean_permits.py
Uses only Python's standard library (no extra packages needed).
"""

from collections import Counter
import csv
from datetime import datetime
from pathlib import Path
import re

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

DATE_FORMATS = ("%m/%d/%Y", "%Y/%m/%d %I:%M:%S %p", "%Y-%m-%d", "%Y/%m/%d")
POINT_RE = re.compile(r"POINT \(([-\d.]+) ([-\d.]+)\)")


def find_file(name):
    """Return the path of a raw file, wherever it was uploaded."""
    for folder in SEARCH_FOLDERS:
        path = folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f"Could not find {name} in data/raw or the top folder")


def parse_year(text):
    """Parse a permit filed date string into its integer year, or None."""
    cleaned = text.strip()
    if not cleaned:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).year
        except ValueError:
            pass
    return None


def parse_point(text):
    """Extract (lat, lon) floats from 'POINT (-122.39 37.76)', or (None, None)."""
    match = POINT_RE.search(text or "")
    if not match:
        return None, None
    return float(match.group(2)), float(match.group(1))


def load_one(name, feature, source):
    """Read one raw CSV file and normalize its fields to a shared structure."""
    rows = []
    with open(find_file(name), newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            # The building and electrical exports use different column names
            # for the same thing. Line them up here.
            status = (raw.get("Current Status") or raw.get("Status") or "").strip()
            zip_code = (raw.get("Zipcode") or raw.get("ZIP Code") or "").strip()
            neighborhood = (
                raw.get("neighborhoods_analysis_boundaries")
                or raw.get("Neighborhoods - Analysis Boundaries")
                or ""
            ).strip()
            filed_date = (raw.get("Filed Date") or "").strip()
            description = (raw.get("Description") or "").strip()
            permit_number = (raw.get("Permit Number") or "").strip()
            # Electrical exports have no building use column, so this stays "".
            existing_use = (raw.get("Existing Use") or "").strip()

            street_num = raw.get("Street Number") or ""
            street_name = raw.get("Street Name") or ""
            street_suffix = raw.get("Street Suffix") or ""
            address = " ".join(f"{street_num} {street_name} {street_suffix}".upper().split())

            block = (raw.get("Block") or "").strip()
            lot = (raw.get("Lot") or "").strip()
            lat, lon = parse_point(raw.get("Location") or "")

            rows.append({
                "permit_number": permit_number,
                "feature": feature,
                "source": source,
                "status": status,
                "year": parse_year(filed_date),
                "zip": zip_code,
                "neighborhood": neighborhood,
                "lat": lat,
                "lon": lon,
                "description": description,
                "existing_use": existing_use,
                "address": address,
                "block": block,
                "lot": lot,
            })
    return rows


def main():
    # 2. Load all four files and combine them into one list.
    rows = []
    for name, (feat, src) in RAW_FILES.items():
        rows.extend(load_one(name, feat, src))
    print(f"Loaded {len(rows):,} permits from {len(RAW_FILES)} files")

    # Identify addresses and parcels known to be strictly non-residential
    # from the building permit files (preserving mixed-use sites that also appear as homes).
    home_addrs, non_home_addrs = set(), set()
    home_parcels, non_home_parcels = set(), set()
    for r in rows:
        if r["source"] != "building":
            continue
        use = r["existing_use"].lower()
        if not use:
            continue
        parcel = (r["block"], r["lot"])
        if use in HOME_USES:
            if r["address"]:
                home_addrs.add(r["address"])
            if parcel[0] and parcel[1]:
                home_parcels.add(parcel)
        else:
            if r["address"]:
                non_home_addrs.add(r["address"])
            if parcel[0] and parcel[1]:
                non_home_parcels.add(parcel)

    strict_non_home_addrs = non_home_addrs - home_addrs
    strict_non_home_parcels = non_home_parcels - home_parcels

    # 3. Keep only approved or finished work.
    rows = [r for r in rows if r["status"].lower() in KEEP_STATUSES]
    print(f"{len(rows):,} are complete or issued")

    # 4. Keep rows with a valid date and location, drop known non-homes, and cross-filter
    #    electrical permits at addresses/parcels known from building permits to be non-residential.
    kept = []
    dropped_known_non_home_electrical = 0
    for r in rows:
        if r["lat"] is None or r["lon"] is None or r["year"] is None:
            continue
        use = r["existing_use"].lower()
        if use and use not in HOME_USES:
            continue
        if use == "":
            parcel = (r["block"], r["lot"])
            if r["address"] in strict_non_home_addrs or parcel in strict_non_home_parcels:
                dropped_known_non_home_electrical += 1
                continue
        kept.append(r)

    print(
        f"{len(kept):,} are homes or unknown use, with a location and date "
        f"(dropped {dropped_known_non_home_electrical:,} electrical permits at known non-home addresses)"
    )

    # 5. One project often has both a building and an electrical permit.
    #    Keep building permits first (they carry building use info) and count each
    #    address, feature and year only once.
    kept.sort(key=lambda r: r["source"])
    seen = set()
    deduped = []
    for r in kept:
        key = (r["address"], r["feature"], r["year"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(r)
    print(f"{len(deduped):,} after removing duplicates")

    # 6. Save the clean files.
    OUT_FOLDER.mkdir(parents=True, exist_ok=True)

    points_fields = [
        "permit_number", "feature", "source", "year", "zip",
        "neighborhood", "lat", "lon", "description",
    ]
    with open(OUT_FOLDER / "permits_points.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=points_fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(deduped)

    counts = Counter((r["zip"], r["year"], r["feature"]) for r in deduped)
    with open(OUT_FOLDER / "permits_by_zip_year.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["zip", "year", "feature", "permits"])
        for (zip_code, year, feature), total in sorted(counts.items()):
            writer.writerow([zip_code, year, feature, total])

    with open(OUT_FOLDER / "map_points.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["feature", "year", "neighborhood", "lat", "lon"])
        for r in deduped:
            writer.writerow([
                r["feature"],
                r["year"],
                r["neighborhood"],
                round(r["lat"], 5),
                round(r["lon"], 5),
            ])

    print(
        "Saved data/clean/permits_points.csv, "
        "data/clean/permits_by_zip_year.csv, and data/clean/map_points.csv"
    )
    feature_counts = Counter(r["feature"] for r in deduped)
    for feature in sorted(feature_counts):
        print(f"  {feature}: {feature_counts[feature]:,}")


if __name__ == "__main__":
    main()
