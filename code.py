import numpy as np
import pandas as pd
from pathlib import Path
from scipy.optimize import milp, linprog, LinearConstraint, Bounds
from scipy.sparse import coo_matrix

PATH = "Bakery_sales_Dashboard.xlsx"
POOL, KS, K_PROD, CAPS = 60, [10, 15, 20, 25, 30, 40], 30, [0.7, 1.0, 1.3]

df = pd.read_csv(PATH, index_col=0)
df["price"] = df.unit_price.str.replace(r"[^0-9,]", "", regex=True).str.replace(",", ".").astype(float)
df["date"] = pd.to_datetime(df.date, format="%m/%d/%Y")
df = df[(df.Quantity > 0) & (df.Quantity < 50) & (df.price > 0) & (df.article != ".")].copy()
df["rev"] = df.Quantity * df.price
total_rev = df.rev.sum()

pool = list(df.groupby("article").rev.sum().sort_values(ascending=False).index[:POOL])
pool_set, idx = set(pool), {a: i for i, a in enumerate(pool)}
tk = df.groupby("ticket_number").agg(items=("article", frozenset), rev=("rev", "sum"))
n_tickets = len(tk)
tk = tk[tk["items"].map(lambda s: s <= pool_set)]
baskets = tk.groupby("items").agg(rev=("rev", "sum"), n=("rev", "size"))
nP, nB = len(pool), len(baskets)

r, c, v = [], [], []
row = 0
for j, b in enumerate(baskets.index):
    for a in b:
        r += [row, row]; c += [nP + j, idx[a]]; v += [1, -1]; row += 1
A_link = coo_matrix((v, (r, c)), shape=(row, nP + nB)).tocsr()
obj1 = np.r_[np.zeros(nP), -baskets.rev.values]
integ = np.r_[np.ones(nP), np.zeros(nB)]

def served(S):
    S = set(S)
    m = np.array([b <= S for b in baskets.index])
    return baskets.rev[m].sum() / total_rev * 100, baskets.n[m].sum() / n_tickets * 100

def assortment(K):
    cons = [LinearConstraint(A_link, -np.inf, 0),
            LinearConstraint(np.r_[np.ones(nP), np.zeros(nB)][None, :], -np.inf, K)]
    res = milp(obj1, constraints=cons, integrality=integ, bounds=Bounds(0, 1), options={"time_limit": 180})
    assert res.status == 0, f"MILP not solved to optimality for K={K}: {res.message}"
    return [a for a, xv in zip(pool, res.x[:nP]) if xv > 0.5]

rows, sets = [], {}
for K in KS:
    opt, top = assortment(K), pool[:K]
    sets[K] = opt
    (r_o, t_o), (r_t, t_t) = served(opt), served(top)
    rows.append({"K": K, "top_K_rev_%": r_t, "opt_rev_%": r_o, "uplift_pts": r_o - r_t,
                 "top_K_tickets_%": t_t, "opt_tickets_%": t_o,
                 "added": ", ".join(sorted(set(opt) - set(top))), "dropped": ", ".join(sorted(set(top) - set(opt)))})
m1 = pd.DataFrame(rows)
print("MODEL 1: ASSORTMENT (revenue share of tickets fully served)")
print(m1.drop(columns=["added", "dropped"]).round(2).to_string(index=False))
print(m1[["K", "added", "dropped"]].to_string(index=False))

S = sets[K_PROD]
sub = df[df.article.isin(S)]
D = (sub.groupby(["date", "article"]).Quantity.sum().unstack(fill_value=0)
        .reindex(index=sorted(df.date.unique()), columns=S, fill_value=0))
P = (sub.groupby("article").rev.sum() / sub.groupby("article").Quantity.sum()).reindex(S)
mu, T, nS = D.mean(), len(D), len(S)
Dv, Pv = D.values.astype(float), P.values
dd, jj = np.nonzero(Dv)
nC = len(dd)
A_prod = coo_matrix((np.r_[np.ones(nC), -np.ones(nC)],
                     (np.r_[np.arange(nC), np.arange(nC)], np.r_[nS + np.arange(nC), jj])),
                    shape=(nC, nS + nC)).tocsr()
bounds2 = np.column_stack([np.zeros(nS + nC), np.r_[np.full(nS, np.inf), Dv[dd, jj]]])
obj2 = np.r_[np.zeros(nS), -Pv[jj] / T]

def exp_rev(q):
    return (np.minimum(Dv, np.asarray(q)[None, :]) * Pv).sum() / T

def production(cap):
    from scipy.sparse import vstack, csr_matrix
    A = vstack([A_prod, csr_matrix(np.r_[np.ones(nS), np.zeros(nC)][None, :])])
    res = linprog(obj2, A_ub=A, b_ub=np.r_[np.zeros(nC), cap], bounds=bounds2, method="highs")
    assert res.status == 0, res.message
    return res.x[:nS]

rows, alloc = [], {}
for cp in CAPS:
    cap = cp * mu.sum()
    q_opt = production(cap)
    q_avg = (mu / mu.sum() * cap).values
    w = (mu * P)
    q_rev = (w / w.sum() * cap).values
    r_o, r_a, r_r = exp_rev(q_opt), exp_rev(q_avg), exp_rev(q_rev)
    rows.append({"capacity_%": int(cp * 100), "units_per_day": cap, "opt_rev_per_day": r_o,
                 "prop_demand_rev": r_a, "prop_revenue_rev": r_r,
                 "uplift_vs_demand_%": (r_o / r_a - 1) * 100,
                 "unmet_units_%": np.maximum(Dv - q_opt[None, :], 0).sum() / Dv.sum() * 100,
                 "demand_ceiling_rev": (Dv * Pv).sum() / T})
    alloc[cp] = q_opt
m2 = pd.DataFrame(rows)
print(f"\nMODEL 2: PRODUCTION ALLOCATION (K = {K_PROD} products, expected revenue per trading day)")
print(m2.round(2).to_string(index=False))
A = pd.DataFrame({f"{int(cp * 100)}%": alloc[cp] for cp in CAPS}, index=S).assign(mean_demand=mu, price=P)
print(A.sort_values("100%", ascending=False).head(10).round(1).to_string())
