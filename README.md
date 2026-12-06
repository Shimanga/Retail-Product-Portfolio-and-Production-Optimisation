# Retail Product Portfolio and Production Optimisation

A quantitative modelling and operations research study using French bakery transaction data.

This project extends my earlier Excel analysis of the same data ([Excel-Sales-Data-Analysis-Project](https://github.com/Shimanga/Excel-Sales-Data-Analysis-Project)). The Excel work described what sold. This version builds two optimisation models that decide what to stock and how much to produce, using only the transactions in the dataset.

## Research questions

1. Which products should the bakery stock when it can only offer K products?
2. How should a limited daily production capacity be split across those products?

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

## Model 1: Assortment selection (binary integer programme)

Choose at most K products to maximise the revenue of tickets that can be served in full.

$$\max \sum_{b} R_b \, y_b \quad \text{s.t.} \quad y_b \le x_i \;\; \forall i \in b, \qquad \sum_i x_i \le K, \qquad x_i \in \{0,1\}, \; 0 \le y_b \le 1$$

* $x_i = 1$ if product $i$ is stocked.
* A basket $b$ is a unique set of products bought on one ticket. $R_b$ is the total revenue of all tickets with that basket.
* $y_b$ can only be 1 if every product in the basket is stocked.
* The model works from the 60 highest-revenue products. Tickets containing any other product count as not servable, for both the optimised set and the baseline.
* The baseline is the top K products ranked by revenue.

### Results

Share of total revenue from fully served tickets:

| K | Top K by revenue | Optimised | Uplift (points) | Tickets served, top K | Tickets served, optimised |
| --- | --- | --- | --- | --- | --- |
| 10 | 40.31% | 41.08% | 0.77 | 55.49% | 56.77% |
| 15 | 46.18% | 49.44% | 3.26 | 59.92% | 66.58% |
| 20 | 49.60% | 56.79% | 7.18 | 62.65% | 71.06% |
| 25 | 53.40% | 62.91% | 9.51 | 65.98% | 76.03% |
| 30 | 67.10% | 68.64% | 1.54 | 77.34% | 80.61% |
| 40 | 76.55% | 79.10% | 2.56 | 85.11% | 88.99% |

Findings:

* Optimisation matters most for small assortments (K = 15 to 25). At K = 25 it serves 9.5 points more revenue than the revenue ranking.
* At K = 25 the gain comes from low-price, high-frequency items such as COUPE (a 0.15 line on about 14% of tickets), BOULE 200G, FICELLE and PAIN AUX RAISINS, which a revenue ranking undervalues. They replace FINANCIER X5, KOUIGN AMANN, PAIN BANETTE and DIVERS VIENNOISERIE. At K = 30 and 40 the swaps are smaller (the TARTE FRUITS lines are dropped, for example) and the gain is under 3 points.
* At K = 30 the revenue ranking already includes COUPE, so the gain narrows.

## Model 2: Production allocation (linear programme)

Using the 30-product assortment from Model 1, choose one daily production quantity per product to maximise expected revenue. Each of the 600 trading days is a demand scenario.

$$\max \frac{1}{T} \sum_{d} \sum_{i} p_i \, s_{id} \quad \text{s.t.} \quad s_{id} \le q_i, \quad s_{id} \le D_{id}, \quad \sum_i q_i \le C, \quad q_i, s_{id} \ge 0$$

* $q_i$ is the production quantity of product $i$.
* $s_{id}$ is the quantity sold on day $d$. $D_{id}$ is observed demand.
* $p_i$ is the average selling price of product $i$.
* $C$ is capacity in units per day. Scenarios: 70% (constrained), 100% (normal) and 130% (expanded) of average total daily demand.
* Baselines: allocate capacity in proportion to average demand, and in proportion to revenue contribution.

### Results

Expected revenue per trading day (euros):

| Capacity | Units per day | Optimised | Proportional to demand | Proportional to revenue | Uplift vs demand | Unmet units |
| --- | --- | --- | --- | --- | --- | --- |
| 70% | 374.88 | 517.05 | 449.09 | 501.52 | 15.13% | 43.60% |
| 100% | 535.54 | 614.55 | 560.52 | 593.63 | 9.64% | 29.48% |
| 130% | 696.20 | 675.68 | 635.51 | 651.33 | 6.32% | 20.53% |

The revenue ceiling if every unit of demand were met is 772.25 per day.

Findings:

* The optimised allocation beats both simple rules at every capacity level, with the largest gain (15%) when capacity is tightest.
* Traditional baguette takes the largest allocation in every scenario, but at 70% capacity it is cut to 130 units against average demand of about 197. Higher-priced items are protected: FORMULE SANDWICH (price about 6.7) is allocated 15 units at 70% capacity, above its average demand of about 9, because the plan covers its high-demand days.
* Extra capacity has diminishing returns. Moving from 100% to 130% raises revenue by about 10%, and about 20% of units are still unmet.

## Assumptions and limitations

* **Revenue, not profit.** The data has no unit costs or leftover-stock values, so Model 2 maximises revenue and has no cost of overproduction. Capacity is the only brake on production.
* **Capacity is in units.** Every product uses one unit of capacity. No production times or ingredient requirements are available. The 70/100/130% levels are scenarios, not measured capacities.
* **All-or-nothing baskets.** Model 1 assumes a ticket is lost if any product on it is not stocked. There is no demand transfer to substitutes.
* **Candidate pool.** Model 1 considers the top 60 products by revenue. Products outside the pool, and tickets containing them, are not part of the optimisation.
* **No seasonality in Model 2.** One quantity is chosen per product across all trading days, although summer demand is roughly double winter demand. Season-specific plans are a natural extension.
* **In-sample evaluation.** The models are optimised and evaluated on the same history. A train/test split by date would test how well the plans hold up.
* **Refunds.** Refund lines are dropped rather than netted against the original sales (0.55% of rows).

## How to run

1. Place the data file in `data/raw/Bakery_sales_raw_1.csv`.
2. Install the requirements: `pip install pandas numpy scipy`.
3. Run `bakery_models.py`, or paste it into one notebook cell. It prints the results of both models.

Settings are on one line near the top of the script: `POOL` (candidate products), `KS` (assortment sizes tested), `K_PROD` (assortment used for Model 2) and `CAPS` (capacity scenarios).

Solver: SciPy's HiGHS, through `scipy.optimize.milp` (Model 1) and `scipy.optimize.linprog` (Model 2). Both models are solved to optimality.

## Repository structure

```
data/raw/Bakery_sales_raw_1.csv
bakery_models.py
README.md
```

## Possible extensions

* Add season and day-type scenarios to Model 2.
* Add demand transfer to substitute products in Model 1.
* Add unit costs and leftover values when they become available, and move to a profit objective.
* Validate the plans on a hold-out period.

## Author

Shimanga. Agricultural data and risk analyst, Lusaka, Zambia. [Add links and contact details here.]
