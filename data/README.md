# Data

```
data/
├── raw/          # downloads (gitignored; src/01_fetch.py rebuilds it)
│   ├── acs/      # Census Data API responses, one JSON per dataset and year
│   ├── fhfa/     # FHFA House Price Index files
│   ├── fred/     # 30-year mortgage rate and CPI
│   ├── census/   # state FIPS / USPS crosswalk
│   └── manifest.json
└── processed/    # outputs of src/02_clean.py to src/04_metrics.py (gitignored)
```

**No data is committed.** Every file is a script away: all sources have public endpoints, and only
the Census needs a (free) key. Run the scripts in order from the repo root:

```
python src/01_fetch.py            # download everything into data/raw/
python src/02_clean.py
python src/03_prices.py
python src/04_metrics.py          # writes the main table, processed/state_year.csv
python src/05_descriptives.py
python src/06_checks.py
```

The article uses the download of **December 19, 2026**.

---

## What `src/01_fetch.py` downloads

| File in `data/raw/` | Source | Key needed |
|---|---|---|
| `acs/acs1_{2005-2019, 2021-2025}.json` | Census Data API, ACS 1-year, all states (20 files) | yes |
| `acs/acs5_{2009-2024}.json` | Census Data API, ACS 5-year, all states (16 files; used only for the cross-checks) | yes |
| `acs/us_acs1_{2005-2019, 2021-2025}.json` | Census Data API, ACS 1-year, the U.S. as a whole (20 files) | yes |
| `fhfa/hpi_po_state.txt` | FHFA HPI, purchase-only, states, quarterly, seasonally adjusted and not; 1991Q1 = 100 | no |
| `fhfa/hpi_at_state.txt` | FHFA HPI, all-transactions, states, quarterly, not seasonally adjusted; 1980Q1 = 100; no header row | no |
| `fhfa/hpi_po_us_and_census.txt` | FHFA HPI, purchase-only, U.S. (`division = USA`) and census divisions | no |
| `fred/MORTGAGE30US.csv` | Freddie Mac PMMS 30-year fixed rate, weekly, via FRED | no |
| `fred/CPIAUCSL.csv` | BLS CPI-U, all items, monthly, seasonally adjusted, via FRED | no |
| `census/state.txt` | Census state reference file (FIPS, USPS code, name), pipe-delimited | no |
| `manifest.json` | written by the script: file, URL, download date, size, note | |

Endpoints:

```
https://api.census.gov/data/{year}/acs/acs1?get=...&for=state:*&key=...     (and acs5; for=us:1)
https://www.fhfa.gov/hpi/download/quarterly_datasets/{file}
https://fred.stlouisfed.org/graph/fredgraph.csv?id={MORTGAGE30US|CPIAUCSL}
https://www2.census.gov/geo/docs/reference/state.txt
```

### ACS variables requested (estimate `E` and 90% margin of error `M`)

| Variable | What it is | Column in the processed tables |
|---|---|---|
| `B25077_001` | Median value, owner-occupied homes (owners' estimate) | `value` |
| `B19013_001` | Median household income, past 12 months | `inc_hh` |
| `B25119_002` / `_003` | Median household income, owner / renter households | `inc_own` / `inc_rent` |
| `B25088_002` | Median selected monthly owner costs, homes with a mortgage | `owner_cost_mtg` |
| `B25103_001` | Median real estate taxes paid, annual | `re_tax` |
| `B25064_001` | Median gross rent (rent plus utilities), monthly | `rent` |
| `B25070_001` to `_011` | Renter households by gross rent as a share of income (total, nine bins, not computed) | `rb_*` |
| `B25001_001` | Total housing units (estimate only) | `housing_units` |
| `B25037_002` | Median year built, owner-occupied (estimate only) | `year_built_own` |
| `B01003_001` | Total population (estimate only) | `pop` |

Labels were checked against the API's variable metadata for 2005, 2012/2015 and 2025: identical.
The key is never written to `manifest.json`.

## Census API key

The Census Data API refuses data queries without a key. Get a free one at
<https://api.census.gov/data/key_signup.html> and put it in a `.env` file at the repo root
(gitignored, never commit it):

```
CENSUS_API_KEY=your_key_here
```

---

## Source quirks worth knowing

- **No standard ACS 1-year for 2020.** The Census Bureau released only experimental 2020 estimates,
  so there is no `acs1_2020.json`. `src/03_prices.py` estimates 2020: the median value follows the
  FHFA index from 2019 to 2021, adjusted so the path meets both real ACS years; incomes, taxes, owner
  costs and rent use the geometric mean of 2019 and 2021. Rent-burden bins stay empty for 2020.
  Every 2020 row carries `bridged_2020 = True`.
- **ACS dollars are each survey year's own dollars.** Nothing is deflated in the tables; ratios
  compare same-year values. `to_2025_dollars` (CPI-U annual average) is there for the few
  after-inflation comparisons.
- **The 2009 ACS 5-year (2005-2009) has no `B25103`.** The fetch drops a variable a vintage lacks
  and records it in the manifest note; the cross-check fills that one gap with the 2006 1-year tax
  rate.
- **ACS medians come from binned data.** Top-coded value bins changed over time ($1M+ early, $2M+
  from 2015, $3M+ in 2025); no state median is near the top bin.
- **FHFA revises its index every quarter.** A later download shifts the sale-price figures slightly.
  The purchase-only index covers single-family homes with conforming mortgages bought or securitized
  by Fannie Mae or Freddie Mac, so it misses jumbo loans and cash sales. FHFA flags seven states with
  fewer than 15,000 sales over ten years (`hpi_thin_sample`): AK, DC, DE, HI, VT, WV, WY.
- **Freddie Mac changed the rate survey on November 17, 2022**, from lender surveys to its Loan
  Product Advisor data.
- **CPI-U has no October 2025 value** (none was published), so the 2025 average covers 11 months.
  It affects only after-inflation dollar changes.
- **Puerto Rico** comes back from the state-level API calls (FIPS 72) and is dropped.

## Sanity anchors

A fresh rebuild must reproduce these (ACS and past rates are final):

- U.S. 2025: median value **$371,100**, median household income **$84,780**, 30-year rate
  **6.60%** (annual mean of 53 weekly readings), payment share **37.62%** ($2,658 a month).
- U.S. 2005: median value $167,500, median household income $46,242.
- 2025 state extremes: value $901,500 (Hawaii) to $176,300 (West Virginia); household income
  $59,346 (Mississippi) to $107,797 (New Jersey); DC, not a state, is at $109,505.
- U.S. 2020 estimate: $250,241, between the real $240,500 (2019) and $281,400 (2021).
- FRED rate series: 1971-04-02 to 2026-12-17 (last reading 7.15%). FHFA: through 2026 Q3, 51
  jurisdictions.

---

## Processed outputs

- **`processed/state_year.csv`**: the main table. One row per jurisdiction per year: 50 states + DC
  × 2005-2025 = 1,071 rows. DC is a city: the article shows it but never counts or ranks it.
- **`processed/us_year.csv`**: the same measures for the U.S. as a whole, from the ACS U.S. medians
  (not an average of states), 2005-2025.
- **`processed/partial_2026.csv`**: inputs for the article's labelled 2026 scenario: FHFA 2026
  Q1-Q3 against the same quarters of 2025, for each state and the U.S., and the 2026 year-to-date
  rate (50 weeks to 2026-12-17).
- **`processed/acs5_state_year.csv`**: ACS 5-year estimates (end years 2009-2024), for the
  cross-checks only.
- `state_year_base.csv`, `state_year_prices.csv`, `us_year_base.csv`, `us_year_prices.csv`:
  intermediate steps (cleaned and merged; then with the 2020 estimate added).

### Columns of `state_year.csv`

| Column | Meaning |
|---|---|
| `fips`, `usps`, `state` | 2-digit state FIPS code, postal code, name |
| `year` | calendar year, 2005-2025 |
| `acs_year`, `bridged_2020` | False / True for the estimated 2020 row |
| `low_precision` | any of value, household income, renter income, owner costs or rent has a coefficient of variation above 15% (no row does) |
| `hpi_thin_sample` | FHFA's thin-sample flag for the state |
| `pop`, `value`, `value_moe`, `inc_hh`, `inc_hh_moe`, `inc_own`, `inc_rent`, `owner_cost_mtg`, `re_tax`, `rent` | ACS inputs (see the variable table), dollars of that year |
| `hpi_po_sa`, `hpi_po_nsa` | FHFA purchase-only index, mean of the year's four quarters (1991Q1 = 100) |
| `hpi_at` | FHFA all-transactions index, annual mean (1980Q1 = 100) |
| `rate_30y` | Freddie Mac 30-year fixed rate, mean of the year's weekly readings, % |
| `cpi`, `to_2025_dollars` | CPI-U annual average; factor converting that year's dollars to 2025 dollars |
| `pti`, `pti_own`, `pti_rent` | median value ÷ median income (all, owner, renter households) |
| `tax_rate` | effective property tax: `re_tax` ÷ `value` |
| `pay_10`, `pay_20` | monthly payment on the median-value home at 10% / 20% down: 30-year principal and interest at `rate_30y`, plus `tax_rate`, 0.35% insurance and (10% down only) 0.5% mortgage insurance on the loan |
| `payti_10`, `payti_20` | payment share: `pay_10` / `pay_20` × 12 ÷ `inc_hh` |
| `payti_10_nattax` | `payti_10` with the U.S. effective tax rate in place of the state's |
| `payti_10_own`, `payti_10_rent` | `pay_10` × 12 ÷ owner / renter household income |
| `owner_cost_share` | `owner_cost_mtg` × 12 ÷ `inc_own` |
| `newbuyer_vs_owner` | `pay_10` ÷ `owner_cost_mtg` (owner costs include utilities, so the gap is understated) |
| `rent_share` | `rent` × 12 ÷ `inc_rent` |
| `rent_burden_30`, `rent_burden_50` | share of renter households (where computed) paying 30%+ / 50%+ of income on rent |
| `buy_vs_rent` | `pay_10` ÷ `rent` |

`us_year.csv` has the same columns for the U.S. (`fips` and `usps` are `US`), minus `state`,
`hpi_thin_sample` and `hpi_at`, which exist only for states.

## Checks the pipeline runs

- **Coverage:** every year 2005-2025 has exactly 51 jurisdictions; ACS and the FIPS crosswalk agree
  on the state list; every FHFA state code maps to a FIPS code; every state-year has all four FHFA
  quarters; every year has at least 50 weekly rate readings and 11 monthly CPI values.
- **ACS sentinels:** Census codes for "not available" (large negative numbers) become blanks; outside
  2020 there are none.
- **The 2020 estimate** must fill every state and leave all real ACS years unchanged.
- **The payment formula** is checked against a known value ($100,000 at 6% for 30 years =
  $599.55 a month), and payment-share rankings must equal price-to-income rankings exactly when
  every state is given the national tax rate.
- **Cross-checks** (`src/06_checks.py`): each result for the highest and lowest states is recalculated with inputs at the
  edge of their margin of error, with FHFA sale prices, with owner income and with ACS 5-year
  estimates; the script writes the results to `outputs/step6_checks.csv` (gitignored).
  - Covered: the top and bottom three states on each measure (eight for the payment share since 2006),
    plus any state more than two standard deviations from the mean.
  - A state passes if it stays in the top or bottom five for a level, ten for a change, or three for the gap between a state's two rankings.
  - Did not hold (10): price-to-income changes for ND (since 2005), TN and VT (since 2015), and VT and NY (since
    2012); payment-share changes since 2006 for WY, RI and NY; ND against renter income; AR's gap between rankings.
  - Held in enough to keep, but not all (6): payment-share changes since 2006 for CO, NC and NV; KS price-to-income;
    UT new buyers against owners; WV against renter income.
  - Not recalculated: DC, the ranking on sale prices, rank changes since 2006, the smaller changes in Florida and
    Arizona, and the state gaps between owners' estimates and sale prices (including 2006-2011).
