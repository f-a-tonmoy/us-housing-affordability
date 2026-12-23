# Why Buying a Home Got So Much Harder

A data analysis of U.S. housing affordability, state by state, **2005 to 2025**. It turns each state's
median home into a monthly mortgage payment at that year's interest rate, then measures that payment
against the median household's income: the **payment share**.

> **Live article:** **<https://f-a-tonmoy.github.io/us-housing-affordability/>**

[![Is a home harder to afford than in 2006? A tile map of the 50 states shaded by the change in the monthly payment's share of median income since 2006: it rose in 40 states, most in Utah (+14.8 points) and Montana (+14.2), and fell most in California (-12.5).](reports/hero-image.png)](https://f-a-tonmoy.github.io/us-housing-affordability/)

This repo holds the finished article and the Python scripts that download, clean and cross-check its
data. The page-building code is not included.

---

## Headline numbers

| Stat | Number |
|---|---|
| Payment share, U.S., 2025 | **37.62%** ($2,658 a month; 10% down) |
| Rise in the payment share from 2021 to 2023, while the 30-year rate went from 2.96% to 6.81% | **+50%** (25.52% → 38.28%) |
| States where the payment share is higher than in 2006, near the housing bubble's peak | **40 of 50** (U.S.: 32.51% → 37.62%) |
| States where the payment share is above 30% | **40** in 2025, against **9** in 2019 and **13** in 2021 |
| How much of the payment share's rise since 2019 comes from higher mortgage rates | **59%** (82% since 2021; 10% since 2006) |
| Payment share in 2025 if mortgage rates had stayed at their 2019 level | **29.84%**, with 19 states above 30% |
| Home price divided by income, U.S. | **3.33** (2013) → **4.42** (2024) |
| States where a new buyer pays more each month than the typical owner with a mortgage | **46** in 2025, against **1** in 2012 |
| Payment on the median home as a share of median renter income | **55.91%** (39.56% in 2019); above half in 35 states |
| Among the biggest rises in the payment share since 2006, in percentage points | **Utah +14.8**, Montana +14.2, Idaho +12.2; California fell 12.5 |

The article also covers:

- **The state ranking.** In 2025 the payment share runs from 68.32% in Hawaii to 23.59% in West Virginia.
  The top is still mostly coastal, but Montana, Utah, Idaho and Tennessee have climbed 11 to 15 places
  since 2006.
- **A self-correction.** On owners' estimates, North Dakota had the 3rd-largest rise in price-to-income
  since 2005 (+60%). On sale prices it ranks 17th (+21%).
- **A 2026 scenario.** Rates and price changes for 2026 so far, applied to 2025 incomes, give a payment share
  of about 38.5%.
- **Limits.** What this data cannot tell us.

---

## Method

- **Payment:** a 30-year fixed loan on the state's median-value home at the year's average Freddie Mac
  rate, 10% down, plus 0.5% mortgage insurance, 0.35% homeowner's insurance and the state's effective
  property tax. Rate, loan terms and insurance are the same in every state.
- **Home values** are owners' estimates from the American Community Survey (ACS), not sale prices. The
  FHFA House Price Index is the independent check.
- **2020** has no standard ACS 1-year release, so its values are estimated and marked as such.
- **DC** is shown but never counted or ranked with the 50 states.
- **Price, income, rate and tax effects** come from an exact split in logs.
- **Double-checking:** the results for the highest and lowest states were recalculated with other data, such as
  sale prices and five-year Census averages. [The data notes](data/README.md#checks-the-pipeline-runs) list
  which ones did not hold up.

Variables, columns and source quirks are in [data/README.md](data/README.md).

---

## Tech stack

- **Data:** Python with pandas, NumPy and Requests
- **Article:** one HTML file with 10 interactive Plotly charts, a data table for each, and a phone
  layout. Scripts and fonts are embedded, so it loads nothing from the web.

---

## Repo layout

```
index.html                the article
data/README.md            sources, variables, columns and the API key
src/
  01_fetch.py             download the Census, FHFA and FRED data
  02_clean.py             build one state x year table, 2005-2025
  03_prices.py            compare owners' estimates with sale prices; estimate 2020
  04_metrics.py           price-to-income, payment share, new-buyer and renter measures
  05_descriptives.py      rankings, growth gaps, the price/income/rate/tax split
  06_checks.py            recheck the highest and lowest states
reports/hero-image.png    README and link-preview image
requirements.txt          Python dependencies
```

---

## How to reproduce

Requires Python 3.10 or later and a free [Census API key](https://api.census.gov/data/key_signup.html).

```bash
python -m venv .venv
source .venv/bin/activate                  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

echo CENSUS_API_KEY=your_key_here > .env   # or type that line into .env in an editor

python src/01_fetch.py
python src/02_clean.py
python src/03_prices.py
python src/04_metrics.py
python src/05_descriptives.py
python src/06_checks.py
```

The article uses data downloaded on December 19, 2026. ACS estimates and past mortgage rates are final.
FHFA revises its index every quarter, so a later download will slightly shift the sale-price checks and
the 2026 scenario.

---

## License and credits

- **Code:** you are welcome to use it for learning and personal projects. It comes with no warranty.
- **Data:** U.S. Census Bureau, FHFA, Bureau of Labor Statistics and Freddie Mac. The last two were downloaded
  from FRED.
- **Fonts:** IBM Plex Sans (© IBM Corp.) and Spectral (© The Spectral Project Authors), under the SIL Open Font
  License 1.1.
- **Charts:** Plotly.js, under the MIT License.
