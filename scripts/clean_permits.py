"""
clean_permits.py

Turns the four raw San Francisco permit exports into clean files
that the analysis, charts, and interactive map can read:

  data/clean/permits_points.csv       one row per green permit, with lat and lon
  data/clean/permits_by_zip_year.csv  counts of permits per ZIP code, year, and subtype
  data/clean/map_points.csv           trimmed file used by the interactive Leaflet map
  data/clean/chart_data.json          pre-aggregated summary metrics for article charts

Run it from the top folder of the repo with:  python3 scripts/clean_permits.py
Uses only Python's standard library (no extra packages needed).
"""

from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
import re
import statistics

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
HOME_USES = {
    "1 family dwelling",
    "2 family dwelling",
    "apartments",
    "residential hotel",
    "artist live/work",
}

# Electrical permit records begin in late 2002; 2003 is the first full year across both sources.
MIN_YEAR = 2003

DATE_FORMATS = ("%m/%d/%Y", "%Y/%m/%d %I:%M:%S %p", "%Y-%m-%d", "%Y/%m/%d")
POINT_RE = re.compile(r"POINT \(([-\d.]+) ([-\d.]+)\)")

# Solar / battery classification and false-positive rules.
PV_RE = re.compile(
    r"\b(pv|p\.v\.|photovoltaic|photo\s*voltaic|microinverter|micro-inverter|"
    r"solar\s*panel|solar\s*panels|solar\s*module|solar\s*modules|solar\s*array|"
    r"solar\s*electric|solar\s*power|solar\s*system|solar\s*energy|solar\s*roof|"
    r"solarapp|inverter|modules?\b|panels?\b|kw\b|kilowatt|net\s*meter)\b",
    re.I,
)
STRONG_PV_RE = re.compile(
    r"\b(pv|p\.v\.|photovoltaic|photo\s*voltaic|modules?|panels?|array|microinverter|"
    r"solar\s*electric|solar\s*roof|solarapp|\d+(?:\.\d+)?\s*(?:\(dc\)\s*)?kw\b)\b",
    re.I,
)
ESS_RE = re.compile(
    r"\b(battery|batteries|ess\b|bess\b|powerwall|power\s*wall|energy\s*storage|"
    r"encharge|franklin|storage\s*system|storage\s*unit|apower|backup\s*battery)\b",
    re.I,
)
SOLAR_NON_PV_RE = re.compile(
    r"\b(solarium|sunroom|solatube|sola\s*tube|solar\s*tube|solar\s*shade|solar\s*screen|"
    r"solar\s*film|solar\s*skylight|solar\s*blinds|solar\s*velux|solar[- ]?powered\s*skylight|"
    r"solar\s*attic\s*fan|solar\s*vent|solar\s*refl\w*|solar\s*reflectance|cool\s*roof|"
    r"solar[- ]?ready|ready\s+for\s+solar|future\s+solar|support\s+solar)\b",
    re.I,
)
SOLAR_THERMAL_RE = re.compile(
    r"\b(thermal|hot\s*water|dhw|water\s*heat\w*|domestic\s*solar|solar\s*water|"
    r"collector|collectors|glycol|hydronic|pool|spa|passive\s*solar|active\s*(?:domestic\s*)?solar)\b",
    re.I,
)
SOLAR_DEMO_ONLY_RE = re.compile(
    r"\b(decommission|permanent\w*\s+remov\w*|remove\s+(?:existing\s+|e\)\s+|\(e\)\s+)?solar)\b",
    re.I,
)
SOLAR_INSTALL_VERB_RE = re.compile(r"\b(re-?install|new|install|add|replace)\b", re.I)
KW_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:\(dc\)\s*|dc\s*|ac\s*)?k[wW]\b")

# Heat pump sub-type and false-positive rules.
HP_DRYER_RE = re.compile(
    r"(?:heat\s*pump\s+(?:clothes\s+)?dryer|ventless\s+(?:heat\s*pump\s+)?dryer|"
    r"dryer\s*\(\s*heat\s*pump\s*\)|heat\s*pump\s+(?:for|ventless)\s+(?:washer|dryer)|"
    r"washer\s*(?:and|&|/)\s*(?:ventless\s+)?(?:heat\s*pump\s+)?dryer\s*\(\s*heat\s*pump\s*\)|"
    r"(?:miele|bosch|lg)\s+heat\s*pump\s+dryer|heat\s*pump\s+ventless)",
    re.I,
)
HP_HVAC_RE = re.compile(
    r"\b(hvac|mini[- ]?split|minisplit|ductless|ducted|furnace|a/c|a\.c\.|air\s*condition\w*|"
    r"condenser|air\s*handler|ahu\b|vrf\b|vrv\b|mitsubishi|daikin|fujitsu|carrier|trane|lennox|"
    r"bosch|space\s*heat\w*|cooling|thermostat|cassette|fan\s*coil|fcu\b|package\s*unit|"
    r"radiant|hydronic|air[- ]to[- ]water|split\s*system|ton\b|btu|heating)\b",
    re.I,
)
HP_WATER_RE = re.compile(
    r"\b(water\s*heat\w*|hpwh|dhw|hot\s*water|domestic\s*water|boiler|rheem|sanden|ao\s*smith|"
    r"bradford|stiebel|tankless)\b",
    re.I,
)
HP_POOL_RE = re.compile(r"\b(swimming\s*pool|pool\s+heat|pool\b|spa\b|hot\s*tub)\b", re.I)
HP_REMOVED_RE = re.compile(r"heat\s*pump\s+removed", re.I)

# High-precision commercial screening for electrical permits (which lack Existing Use).
RES_OVERRIDE_RE = re.compile(r"\b(residential\s+adu|to\s+residential|single[- ]family|dwelling\s+unit)\b", re.I)
COMM_DESC_RE = re.compile(
    r"\b(tenant\s*improvement|tenant\s*fitout|tenant\s*buildout|\bti\b|t\.i\.|t\s+i\b|"
    r"suite\s*#?[a-z0-9]|ste\.?\s*#?[a-z0-9]|"
    r"commercial|non-?res(?:idential)?|retail|restaurant|cafe|coffee\s*shop|bakery|grocery|"
    r"supermarket|hotel|motel|hospital|clinic|dental|medical|school|sfusd|ucsf|"
    r"university|college|church|synagogue|temple|mosque|gym\b|fitness|salon|warehouse|"
    r"fire\s*station|police|city\s*hall|municipal|sfmta|muni\b|bart\b|pier\s+\d|biotech|"
    r"pharmacy|day\s*care|preschool|museum|branch\s*library|public\s*library|theater|theatre|"
    r"brewery|laundromat|car\s*wash|auto\s*shop|community\s*room|break\s*room|parking\s*garage|"
    r"office\s+(?:building|suite|ti|floor|flr|remodel|buildout)|"
    r"flrs?\s+\d{2}|floors?\s+\d{2}|"
    r"bms\b|vav\b|rtu\b|ddc\b|chiller|cooling\s*tower|idf\b|mdf\b|"
    r"server\s*room|data\s*center|wshp\b|water[- ]sour[cs]e\s*heat\s*pump|"
    r"condenser\s*water|make[- ]?up\s*air|kitchen\s*hood|walk-in|"
    r"ada\s*toilet|t-bar|life\s*safety|horn\s*/\s*strobe|duct\s*detector|"
    r"switchboard|480\s*v|277/480|480/277|48/277|fire\s*alarm\s*tie)\b",
    re.I,
)


def find_file(name):
    """Return the path of a raw file, wherever it was uploaded."""
    for folder in SEARCH_FOLDERS:
        path = folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f"Could not find {name} in data/raw or the top folder")


def parse_date(text):
    """Parse a DataSF date string into a datetime, or None."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            pass
    return None


def parse_point(text):
    """Extract (lat, lon) floats from 'POINT (-122.39 37.76)', or (None, None)."""
    match = POINT_RE.search(text or "")
    if not match:
        return None, None
    return float(match.group(2)), float(match.group(1))


def parse_units(proposed_units, existing_units):
    """Return first positive integer unit count from proposed/existing units, else 0."""
    for raw_val in (proposed_units, existing_units):
        text = (raw_val or "").strip()
        if not text:
            continue
        try:
            val = int(float(text))
            if val > 0:
                return val
        except ValueError:
            pass
    return 0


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
            filed_dt = parse_date(raw.get("Filed Date"))
            issued_dt = parse_date(raw.get("Issued Date"))
            completed_dt = parse_date(raw.get("Completed Date"))
            description = (raw.get("Description") or "").strip()
            permit_number = (raw.get("Permit Number") or "").strip()

            # Electrical exports have no building use or unit-count columns.
            existing_use = (raw.get("Existing Use") or "").strip().lower()
            proposed_use = (raw.get("Proposed Use") or "").strip().lower()
            units = parse_units(raw.get("Proposed Units"), raw.get("Existing Units"))

            unit = (raw.get("Unit") or "").strip()
            if unit in ("0", "00"):
                unit = ""
            st_num_suf = (raw.get("Street Number Suffix") or "").strip().upper()
            street_num = raw.get("Street Number") or ""
            street_name = raw.get("Street Name") or ""
            street_suffix = raw.get("Street Suffix") or ""
            address = " ".join(f"{street_num} {street_name} {street_suffix}".upper().split())

            block = (raw.get("Block") or "").strip()
            lot = (raw.get("Lot") or "").strip()
            lat, lon = parse_point(raw.get("Location") or "")

            rows.append({
                "permit_number": permit_number,
                "raw_feature": feature,
                "feature": feature,
                "subtype": "",
                "source": source,
                "status": status,
                "status_lower": status.lower(),
                "filed_dt": filed_dt,
                "issued_dt": issued_dt,
                "completed_dt": completed_dt,
                "year": filed_dt.year if filed_dt else None,
                "month": filed_dt.month if filed_dt else None,
                "zip": zip_code,
                "neighborhood": neighborhood,
                "lat": lat,
                "lon": lon,
                "description": description,
                "existing_use": existing_use,
                "proposed_use": proposed_use,
                "units": units,
                "unit": unit,
                "st_num_suf": st_num_suf,
                "address": address,
                "block": block,
                "lot": lot,
                "has_battery": False,
                "kw": None,
            })
    return rows


def percentile(sorted_vals, pct):
    """Return nearest-rank percentile from an already-sorted non-empty list."""
    if not sorted_vals:
        return None
    idx = min(len(sorted_vals) - 1, int(len(sorted_vals) * pct))
    return sorted_vals[idx]


def build_chart_data(raw_rows, deduped, drops):
    """Assemble pre-aggregated summary metrics for the site charts."""
    all_filed_dts = [r["filed_dt"] for r in raw_rows if r["filed_dt"] is not None]
    ew_solar_dts = [
        r["filed_dt"] for r in raw_rows
        if r["raw_feature"] == "solar" and r["source"] == "electrical"
        and r["permit_number"].startswith("EW") and r["filed_dt"] is not None
    ]
    ew_hp_dts = [
        r["filed_dt"] for r in raw_rows
        if r["raw_feature"] == "heat pump" and r["source"] == "electrical"
        and r["permit_number"].startswith("EW") and r["filed_dt"] is not None
    ]

    min_year = min(r["year"] for r in deduped)
    max_year = max(r["year"] for r in deduped)

    solar_rows = [r for r in deduped if r["feature"] == "solar"]
    battery_rows = [r for r in deduped if r["feature"] == "battery"]
    hp_rows = [r for r in deduped if r["feature"] == "heat pump"]

    solar_addrs = {r["address"] for r in solar_rows}
    battery_addrs = {r["address"] for r in battery_rows}
    hp_addrs = {r["address"] for r in hp_rows}

    annual = []
    for y in range(min_year, max_year + 1):
        s_only = sum(1 for r in solar_rows if r["year"] == y and r["subtype"] == "solar_only")
        s_bat = sum(1 for r in solar_rows if r["year"] == y and r["subtype"] == "solar_battery")
        s_tot = s_only + s_bat
        kws = [r["kw"] for r in solar_rows if r["year"] == y and r["kw"] is not None]
        med_kw = round(statistics.median(kws), 2) if kws else None

        stand_bat = sum(1 for r in battery_rows if r["year"] == y)
        hp_hvac = sum(1 for r in hp_rows if r["year"] == y and r["subtype"] == "space_hvac")
        hp_wh = sum(1 for r in hp_rows if r["year"] == y and r["subtype"] == "water_heater")
        hp_both = sum(1 for r in hp_rows if r["year"] == y and r["subtype"] == "both")
        hp_unsp = sum(1 for r in hp_rows if r["year"] == y and r["subtype"] == "unspecified")
        hp_tot = hp_hvac + hp_wh + hp_both + hp_unsp

        annual.append({
            "year": y,
            "solar_only": s_only,
            "solar_battery": s_bat,
            "solar_total": s_tot,
            "solar_battery_pct": round(100.0 * s_bat / s_tot, 1) if s_tot else 0.0,
            "solar_median_kw": med_kw,
            "battery_standalone": stand_bat,
            "hp_hvac": hp_hvac,
            "hp_water_heater": hp_wh,
            "hp_both": hp_both,
            "hp_unspecified": hp_unsp,
            "hp_total": hp_tot,
            "incomplete": y == max_year,
        })

    ytd_jan_aug = []
    for y in range(2023, max_year + 1):
        s_ja = sum(1 for r in solar_rows if r["year"] == y and r["month"] <= 8)
        s_sd = sum(1 for r in solar_rows if r["year"] == y and r["month"] >= 9)
        h_ja = sum(1 for r in hp_rows if r["year"] == y and r["month"] <= 8)
        h_sd = sum(1 for r in hp_rows if r["year"] == y and r["month"] >= 9)
        ytd_jan_aug.append({
            "year": y,
            "solar_jan_aug": s_ja,
            "solar_sep_dec": s_sd,
            "hp_jan_aug": h_ja,
            "hp_sep_dec": h_sd,
        })

    all_neighborhoods = sorted({r["neighborhood"] for r in deduped if r["neighborhood"]})
    sol_nb = Counter(r["neighborhood"] for r in solar_rows if r["neighborhood"])
    bat_nb = Counter(r["neighborhood"] for r in battery_rows if r["neighborhood"])
    hp_nb = Counter(r["neighborhood"] for r in hp_rows if r["neighborhood"])
    neighborhoods = sorted(
        [
            {
                "name": nb,
                "solar": sol_nb[nb],
                "battery": bat_nb[nb],
                "heat_pump": hp_nb[nb],
            }
            for nb in all_neighborhoods
        ],
        key=lambda d: (-d["solar"], -d["heat_pump"], d["name"]),
    )

    sol_first_yr = {}
    for r in solar_rows:
        sol_first_yr[r["address"]] = min(sol_first_yr.get(r["address"], 9999), r["year"])
    hp_first_yr = {}
    for r in hp_rows:
        hp_first_yr[r["address"]] = min(hp_first_yr.get(r["address"], 9999), r["year"])

    both_addrs = solar_addrs & hp_addrs
    seq = Counter(
        "solar_first" if sol_first_yr[a] < hp_first_yr[a]
        else ("same_year" if sol_first_yr[a] == hp_first_yr[a] else "hp_first")
        for a in both_addrs
    )

    tracks = [
        ("Solar — electrical (EW / SolarAPP+)", lambda r: r["feature"] == "solar" and r["source"] == "electrical"),
        ("Heat pump — electrical", lambda r: r["feature"] == "heat pump" and r["source"] == "electrical"),
        ("Heat pump — building", lambda r: r["feature"] == "heat pump" and r["source"] == "building"),
        ("Solar — building (S-prefix / OTC)", lambda r: r["feature"] == "solar" and r["source"] == "building"),
    ]
    turnaround = []
    for label, pred in tracks:
        sub = [r for r in deduped if r["year"] >= 2022 and pred(r)]
        fi = sorted(
            (r["issued_dt"] - r["filed_dt"]).days
            for r in sub
            if r["filed_dt"] and r["issued_dt"] and (r["issued_dt"] - r["filed_dt"]).days >= 0
        )
        fc = sorted(
            (r["completed_dt"] - r["filed_dt"]).days
            for r in sub
            if r["filed_dt"] and r["completed_dt"] and (r["completed_dt"] - r["filed_dt"]).days >= 0
        )
        turnaround.append({
            "label": label,
            "count": len(sub),
            "completed_count": len(fc),
            "issued_median_days": round(statistics.median(fi)) if fi else None,
            "issued_p90_days": percentile(fi, 0.9),
            "completed_median_days": round(statistics.median(fc)) if fc else None,
            "completed_p90_days": percentile(fc, 0.9),
        })

    return {
        "meta": {
            "as_of": max(all_filed_dts).strftime("%Y-%m-%d") if all_filed_dts else None,
            "min_year": min_year,
            "max_year": max_year,
            "ew_cutoff_solar": max(ew_solar_dts).strftime("%Y-%m-%d") if ew_solar_dts else None,
            "ew_cutoff_hp": max(ew_hp_dts).strftime("%Y-%m-%d") if ew_hp_dts else None,
            "total_permits": len(deduped),
            "solar_permits": len(solar_rows),
            "solar_battery_permits": sum(1 for r in solar_rows if r["subtype"] == "solar_battery"),
            "battery_permits": len(battery_rows),
            "hp_permits": len(hp_rows),
            "solar_unique_addresses": len(solar_addrs),
            "battery_unique_addresses": len(battery_addrs),
            "hp_unique_addresses": len(hp_addrs),
            "dropped_counts": dict(sorted(drops.items())),
        },
        "annual": annual,
        "ytd_jan_aug": ytd_jan_aug,
        "neighborhoods": neighborhoods,
        "stacking": {
            "solar_addresses": len(solar_addrs),
            "hp_addresses": len(hp_addrs),
            "both_addresses": len(both_addrs),
            "hp_with_solar_pct": round(100.0 * len(both_addrs) / len(hp_addrs), 1) if hp_addrs else 0.0,
            "solar_first": seq["solar_first"],
            "same_year": seq["same_year"],
            "hp_first": seq["hp_first"],
        },
        "turnaround": turnaround,
    }


def main():
    # 2. Load all four files and combine them into one list.
    rows = []
    for name, (feat, src) in RAW_FILES.items():
        rows.extend(load_one(name, feat, src))
    print(f"Loaded {len(rows):,} permits from {len(RAW_FILES)} files")

    # Identify addresses and parcels known to be strictly non-residential from the building
    # permit files, checking Proposed Use first so new residential builds (e.g. vacant lot ->
    # apartments) are treated as homes and commercial conversions are filtered out.
    home_addrs, non_home_addrs = set(), set()
    home_parcels, non_home_parcels = set(), set()
    for r in rows:
        if r["source"] != "building":
            continue
        eff_use = r["proposed_use"] or r["existing_use"]
        if not eff_use:
            continue
        parcel = (r["block"], r["lot"])
        if eff_use in HOME_USES:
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

    # 3. Filter status, timeframe, building use, commercial electrical text, and false positives.
    drops = Counter()
    kept = []
    for r in rows:
        if r["status_lower"] not in KEEP_STATUSES:
            drops["status_not_issued_complete"] += 1
            continue
        if r["lat"] is None or r["lon"] is None or r["year"] is None:
            drops["missing_loc_or_date"] += 1
            continue
        if r["year"] < MIN_YEAR:
            drops["pre_2003"] += 1
            continue

        desc = r["description"]
        is_comm_text = bool(COMM_DESC_RE.search(desc)) and not bool(RES_OVERRIDE_RE.search(desc))
        parcel = (r["block"], r["lot"])

        if r["source"] == "building":
            eff_use = r["proposed_use"] or r["existing_use"]
            if eff_use and eff_use not in HOME_USES:
                drops["non_home_building_use"] += 1
                continue
            if not eff_use:
                if r["address"] in strict_non_home_addrs or parcel in strict_non_home_parcels:
                    drops["blank_use_crossref_non_home"] += 1
                    continue
                if is_comm_text:
                    drops["blank_use_commercial_text"] += 1
                    continue
        else:
            if r["address"] in strict_non_home_addrs or parcel in strict_non_home_parcels:
                drops["elec_crossref_non_home"] += 1
                continue
            if is_comm_text:
                drops["elec_commercial_text"] += 1
                continue

        if r["raw_feature"] == "solar":
            has_ess = bool(ESS_RE.search(desc))
            has_strong_pv = bool(STRONG_PV_RE.search(desc))
            has_pv = bool(PV_RE.search(desc))

            if has_ess and not has_strong_pv:
                r["feature"] = "battery"
                r["subtype"] = "standalone"
                r["has_battery"] = True
            else:
                if SOLAR_NON_PV_RE.search(desc) and not has_strong_pv:
                    drops["solar_non_pv"] += 1
                    continue
                if SOLAR_THERMAL_RE.search(desc) and not has_strong_pv:
                    drops["solar_thermal_dhw_pool"] += 1
                    continue
                if SOLAR_DEMO_ONLY_RE.search(desc) and not SOLAR_INSTALL_VERB_RE.search(desc):
                    drops["solar_demo_only"] += 1
                    continue
                if r["source"] == "building" and not has_pv:
                    drops["solar_building_no_pv_keyword"] += 1
                    continue
                r["feature"] = "solar"
                r["has_battery"] = has_ess
                r["subtype"] = "solar_battery" if has_ess else "solar_only"

            m_kw = KW_RE.search(desc)
            if m_kw:
                kw_val = float(m_kw.group(1))
                if 0.5 <= kw_val <= 100:
                    r["kw"] = round(kw_val, 2)
        else:
            if HP_REMOVED_RE.search(desc):
                drops["hp_removed"] += 1
                continue
            is_hvac = bool(HP_HVAC_RE.search(desc))
            is_water = bool(HP_WATER_RE.search(desc))
            if HP_DRYER_RE.search(desc) and not is_hvac and not is_water:
                drops["hp_dryer_only"] += 1
                continue
            if HP_POOL_RE.search(desc) and not is_hvac and not is_water:
                drops["hp_pool_only"] += 1
                continue

            r["feature"] = "heat pump"
            if is_hvac and is_water:
                r["subtype"] = "both"
            elif is_water:
                r["subtype"] = "water_heater"
            elif is_hvac:
                r["subtype"] = "space_hvac"
            else:
                r["subtype"] = "unspecified"

        kept.append(r)

    print(
        f"{len(kept):,} valid residential permits from {MIN_YEAR}+ "
        f"(dropped {drops['elec_crossref_non_home'] + drops['elec_commercial_text']:,} commercial electrical, "
        f"{drops['solar_non_pv'] + drops['solar_thermal_dhw_pool'] + drops['solar_demo_only'] + drops['solar_building_no_pv_keyword']:,} non-PV solar, "
        f"{drops['hp_dryer_only'] + drops['hp_pool_only'] + drops['hp_removed']:,} dryer/pool/removed HP)"
    )

    # 4. Deduplicate: prefer complete over issued, then building over electrical,
    #    keeping distinct units / street suffixes separate and merging metadata from dropped duplicates.
    kept.sort(key=lambda r: (0 if r["status_lower"] == "complete" else 1, 0 if r["source"] == "building" else 1))
    seen = {}
    deduped = []
    for r in kept:
        key = (r["address"], r["st_num_suf"], r["unit"], r["feature"], r["year"])
        if key in seen:
            winner = seen[key]
            if not winner["has_battery"] and r["has_battery"]:
                winner["has_battery"] = True
                if winner["feature"] == "solar":
                    winner["subtype"] = "solar_battery"
            if winner["kw"] is None and r["kw"] is not None:
                winner["kw"] = r["kw"]
            if winner["units"] == 0 and r["units"] > 0:
                winner["units"] = r["units"]
            if winner["feature"] == "heat pump" and winner["subtype"] == "unspecified" and r["subtype"] != "unspecified":
                winner["subtype"] = r["subtype"]
            drops["deduped"] += 1
            continue
        seen[key] = r
        deduped.append(r)

    print(f"{len(deduped):,} after removing {drops['deduped']:,} duplicates")

    # Identify addresses that have both solar PV and heat pump permits.
    solar_addrs = {r["address"] for r in deduped if r["feature"] == "solar"}
    hp_addrs = {r["address"] for r in deduped if r["feature"] == "heat pump"}
    stacked_addrs = solar_addrs & hp_addrs

    # 5. Save the clean files.
    OUT_FOLDER.mkdir(parents=True, exist_ok=True)

    points_fields = [
        "permit_number", "feature", "subtype", "source", "status", "year", "month",
        "zip", "neighborhood", "lat", "lon", "kw", "units", "description",
    ]
    with open(OUT_FOLDER / "permits_points.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(points_fields)
        for r in deduped:
            writer.writerow([
                r["permit_number"],
                r["feature"],
                r["subtype"],
                r["source"],
                r["status_lower"],
                r["year"],
                r["month"],
                r["zip"],
                r["neighborhood"],
                r["lat"],
                r["lon"],
                "" if r["kw"] is None else f"{r['kw']:.2f}",
                r["units"] if r["units"] > 0 else "",
                r["description"],
            ])

    counts = Counter((r["zip"], r["year"], r["feature"], r["subtype"]) for r in deduped)
    with open(OUT_FOLDER / "permits_by_zip_year.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["zip", "year", "feature", "subtype", "permits"])
        for (zip_code, year, feature, subtype), total in sorted(counts.items()):
            writer.writerow([zip_code, year, feature, subtype, total])

    with open(OUT_FOLDER / "map_points.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["feature", "subtype", "year", "neighborhood", "lat", "lon", "kw", "units", "stacked"])
        for r in deduped:
            writer.writerow([
                r["feature"],
                r["subtype"],
                r["year"],
                r["neighborhood"],
                round(r["lat"], 5),
                round(r["lon"], 5),
                "" if r["kw"] is None else f"{r['kw']:.2f}",
                r["units"] if r["units"] > 0 else "",
                "1" if r["address"] in stacked_addrs else "0",
            ])

    chart_data = build_chart_data(rows, deduped, drops)
    with open(OUT_FOLDER / "chart_data.json", "w", encoding="utf-8") as f:
        json.dump(chart_data, f, indent=2)
        f.write("\n")

    try:
        import build_charts
    except ImportError:
        from scripts import build_charts

    chart_paths = build_charts.generate_all(chart_data, Path("charts"))

    print(
        "Saved data/clean/permits_points.csv, data/clean/permits_by_zip_year.csv, "
        f"data/clean/map_points.csv, data/clean/chart_data.json, and {len(chart_paths)} SVG charts in charts/"
    )
    feature_counts = Counter(r["feature"] for r in deduped)
    for feature in sorted(feature_counts):
        print(f"  {feature}: {feature_counts[feature]:,}")


if __name__ == "__main__":
    main()
