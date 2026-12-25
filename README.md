# Product Observatory

**Weekly product analytics for category managers, built on synthetic loyalty-card data.** It answers the questions asked every Monday: *what changed, is it real, and did the promotion actually work?* Each product's weekly sales are compared with a rolling statistical baseline, so unusual weeks are flagged and promotion uplift comes with a 95% confidence interval. Customers are grouped into segments with hierarchical clustering, and you can ask questions in plain English.

Because the data is synthetic, the right answers are known. The app scores its own statistics against the events and shopper types planted in the data, and that evaluation changed the method. See [Evaluation](#evaluation).

![Product Observatory: ranked insights, product list, weekly units against the expected range, and promotion uplift with 95% intervals](docs/screenshot.png)

> **Status:** working prototype, part of my portfolio. Every product, customer and figure is synthetic: no real retailer or customer data is used. "Ask the data" has been tested with its built-in router and a scripted stand-in for Claude, not yet against the live API.

## Contents

- [Features](#features)
- [Quick start](#quick-start)
- [A tour of the app](#a-tour-of-the-app)
- [How it works](#how-it-works)
- [Evaluation](#evaluation)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Running it other ways](#running-it-other-ways)
- [Configuration](#configuration)
- [REST API](#rest-api)
- [Database](#database)
- [Testing](#testing)
- [Design decisions](#design-decisions)
- [Troubleshooting](#troubleshooting)
- [Limitations and roadmap](#limitations-and-roadmap)

## Features

- **Transaction-level synthetic data.** 5,000 loyalty customers, about 58,000 baskets and 117,000 line items over 26 weeks, for 12 products in 6 categories. Weekly units, penetration and repeat rate are *measured* from the baskets, the way they would be from real transactions.
- **Statistical baselines.** Each week is compared with a straight-line fit to recent normal weeks, so steady growth or decline isn't mistaken for a spike.
- **Anomaly detection** using a robust spread (median absolute deviation), with level-shift handling, so a lasting change stops being flagged week after week.
- **Promotion uplift with 95% intervals.** A promotion only "works" if its whole interval is above zero, and one entirely below zero is reported as a backfire.
- **Ranked plain-language insights**, most important first, across all products.
- **Customer segmentation.** Ward hierarchical clustering on ten behaviour features, with k chosen by silhouette score. Segments are named from their profiles.
- **Ask the data.** Claude answers questions using six read-only analytics tools. Without an API key, a built-in router answers common questions from the same tools. Every lookup is shown, and a grounding check flags any number in an answer that the data doesn't support.
- **Built-in evaluation.** The app scores the statistics and the clustering against the ground truth planted in the data, and a benchmark repeats this over 20 freshly generated datasets.
- **Accessible charts.** Every chart has keyboard access, a text alternative and a table view, and colour is never the only cue.
- **One-command start.** `npm start` sets up Python and Node, generates the data, starts both servers and opens your browser.

## Quick start

**You need** [Node.js 18+](https://nodejs.org) and [Python 3.10+](https://www.python.org/downloads/).

```bash
git clone https://github.com/debra-builds-for-good/product-observatory.git
cd product-observatory
npm start
```

The first run takes a minute or two. It:

1. creates a Python virtual environment in `backend/.venv` and installs the backend packages
2. installs the frontend packages
3. creates a SQLite database (`backend/observatory.db`), applies the migrations and generates the synthetic data (about 2 seconds)
4. starts the API on **http://localhost:8001** and the app on **http://localhost:5174**, then opens your browser

Later runs start in a few seconds. Press **Ctrl+C** to stop both servers. The ports differ from Signal Desk's (8000 and 5173), so both of my portfolio apps can run at once.

| Command | What it does |
|---|---|
| `npm start` | Set up anything missing, run both servers, open the browser |
| `npm start -- --no-open` | The same, without opening a browser |
| `npm run setup` | Install everything and prepare the database, without starting the servers |
| `npm test` | Run the backend and frontend test suites |
| `npm run benchmark` | Re-score both anomaly methods over 20 generated datasets (about 30 seconds) |
| `npm run db:reset` | Delete everything and regenerate the synthetic data |

No API key is needed. To have Claude answer questions, set `ANTHROPIC_API_KEY` before `npm start` (`export ANTHROPIC_API_KEY=sk-ant-...` on macOS and Linux, `$env:ANTHROPIC_API_KEY="sk-ant-..."` in Windows PowerShell).

## A tour of the app

**Products**

1. The top of the page ranks what needs attention across all 12 products. The Sourdough stock-out on 14 Sep and the Garden Peas shortage in the latest two weeks come first.
2. Pick a product. The chart shows weekly units against the expected range (the shaded band), with promotion weeks shaded and anomalies marked. Hover, or use the arrow keys, to read any week. **Table view** lists every value.
3. The KPI tiles show units and revenue, penetration (the share of active customers who bought), repeat rate (the share of buyers who bought in two or more weeks) and average promotion uplift.
4. The uplift chart compares promotions across products. A filled dot means the 95% interval is entirely on one side of 0%. An open dot means it crosses 0%, so the result is inconclusive (see Frozen Mixed Berries).

**Customers:** five segments with their sizes and profiles. A heatmap shows how each segment differs from the average customer, alongside the clustering tree with its cut, and the silhouette scores that chose the number of segments.

**Ask the data:** try "Did the Oat Drink promotion work?", "Any unusual weeks?" or "What kinds of customers do we have?". Open **Data looked up** to see every lookup behind an answer.

**Method:** how well the statistics and the clustering recover what was planted in the data, for the prototype's method and the current one.

## How it works

```mermaid
flowchart LR
    G[Synthetic generator<br/>seeded] --> DB[(Customers, baskets,<br/>line items, promotions)]
    G -. ground truth .-> T[(Planted events and<br/>shopper types)]
    DB --> W[Weekly units, revenue,<br/>penetration, repeat rate]
    W --> S[Baselines, anomalies,<br/>uplift, trend]
    S --> I[Ranked insights]
    DB --> F[Customer features] --> C[Ward clustering<br/>k by silhouette]
    S & C --> A[Ask the data<br/>read-only tools]
    S & C & T --> E[Evaluation]
```

### Synthetic data (`synthetic.py`)

A small, seeded simulation (the same seed always gives the same data):

- **Customers** belong to one of five hidden shopper types: plant-based, family weekly shop, promotion hunter, coffee on the go and occasional. Each type sets how often they shop, which categories they buy and how strongly they respond to promotions. Each customer also has individual variation.
- **Products** each have a weekly demand multiplier: a trend, summer seasonality for the drinks, and planted events. Three are planted: a stock-out for Sourdough (week 17), a viral spike for Greek Yogurt (weeks 21 and 22), and an ongoing shortage for Garden Peas (the last two weeks).
- **Promotions** cut the price and raise the chance of buying. Frozen Mixed Berries' promotions are deliberately planted with no effect.

The ground truth (planted events and each customer's shopper type) is stored in two tables that the app's analytics never read. Only the evaluation reads them.

### Statistics (`stats.py`, `analytics.py`)

| | How it's calculated |
|---|---|
| **Baseline** | A straight-line fit to the previous 8 normal weeks (no promotion, not flagged), projected to this week. It needs 5 or more such weeks |
| **Spread** | 1.4826 × the median absolute residual over the last 13 normal weeks, scaled by √(n ÷ (n − 2)) and floored at 4% of the mean |
| **Anomaly** | A non-promotion week more than 3.5 spreads from its baseline |
| **Level shift** | A run of 3 or more flagged weeks on the same side becomes a new level, not an anomaly, and goes back into the baseline |
| **Promotion uplift** | The mean of (promotion week ÷ baseline − 1), with a 95% interval from the spread of normal weeks' ratios to their baselines |
| **Trend** | The mean of the last 13 weeks against the 13 before |
| **Penetration** | Customers who bought the product ÷ customers who shopped, per 13-week period |
| **Repeat rate** | Buyers who bought in 2 or more different weeks ÷ all buyers, per 13-week period |

Insights are generated from these statistics and ranked: anomalies first, then promotions, then trends. The trend insight uses penetration and repeat rate to say *why* sales moved. For example: "Penetration fell 3.8 pts while repeat rate held at 42%: fewer customers are buying, but those who do keep coming back. That points to reach, not retention."

### Customer segments (`segments.py`)

1. **Features.** Ten per customer who shopped at least twice: trips per week, units and spend per trip, share of units bought on promotion, share in each of the 6 categories, and weeks since the last trip.
2. **Shrinkage.** Category and promotion shares are pulled toward the average in proportion to how little a customer bought, so three loaves don't make someone "100% bakery".
3. **Scaling.** Counts are log-transformed and every feature is standardised.
4. **Clustering.** Ward hierarchical clustering.
5. **Choosing k.** The silhouette score is computed for 3 to 8 segments, and the highest wins.
6. **Naming.** Each segment is named by rules on how it differs from the average customer: "Promotion seekers" buy at least 1.8× the average share on promotion, for example.

### Ask the data (`ask.py`)

| Tool | Returns |
|---|---|
| `list_products` | Every product with its status and 13-week change |
| `get_product_report` | One product's units, trend, penetration, repeat rate, promotions with uplift and 95% interval, anomalies and insights |
| `get_weekly_series` | Week-by-week units, revenue, expected range and flags |
| `compare_products` | All products ranked by a metric |
| `get_anomalies` | Every unusual week across products |
| `get_customer_segments` | The segments with sizes and descriptions |

With an API key, Claude runs a tool-use loop of up to 8 turns, under a system prompt that requires every figure to come from the tools. Without a key, a rules-based router recognises promotions, anomalies, trends, penetration, repeat rate, segments and product names (with fuzzy matching, so "berries" finds Frozen Mixed Berries).

Either way, the question, the answer and every tool call are stored. The **grounding check** extracts each number from the answer and looks for it in the tool results, allowing for rounding and sign. It shows a warning for any number it can't find.

## Evaluation

The method started as a faithful port of my portfolio prototype, and a test checks it still matches the prototype's own output exactly. Scoring that method against the planted events showed two problems:

- **Seasonal products set off chains of anomalies.** Flagged weeks are left out of later baselines, so once a seasonal upswing began, the baseline stayed stuck and every following week was flagged.
- **Too many false alarms.** Estimating the spread from just 8 residuals of a 2-parameter fit often understates the noise, giving about 9 false alarms per 100 normal weeks, where a 3.5-spread rule implies far fewer.

Three changes fixed most of this. Each was tested on 20 freshly generated datasets (4,740 normal weeks and 100 planted events), and `npm run benchmark` reproduces the numbers:

| Method | Recall on planted events | False alarms per 100 normal weeks | Promotion verdicts right |
|---|---|---|---|
| Prototype, as specified | 95% | 9.26 | 98% |
| + level shifts | 95% | 3.23 | 96% |
| + spread over 13 weeks and small-sample correction (**current**) | 94% | **1.62** | 96% |

False alarms fall by 83% for one point of recall. A fourth change is a bug fix: the prototype called any interval that wasn't entirely above zero "inconclusive", including one entirely *below* zero. That case is now reported as a promotion that backfired.

**Segmentation** is scored with the adjusted Rand index (1 = matches the hidden shopper types exactly, 0 = chance). On the bundled dataset it's 0.73, with k = 5, which matches the five types. Over 20 datasets the mean is 0.72 (lowest 0.69). Shrinkage raised it from 0.67. I chose its strength against the ground truth on one dataset, then confirmed it on others. The silhouette score picks k = 4 on most datasets: promotion seekers merge with occasional shoppers, because both visit rarely and differ mainly in *when* they buy. That's a real limit of behaviour features averaged over 26 weeks.

The **Method** page in the app shows the same scoring for the current dataset, including the specific weeks missed and falsely flagged.

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React + TypeScript<br/>Vite]
    end
    subgraph Backend[Python backend]
        API[FastAPI]
        AN[Analytics<br/>pandas, numpy]
        SEG[Segmentation<br/>scipy]
        ASK[Ask the data]
        R[SQLAlchemy]
    end
    DB[(SQLite or<br/>Postgres)]
    CL[Claude API]
    UI -- "/api/*" --> API
    API --> AN & SEG & ASK
    ASK --> AN & SEG
    AN & SEG & ASK --> R --> DB
    ASK -. optional .-> CL
```

- **Frontend:** React 18 in strict TypeScript (`noUncheckedIndexedAccess` included) with Vite. The charts are hand-built SVG, with no chart library, and the styles are plain CSS using the same design tokens as my portfolio.
- **Backend:** FastAPI and Pydantic 2. The statistics use pandas and numpy, the clustering uses scipy, storage uses SQLAlchemy 2 with Alembic migrations, and Ask the data uses the Anthropic SDK.
- **Caching:** reports and segments are computed on the first request and cached until the data changes. The first page load takes about a second, and later requests take a few milliseconds.

## Project structure

```
product-observatory/
├── package.json             npm start / setup / test / benchmark / db:reset
├── scripts/start.mjs        one-command setup and launcher (macOS, Linux, Windows)
├── docker-compose.yml       optional local Postgres
├── docs/                    README images
├── backend/
│   ├── requirements.txt
│   ├── alembic.ini, migrations/
│   ├── tests/               pytest suites + fixtures/prototype_analysis.json
│   └── observatory/
│       ├── api.py           REST API; also serves the built frontend
│       ├── synthetic.py     seeded data generator (shopper types, products, planted events)
│       ├── seed.py          writes the generated data to the database
│       ├── stats.py         baseline, spread, anomalies, level shifts, uplift, trend
│       ├── analytics.py     weekly series, penetration, repeat rate, ranked insights
│       ├── segments.py      customer features, shrinkage, Ward clustering, silhouette, ARI
│       ├── ask.py           read-only tools, Claude loop, offline router, grounding check
│       ├── evaluation.py    scores both methods and the segments against the ground truth
│       ├── benchmark.py     the same over 20 generated datasets
│       ├── models.py        Pydantic models for the API
│       ├── orm.py           relational schema
│       ├── db.py            engine, sessions, `python -m observatory.db init|seed|reset`
│       └── config.py
└── frontend/
    ├── vite.config.ts, tsconfig.json
    └── src/
        ├── App.tsx          shell, tabs, health check
        ├── api.ts, types.ts typed client mirroring the backend models
        ├── views/           ProductsView, CustomersView, AskView, MethodView
        ├── components/      SalesChart, UpliftChart, ProfileHeatmap, Dendrogram, SilhouetteChart,
        │                    ProductList, Kpis, InsightList, Sparkline, StatusTag, ToolTrace
        └── test/            Vitest and Testing Library
```

## Running it other ways

**Two terminals (development):**

```bash
# Terminal 1: backend on :8001
cd backend
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m observatory.db init          # create tables and generate the data (safe to repeat)
uvicorn observatory.api:app --reload --port 8001

# Terminal 2: frontend on :5174
cd frontend
npm install
npm run dev
```

**One server:** run `npm run build` in `frontend/`, then `uvicorn observatory.api:app --port 8001` in `backend/`. FastAPI serves the built app at `/` and the API under `/api`.

**Postgres:** run `docker compose up -d`, then `DATABASE_URL=postgresql://observatory:observatory@localhost:5433/observatory npm start`. The tables and data are created on first start.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | unset | Lets Claude answer Ask-the-data questions. Unset means the built-in router answers |
| `OBSERVATORY_MODEL` | `claude-sonnet-5-5` | Model used by Ask the data |
| `OBSERVATORY_MAX_STEPS` | `8` | Maximum model turns per question |
| `DATABASE_URL` | `sqlite:///backend/observatory.db` | Database. Postgres: `postgresql://user:pass@host:5432/db` |
| `OBSERVATORY_CORS` | `http://localhost:5174` | Comma-separated origins allowed to call the API |
| `OBSERVATORY_FRONTEND` | `frontend/dist` | Folder of the built app to serve |
| `API_PORT` / `UI_PORT` | `8001` / `5174` | Ports used by `npm start` |
| `VITE_API_TARGET` | `http://localhost:8001` | Where the dev server forwards `/api` |

## REST API

Interactive docs are at **http://localhost:8001/docs**.

| Method | Path | Returns |
|---|---|---|
| `GET` | `/api/health` | Database state, whether Claude is available, model |
| `GET` | `/api/overview` | All products with status, trend, sparkline and uplift, plus every insight ranked |
| `GET` | `/api/products/{id}` | One product: 26 weekly points with baseline, range, z and flags; penetration; repeat rate; insights |
| `GET` | `/api/segments` | Segments, profiles, silhouette by k and the dendrogram |
| `POST` | `/api/ask` | `{"question": "...", "offline": false}` returns the answer, mode, tool trace and any ungrounded numbers |
| `GET` | `/api/ask/history` | Recent questions with answers and traces (`?limit=`) |
| `GET` | `/api/evaluation` | Both methods and the segments scored against the ground truth, plus the 20-dataset benchmark |

```bash
curl -s localhost:8001/api/ask -H 'Content-Type: application/json' \
  -d '{"question": "Did the berries promo work?", "offline": true}'
```

```json
{
  "answer": "Frozen Mixed Berries 500g ran 2 promotion weeks (w/c 24 Aug, w/c 19 Oct). Average uplift was +0.4% with a 95% interval of -9.6% to +10.4%, so the result is inconclusive.",
  "mode": "offline",
  "trace": [{ "step": 0, "tool": "get_product_report", "input": {"product_id": "berry"}, "result": { ... } }],
  "ungrounded_numbers": [],
  ...
}
```

## Database

Eleven tables: SQLite by default and Postgres in production. The same migration works on both, and the test suite passes on both (Postgres 16 tested).

```mermaid
erDiagram
    categories ||--o{ products : contains
    products ||--o{ promotions : has
    weeks ||--o{ promotions : in
    customers ||--o{ baskets : makes
    weeks ||--o{ baskets : in
    baskets ||--o{ basket_items : contains
    products ||--o{ basket_items : sold
    questions ||--o{ question_tool_calls : logs
    products ||--o{ synthetic_events : "ground truth"
    customers ||--|| synthetic_customer_archetypes : "ground truth"
```

The database enforces integrity itself, with foreign keys, unique product-per-basket and product-per-week promotion rules, and check constraints on prices, quantities, discounts and event kinds. Commands (run in `backend/`):

| Command | What it does |
|---|---|
| `python -m observatory.db init` | Apply migrations, and generate the data if the database is empty |
| `python -m observatory.db seed` | Regenerate the synthetic data (keeps Ask-the-data history) |
| `python -m observatory.db reset` | Delete everything and start fresh (asks first) |

## Testing

```bash
npm test                    # both suites
cd backend && pytest -q     # 46 tests, about 7 seconds
cd frontend && npm test     # 10 tests
```

- **Statistics:** the port matches the prototype's own output for all six of its products, within 1e-9, and there are tests for level shifts, short stock-outs, promotion weeks and runs split by direction.
- **Data:** the generator is deterministic, promotion lines are discounted, and every basket has items.
- **Analytics:** weekly units equal the sum of line items, and penetration and repeat rate are re-derived from raw SQL. Planted events are found, promotion verdicts are right, and seasonal products don't set off anomaly chains.
- **Segments:** silhouette and ARI on known cases, recovery of the shopper types (ARI above 0.6), and the effect of shrinkage.
- **Ask the data:** seven router questions, the grounding check, the Claude loop driven by a scripted client, and bad tool input.
- **API:** every endpoint, plus 404 and 422 responses.
- **Frontend:** chart markers, keyboard tooltip, table view, uplift verdict styling, heatmap labels, and the Ask flow with a mocked API.

Set `TEST_DATABASE_URL=postgresql://...` to run the backend suite on Postgres. No test calls the real Claude API.

## Design decisions

- **Synthetic data with planted truth, not a public dataset.** Public retail datasets don't say which weeks were really stock-outs or which customers are which type. Planting them makes the statistics testable, and that's what found the false-alarm problem.
- **Simple, explainable statistics.** A rolling straight line, a median-based spread and a z-score can be explained to a category manager in one sentence each, and the evaluation shows they work. A forecasting model would need more history than 26 weeks.
- **Changes driven by measurement.** Every change from the prototype is measured against the ground truth, and the prototype's method is kept, tested, so the comparison stays honest.
- **The model answers from tools, not from memory.** Ask the data can only see what the analytics tools return, and the grounding check makes any slip visible.
- **Charts without a chart library.** The four chart types are small enough to build in SVG, which keeps full control of accessibility (keyboard, text alternatives, table views) and of the look, which matches my portfolio. The heatmap's diverging colours were validated for colour-vision deficiency and contrast.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Python 3.10 or newer is needed` | Install Python 3.10+ and run `npm start` again |
| `Port 8001 is already in use` | Close the other program, or run `API_PORT=8011 npm start` (or `UI_PORT` for 5174) |
| The app says the database isn't set up | Run `python -m observatory.db init` in `backend/`. `npm start` does this for you |
| The first page load is slow | Reports and segments are computed on first use (about a second), then cached |
| Want fresh data | `npm run db:reset` |

## Limitations and roadmap

**Current limitations**

- With 26 weeks of history, the baseline can't model seasonality directly. Level shifts handle a lasting change, but the first week or two of a seasonal turn can still be flagged.
- Promotion seekers are hard to separate from occasional shoppers using behaviour averaged over 26 weeks.
- Ask the data hasn't yet been evaluated against the live Claude API on a set of questions with known answers.
- There's no authentication. Run it only on a trusted network.

**Roadmap**

1. A question set with known answers, to score Ask the data with Claude against the router
2. A year-on-year seasonal baseline once 52+ weeks of data exist
3. Time-aware segment features (when customers buy relative to promotions), to separate promotion seekers
4. Promotion cannibalisation: did the promotion take sales from the sister product in the same category?
5. Deployment with a read-only demo mode, and a CI pipeline

## Licence

No licence has been chosen yet. Until one is added, all rights are reserved by the author.
