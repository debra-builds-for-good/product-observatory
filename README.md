# Product Observatory

**Weekly product analytics for category managers, built on synthetic loyalty-card data.** It answers the questions asked every Monday: *what changed, is it real, and did the promotion actually work?* Each product's weekly sales are compared with a rolling statistical baseline, so unusual weeks are flagged and promotion uplift comes with a 95% confidence interval. Customers are grouped into segments with hierarchical clustering, and you can ask questions in plain English.

Because the data is synthetic, the right answers are known. The app scores its own statistics against the events and shopper types planted in the data, and that evaluation changed the method. See [Evaluation](#evaluation).

![Product Observatory: ranked insights, product list, weekly units against the expected range, and promotion uplift with 95% intervals](docs/screenshot.png)

> **Status:** working prototype, part of my portfolio. Every product, customer and figure is synthetic: no real retailer or customer data is used. "Ask the data" has been tested with its built-in router and a scripted stand-in for Claude, not yet against the live API.

