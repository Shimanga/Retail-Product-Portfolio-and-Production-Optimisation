# Retail Product Portfolio and Production Optimisation

## A Quantitative Study of Retail Assortment and Production Planning

Retail businesses make interconnected decisions about the products they offer and how they allocate limited resources to meet customer demand. A bakery has a large product range, limited space to display it and finite production capacity. It must decide which products to offer and how to split production across them.

This study uses 234,000 transaction lines from a French bakery to build two connected optimisation models. An assortment model chooses which products to stock, and a production model allocates daily capacity across the chosen products. Both models are fitted on an earlier period and tested on a later one, and compared against simple decision rules. A seasonal demand forecast extends the production model.

The project extends my earlier Excel analysis of the same data (`Bakery_sales_Dashboard.xlsx`, included here). The Excel work described what sold. This version decides what to stock and how much to produce, using only the transactions in the dataset.

## Research questions

1. Which products should the bakery stock when it can only offer K products?
2. How should a limited daily production capacity be split across those products?

The two decisions are linked. Model 2 uses the 30-product assortment chosen by Model 1.

## Data

* 234,005 transaction lines, 136,451 tickets, 148 products (after removing a junk article named ".").
* Period: 2 January 2021 to 30 September 2022, 600 trading days.
* Columns: date, time, ticket number, article, quantity, unit price.
* No costs, production times or capacities are in the data, so none are assumed beyond the scenario settings listed below.

### Preparation

* Price text such as `0,90 €` is converted to a number (French decimal comma, currency symbol removed).
* Dates are parsed as month/day/year.
* Kept: lines with positive quantity, positive price and quantity below 50.
* Removed: the "." article, refund lines, zero-price freebies, and three lines of 50 units or more (a 200-unit keying error and two exceptional bulk orders).

### Train/test split

The data is split by date. Both models are fitted on the training period only and then scored on the later test period, which they have not seen.

| Period | Dates | Trading days |
| --- | --- | --- |
| Train | 2 Jan 2021 to 31 Mar 2022 | 420 |
| Test | 1 Apr 2022 to 30 Sep 2022 | 180 |

The product pool, baskets, demand and prices used to build each model all come from the training period.

## Model 1: Assortment selection (binary integer programme)

Choose at most K products to maximise the revenue of tickets that can be served in full.

$$\max \sum_{b} R_b \, y_b \quad \text{s.t.} \quad y_b \le x_i \;\; \forall i \in b, \qquad \sum_i x_i \le K, \qquad x_i \in \{0,1\}, \; 0 \le y_b \le 1$$

* $x_i = 1$ if product $i$ is stocked.
* A basket $b$ is a unique set of products bought on one ticket. $R_b$ is the total revenue of all tickets with that basket.
* $y_b$ can only be 1 if every product in the basket is stocked.
* The model works from the 60 highest-revenue products in the training period. Tickets containing any other product count as not servable, for both the optimised set and the baseline.
* The baseline is the top K products ranked by training-period revenue.

### Results

Share of total revenue from fully served tickets. The optimised set is chosen on the training period and scored on both periods.

| K | Top K (train) | Optimised (train) | Top K (test) | Optimised (test) | Uplift on test (points) | Tickets served on test, top K | Tickets served on test, optimised |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | 39.88% | 40.91% | 40.39% | 41.39% | 1.00 | 56.83% | 57.50% |
| 15 | 45.10% | 49.00% | 46.03% | 49.85% | 3.82 | 60.98% | 66.45% |
| 20 | 49.13% | 56.34% | 50.44% | 57.37% | 6.93 | 63.56% | 72.06% |
| 25 | 52.97% | 62.35% | 54.16% | 63.91% | 9.75 | 66.91% | 77.18% |
| 30 | 66.73% | 68.13% | 67.75% | 68.81% | 1.06 | 78.17% | 81.35% |
| 40 | 76.91% | 78.86% | 77.62% | 79.12% | 1.49 | 86.63% | 89.60% |

Findings:

* The gains hold on unseen data. At K = 25 the optimised assortment serves 9.75 points more revenue than the revenue ranking in the test period, in line with the 9.38 points in the training period.
* Optimisation matters most for small assortments (K = 15 to 25). The gain comes from low-price, high-frequency items such as COUPE (a 0.15 line on about 14% of tickets), BOULE 200G, FICELLE and PAIN AUX RAISINS, which a revenue ranking undervalues. At K = 25 they replace DIVERS VIENNOISERIE, FINANCIER X5, KOUIGN AMANN and PAIN BANETTE.
* The gain narrows to about one point at K = 30, because the revenue ranking already includes COUPE by then. At K = 30 and 40 the swaps are smaller (the TARTE FRUITS lines are dropped, for example).

## Model 2: Production allocation (linear programme)

Using the 30-product assortment from Model 1, choose one daily production quantity per product to maximise expected revenue. Each training-period trading day is a demand scenario.

$$\max \frac{1}{T} \sum_{d} \sum_{i} p_i \, s_{id} \quad \text{s.t.} \quad s_{id} \le q_i, \quad s_{id} \le D_{id}, \quad \sum_i q_i \le C, \quad q_i, s_{id} \ge 0$$

* $q_i$ is the production quantity of product $i$.
* $s_{id}$ is the quantity sold on day $d$. $D_{id}$ is observed demand.
* $p_i$ is the average selling price of product $i$ in the training period.
* $C$ is capacity in units per day. Scenarios: 70% (constrained), 100% (normal) and 130% (expanded) of average total daily training demand.
* Baselines: allocate capacity in proportion to average demand, and in proportion to revenue contribution.
* The plans are scored on the test period using the test-period demand and average prices.

### Results

Expected revenue per trading day (euros):

| Capacity | Units per day | Optimised (train) | Optimised (test) | Proportional to demand (test) | Proportional to revenue (test) | Uplift vs demand (test) | Unmet units (test) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 70% | 347.99 | 472.64 | 544.71 | 465.90 | 528.42 | 16.92% | 51.84% |
| 100% | 497.14 | 564.01 | 666.84 | 600.70 | 641.52 | 11.01% | 37.47% |
| 130% | 646.28 | 618.73 | 751.06 | 699.41 | 717.98 | 7.39% | 27.34% |

The revenue ceiling in the test period, if every unit of demand were met, is 923.92 per day.

Findings:

* The optimised allocation beats both simple rules at every capacity level on unseen data, with the largest gain (about 17%) when capacity is tightest.
* Test-period revenue per day is higher than in training because summer is a larger share of the test period (July and August are two of its six months) than of the training period. Capacity is set from training demand, so more demand goes unmet in the test period.
* Traditional baguette takes the largest allocation in every scenario, but at 70% capacity it is cut to 120 units against average training demand of about 180. Higher-priced items are protected: FORMULE SANDWICH (price about 6.6) is allocated 15 units at 70% capacity, above its average demand of about 8, because the plan covers its high-demand days.
* Extra capacity has diminishing returns and a large share of demand stays unmet. Moving from 100% to 130% raises test revenue by about 13%, and about 27% of units are still unmet.

## Model 2 extension: Seasonal demand forecast and production plan

Model 2 uses one plan for every day, but demand varies strongly with the season. The extension forecasts demand by season and day type, then builds a separate production plan for each.

* **Segments:** 3 seasons (low: October to February, shoulder: March to June and September, peak: July and August) and 2 day types (weekday, weekend), giving 6 segments. The season grouping is a calendar rule, based on summer being the peak.
* **Forecast:** the demand scenarios for a segment are the training days in that segment. Segments range from 18 training days (peak weekends) to 124 (low-season weekdays).
* **Plan:** Model 2 is solved separately for each segment, with the same total daily capacity as the single plan, so the comparison isolates the effect of seasonal planning.
* **Baselines:** the single plan from Model 2, and a seasonal plan that splits capacity in proportion to each segment's average demand.

### Forecast accuracy

Error in predicting the total daily units of the 30 products, on the test period:

| Forecast | Mean absolute error (units) | Error as % of mean demand |
| --- | --- | --- |
| Overall training mean | 253.1 | 41.0% |
| Season and day-type mean | 139.4 | 22.6% |

### Production results

Expected revenue per trading day on the test period (euros):

| Capacity | Single plan | Seasonal, proportional to demand | Seasonal, optimised | Uplift vs single plan | Unmet units, single | Unmet units, seasonal |
| --- | --- | --- | --- | --- | --- | --- |
| 70% | 544.71 | 479.90 | 562.19 | 3.21% | 51.84% | 51.75% |
| 100% | 666.84 | 614.85 | 679.79 | 1.94% | 37.47% | 37.07% |
| 130% | 751.06 | 710.81 | 761.02 | 1.33% | 27.34% | 24.83% |

Findings:

* Forecasting by season and day type cuts the daily demand error by almost half, from 41% to 23% of mean demand.
* The seasonal plan beats the single plan at every capacity level, but by less than the forecast gain: 3.2%, 1.9% and 1.3%.
* Optimisation matters more than segmentation. The seasonal plan that only splits capacity in proportion to demand earns less than the single optimised plan at every capacity level.
* Total capacity is the same in every season here, so peak-season demand stays largely unmet. Letting capacity vary by season is a different decision and is left as an extension.

## Assumptions and limitations

* **Revenue, not profit.** The data has no unit costs or leftover-stock values, so Model 2 maximises revenue and has no cost of overproduction. Capacity is the only brake on production. This is not a profitability analysis.
* **Capacity is in units.** Every product uses one unit of capacity. No production times or ingredient requirements are available. The 70/100/130% levels are scenarios, not measured capacities.
* **All-or-nothing baskets.** Model 1 assumes a ticket is lost if any product on it is not stocked. There is no demand transfer to substitutes.
* **Candidate pool.** Model 1 considers the top 60 products by training revenue. Products outside the pool, and tickets containing them, are not part of the optimisation.
* **Coarse seasonal segments.** Some segments have few training days (18 for peak weekends), the season boundaries are a calendar rule, and capacity is the same in every season. The test period has a larger summer share than the training period, so the plans are scored on a different demand mix from the one they were built on.
* **Single split.** One chronological split is used, not repeated validation. The test period is six months, so results could change with a different cut-off.
* **Refunds.** Refund lines are dropped rather than netted against the original sales (0.55% of rows).

## How to run

1. Place `Bakery_sales_raw_1.csv` in the same folder as `code.py`.
2. Install the requirements: `pip install pandas numpy scipy`.
3. Run `code.py`, or paste it into one notebook cell. It prints the results of both models.

Settings are on one line near the top of the script: `POOL` (candidate products), `KS` (assortment sizes tested), `K_PROD` (assortment used for Model 2), `CAPS` (capacity scenarios) and `SPLIT` (first day of the test period).

Solver: SciPy's HiGHS, through `scipy.optimize.milp` (Model 1) and `scipy.optimize.linprog` (Model 2). Both models are solved to optimality.

## Repository structure

```
Bakery_sales_raw_1.csv
Bakery_sales_Dashboard.xlsx
code.py
README.md
```

## Possible extensions

* Let production capacity vary by season, not only the product mix.
* Add demand transfer to substitute products in Model 1.
* Add unit costs and leftover values when they become available, and move to a profit objective.
* Repeat the validation over several rolling train/test windows.

## Author

Shimanga Mubitana. Quantitative Researcher, Lusaka, Zambia.
