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

