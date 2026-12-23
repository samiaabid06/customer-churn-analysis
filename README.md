<div align="center">

# Customer Churn Analytics
**https://customer-churn-analysis-lyart.vercel.app/?contract=&internet=&payment=&tenure=&senior=**
**A retention analytics dashboard for 7,043 telecom customers: who leaves, what it costs, and who to call first.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2-D71F00?logo=sqlalchemy&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-read--only_snapshot-003B57?logo=sqlite&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8-4479A1?logo=mysql&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-2-150458?logo=pandas&logoColor=white)
![Power BI](https://img.shields.io/badge/Power_BI-DAX-F2C811?logo=powerbi&logoColor=black)
![Vercel](https://img.shields.io/badge/Vercel-ready-000000?logo=vercel&logoColor=white)
![Tests](https://img.shields.io/badge/tests-98_passing-067647)

<img src="docs/screenshots/01-overview-dashboard.png" alt="Overview dashboard: KPI cards, churn and retention donut, key insights, tenure churn curve and group breakdowns" width="900">

</div>

---

## Overview

This project takes the IBM Telco Customer Churn dataset from a raw CSV to a working analytics product:

- a **cleaning pipeline** in Pandas that validates and loads the data into **SQLite or MySQL**,
- an **SQL query layer** that every figure in the app comes from,
- a **Flask dashboard** with five pages: Overview, Executive summary, Segments, Customers to contact and Method,
- **CSV reports** for the retention team and for executives,
- matching **SQL scripts**, a **Jupyter EDA notebook** and **Power BI** measures and theme,
- a **read-only deployment** on Vercel that needs no paid database.

Everything is descriptive analytics on a single snapshot. There is no machine-learning model and no live data feed.

## Business problem

A subscription business loses revenue every time a customer cancels. The retention team needs to know:

1. How large is the churn problem, in customers and in monthly revenue?
2. Which customer groups churn the most, and are those groups big enough to matter?
3. Which customers who are still active look like the groups that left, so outreach can start with them?

## Key analytical findings

Overall, **1,869 of 7,043 customers churned (26.5%)**, taking **$139,131 of $456,117 in monthly charges (30.5%)**. Revenue loss outpaces customer loss because churned customers paid more: $74.44 a month on average against $61.27 for customers who stayed.

| Driver | Highest churn | Lowest churn | Share of revenue lost |
|---|---|---|---|
| Contract | Month-to-month **42.7%** | Two year 2.8% | Month-to-month: 86.9% |
| Time with the company | First 12 months **47.4%** | 49–72 months 9.5% | First 12 months: 49.6% |
| Internet service | Fiber optic **41.9%** | No internet 7.4% | Fiber optic: 82.2% |
| Payment method | Electronic check **45.3%** | Credit card (automatic) 15.2% | Electronic check: 60.6% |
| Tech support | None **41.6%** | Has tech support 15.2% | |

- **Highest-risk large segment:** month-to-month customers on fiber internet. **1,162 of 2,128 churned (54.6%, 95% CI 52.5–56.7%)**, which is $100,482 a month, or 72.2% of all revenue lost.
- **Retention opportunity:** 1,175 active customers sit in segments whose historical churn is 40% or more. They pay **$86,624 a month**.

## Business recommendations

1. **Convert month-to-month customers** to annual plans with a first-year incentive.
2. **Invest in the first 12 months**, when churn is 47.4%, with onboarding check-ins.
3. **Bundle tech support for fiber customers.** Customers without it churn at 41.6%, against 15.2% for those with it.
4. **Start outreach with the campaign shortlist:** 265 active month-to-month customers in their first year who pay $70 or more a month. Together they pay $21,525 a month, and 69.2% of customers with this profile have already left.

These are associations, not proven causes. Test each offer on a small group against a control group before rolling it out.

## Features

| Area | What it does |
|---|---|
| **Overview** | Six KPI cards (customers, churned, retained, churn rate, revenue lost and revenue lost %), a churn/retention donut, a revenue split, rule-based key insights, a tenure churn curve, stacked distributions by contract, internet, payment and tenure, a lost-revenue breakdown, and churn-rate bars for services and profile. |
| **Interactive filters** | Contract, internet service, payment method, tenure band and senior citizen. Filters apply on change, are kept in the URL so views can be shared, and show "+x pts vs overall" deltas. |
| **Executive summary** | Headline figures, the findings, the recommended actions, retention opportunity by risk tier, and revenue impact tables. Prints cleanly to PDF. |
| **Segments** | Any two of 12 attributes compared. Churn-rate ranking with **95% Wilson confidence intervals**, risk indicators relative to the average, sample-reliability labels, customer volume, a heatmap matrix, sorting, and an optional base-population filter. |
| **Customers to contact** | Only active (not churned) customers. Search by ID; filter by contract, tenure, charge range, internet, payment, tech support and risk tier; sort; paginate; select rows. |
| **Customer profile** | Full account and services detail, plus the churn of similar customers for each attribute. |
| **Transparent risk tiers** | Each active customer gets their segment's historical churn rate (contract × internet × tenure band): High ≥ 40%, Moderate 20–40%, Low < 20%. Segments under 50 customers are Unrated. This is a lookup table, not a prediction. |
| **CSV reporting** | Filtered or selected customer lists (UTF-8 with BOM for Excel, protected against formula injection, dated filenames) and an executive summary report. A toast confirms each export. |
| **Data status** | The sidebar shows the record count, the data source and when the data was loaded. `/health` returns the same information as JSON. |
| **Method** | Documents the dataset, cleaning, missing values, calculations, risk tiers, SQL design, deployment data, assumptions and limitations. |

## Dashboard screenshots

All images are screenshots of the running application, captured in its Vercel (read-only snapshot) mode.

| Executive summary | Segment comparison |
|---|---|
| <img src="docs/screenshots/02-executive-summary.png" alt="Executive summary" width="440"> | <img src="docs/screenshots/03-customer-segments.png" alt="Segments page with ranking, confidence intervals and matrix" width="440"> |
| **Customers to contact** | **Customer profile** |
| <img src="docs/screenshots/04-customers-to-contact.png" alt="Customers to contact list with filters and risk tiers" width="440"> | <img src="docs/screenshots/05-customer-profile.png" alt="Customer profile with peer churn rates" width="440"> |
| **Filtered overview** (month-to-month) | **Row selection and export feedback** |
| <img src="docs/screenshots/07-overview-filtered.png" alt="Overview filtered to month-to-month contracts" width="440"> | <img src="docs/screenshots/08-customer-selection-export.png" alt="Selected customers being exported to CSV" width="440"> |

<details>
<summary>Methodology page and mobile layout</summary>

<img src="docs/screenshots/06-methodology.png" alt="Methodology page" width="640"> &nbsp; <img src="docs/screenshots/09-mobile-overview.png" alt="Mobile overview" width="220">

</details>

## Technology stack

| Layer | Tools |
|---|---|
| Data processing | Python 3.12, Pandas, NumPy |
| Storage | SQLite (default and deployment), MySQL 8 (optional), SQLAlchemy 2 Core |
| Web | Flask 3, Jinja2 templates, hand-written CSS and server-rendered charts, about 100 lines of vanilla JavaScript (no front-end framework or chart library) |
| Analysis | SQL (CTEs, window functions), Jupyter notebook, Matplotlib |
| BI | Power BI with DAX measures and a theme |
| Quality | pytest (98 tests), GitHub Actions |
| Hosting | Vercel Python runtime (Fluid compute) |

## Architecture

```mermaid
flowchart LR
    RAW["Raw CSV<br/>data/raw"] --> CLEAN["Cleaning<br/>churn/cleaning.py"]
    CLEAN --> CSV["Clean CSV<br/>data/processed"]
    CLEAN --> DB[("Local SQLite<br/>or MySQL")]
    CLEAN --> SNAP[("Read-only snapshot<br/>data/snapshot/churn.db")]
    DB --> Q["SQL query layer<br/>churn/queries.py"]
    SNAP --> Q
    Q --> WEB["Flask app<br/>web/"]
    WEB --> PAGES["Dashboard pages"]
    WEB --> EXPORT["CSV reports"]
    WEB --> HEALTH["/health"]
    DB --> SQL["SQL scripts<br/>sql/"]
    DB --> PBI["Power BI<br/>powerbi/"]
    CSV --> PBI
    CSV --> NB["EDA notebook"]
```

The web app is **read-only** and depends only on Flask, SQLAlchemy and python-dotenv. Pandas is needed only to rebuild the data, which keeps the deployed function small.

## Data processing pipeline

`python run_pipeline.py` runs these steps:

1. **Read** the raw CSV (7,043 rows, 21 columns).
2. **Validate** that all expected columns exist and remove duplicate IDs.
3. **Fix types.** `TotalCharges` is text in the source. The 11 blank values all belong to customers with 0 months of tenure, so they become $0. A blank for a billed customer stops the pipeline.
4. **Derive** `ChurnFlag`, `TenureGroup` (0–12, 13–24, 25–48 and 49–72 months) and `ChargeGroup` (up to $35, $35–70, over $70). `SeniorCitizen` becomes No/Yes.
5. **Load** in one transaction, replacing the previous contents, and record load metadata.
6. **Verify** that the database counts match the cleaned file.
7. With `--snapshot`, **build** the compact read-only SQLite file used for deployment and verify it too.

```text
1. Read      7,043 rows, 21 columns
2. Cleaned   7,043 rows, 24 columns -> telco_churn_clean.csv
3. Loaded    7,043 rows into sqlite
4. Verified  churn rate 26.5% (1,869 of 7,043 customers)
5. Snapshot  data/snapshot/churn.db (1,892 KB)
```

## Database design

| Table | Purpose |
|---|---|
| `customers` | One row per customer: 21 source columns plus `ChurnFlag`, `TenureGroup` and `ChargeGroup`. Primary key `customerID`. Indexed on `Contract`, `tenure`, `Churn`, `ChurnFlag`, `InternetService` and `MonthlyCharges`. |
| `dataset_info` | Key/value facts about the last load: `loaded_at`, `row_count`, `churned_count`, `source_file` and a short `source_sha256`. |

The schema is defined once in `churn/database.py` with SQLAlchemy Core and works on SQLite and MySQL. For MySQL, `sql/01_create_database.sql` creates the database.

## SQL analytics

- **`churn/queries.py`** holds every query the app runs. Column names come only from fixed whitelists, and every user value is a bound parameter, so input never becomes SQL text. Search uses an escaped `LIKE` that behaves the same on SQLite and MySQL.
- Queries use **CTEs** for segment rates and risk tiers, the **`RANK()` window function** for segment ranking, and conditional aggregation for revenue lost.
- **`sql/02_analysis_queries.sql`** answers the business questions in MySQL Workbench: overall churn, churn by contract, tenure (`CASE WHEN`), the highest-churn combinations (`HAVING`) and more.

## Power BI integration

`powerbi/` contains `measures.dax` (Total Customers, Churn Rate, Retention Rate, Lost Monthly Revenue and others), a `theme.json`, and step-by-step build instructions in [`powerbi/README.md`](powerbi/README.md). Connect Power BI to the MySQL database or to `data/processed/telco_churn_clean.csv`. Its cards should show 7,043 customers, a 26.5% churn rate, a 73.5% retention rate and $139.1K lost.

## Installation

You need Python 3.11 or later (3.12 recommended).

```bash
git clone https://github.com/<your-username>/customer-churn-analysis.git
cd customer-churn-analysis

python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux

pip install -r requirements-dev.txt   # pipeline, notebook, MySQL driver, tests
# or: pip install -r requirements.txt  # only what the web app needs
```

## Local execution

```bash
python run_pipeline.py            # build data/churn.db from the raw CSV
python run_pipeline.py --snapshot # also rebuild the deployment snapshot
python run_app.py                 # open http://127.0.0.1:5000
```

If you skip the pipeline, the app opens the committed read-only snapshot, so `pip install -r requirements.txt` followed by `python run_app.py` works straight after cloning.

### Use MySQL

1. Run `sql/01_create_database.sql` in MySQL Workbench (MySQL 8).
2. Copy `.env.example` to `.env` and set `DATABASE_URL`.
3. Run `python run_pipeline.py`. Step 3 should say `mysql`.
4. Run `python run_app.py`. The sidebar data status shows **MySQL**.

## Environment configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | *(unset)* | Any SQLAlchemy URL, for example `mysql+pymysql://user:pass@localhost:3306/churn_db`. URL-encode special characters in the password. |
| `VERCEL` | set by Vercel | When set, the app uses the read-only snapshot. |
| `LOG_LEVEL` | `INFO` | Python logging level. |
| `FLASK_DEBUG` | `0` | Set to `1` for auto-reload when running `run_app.py`. |
| `PORT` | `5000` | Local port for `run_app.py`. |

The app chooses its database in this order: `DATABASE_URL`, then the snapshot (on Vercel, or when `data/churn.db` does not exist), then the local `data/churn.db`. `.env` is git-ignored. Never commit it.

## Vercel deployment

The dashboard is built for Vercel's free Hobby plan and needs **no external database or credit card**.

| Concern | How it is handled |
|---|---|
| Entrypoint | Root `app.py` exposes `app`. Vercel auto-detects Flask. |
| Python version | `.python-version` sets 3.12. |
| Dependencies | `requirements.txt` lists only Flask, SQLAlchemy and python-dotenv. |
| Static files | Served from `public/static/` by Vercel's CDN; Flask serves the same folder locally. |
| Database | `data/snapshot/churn.db` (about 1.9 MB) is committed and opened with `mode=ro&immutable=1`, so SQLite never writes to the read-only filesystem. |
| Bundle size | `vercel.json` excludes the raw data, notebooks, tests, docs and Power BI files from the function. |
| CSV exports | Generated in memory per request. Nothing touches disk. |

**Deploy from GitHub:** import the repository in the Vercel dashboard (**Add New → Project**). Leave the root directory as `./`, the framework preset as auto-detected (Flask), and the build settings at their defaults. No environment variables are needed.

**Deploy with the CLI:**

```bash
npm i -g vercel
vercel          # preview deployment
vercel --prod   # production deployment
```

After deploying, `https://<your-app>.vercel.app/health` should return `"customers": 7043` and `"source": "SQLite snapshot (read-only)"`.

## Testing

```bash
pytest -q
```

There are **98 tests**, all of which pass:

| File | Covers |
|---|---|
| `test_cleaning.py` (7) | Row counts, blank totals, missing values, duplicates, validation errors |
| `test_queries.py` (32) | Every SQL figure checked against Pandas: summary, all 12 dimensions, filters, revenue breakdown, insights, Wilson intervals, segments, matrix, risk tiers, customer filters, literal wildcards |
| `test_web.py` (49) | Every route, filters, empty states, search, CSV exports (filtered, selected, empty), the report CSV, profiles, invalid and hostile input, open-redirect protection, security headers, static files, `/health`, a missing database |
| `test_deployment.py` (8) | The snapshot matches the raw data and is read-only, Vercel mode end to end, the web app imports without Pandas, lean requirements, `vercel.json`, `.gitignore` |
| `test_end_to_end.py` (2) | The real pipeline command into a fresh database, then every page; a bad connection is reported |

Set `TEST_DATABASE_URL` to run the suite against an empty MySQL database. GitHub Actions runs the tests on every push.

## Repository structure

```text
customer-churn-analysis/
├── app.py                  # WSGI entrypoint (Vercel)
├── run_app.py              # local server
├── run_pipeline.py         # raw CSV -> clean CSV -> database (+ --snapshot)
├── churn/                  # data layer (no web code)
│   ├── config.py           # paths, database selection
│   ├── schema.py           # column names (no heavy imports)
│   ├── cleaning.py         # Pandas cleaning
│   ├── database.py         # tables, loading, engine cache, snapshot builder
│   └── queries.py          # every SQL query, whitelists, risk tiers, intervals
├── web/                    # Flask app
│   ├── __init__.py         # app factory, routes, exports, error handling
│   ├── params.py           # query-string validation
│   ├── formatting.py       # Jinja filters, display names
│   └── templates/          # pages + shared macros
├── public/static/          # CSS, JS, font, icon (served by Vercel's CDN)
├── data/
│   ├── raw/                # IBM Telco CSV (source)
│   ├── processed/          # cleaned CSV (generated, git-ignored)
│   └── snapshot/churn.db   # read-only deployment database (committed)
├── sql/                    # MySQL setup and analysis queries
├── notebooks/              # exploratory data analysis
├── powerbi/                # DAX measures, theme, build guide
├── docs/screenshots/       # README images
├── tests/                  # pytest suite
├── vercel.json  .vercelignore  .python-version
├── requirements.txt        # runtime (web app)
└── requirements-dev.txt    # pipeline, notebook, MySQL, tests
```

## Dataset attribution

[IBM Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn), originally published by IBM as sample data for IBM Cognos Analytics and redistributed on Kaggle. The company and its customers are fictional.

## Limitations

- **Association, not causation.** The data shows which groups leave more, not why. Self-selection is likely; for example, customers who plan to stay choose two-year contracts.
- **A single snapshot with no dates.** Tenure comparisons are across customers, not over time. Nothing in the app is real-time.
- **Risk tiers are not predictions.** They are historical segment rates. Active customers are part of the history the rates come from, and the tiers have not been validated as a forecast.
- **Synthetic data.** The patterns are plausible but describe no real company.
- **Scale.** The design is validated on this 7,043-row dataset. It has not been load-tested for high traffic or much larger data.

## Future enhancements

- A validated churn model (for example, logistic regression with a holdout evaluation), shown next to, not instead of, the transparent tiers.
- Time-based cohort analysis if dated data becomes available.
- Campaign tracking: record contacted customers and measure retention against a control group.
- A dark theme, with its own validated chart palette.

## License

The code is released under the MIT License. The dataset belongs to IBM and is used here as public sample data. The Archivo font is licensed under the SIL Open Font License (`public/static/fonts/OFL.txt`).
