"""
Step 5: descriptive analytics on data/processed/state_year.csv and us_year.csv.

  1. National trend turning points.
  2. Rankings on price-to-income vs payment-to-income, and which states move (and why).
  3. Price growth vs income growth over 10 years (2015-25), 20 years (2005-25) and from the
     trough (2012-25), using BOTH price measures (ACS value, FHFA index). A state counts as a
     robust outlier only if both measures put it in the top (or bottom) 10.
  4. Rate effect: exact log split of the change in payment-to-income into price, income, rate
     and property-tax parts. ln(PayTI) = ln(B) + ln(P) - ln(Y), where the bracket
     B = P&I factor x (1 - down) + PMI + tax rate + insurance carries rate and tax; B's change
     is split between rate and tax with a two-factor Shapley average (order-independent).
     Plus a counterfactual: 2025 payment-to-income at the 2019 rate.
  5. 2006 (bubble peak) vs 2025 by state.
  6. New buyer vs existing owner, and the renter view, by state.

Output: outputs/step5_state_summary.csv (one row per state), printed key numbers.
Run:    conda run -n intro_ds python src/05_descriptives.py
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUTS = ROOT / "data" / "processed", ROOT / "outputs"

# Reuse the exact payment assumptions from step 4 (file name starts with a digit, so load by path).
_spec = importlib.util.spec_from_file_location("m4", ROOT / "src" / "04_metrics.py")
m4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m4)
DOWN = 0.10
SAND = ["AZ", "CA", "FL", "NV"]   # the 2000s bubble's epicentre states, for the 2006 comparison


def bracket(rate, tax):
    """Monthly cost per $1 of value / 12-month scale: payment = value * bracket / 12 (10% down)."""
    return 12 * m4.pi_factor(rate) * (1 - DOWN) + m4.PMI * (1 - DOWN) + tax + m4.INSURANCE


def decompose(d, y0, y1):
    """Exact log decomposition of the change in payti_10 between y0 and y1, per row (state or US)."""
    a, b = d[d.year == y0].set_index("usps"), d[d.year == y1].set_index("usps")
    out = pd.DataFrame(index=a.index)
    out["total"] = np.log(b.payti_10 / a.payti_10)
    out["price"] = np.log(b.value / a.value)
    out["income"] = -np.log(b.inc_hh / a.inc_hh)
    r0, r1, t0, t1 = a.rate_30y, b.rate_30y, a.tax_rate, b.tax_rate
    rate = 0.5 * (np.log(bracket(r1, t0) / bracket(r0, t0)) + np.log(bracket(r1, t1) / bracket(r0, t1)))
    out["rate"] = rate
    out["tax"] = np.log(bracket(r1, t1) / bracket(r0, t0)) - rate
    assert np.allclose(out[["price", "income", "rate", "tax"]].sum(axis=1), out.total, atol=1e-6)
    return out


def growth(d, y0, y1, col):
    a, b = d[d.year == y0].set_index("usps")[col], d[d.year == y1].set_index("usps")[col]
    return b / a - 1


if __name__ == "__main__":
    st = pd.read_csv(PROC / "state_year.csv", dtype={"fips": str})
    us = pd.read_csv(PROC / "us_year.csv", dtype={"fips": str})
    pd.set_option("display.width", 200)
    S = pd.DataFrame(index=st[st.year == 2025].set_index("usps").index)   # per-state summary

    # ---- 1. national trend
    u = us.set_index("year")
    print("=== 1. US turning points (payment share at 10% down) ===")
    print(f"peak {u.payti_10.idxmax()} {u.payti_10.max():.1%} | trough {u.payti_10.idxmin()} {u.payti_10.min():.1%} | "
          f"2006 {u.payti_10[2006]:.1%} | 2019 {u.payti_10[2019]:.1%} | 2021 {u.payti_10[2021]:.1%} | 2025 {u.payti_10[2025]:.1%}")
    print(f"PTI: 2006 {u.pti[2006]:.2f}, 2012 {u.pti[2012]:.2f}, 2019 {u.pti[2019]:.2f}, 2025 {u.pti[2025]:.2f} "
          f"(peak {u.pti.idxmax()} {u.pti.max():.2f})")
    print(f"2019->21: PTI {u.pti[2021]/u.pti[2019]-1:+.1%}, PayTI {u.payti_10[2021]/u.payti_10[2019]-1:+.1%} | "
          f"2021->23: PTI {u.pti[2023]/u.pti[2021]-1:+.1%}, PayTI {u.payti_10[2023]/u.payti_10[2021]-1:+.1%}")

    # ---- 2. rankings and movers
    g = st[st.year == 2025].set_index("usps")
    S["pti_2025"], S["payti_10_2025"] = g.pti, g.payti_10
    S["rank_pti"] = g.pti.rank(ascending=False).astype(int)            # 1 = least affordable
    S["rank_payti"] = g.payti_10.rank(ascending=False).astype(int)
    S["rank_move"] = S.rank_pti - S.rank_payti                         # > 0: looks worse once payments are counted
    S["tax_rate_2025"] = g.tax_rate
    print("\n=== 2. 2025 rankings (1 = least affordable) ===")
    print("Top 10 by PTI:   ", S.sort_values("rank_pti").index[:10].tolist())
    print("Top 10 by PayTI: ", S.sort_values("rank_payti").index[:10].tolist())
    mv = S.reindex(S.rank_move.abs().sort_values(ascending=False).index).head(8)
    print("Biggest movers (rank_pti -> rank_payti, tax rate):")
    print(mv[["rank_pti", "rank_payti", "rank_move", "tax_rate_2025"]].assign(tax_rate_2025=lambda x: (x.tax_rate_2025 * 100).round(2)).to_string())
    print(f"Corr(rank move, tax rate) = {S.rank_move.corr(S.tax_rate_2025):.2f}  (move > 0 = ranks worse once payments are counted)")

    # ---- 3. price vs income growth, both measures, three windows
    print("\n=== 3. Price growth minus income growth (change in price/income ratio) ===")
    for y0 in [2015, 2005, 2012]:
        inc = growth(st, y0, 2025, "inc_hh")
        acs = (1 + growth(st, y0, 2025, "value")) / (1 + inc) - 1
        fhfa = (1 + growth(st, y0, 2025, "hpi_po_sa")) / (1 + inc) - 1
        S[f"ratio_chg_acs_{y0}"], S[f"ratio_chg_fhfa_{y0}"] = acs, fhfa
        top_a, top_f = set(acs.nlargest(10).index), set(fhfa.nlargest(10).index)
        bot_a, bot_f = set(acs.nsmallest(10).index), set(fhfa.nsmallest(10).index)
        n_out_acs, n_out_fhfa = (acs > 0).sum(), (fhfa > 0).sum()
        uinc = u.inc_hh[2025] / u.inc_hh[y0]
        print(f"{y0}->2025: US ratio change ACS {u.value[2025]/u.value[y0]/uinc-1:+.0%}, FHFA {u.hpi_po_sa[2025]/u.hpi_po_sa[y0]/uinc-1:+.0%} | "
              f"states where prices outran incomes: ACS {n_out_acs}, FHFA {n_out_fhfa} | "
              f"rank corr ACS vs FHFA {acs.corr(fhfa, method='spearman'):.2f}")
        print(f"   robust top 10 (both): {sorted(top_a & top_f, key=lambda s: -acs[s])}  "
              f"| ACS only: {sorted(top_a - top_f)} | FHFA only: {sorted(top_f - top_a)}")
        print(f"   robust bottom 10 (both): {sorted(bot_a & bot_f, key=lambda s: acs[s])}")
        print(f"   largest by ACS: {(acs.nlargest(5) * 100).round(0).to_dict()} | by FHFA: {(fhfa.nlargest(5) * 100).round(0).to_dict()}")

    # ---- 4. rate effect
    print("\n=== 4. Log split of the change in payment share (shares of total log change) ===")
    for y0, y1 in [(2019, 2025), (2021, 2025), (2006, 2025), (2012, 2025)]:
        du = decompose(us.assign(usps="US"), y0, y1).loc["US"]
        ds = decompose(st, y0, y1)
        sh = ds[["price", "income", "rate", "tax"]].div(ds.total, axis=0)
        print(f"{y0}->{y1}  US: total {np.expm1(du.total):+.0%} | price {du.price:+.3f} income {du.income:+.3f} "
              f"rate {du.rate:+.3f} tax {du.tax:+.3f} (log pts) | rate share of US rise {du.rate/du.total:.0%}")
        print(f"     states: rate part ranges {ds.rate.min():+.3f} to {ds.rate.max():+.3f} log pts "
              f"(nearly uniform: one national rate); price-minus-income part ranges "
              f"{(ds.price + ds.income).min():+.3f} ({(ds.price + ds.income).idxmin()}) to "
              f"{(ds.price + ds.income).max():+.3f} ({(ds.price + ds.income).idxmax()})")
        if (y0, y1) == (2019, 2025):
            S["d1925_total"], S["d1925_price_less_income"], S["d1925_rate"], S["d1925_tax"] = \
                ds.total, ds.price + ds.income, ds.rate, ds.tax
            rate_share = (ds.rate / ds.total)
            print(f"     rate share of each state's rise: median {rate_share.median():.0%}, "
                  f"lowest {rate_share.min():.0%} ({rate_share.idxmin()}), highest {rate_share.max():.0%} ({rate_share.idxmax()})")
    # counterfactual: 2025 at the 2019 rate
    cf = lambda d: d.value * bracket(u.rate_30y[2019], d.tax_rate) / d.inc_hh
    g25 = st[st.year == 2025].set_index("usps")
    S["payti_10_2025_at_2019_rate"] = cf(g25)
    uu = us[us.year == 2025].iloc[0]
    print(f"Counterfactual: US 2025 payment share at the 2019 rate ({u.rate_30y[2019]:.2f}%) = {cf(uu):.1%} "
          f"(actual {uu.payti_10:.1%}); states over 30% would be {(S.payti_10_2025_at_2019_rate > .30).sum()} instead of "
          f"{(S.payti_10_2025 > .30).sum()}")

    # ---- 5. 2006 vs 2025
    g06 = st[st.year == 2006].set_index("usps")
    S["payti_10_2006"], S["pti_2006"] = g06.payti_10, g06.pti
    S["above_2006"] = S.payti_10_2025 > S.payti_10_2006
    print("\n=== 5. 2006 bubble peak vs 2025 (payment share, 10% down) ===")
    print(f"States with a higher payment share in 2025 than 2006: {S.above_2006.sum()} of 51; "
          f"higher price/income ratio: {(S.pti_2025 > S.pti_2006).sum()}")
    print(f"Sand states {SAND}: 2006 -> 2025 {[(s, round(S.payti_10_2006[s]*100), round(S.payti_10_2025[s]*100)) for s in SAND]}")
    d = (S.payti_10_2025 - S.payti_10_2006).sort_values() * 100
    print(f"Biggest rise (pct points): {d.tail(8).round(1).to_dict()}")
    print(f"Biggest fall / smallest rise: {d.head(6).round(1).to_dict()}")
    r06 = S.payti_10_2006.rank(ascending=False)
    print(f"2006 top-10 least affordable: {r06.nsmallest(10).index.tolist()}")
    print(f"2025 top-10 least affordable: {S.rank_payti.nsmallest(10).index.tolist()}")
    print(f"Rank corr 2006 vs 2025 payment share: {S.payti_10_2006.corr(S.payti_10_2025, method='spearman'):.2f}")

    # ---- 6. new buyer vs existing owner, and renters
    g19, g12 = st[st.year == 2019].set_index("usps"), st[st.year == 2012].set_index("usps")
    S["newbuyer_vs_owner_2025"], S["newbuyer_vs_owner_2019"] = g25.newbuyer_vs_owner, g19.newbuyer_vs_owner
    S["owner_cost_share_2025"] = g25.owner_cost_share
    S["payti_10_rent_2025"], S["payti_10_rent_2019"] = g25.payti_10_rent, g19.payti_10_rent
    S["buy_vs_rent_2025"], S["rent_burden_30_2025"] = g25.buy_vs_rent, g25.rent_burden_30
    print("\n=== 6a. New buyer's payment / existing mortgaged owners' median costs ===")
    print(f"US: 2012 {u.newbuyer_vs_owner[2012]:.2f}, 2019 {u.newbuyer_vs_owner[2019]:.2f}, 2025 {u.newbuyer_vs_owner[2025]:.2f}")
    print(f"States above 1.0 (new buyer pays more): 2012 {(g12.newbuyer_vs_owner > 1).sum()}, "
          f"2019 {(g19.newbuyer_vs_owner > 1).sum()}, 2025 {(g25.newbuyer_vs_owner > 1).sum()}")
    nb = S.newbuyer_vs_owner_2025.sort_values()
    print(f"Highest: {nb.tail(8).round(2).to_dict()}")
    print(f"Lowest:  {nb.head(6).round(2).to_dict()}")
    print(f"Corr with PTI 2025: {S.newbuyer_vs_owner_2025.corr(S.pti_2025, method='spearman'):.2f} "
          f"| with 2019->25 price-minus-income change: {S.newbuyer_vs_owner_2025.corr(S.d1925_price_less_income, method='spearman'):.2f}")
    print("\n=== 6b. Renters ===")
    pr = S.payti_10_rent_2025.sort_values()
    print(f"US payment on median home / median renter income: 2019 {u.payti_10_rent[2019]:.0%}, 2025 {u.payti_10_rent[2025]:.0%}")
    print(f"States where it exceeds 50%: 2019 {(S.payti_10_rent_2019 > .5).sum()}, 2025 {(S.payti_10_rent_2025 > .5).sum()} | "
          f"under 30%: 2025 {(S.payti_10_rent_2025 < .3).sum()}")
    print(f"Highest: {(pr.tail(5) * 100).round(0).to_dict()} | lowest: {(pr.head(5) * 100).round(0).to_dict()}")
    print(f"Buy/rent multiple 2025: US {u.buy_vs_rent[2025]:.2f} (2012 {u.buy_vs_rent[2012]:.2f}); "
          f"highest {S.buy_vs_rent_2025.nlargest(4).round(2).to_dict()}, lowest {S.buy_vs_rent_2025.nsmallest(4).round(2).to_dict()}")
    print(f"Renters paying 30%+ on rent, 2025: US {u.rent_burden_30[2025]:.0%}; "
          f"range {S.rent_burden_30_2025.min():.0%} ({S.rent_burden_30_2025.idxmin()}) to "
          f"{S.rent_burden_30_2025.max():.0%} ({S.rent_burden_30_2025.idxmax()})")

    OUTS.mkdir(exist_ok=True)
    S.round(4).to_csv(OUTS / "step5_state_summary.csv")
    print(f"\nWrote outputs/step5_state_summary.csv ({S.shape[0]} states x {S.shape[1]} columns)")
