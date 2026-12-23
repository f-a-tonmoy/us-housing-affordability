"""
Step 4: affordability metrics, with fixed assumptions identical across states and years.

Price-to-income (unit-free, same-year dollars):
  pti       = median value / median household income (all households)   <- headline
  pti_own   = ... / median owner-household income
  pti_rent  = ... / median renter-household income

Payment-to-income: monthly cost of buying the state's median-value home at that year's
average 30-year rate, as a share of monthly median household income.
  Fixed assumptions:  30-year fixed, annual mean Freddie Mac PMMS rate;
                      10% down (headline) and 20% down (sensitivity);
                      mortgage insurance 0.5% of the loan a year when down < 20%;
                      homeowners insurance 0.35% of value a year (one national figure:
                      no free, current state-level premium series exists).
  Property tax:       state effective rate = median real estate taxes / median value (ACS),
                      per state and year. This is the only input that differs by state, so it
                      is the only thing that can re-rank states. `payti_10_nattax` uses the US
                      effective rate instead, isolating that effect.

Other measures:
  owner_cost_share   existing mortgaged owners: median monthly owner costs x 12 / median
                     owner income. Owner costs include utilities and fees, so this is biased
                     UP relative to a new buyer's mortgage-tax-insurance payment (conservative).
  newbuyer_vs_owner  new buyer's monthly payment / existing mortgaged owners' median costs
  rent_share         median gross rent x 12 / median renter income
  rent_burden_30/50  share of renters (where computed) paying 30%+ / 50%+ of income on rent
  buy_vs_rent        new buyer's monthly payment / median gross rent

Ratios of medians are not medians of ratios; they describe the typical home against the
typical household, not any one household's burden.

Outputs:
  data/processed/state_year.csv   final state x year table (Phase 1 deliverable)
  data/processed/us_year.csv      same metrics for the US

Run:  conda run -n intro_ds python src/04_metrics.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"

TERM_MONTHS = 360
INSURANCE = 0.0035      # homeowners insurance, share of value per year
PMI = 0.005             # mortgage insurance, share of loan per year, when down payment < 20%
CV_FLAG = 0.15          # ACS coefficient of variation above which a cell is flagged


def pi_factor(rate_pct):
    """Monthly principal + interest per $1 borrowed (standard amortisation formula)."""
    r = rate_pct / 100 / 12
    return r / (1 - (1 + r) ** -TERM_MONTHS)


def monthly_payment(value, rate_pct, tax_rate, down):
    loan = value * (1 - down)
    pmi = PMI * loan / 12 if down < 0.20 else 0.0
    return loan * pi_factor(rate_pct) + tax_rate * value / 12 + INSURANCE * value / 12 + pmi


def add_metrics(d, nat_tax):
    """nat_tax: Series year -> US effective property-tax rate."""
    d = d.copy()
    d["pti"] = d.value / d.inc_hh
    d["pti_own"] = d.value / d.inc_own
    d["pti_rent"] = d.value / d.inc_rent
    d["tax_rate"] = d.re_tax / d.value
    d["pay_10"] = monthly_payment(d.value, d.rate_30y, d.tax_rate, 0.10)
    d["pay_20"] = monthly_payment(d.value, d.rate_30y, d.tax_rate, 0.20)
    d["payti_10"] = d.pay_10 * 12 / d.inc_hh
    d["payti_20"] = d.pay_20 * 12 / d.inc_hh
    d["payti_10_nattax"] = monthly_payment(d.value, d.rate_30y, d.year.map(nat_tax), 0.10) * 12 / d.inc_hh
    d["payti_10_own"] = d.pay_10 * 12 / d.inc_own
    d["payti_10_rent"] = d.pay_10 * 12 / d.inc_rent
    d["owner_cost_share"] = d.owner_cost_mtg * 12 / d.inc_own
    d["newbuyer_vs_owner"] = d.pay_10 / d.owner_cost_mtg
    d["rent_share"] = d.rent * 12 / d.inc_rent
    computed = d.rb_total - d.rb_notcomputed
    d["rent_burden_30"] = d[["rb_30_35", "rb_35_40", "rb_40_50", "rb_50plus"]].sum(axis=1, min_count=4) / computed
    d["rent_burden_50"] = d.rb_50plus / computed
    d["buy_vs_rent"] = d.pay_10 / d.rent
    # ACS precision (MOE is at 90% confidence -> SE = MOE / 1.645). Bridged 2020 cells have no MOE.
    for c in ["value", "inc_hh", "inc_rent", "owner_cost_mtg", "rent"]:
        d[f"{c}_cv"] = d[f"{c}_moe"] / 1.645 / d[c]
    d["low_precision"] = (d[[c for c in d if c.endswith("_cv")]] > CV_FLAG).any(axis=1)
    return d


if __name__ == "__main__":
    st = pd.read_csv(PROC / "state_year_prices.csv", dtype={"fips": str})
    us = pd.read_csv(PROC / "us_year_prices.csv", dtype={"fips": str})
    nat_tax = (us.re_tax / us.value).set_axis(us.year)
    st, us = add_metrics(st, nat_tax), add_metrics(us, nat_tax)

    # ---- checks
    assert st.groupby("year").fips.nunique().eq(51).all()
    assert st[["pti", "payti_10", "payti_20", "owner_cost_share", "rent_share"]].notna().all().all()
    # With one national rate and national tax, payment-to-income is a fixed multiple of
    # price-to-income in each year, so state ranks must match exactly (plan, section A2).
    rho_nat = st.groupby("year")[["pti", "payti_10_nattax"]].apply(
        lambda g: g.pti.corr(g.payti_10_nattax, method="spearman"))
    assert (rho_nat > 0.9999).all(), rho_nat
    # Hand check of the formula: $100,000 at 6% for 30 years = $599.55 a month
    assert abs(100_000 * pi_factor(6.0) - 599.55) < 0.01

    keep_ids = ["fips", "usps", "state", "year", "pop", "acs_year", "bridged_2020", "low_precision", "hpi_thin_sample"]
    inputs = ["value", "value_moe", "inc_hh", "inc_hh_moe", "inc_own", "inc_rent", "owner_cost_mtg", "re_tax",
              "rent", "hpi_po_sa", "hpi_po_nsa", "hpi_at", "rate_30y", "cpi", "to_2025_dollars"]
    metrics = ["pti", "pti_own", "pti_rent", "tax_rate", "pay_10", "pay_20", "payti_10", "payti_20",
               "payti_10_nattax", "payti_10_own", "payti_10_rent", "owner_cost_share", "newbuyer_vs_owner",
               "rent_share", "rent_burden_30", "rent_burden_50", "buy_vs_rent"]
    st[[c for c in keep_ids + inputs + metrics if c in st]].to_csv(PROC / "state_year.csv", index=False)
    us[[c for c in keep_ids + inputs + metrics if c in us]].to_csv(PROC / "us_year.csv", index=False)

    # ---- printout for the step-4 review
    pd.set_option("display.width", 200)
    show = ["year", "value", "inc_hh", "rate_30y", "pti", "pti_own", "pti_rent", "payti_10", "payti_20",
            "owner_cost_share", "newbuyer_vs_owner", "rent_share", "rent_burden_30", "buy_vs_rent"]
    t = us[show].copy()
    print("=== US (ACS US medians; 2020 bridged) ===")
    print(t.round({"value": 0, "inc_hh": 0, "rate_30y": 2, "pti": 2, "pti_own": 2, "pti_rent": 2, "payti_10": 3,
                   "payti_20": 3, "owner_cost_share": 3, "newbuyer_vs_owner": 2, "rent_share": 3,
                   "rent_burden_30": 3, "buy_vs_rent": 2}).to_string(index=False))

    print("\n=== Rank agreement across 51 states (Spearman) ===")
    for y in [2006, 2012, 2019, 2021, 2025]:
        g = st[st.year == y]
        r_st = g.pti.corr(g.payti_10, method="spearman")
        moves = (g.pti.rank(ascending=False) - g.payti_10.rank(ascending=False)).abs()
        print(f"{y}: PTI vs PayTI (state tax) rho={r_st:.3f}; median rank move {moves.median():.0f}, "
              f"states moving 10+ places: {(moves >= 10).sum()}; with national tax rho={rho_nat[y]:.4f}")

    g = st[st.year == 2025].set_index("usps")
    print("\n=== 2025 state extremes ===")
    for c in ["pti", "payti_10", "tax_rate", "owner_cost_share", "newbuyer_vs_owner", "payti_10_rent", "buy_vs_rent"]:
        s = g[c].sort_values()
        print(f"{c:18s} low: {s.head(3).round(3).to_dict()}  high: {s.tail(3).round(3).to_dict()}")
    print("\nStates over 30% payment-to-income (10% down), 2025:", int((g.payti_10 > 0.30).sum()),
          "| 2019:", int((st[st.year == 2019].payti_10 > 0.30).sum()),
          "| 2021:", int((st[st.year == 2021].payti_10 > 0.30).sum()),
          "| 2006:", int((st[st.year == 2006].payti_10 > 0.30).sum()))
    print("Low-precision state-years (any CV > 15%):",
          st.loc[st.low_precision, ["usps", "year"]].groupby("usps").year.apply(list).to_dict() or "none")
