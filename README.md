# Home Prices Ran Ahead of Paychecks for a Decade. Then the Bill Came Due.

A data story on U.S. housing affordability, state by state, **2005 to 2025**. It starts with the
ratio everyone quotes, home prices divided by incomes, then turns each state's median home into a
**monthly mortgage payment** at that year's interest rate, to show how cheap money hid a decade of
prices outrunning paychecks, and what happened when rates more than doubled.

> **Live article:** **<https://f-a-tonmoy.github.io/us-housing-affordability/>**

[![Is a home harder to afford than in 2006? A tile map of the 50 states shaded by the change in the monthly payment's share of median income since 2006: it rose in 40 states, most in Utah (+14.8 points) and Montana (+14.2), and fell most in California (-12.5).](reports/hero-image.png)](https://f-a-tonmoy.github.io/us-housing-affordability/)

Built with a Python pipeline that downloads, cleans, merges and cross-checks the data, then renders one
self-contained HTML article with interactive Plotly charts. This repo holds the finished article and the
data scripts; the page-building code is not included. Sources: the U.S. Census Bureau's
American Community Survey (via the Census Data API), the FHFA House Price Index, and Freddie Mac's
30-year mortgage rate and the CPI, both via FRED.

---

## Headline numbers

| Stat | Number |
|---|---|
| Share of the median household's income the monthly payment on the median home takes, 2025 | **37.6%** ($2,658 a month; 10% down) |
| The jump from 2021 to 2023, while the 30-year rate went 2.96% → 6.81% | **+50%** (25.5% → 38.3%) |
| States where that share is higher than in 2006, near the housing bubble's peak | **40 of 50** (U.S.: 32.5% → 37.6%) |
| States above 30% of income | **40** in 2025, against **9** in 2019 and **13** in 2021 |
| Share of the 2019–2025 rise that comes from higher rates (log terms) | **59%** (82% from 2021; 10% from 2006) |
| 2025 payment share if rates had stayed at their 2019 level | **29.8%**, with 19 states above 30% |
| Price-to-income, U.S. | **3.33** (2013) → **4.42** (2024) |
| States where a new buyer pays more each month than the typical owner with a mortgage | **46** in 2025, against **1** in 2012 |
| The median home's payment as a share of median renter income | **56%** (40% in 2019); above half in 35 states |
| Biggest rises since 2006 that passed every cross-check | **Utah +14.8**, Montana +14.2, Idaho +12.2 points; California fell 12.5 |
| Extreme-state claims re-tested up to four ways | **61**: 45 passed every check, 6 passed enough, 10 dropped |

---

## What the article finds

1. **The ratio everyone quotes.** U.S. price-to-income climbed from 3.33 in 2013 to 4.42 in 2024. The
   figures run below Harvard's (5.0) most likely because they use owners' estimates of every owned home, not sale
   prices, but the growth rates match.
2. **What the ratio leaves out.** From 2019 to 2021, price-to-income rose 10% while the payment share
   did not move, because rates fell. From 2021 to 2023 the ratio rose 8% and the payment share 50%.
3. **How much was prices, and how much was rates.** An exact split of the change into price, income,
   rate and property-tax parts. Rates explain 59% of the rise since 2019, 82% since 2021, and about a tenth since 2006, when rates were close to where they are now.
4. **State by state in 2025.** From 68.3% of median income in Hawaii to 23.6% in West Virginia; 40
   states above the 30% line. Property tax is the only thing that reorders the states, and only
   Illinois moves more than ten places.
5. **Higher than 2006.** The payment share is higher than at the 2006 bubble-era high in 40 of 50
   states. Over HUD's 2010–2020 window it fell in 46 states; by 2025 it is above its 2010 level in all 50.
6. **The middle of the ranking moved.** The least affordable states are mostly the same coastal ones,
   but Montana, Utah, Idaho and Tennessee climbed 11 to 15 places.
7. **The North Dakota mirage.** On owners' estimates, North Dakota had the 3rd-largest rise in
   price-to-income since 2005 (+60%); on sale prices it ranks 17th (+21%). The gap between the two
   measures tracks how much newer the owned housing became (correlation 0.62). This is the article's
   self-correction section.
8. **New buyers against current owners.** A new buyer would pay more each month than the typical
   owner with a mortgage in 46 states, against 1 in 2012.
9. **The renter's view.** Buying the median home would take 56% of the median renter's income, and
   over half of it in 35 states.

The article also gives a clearly labelled **2026 scenario** (2026 year-to-date rate and FHFA price
change applied to 2025 incomes: about 38.5%, with 44 states above 30%), and ends with a section on
what this data cannot tell us.

---

## Tech stack

- **Python**: pandas, NumPy and Requests for the pipeline and statistics
- **Plotly**: every chart (line, indexed lines, stacked decomposition bars, tile-grid map, dumbbell,
  slope chart, scatter, ranked bars), with scroll-triggered entrance animations
- **HTML, CSS, plain JavaScript**: section navigation, a data-table twin under every chart,
  reduced-motion and print support, a phone layout
- **No backend, no framework, nothing loaded from the web**: the output is one HTML file with
  plotly.js (basic bundle) and both typefaces embedded
- **Pillow + fontTools** for the hero and link-preview image

---

## Repo layout

```
data/
  README.md               every dataset, variable and column, and the API key
  raw/, processed/        gitignored: the scripts rebuild all of it
src/
  01_fetch.py             download ACS (Census API), FHFA HPI, FRED rate and CPI
  02_clean.py             one state x year table, 2005-2025; US table; 2026 inputs
  03_prices.py            owners' estimates vs sale prices; the 2020 estimate
  04_metrics.py           price-to-income, payment share, new-buyer and renter measures
  05_descriptives.py      rankings, growth gaps, the price/income/rate/tax split
  06_checks.py            re-tests every extreme-state claim up to four ways
reports/
  hero-image.png          README, LinkedIn and link-preview card (2400 x 1350)
index.html                the article, served at the Pages root
requirements.txt          Python dependencies
```

---

## How to reproduce

Requires Python 3.10 or later and the packages in `requirements.txt` (pandas, NumPy, Requests).

```bash
# 1. Environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Census API key (free: https://api.census.gov/data/key_signup.html) in .env at the repo root
echo CENSUS_API_KEY=your_key_here > .env   # or type that line into .env in an editor

# 3. Download, clean, measure, describe, cross-check
python src/01_fetch.py
python src/02_clean.py
python src/03_prices.py
python src/04_metrics.py
python src/05_descriptives.py
python src/06_checks.py

# 4. Preview the article
python -m http.server 8000
# open http://localhost:8000/
```

Every number this analysis produces (prose, stat band, captions, tables, chart labels and the hero
image) was filled in from the processed data when the page was built. Figures quoted from other
sources (Harvard, HUD, Kiel and Zabel) and the fixed loan assumptions were typed in.

> **Note on reproducibility.** The data were downloaded on December 19, 2026. ACS estimates and past
> mortgage rates are final and reproduce exactly. FHFA revises its index every quarter, so a later
> download will shift the sale-price checks and the 2026 scenario slightly, and the 2026 scenario
> will also move as new weekly rates come in.

---

## Key conventions in the data

- **Payment share** = the monthly payment on the state's median-value home (a 30-year fixed loan at
  that year's average Freddie Mac rate with 10% down, plus 0.5% mortgage insurance, 0.35%
  homeowner's insurance and the state's effective property tax, median taxes paid ÷ median value)
  ÷ monthly median household income. Loan terms and insurance are the same everywhere; 20% down and
  owner-household income are reported as sensitivities.
- **Price-to-income** = ACS median value of owner-occupied homes ÷ ACS median household income.
  These are owners' estimates, not sale prices; the FHFA repeat-sales index is the independent check.
- **Grain:** the 50 states, 2005–2025, ACS 1-year estimates. **DC** appears in charts and tables
  but is a city: it is never counted or ranked with the states.
- **2020** has no standard ACS 1-year release. Its values follow the FHFA index from 2019 to 2021,
  adjusted to meet both real ACS years, and are marked as estimated wherever they appear.
- **Cross-checks:** every state named as an extreme (top and bottom three on each headline measure,
  eight on the 2006 comparison, plus any state more than two standard deviations out) is recomputed
  with inputs at the edge of their margin of error, with FHFA sale prices, with owner income, and with
  ACS 5-year estimates. A claim stands if it passes at least two; a claim about a change over time
  must also pass the sale-price check. Partial passes are noted in the text.
- **The price / income / rate / tax split** is exact in logs; rate and tax are separated with a
  two-way (Shapley) average.
- **One national rate:** every state borrows at the Freddie Mac average, so the rate effect is nearly the same everywhere. Freddie Mac changed its survey method on November 17, 2022.
- **Left out:** Puerto Rico.

---

## License

The analysis code in this repository is released as-is for portfolio and educational use. The
underlying data are published by U.S. federal agencies and Freddie Mac (U.S. Census Bureau, FHFA,
Bureau of Labor Statistics, Freddie Mac via FRED). The embedded fonts, IBM Plex Sans (© IBM Corp.)
and Spectral (© The Spectral Project Authors), are under the SIL Open Font License 1.1; plotly.js is under the MIT License.
