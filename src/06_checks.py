"""
Step 6: self-correction. Every extreme state is cross-checked before it is called a finding.

Which states are tested: for each headline metric, the top 3 and bottom 3 states, plus any
state more than 2 standard deviations from the mean.

The four checks. Each recomputes the SAME metric from different inputs and asks whether the
state stays extreme (top/bottom 5 for levels, top/bottom 10 for changes, top/bottom 3 for the
rank-move metric):
  1. moe   ACS sampling error: push that state's inputs to the adverse end of their 90% margin
           of error (value, incomes, owner costs, rent, taxes; latest year one way, base year
           the other). Worst case, since errors are treated as all lining up against the claim.
  2. fhfa  Price from the FHFA sales index instead of owners' reports:
           value(y) = ACS value(2015) * HPI(y) / HPI(2015). Levels anchored in a calm year;
           growth is pure FHFA growth.
  3. own   Owner-household income instead of all-household income (N/A for metrics that don't
           use household income).
  4. acs5  ACS 5-year estimates (bigger samples) for a window around each year:
           2005/2006 -> 2005-09, 2012 -> 2010-14, 2015 -> 2013-17, 2025 -> 2020-24,
           at the average mortgage rate of the window.
Verdict (plan rule): a finding if it survives at least 2 of the applicable checks. Reported
in full so a claim that passes only the sampling-error check is visible. Stricter rule for
price-growth claims: they must also pass the fhfa check, the only check not built on owners'
self-reported values.

Also: the North Dakota test (is ACS value growth > FHFA growth explained by new, bigger
housing stock?) and the Utah/Idaho test (new-buyer gap beyond what price-to-income predicts).

Output: outputs/step6_checks.csv
Run:    conda run -n intro_ds python src/06_checks.py
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUTS = ROOT / "data" / "processed", ROOT / "outputs"
_spec = importlib.util.spec_from_file_location("m4", ROOT / "src" / "04_metrics.py")
m4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m4)

YEARS_USED = [2005, 2006, 2012, 2015, 2025]
ACS5_WINDOW = {2005: 2009, 2006: 2009, 2012: 2014, 2015: 2017, 2025: 2024}   # year -> 5-year end year
# column -> sign of its effect on the metrics (+1 raises burden). Used for the adverse MOE push.
MOE_COLS = {"value": +1, "re_tax": +1, "inc_hh": -1, "inc_own": -1, "inc_rent": -1, "owner_cost_mtg": -1, "rent": -1}


def at(d, y, col):
    # Rankings and "extreme" tests are among the 50 states; DC is a city and is reported separately.
    return d[(d.year == y) & (d.usps != "DC")].set_index("usps")[col]


# metric name -> (function of a metrics panel, kind). kind sets how many ranks count as "still extreme".
METRICS = {
    "pti_2025":           (lambda d: at(d, 2025, "pti"), "level"),
    "payti_10_2025":      (lambda d: at(d, 2025, "payti_10"), "level"),
    "pti_chg_2005_2025":  (lambda d: at(d, 2025, "pti") / at(d, 2005, "pti") - 1, "change"),
    "pti_chg_2015_2025":  (lambda d: at(d, 2025, "pti") / at(d, 2015, "pti") - 1, "change"),
    "pti_chg_2012_2025":  (lambda d: at(d, 2025, "pti") / at(d, 2012, "pti") - 1, "change"),
    "payti_pp_2006_2025": (lambda d: at(d, 2025, "payti_10") - at(d, 2006, "payti_10"), "change"),
    "newbuyer_vs_owner_2025": (lambda d: at(d, 2025, "newbuyer_vs_owner"), "level"),
    "payti_rent_2025":    (lambda d: at(d, 2025, "payti_10_rent"), "level"),
    "rank_move_2025":     (lambda d: at(d, 2025, "pti").rank(ascending=False) - at(d, 2025, "payti_10").rank(ascending=False), "rank"),
}
K = {"level": 5, "change": 10, "rank": 3}
# The 2006-vs-2025 section names the top 8 risers and bottom 5 fallers, so test that many.
N_TESTED = {"payti_pp_2006_2025": 8}
PRICE_GROWTH = {"pti_chg_2005_2025", "pti_chg_2015_2025", "pti_chg_2012_2025", "payti_pp_2006_2025"}


def inputs():
    st = pd.read_csv(PROC / "state_year_prices.csv", dtype={"fips": str})
    st = st[st.year.isin(YEARS_USED)].copy()
    us = pd.read_csv(PROC / "us_year_prices.csv")
    nat_tax = (us.re_tax / us.value).set_axis(us.year)
    rates = st.groupby("year").rate_30y.first()
    allrates = pd.read_csv(PROC / "state_year_base.csv").groupby("year").rate_30y.first()
    return st, nat_tax, allrates


def variant_fhfa(st):
    d = st.copy()
    full = pd.read_csv(PROC / "state_year_prices.csv", dtype={"fips": str})
    full = full[full.usps != "DC"]   # 50 states
    base = full[full.year == 2015].set_index("usps")
    d["value"] = d.usps.map(base.value) * d.hpi_po_sa / d.usps.map(base.hpi_po_sa)
    return d


def variant_own(st):
    return st.assign(inc_hh=st.inc_own)


def variant_acs5(st, allrates):
    a5 = pd.read_csv(PROC / "acs5_state_year.csv", dtype={"fips": str})
    rows = []
    for y, end in ACS5_WINDOW.items():
        w = a5[a5.year == end].copy()
        w["year"] = y
        w["rate_30y"] = allrates.loc[end - 4:end].mean()   # average rate over the 5-year window
        rows.append(w)
    d = pd.concat(rows, ignore_index=True)
    if d.re_tax.isna().any():   # 2005-09 5-year lacks the property-tax table: use the 1-year 2006 tax rate
        t06 = st[st.year == 2006].set_index("usps")
        miss = d.re_tax.isna()
        d.loc[miss, "re_tax"] = d.loc[miss, "usps"].map(t06.re_tax / t06.value) * d.loc[miss, "value"]
    return d


def variant_moe(st, state, push):
    """Push one state's inputs to the edge of their 90% MOE. push=-1 lowers the burden in the
    latest year and raises it in the base years (adverse to a 'high' claim); push=+1 the reverse."""
    d = st.copy()
    sel = d.usps == state
    for c, sign in MOE_COLS.items():
        moe = d.loc[sel, f"{c}_moe"]
        yr_sign = np.where(d.loc[sel, "year"] == 2025, 1, -1)
        d.loc[sel, c] = d.loc[sel, c] + push * sign * yr_sign * moe
    return d


def still_extreme(series, state, side, k):
    r = series.rank(ascending=(side == "low"))   # rank 1 = most extreme on that side
    return bool(r[state] <= k)


if __name__ == "__main__":
    st, nat_tax, allrates = inputs()
    calc = lambda d: m4.add_metrics(d, nat_tax)
    base = calc(st)
    variants = {"fhfa": calc(variant_fhfa(st)), "own": calc(variant_own(st)), "acs5": calc(variant_acs5(st, allrates))}

    rows = []
    for name, (f, kind) in METRICS.items():
        main = f(base)
        z = (main - main.mean()) / main.std()
        n = N_TESTED.get(name, 3)
        cands = {**{s: "high" for s in main.nlargest(n).index}, **{s: "low" for s in main.nsmallest(n).index}}
        cands.update({s: ("high" if z[s] > 0 else "low") for s in z[z.abs() > 2].index})
        if kind == "rank":   # only the big movers matter here
            cands = {s: ("high" if main[s] > 0 else "low") for s in main.abs().nlargest(3).index}
        alt = {v: f(variants[v]) for v in variants}
        for s, side in cands.items():
            k = K[kind]
            res = {"metric": name, "state": s, "side": side, "value": main[s],
                   "rank": int(main.rank(ascending=(side == "low"))[s]), "z": round(z[s], 2)}
            push = -1 if side == "high" else +1
            res["moe"] = still_extreme(f(calc(variant_moe(st, s, push))), s, side, k)
            for v, a in alt.items():
                same = np.allclose(a.reindex(main.index).values, main.values, equal_nan=True)
                res[v] = None if same else still_extreme(a, s, side, k)
                res[f"{v}_value"] = a[s]
            checks = [res[c] for c in ["moe", "fhfa", "own", "acs5"] if res[c] is not None]
            res["passed"], res["applicable"] = sum(checks), len(checks)
            res["verdict"] = ("ROBUST" if res["passed"] == res["applicable"] else
                              "FINDING" if res["passed"] >= 2 else "NOT A FINDING")
            # Stricter rule (agreed after the first run): moe/own/acs5 all reuse owners' self-reported
            # values, so FHFA is the only independent price check. A price-growth claim must pass it.
            if name in PRICE_GROWTH and res["fhfa"] is False:
                res["verdict"] = "NOT A FINDING"
            rows.append(res)
    out = pd.DataFrame(rows)
    OUTS.mkdir(exist_ok=True)
    out.round(4).to_csv(OUTS / "step6_checks.csv", index=False)

    pd.set_option("display.width", 220)
    fmt = out.copy()
    for c in ["moe", "fhfa", "own", "acs5"]:
        fmt[c] = fmt[c].map({True: "pass", False: "FAIL", None: "n/a"})
    fmt["value"] = fmt.value.round(3)
    print("=== Cross-checks (rank: 1 = most extreme on that side) ===")
    for m, g in fmt.groupby("metric", sort=False):
        print(f"\n{m}  (still extreme = top/bottom {K[METRICS[m][1]]})")
        print(g[["state", "side", "value", "rank", "z", "moe", "fhfa", "own", "acs5", "passed", "applicable", "verdict"]]
              .to_string(index=False))
    print("\nVerdict counts:", out.verdict.value_counts().to_dict())
    print("Not findings:", out.loc[out.verdict == "NOT A FINDING", ["metric", "state"]].values.tolist())

    # ---- The North Dakota test: does new housing stock explain ACS growth > FHFA growth?
    full = pd.read_csv(PROC / "state_year_prices.csv", dtype={"fips": str})
    full = full[full.usps != "DC"]   # 50 states
    a, b = full[full.year == 2005].set_index("usps"), full[full.year == 2025].set_index("usps")
    t = pd.DataFrame({
        "acs_minus_fhfa": np.log(b.value / a.value) - np.log(b.hpi_po_sa / a.hpi_po_sa),
        "stock_growth": b.housing_units / a.housing_units - 1,
        "year_built_shift": b.year_built_own - a.year_built_own,   # years newer (+) the median owned home got
    })
    print("\n=== Why do owners' values outgrow sale prices? (2005->2025, across 50 states) ===")
    print(f"corr(ACS-minus-FHFA log growth, housing-stock growth) = {t.acs_minus_fhfa.corr(t.stock_growth):.2f} "
          f"(Spearman {t.acs_minus_fhfa.corr(t.stock_growth, method='spearman'):.2f})")
    print(f"corr(ACS-minus-FHFA, shift in median year built of owned homes) = {t.acs_minus_fhfa.corr(t.year_built_shift):.2f} "
          f"(Spearman {t.acs_minus_fhfa.corr(t.year_built_shift, method='spearman'):.2f})")
    show = t.assign(rank_gap=t.acs_minus_fhfa.rank(ascending=False), rank_stock=t.stock_growth.rank(ascending=False))
    print(show.loc[["ND", "SD", "AR", "LA", "MS", "TX", "UT", "ID", "NY", "NJ", "CT", "VT"]]
          .assign(acs_minus_fhfa=lambda x: (np.expm1(x.acs_minus_fhfa) * 100).round(0),
                  stock_growth=lambda x: (x.stock_growth * 100).round(0)).to_string())
    print(f"Median state: stock growth {t.stock_growth.median():.0%}, year-built shift {t.year_built_shift.median():+.0f} years")

    # ---- Utah / Idaho: new-buyer gap beyond what price-to-income predicts
    g = base[(base.year == 2025) & (base.usps != "DC")].set_index("usps")
    slope, icpt = np.polyfit(np.log(g.pti), np.log(g.newbuyer_vs_owner), 1)
    resid = np.log(g.newbuyer_vs_owner) - (icpt + slope * np.log(g.pti))
    g24 = calc(st.assign(year=st.year)).pipe(lambda d: d)   # unchanged; 2024 check below uses state_year.csv
    sy = pd.read_csv(PROC / "state_year.csv")
    h = sy[(sy.year == 2024) & (sy.usps != "DC")].set_index("usps")
    s24, i24 = np.polyfit(np.log(h.pti), np.log(h.newbuyer_vs_owner), 1)
    r24 = np.log(h.newbuyer_vs_owner) - (i24 + s24 * np.log(h.pti))
    print("\n=== New-buyer gap beyond price-to-income (log residual; + = gap bigger than PTI predicts) ===")
    print(f"2025 fit: log gap = {icpt:.2f} + {slope:.2f} log PTI, R^2 = {np.corrcoef(np.log(g.pti), np.log(g.newbuyer_vs_owner))[0,1]**2:.2f}")
    print("Largest + residuals 2025:", (resid.nlargest(6) * 100).round(1).to_dict())
    print("Same states in 2024:     ", (r24.reindex(resid.nlargest(6).index) * 100).round(1).to_dict())
    print("Largest - residuals 2025:", (resid.nsmallest(5) * 100).round(1).to_dict())
    hp = full[full.year.isin([2015, 2025])].pivot(index="usps", columns="year", values="hpi_po_sa")
    print(f"corr(residual, FHFA growth 2015->2025) = {resid.corr(np.log(hp[2025] / hp[2015]), method='spearman'):.2f} (Spearman)")
