"""
Step 3: price series. ACS median value (B25077) is the dollar level; FHFA is used to
(a) test it, and (b) fill 2020.

(a) Anchoring test. For an anchor year A, the FHFA-implied dollar value is
        value_hpi(s, y) = ACS value(s, A) * HPI(s, y) / HPI(s, A)
    using the purchase-only, seasonally adjusted index, averaged over the year.
    Error(s, y) = value_hpi / ACS value - 1.
      > 0: sale prices (FHFA) rose more than owners' self-reported values (ACS)
      < 0: owners report more growth than the repeat-sales index shows
    Run for anchors 2005 and 2015. A level shift that stays flat = the two series agree on
    growth; a trend = they disagree.

(b) 2020 bridge. No standard ACS 1-year exists for 2020. Value:
        v2020 = v2019 * (HPI2020 / HPI2019) * R ** 0.5,  R = (v2021/v2019) / (HPI2021/HPI2019)
    i.e. follow FHFA's path but spread the 2019->2021 ACS/FHFA gap evenly (in logs) so the
    bridge lands exactly on both real ACS years. Other dollar medians (income, taxes, owner
    costs, rent) have no index, so they use the geometric mean of 2019 and 2021.
    Bridged cells are flagged `bridged_2020`. Rent-burden bins stay empty for 2020.

Outputs:
  data/processed/state_year_prices.csv   base panel + 2020 bridge (flagged)
  data/processed/us_year_prices.csv      same bridge for the US row
  outputs/step3_hpi_vs_acs.csv           anchoring error by state x year x anchor

Run:  conda run -n intro_ds python src/03_prices.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUTS = ROOT / "data" / "processed", ROOT / "outputs"
ANCHORS = [2005, 2015]
HIGH_COST = ["CA", "HI", "MA", "NY", "DC", "WA"]   # where FHFA's conforming-only sample is most likely to bias growth
BRIDGE_GEO = ["inc_hh", "inc_own", "inc_rent", "re_tax", "owner_cost_mtg", "rent", "pop"]


def anchoring_errors(p):
    """Error of the FHFA-implied value against ACS, for every ACS year and anchor."""
    acs = p[p.acs_year]
    out = []
    for a in ANCHORS:
        base = acs[acs.year == a].set_index("fips")[["value", "hpi_po_sa"]]
        e = acs[["fips", "usps", "year", "value", "hpi_po_sa"]].copy()
        e["anchor"] = a
        e["value_hpi"] = e.fips.map(base.value) * e.hpi_po_sa / e.fips.map(base.hpi_po_sa)
        e["err"] = e.value_hpi / e.value - 1
        out.append(e)
    return pd.concat(out, ignore_index=True)


def bridge_2020(p):
    p = p.set_index(["fips", "year"]).sort_index()
    y19, y20, y21 = (p.xs(y, level="year") for y in (2019, 2020, 2021))
    R = (y21.value / y19.value) / (y21.hpi_po_sa / y19.hpi_po_sa)
    bridged = {"value": y19.value * (y20.hpi_po_sa / y19.hpi_po_sa) * np.sqrt(R)}
    for c in BRIDGE_GEO:
        bridged[c] = np.sqrt(y19[c] * y21[c])
    for c, s in bridged.items():
        p.loc[(slice(None), 2020), c] = s.values   # both indexed by fips in the same sorted order
    p["bridged_2020"] = p.index.get_level_values("year") == 2020
    return p.reset_index(), R


if __name__ == "__main__":
    p = pd.read_csv(PROC / "state_year_base.csv", dtype={"fips": str})
    err = anchoring_errors(p)
    OUTS.mkdir(exist_ok=True)
    err.round(4).to_csv(OUTS / "step3_hpi_vs_acs.csv", index=False)

    pb, R = bridge_2020(p)
    # check: bridge must reproduce the real 2019 and 2021 values and fill every state's 2020
    assert pb.loc[pb.year == 2020, ["value"] + BRIDGE_GEO].notna().all().all()
    assert (pb.loc[pb.year != 2020, "value"].values == p.loc[p.year != 2020, "value"].values).all()
    pb.to_csv(PROC / "state_year_prices.csv", index=False)
    us, _ = bridge_2020(pd.read_csv(PROC / "us_year_base.csv", dtype={"fips": str}))
    us.to_csv(PROC / "us_year_prices.csv", index=False)

    pd.set_option("display.width", 160)
    for a in ANCHORS:
        e = err[(err.anchor == a) & (err.year != a)]
        by_year = e.groupby("year").err.agg(median="median", mean_abs=lambda s: s.abs().mean(),
                                             p10=lambda s: s.quantile(.1), p90=lambda s: s.quantile(.9))
        print(f"\n=== Anchor {a}: FHFA-implied value vs ACS, across 51 states (error, %) ===")
        print((by_year * 100).round(1).to_string())
        last = e[e.year == 2025].set_index("usps").err.sort_values() * 100
        print(f"2025 error, most negative (owners report MORE growth than sales): "
              f"{last.head(6).round(1).to_dict()}")
        print(f"2025 error, most positive (sales rose MORE than owners report):  "
              f"{last.tail(6).round(1).to_dict()}")
        mape = e.groupby("usps").err.apply(lambda s: s.abs().mean() * 100)
        print(f"Per-state mean |error|: median {mape.median():.1f}%, max {mape.max():.1f}% ({mape.idxmax()})")
        print(f"High-cost states, 2025 error: {last.reindex(HIGH_COST).round(1).to_dict()}")

    # The bust: did owners mark values down as fast as sales prices fell? (2006 -> 2011)
    acs = p[p.acs_year].set_index(["usps", "year"])
    bust = pd.DataFrame({
        "acs_chg": acs.xs(2011, level="year").value / acs.xs(2006, level="year").value - 1,
        "hpi_chg": acs.xs(2011, level="year").hpi_po_sa / acs.xs(2006, level="year").hpi_po_sa - 1,
    }) * 100
    bust["gap"] = bust.acs_chg - bust.hpi_chg
    print("\n=== 2006->2011 bust: change in ACS value vs FHFA index (%) ===")
    print(f"Median state: ACS {bust.acs_chg.median():.1f}%, FHFA {bust.hpi_chg.median():.1f}%")
    print("Largest FHFA drops:")
    print(bust.sort_values("hpi_chg").head(6).round(1).to_string())

    print("\n=== 2020 bridge ===")
    r = (R.rename(lambda f: p.set_index("fips").usps.drop_duplicates().get(f, f)) - 1) * 100
    print(f"ACS vs FHFA 2019->2021 growth gap R-1 (%): median {r.median():.1f}, "
          f"range {r.min():.1f} ({r.idxmin()}) to {r.max():.1f} ({r.idxmax()})")
    v = pb.pivot(index="usps", columns="year", values="value")
    g = (v[2020] / v[2019] - 1) * 100
    print(f"Bridged 2019->2020 value growth: median {g.median():.1f}%, range {g.min():.1f} to {g.max():.1f}")
    print(v.loc[["CA", "TX", "NY", "FL", "ID", "WV"], [2019, 2020, 2021]].round(0).to_string())
