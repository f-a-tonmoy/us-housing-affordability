"""
Step 1: acquisition. Downloads every raw source into data/raw/ and logs a manifest.

Sources (see the plan, section B):
  - FHFA HPI, state, purchase-only (SA + NSA) and all-transactions (NSA)
  - Census ACS 1-year (2005-2019, 2021-2025) and 5-year (2009-2024) via the Census Data API
  - FRED: MORTGAGE30US (Freddie Mac PMMS 30-year fixed), CPIAUCSL (CPI-U, for dollar figures only)
  - Census state reference file (FIPS <-> USPS crosswalk)

Raw files are re-fetchable, so data/raw/ is gitignored. The Census key is read from .env
(CENSUS_API_KEY) and never written to disk or to the manifest.

Run:  conda run -n intro_ds python src/01_fetch.py
"""
import json
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
TODAY = date.today().isoformat()
MANIFEST = []  # one dict per downloaded file


def census_key():
    """Read CENSUS_API_KEY from the project's .env (simple KEY=VALUE parser, no extra dependency)."""
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("CENSUS_API_KEY"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("CENSUS_API_KEY not found in .env")


def get(url, params=None, tries=3):
    """GET with a few retries. Plain requests user agent: if a site blocks it, we report it, not work around it."""
    for i in range(tries):
        r = requests.get(url, params=params, timeout=120)
        if r.status_code == 200:
            return r
        if r.status_code in (429, 500, 502, 503, 504) and i < tries - 1:
            time.sleep(5 * (i + 1))
            continue
        r.raise_for_status()
    r.raise_for_status()


def save(path, content, url, note=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    MANIFEST.append({"file": str(path.relative_to(ROOT)), "url": url, "downloaded": TODAY,
                     "bytes": len(content), "note": note})


# ---------------------------------------------------------------- FHFA
FHFA_BASE = "https://www.fhfa.gov/hpi/download/quarterly_datasets/"


def fetch_fhfa():
    notes = {"hpi_po_state.txt": "purchase-only SA+NSA, 1991Q1=100",
             "hpi_at_state.txt": "all-transactions NSA, 1980Q1=100, no header",
             "hpi_po_us_and_census.txt": "purchase-only SA+NSA, US (division=USA) and census divisions"}
    for name, note in notes.items():
        url = FHFA_BASE + name
        save(RAW / "fhfa" / name, get(url).content, url, note)


# ---------------------------------------------------------------- FRED
def fetch_fred():
    for sid in ["MORTGAGE30US", "CPIAUCSL"]:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
        save(RAW / "fred" / f"{sid}.csv", get(url).content, url)


# ---------------------------------------------------------------- Census reference
def fetch_state_ref():
    url = "https://www2.census.gov/geo/docs/reference/state.txt"
    save(RAW / "census" / "state.txt", get(url).content, url, "FIPS/USPS/name crosswalk, pipe-delimited")


# ---------------------------------------------------------------- ACS
# Estimates and margins of error. Tables that did not exist in early years are dropped
# for that year only (the API names the unknown variable in its error message).
ACS_VARS = (
    ["NAME", "B01003_001E",
     "B25001_001E",   # total housing units (stock growth, for the ACS-vs-FHFA composition test)
     "B25037_002E"]   # median year structure built, owner-occupied (age of the owned stock)
    + [f"{t}{s}" for t in ["B25077_001", "B19013_001", "B25119_001", "B25119_002", "B25119_003",
                           "B25088_002", "B25103_001", "B25064_001"] for s in ("E", "M")]
    + [f"B25070_{i:03d}E" for i in range(1, 12)]  # gross rent as % of income: total, 9 bins, not computed
)
ACS1_YEARS = [y for y in range(2005, 2026) if y != 2020]  # Census released no standard 2020 1-year
ACS5_YEARS = list(range(2009, 2025))                      # 2021-2025 5-year not out until Jan 2027


def fetch_acs_year(year, dataset, key, geo="state:*"):
    """One ACS pull (all states, or geo='us:1' for the nation). Returns (DataFrame, variables the vintage lacks, ...)."""
    url = f"https://api.census.gov/data/{year}/acs/{dataset}"
    wanted, dropped = list(ACS_VARS), []
    while True:
        r = requests.get(url, params={"get": ",".join(wanted), "for": geo, "key": key}, timeout=120)
        if r.status_code == 200:
            break
        # e.g. "error: unknown variable 'B25103_001E'" -> drop it and retry
        msg = r.text
        bad = next((v for v in wanted if f"'{v}'" in msg), None)
        if r.status_code == 400 and bad and bad != "NAME":
            wanted.remove(bad)
            dropped.append(bad)
            continue
        raise RuntimeError(f"ACS {dataset} {year}: HTTP {r.status_code}: {msg[:300]}")
    rows = r.json()
    df = pd.DataFrame(rows[1:], columns=rows[0])
    df.insert(0, "year", year)
    return df, dropped, r.content, url


def fetch_acs():
    key = census_key()
    log = {}
    for dataset, years in [("acs1", ACS1_YEARS), ("acs5", ACS5_YEARS)]:
        for y in years:
            df, dropped, content, url = fetch_acs_year(y, dataset, key)
            # Save the raw JSON exactly as returned; the URL in the manifest has no key.
            save(RAW / "acs" / f"{dataset}_{y}.json", content, f"{url}?get=...&for=state:*",
                 f"{len(df)} rows; missing vars: {','.join(dropped) or 'none'}")
            log[f"{dataset}_{y}"] = {"rows": len(df), "missing": dropped}
            time.sleep(0.3)
    # National medians for the US trend line (a state average is not the US median).
    for y in ACS1_YEARS:
        df, dropped, content, url = fetch_acs_year(y, "acs1", key, geo="us:1")
        save(RAW / "acs" / f"us_acs1_{y}.json", content, f"{url}?get=...&for=us:1",
             f"US total; missing vars: {','.join(dropped) or 'none'}")
        time.sleep(0.3)
    return log


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    fetch_fhfa()
    fetch_fred()
    fetch_state_ref()
    acs_log = fetch_acs()
    (RAW / "manifest.json").write_text(json.dumps(MANIFEST, indent=2), encoding="utf-8")
    print(f"Downloaded {len(MANIFEST)} files on {TODAY}")
    for k, v in acs_log.items():
        print(f"  {k}: {v['rows']} rows, missing: {', '.join(v['missing']) or 'none'}")
