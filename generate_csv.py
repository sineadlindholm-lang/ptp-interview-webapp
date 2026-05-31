"""
Build a Census API request for the Total Population (and a few additional
socio-economic fields) of every US Congressional District in Arizona,
Michigan, Pennsylvania, and Wisconsin, then write the result to a CSV.

Dataset: 2022 American Community Survey 5-Year Estimates, Detailed Tables
         (api.census.gov/data/2022/acs/acs5)

Variables requested:
    NAME          District name
    B01003_001E   Total population            (REQUIRED)
    B19013_001E   Median household income ($, 2022 inflation-adjusted)
    B01002_001E   Median age (years)
    B19301_001E   Per capita income ($)
    B25077_001E   Median value, owner-occupied housing units ($)
    B25064_001E   Median gross rent ($/month)
    B25001_001E   Total housing units

Geography: congressional district:* in state:04,26,42,55
    04 = Arizona, 26 = Michigan, 42 = Pennsylvania, 55 = Wisconsin
"""

import csv
import os
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

API_KEY = os.environ.get("CENSUS_API_KEY")
if not API_KEY:
    sys.exit(
        "Set the CENSUS_API_KEY environment variable first, e.g.\n"
        "    export CENSUS_API_KEY=your_key   (get one free at "
        "https://api.census.gov/data/key_signup.html)"
    )

DATASET = "https://api.census.gov/data/2022/acs/acs5"

# Census variable code -> friendly CSV column name
VARIABLES = {
    "NAME": "district_name",
    "B01003_001E": "total_population",
    "B19013_001E": "median_household_income",
    "B01002_001E": "median_age",
    "B19301_001E": "per_capita_income",
    "B25077_001E": "median_home_value",
    "B25064_001E": "median_gross_rent",
    "B25001_001E": "total_housing_units",
}

STATE_FIPS = {"04": "Arizona", "26": "Michigan", "42": "Pennsylvania", "55": "Wisconsin"}

# Numeric columns the Census returns as strings; cast for a clean CSV.
INT_COLS = {
    "total_population",
    "median_household_income",
    "per_capita_income",
    "median_home_value",
    "median_gross_rent",
    "total_housing_units",
}
FLOAT_COLS = {"median_age"}


def build_url() -> str:
    params = {
        "get": ",".join(VARIABLES.keys()),
        "for": "congressional district:*",
        "in": "state:" + ",".join(STATE_FIPS.keys()),
        "key": API_KEY,
    }
    return f"{DATASET}?{urlencode(params, safe=',:* ')}"


def fetch(url: str) -> list[list[str]]:
    with urlopen(url, timeout=60) as resp:
        import json

        return json.load(resp)


def to_clean_rows(raw: list[list[str]]) -> tuple[list[str], list[dict]]:
    header = raw[0]
    out_fields = [
        "state_fips",
        "state",
        "congressional_district",
        "district_name",
        "total_population",
        "median_household_income",
        "median_age",
        "per_capita_income",
        "median_home_value",
        "median_gross_rent",
        "total_housing_units",
    ]
    rows = []
    for record in raw[1:]:
        rec = dict(zip(header, record))
        row = {
            "state_fips": rec["state"],
            "state": STATE_FIPS.get(rec["state"], rec["state"]),
            "congressional_district": rec["congressional district"],
        }
        for code, name in VARIABLES.items():
            value = rec[code]
            # Census uses large negative sentinels (e.g. -666666666) for
            # suppressed/null estimates; blank those out.
            if name in INT_COLS:
                row[name] = int(value) if value and not value.startswith("-") else ""
            elif name in FLOAT_COLS:
                row[name] = float(value) if value and not value.startswith("-") else ""
            else:
                row[name] = value
        rows.append(row)
    rows.sort(key=lambda r: (r["state"], int(r["congressional_district"])))
    return out_fields, rows


def main() -> None:
    url = build_url()
    print("Request URL:\n" + url + "\n", file=sys.stderr)
    raw = fetch(url)
    fields, rows = to_clean_rows(raw)
    out_path = os.path.join(os.path.dirname(__file__), "census_districts.csv")
    with open(out_path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} districts to {out_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
