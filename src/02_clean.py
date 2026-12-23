"""
Step 2: clean and merge the raw downloads into one state x year table.

Alignment rules (plan, section D2):
  - Geography: 50 states + DC, keyed by 2-digit FIPS. ACS uses FIPS, FHFA uses USPS codes;
    Census's state.txt is the crosswalk. Puerto Rico is dropped.
  - Time: calendar years 2005-2025. ACS is annual as published (income = past 12 months,
    value = at interview). FHFA = mean of the four quarters. Mortgage rate = mean of the weekly
    readings. CPI-U = mean of the available months. 2026 is partial and left out of the panel.
  - Dollars: ACS dollars are each survey year's own dollars. Nothing is deflated here; the
    factor `to_2025_dollars` (CPI-U annual average) is stored for later dollar comparisons.
    Ratios (price/income, payment/income) are same-year and need no deflating.
  - 2020 has no standard ACS 1-year, so its ACS columns are left empty here (bridged in step 3).

Outputs:
  data/processed/state_year_base.csv   ACS 1-year + FHFA + rate + CPI, 51 states x 2005-2025
  data/processed/acs5_state_year.csv   ACS 5-year (end year 2009-2024), for robustness checks only
  data/processed/us_year_base.csv      same columns for the US as a whole (national trend line)

Run:  conda run -n intro_ds python src/02_clean.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
YEARS = range(2005, 2026)

# ACS variable -> clean column name. Labels were checked as identical in 2005, 2012 and 2025.
ACS_RENAME = {
    "B01003_001E": "pop",
    "B25001_001E": "housing_units",
    "B25037_002E": "year_built_own",                                    # median year built, owner-occupied
    "B25077_001E": "value", "B25077_001M": "value_moe",                 # median value, owner-occupied
    "B19013_001E": "inc_hh", "B19013_001M": "inc_hh_moe",               # median household income, all
    "B25119_002E": "inc_own", "B25119_002M": "inc_own_moe",             # ... owner households
    "B25119_003E": "inc_rent", "B25119_003M": "inc_rent_moe",           # ... renter households
    "B25088_002E": "owner_cost_mtg", "B25088_002M": "owner_cost_mtg_moe",  # median monthly owner costs, with mortgage
    "B25103_001E": "re_tax", "B25103_001M": "re_tax_moe",               # median real estate taxes paid (annual)
    "B25064_001E": "rent", "B25064_001M": "rent_moe",                   # median gross rent (monthly)
    # B25070: renter households by gross rent as % of income
    "B25070_001E": "rb_total", "B25070_002E": "rb_lt10", "B25070_003E": "rb_10_15",
    "B25070_004E": "rb_15_20", "B25070_005E": "rb_20_25", "B25070_006E": "rb_25_30",
    "B25070_007E": "rb_30_35", "B25070_008E": "rb_35_40", "B25070_009E": "rb_40_50",
    "B25070_010E": "rb_50plus", "B25070_011E": "rb_notcomputed",
}


def crosswalk():
    """51-row FIPS / USPS / name table (50 states + DC)."""
    st = pd.read_csv(RAW / "census" / "state.txt", sep="|", dtype=str)
    st = st[st.STATE.astype(int) <= 56].rename(columns={"STATE": "fips", "STUSAB": "usps", "STATE_NAME": "state"})
    st = st[st.fips != "72"][["fips", "usps", "state"]]   # keep states + DC only
    assert len(st) == 51, len(st)
    return st


def load_acs(dataset):
    frames = []
    for p in sorted((RAW / "acs").glob(f"{dataset}_*.json")):
        rows = json.loads(p.read_text())
        df = pd.DataFrame(rows[1:], columns=rows[0])
        df["year"] = int(p.stem.split("_")[1])
        frames.append(df)
    df = pd.concat(frames, ignore_index=True).rename(columns={"state": "fips"})
    df = df[df.fips != "72"].rename(columns=ACS_RENAME)
    num = [c for c in ACS_RENAME.values() if c in df.columns]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce")
    df[num] = df[num].where(df[num] >= 0)   # Census uses large negative codes for "not available"
    return df[["fips", "year"] + num]


def load_us(nat):
    """US-level ACS medians + FHFA US purchase-only index + national inputs, one row per year."""
    frames = []
    for p in sorted((RAW / "acs").glob("us_acs1_*.json")):
        rows = json.loads(p.read_text())
        df = pd.DataFrame(rows[1:], columns=rows[0])
        df["year"] = int(p.stem.split("_")[-1])
        frames.append(df)
    us = pd.concat(frames, ignore_index=True).rename(columns=ACS_RENAME)
    num = [c for c in ACS_RENAME.values() if c in us.columns]
    us[num] = us[num].apply(pd.to_numeric, errors="coerce")
    us[num] = us[num].where(us[num] >= 0)
    h = pd.read_csv(RAW / "fhfa" / "hpi_po_us_and_census.txt", sep="\t")
    h = h[(h.division == "USA") & h.year.isin(YEARS)]
    assert (h.groupby("year").size() == 4).all()
    h = h.groupby("year")[["index_po_seasonally_adjusted", "index_po_not_seasonally_adjusted"]].mean()
    h.columns = ["hpi_po_sa", "hpi_po_nsa"]
    out = (pd.DataFrame({"year": list(YEARS)}).merge(us[["year"] + num], on="year", how="left")
             .merge(h.reset_index(), on="year").merge(nat, on="year"))
    out.insert(0, "fips", "US")
    out.insert(1, "usps", "US")
    out["acs_year"] = out.value.notna()
    assert set(out.loc[~out.acs_year, "year"]) == {2020}
    return out


def load_fhfa(usps_to_fips):
    po = pd.read_csv(RAW / "fhfa" / "hpi_po_state.txt", sep="\t")
    at = pd.read_csv(RAW / "fhfa" / "hpi_at_state.txt", sep="\t", header=None, names=["state", "yr", "qtr", "hpi_at"])
    thin = set(po.loc[po.warning.notna(), "state"])   # <15,000 sales over the latest ten years
    q = po.merge(at, on=["state", "yr", "qtr"], how="left")
    q = q[q.yr.isin(YEARS)]
    assert (q.groupby(["state", "yr"]).size() == 4).all(), "every state-year needs 4 quarters"
    a = (q.groupby(["state", "yr"])[["indx_sa", "indx_nsa", "hpi_at"]].mean().reset_index()
           .rename(columns={"yr": "year", "indx_sa": "hpi_po_sa", "indx_nsa": "hpi_po_nsa"}))
    a["hpi_thin_sample"] = a.state.isin(thin)
    a["fips"] = a.state.map(usps_to_fips)
    assert a.fips.notna().all(), "unmatched FHFA state code"
    return a.drop(columns="state")


def load_fred():
    m = pd.read_csv(RAW / "fred" / "MORTGAGE30US.csv", parse_dates=["observation_date"])
    c = pd.read_csv(RAW / "fred" / "CPIAUCSL.csv", parse_dates=["observation_date"])
    rate = m.groupby(m.observation_date.dt.year).MORTGAGE30US.agg(rate_30y="mean", rate_weeks="size")
    cpi = c.dropna().groupby(c.dropna().observation_date.dt.year).CPIAUCSL.agg(cpi="mean", cpi_months="size")
    nat = rate.join(cpi).loc[list(YEARS)].rename_axis("year").reset_index()
    assert (nat.rate_weeks >= 50).all() and (nat.cpi_months >= 11).all()
    nat["to_2025_dollars"] = nat.loc[nat.year == 2025, "cpi"].iloc[0] / nat.cpi
    return nat


def partial_2026():
    """Inputs for the article's clearly labelled 2026 scenario (no 2026 ACS exists yet):
    FHFA purchase-only SA index, mean of 2026 Q1-Q3 vs the same quarters of 2025, for each state and
    the US, plus the 2026 year-to-date average 30-year rate."""
    po = pd.read_csv(RAW / "fhfa" / "hpi_po_state.txt", sep="\t")
    us = pd.read_csv(RAW / "fhfa" / "hpi_po_us_and_census.txt", sep="\t")
    us = us[us.division == "USA"].rename(columns={"division": "state", "year": "yr", "index_po_seasonally_adjusted": "indx_sa"})
    q = pd.concat([po[["state", "yr", "qtr", "indx_sa"]], us[["state", "yr", "qtr", "indx_sa"]]])
    q26 = q[q.yr == 2026]
    qtrs = sorted(q26.qtr.unique())
    assert (q26.groupby("state").size() == len(qtrs)).all(), "every state needs the same 2026 quarters"
    same = q[q.qtr.isin(qtrs)]
    out = same.pivot_table(index="state", columns="yr", values="indx_sa", aggfunc="mean")[[2025, 2026]]
    out.columns = ["hpi_2025_same_qtrs", "hpi_2026_ytd"]
    m = pd.read_csv(RAW / "fred" / "MORTGAGE30US.csv", parse_dates=["observation_date"])
    m26 = m[m.observation_date.dt.year == 2026]
    out["quarters_2026"] = f"Q{qtrs[0]}-Q{qtrs[-1]}"
    out["rate_2026_ytd"], out["rate_weeks_2026"] = m26.MORTGAGE30US.mean(), len(m26)
    out["rate_last_date"] = m26.observation_date.max().date().isoformat()
    return out.reset_index().rename(columns={"state": "usps"}).replace({"usps": {"USA": "US"}})


if __name__ == "__main__":
    xw = crosswalk()
    acs1 = load_acs("acs1")
    fhfa = load_fhfa(dict(zip(xw.usps, xw.fips)))
    nat = load_fred()

    # Full 51 x 21 grid so 2020 exists as a row (FHFA and rates have it; ACS does not).
    grid = xw.merge(pd.DataFrame({"year": list(YEARS)}), how="cross")
    panel = (grid.merge(acs1, on=["fips", "year"], how="left")
                 .merge(fhfa, on=["fips", "year"], how="left")
                 .merge(nat, on="year", how="left"))
    panel["acs_year"] = panel.value.notna()

    # ---- checks
    assert len(panel) == 51 * len(YEARS)
    assert panel.groupby("year").fips.nunique().eq(51).all()
    assert set(panel.loc[~panel.acs_year, "year"]) == {2020}, "only 2020 may lack ACS"
    assert panel.hpi_po_sa.notna().all() and panel.rate_30y.notna().all()
    assert set(acs1.fips) == set(xw.fips), "ACS and crosswalk disagree on states"

    OUT.mkdir(parents=True, exist_ok=True)
    panel.to_csv(OUT / "state_year_base.csv", index=False)
    acs5 = xw.merge(load_acs("acs5"), on="fips", how="left")
    acs5.to_csv(OUT / "acs5_state_year.csv", index=False)
    us = load_us(nat)
    us.to_csv(OUT / "us_year_base.csv", index=False)
    p26 = partial_2026()
    p26.to_csv(OUT / "partial_2026.csv", index=False)
    print(f"partial_2026.csv: {len(p26)} rows, {p26.quarters_2026.iloc[0]}, rate {p26.rate_2026_ytd.iloc[0]:.2f}% "
          f"over {p26.rate_weeks_2026.iloc[0]} weeks to {p26.rate_last_date.iloc[0]}")
    print(f"us_year_base.csv: {len(us)} rows (US medians, FHFA US index)")

    # ---- printout for the step-2 review
    print(f"state_year_base.csv: {panel.shape[0]} rows x {panel.shape[1]} cols, "
          f"{panel.fips.nunique()} states, {panel.year.min()}-{panel.year.max()}")
    print(f"acs5_state_year.csv: {acs5.shape[0]} rows, end years {acs5.year.min()}-{acs5.year.max()}")
    acs_cols = [c for c in ACS_RENAME.values() if c in panel]
    miss = panel.loc[panel.acs_year, acs_cols].isna().sum()
    print("Missing ACS cells outside 2020:", miss[miss > 0].to_dict() or "none")
    print("FHFA thin-sample states:", sorted(panel.loc[panel.hpi_thin_sample, "usps"].unique()))
    print("\nNational inputs by year:")
    print(nat[["year", "rate_30y", "rate_weeks", "cpi", "cpi_months", "to_2025_dollars"]]
          .round(3).to_string(index=False))
