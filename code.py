import numpy as np
import pandas as pd
from scipy.optimize import milp, linprog, LinearConstraint, Bounds
from scipy.sparse import coo_matrix

PATH = "Bakery_sales_raw_1.csv"
POOL, KS, K_PROD, CAPS, SPLIT = 60, [10, 15, 20, 25, 30, 40], 30, [0.7, 1.0, 1.3], "2022-04-01"

df = pd.read_csv(PATH, index_col=0)
df["price"] = df.unit_price.str.replace(r"[^0-9,]", "", regex=True).str.replace(",", ".").astype(float)
df["date"] = pd.to_datetime(df.date, format="%m/%d/%Y")
df = df[(df.Quantity > 0) & (df.Quantity < 50) & (df.price > 0) & (df.article != ".")].copy()
df["rev"] = df.Quantity * df.price
train, test = df[df.date < SPLIT], df[df.date >= SPLIT]
print(f"Train: {train.date.min().date()} to {train.date.max().date()} ({train.date.nunique()} trading days)")
print(f"Test:  {test.date.min().date()} to {test.date.max().date()} ({test.date.nunique()} trading days)")

def basket_table(d):
    tk = d.groupby("ticket_number").agg(items=("article", frozenset), rev=("rev", "sum"))
    return tk.groupby("items").agg(rev=("rev", "sum"), n=("rev", "size"))

def served(S, bt):
    S = set(S)
    m = np.array([b <= S for b in bt.index])
    return bt.rev[m].sum() / bt.rev.sum() * 100, bt.n[m].sum() / bt.n.sum() * 100

pool = list(train.groupby("article").rev.sum().sort_values(ascending=False).index[:POOL])
pool_set, idx = set(pool), {a: i for i, a in enumerate(pool)}
bt_train, bt_test = basket_table(train), basket_table(test)
bt_fit = bt_train[[b <= pool_set for b in bt_train.index]]
nP, nB = len(pool), len(bt_fit)

r, c, v = [], [], []
row = 0
for j, b in enumerate(bt_fit.index):
    for a in b:
        r += [row, row]; c += [nP + j, idx[a]]; v += [1, -1]; row += 1
A_link = coo_matrix((v, (r, c)), shape=(row, nP + nB)).tocsr()
obj1 = np.r_[np.zeros(nP), -bt_fit.rev.values]
integ = np.r_[np.ones(nP), np.zeros(nB)]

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
    (tr_o, _), (tr_t, _) = served(opt, bt_train), served(top, bt_train)
    (te_o, tk_o), (te_t, tk_t) = served(opt, bt_test), served(top, bt_test)
    rows.append({"K": K, "train_top_%": tr_t, "train_opt_%": tr_o, "test_top_%": te_t, "test_opt_%": te_o,
                 "test_uplift_pts": te_o - te_t, "test_tickets_top_%": tk_t, "test_tickets_opt_%": tk_o,
                 "added": ", ".join(sorted(set(opt) - set(top))), "dropped": ", ".join(sorted(set(top) - set(opt)))})
m1 = pd.DataFrame(rows)
print("\nMODEL 1: ASSORTMENT (revenue share of tickets fully served)")
print(m1.drop(columns=["added", "dropped"]).round(2).to_string(index=False))
print(m1[["K", "added", "dropped"]].to_string(index=False))

S = sets[K_PROD]

def demand(d):
    x = d[d.article.isin(S)].groupby(["date", "article"]).Quantity.sum().unstack(fill_value=0)
    return x.reindex(index=sorted(d.date.unique()), columns=S, fill_value=0)

def prices(d):
    x = d[d.article.isin(S)]
    return (x.groupby("article").rev.sum() / x.groupby("article").Quantity.sum()).reindex(S)

Dtr, Dte = demand(train), demand(test)
Ptr = prices(train)
Pte = prices(test).fillna(Ptr)
mu = Dtr.mean()
Dv, Pv = Dtr.values.astype(float), Ptr.values
Dt, Pt = Dte.values.astype(float), Pte.values

def exp_rev(q, D, P):
    return (np.minimum(D, np.asarray(q)[None, :]) * P).sum() / len(D)

def production(Dm, Pm, cap):
    n_days, n = Dm.shape
    dd, jj = np.nonzero(Dm)
    nC = len(dd)
    A = coo_matrix((np.r_[np.ones(nC), -np.ones(nC), np.ones(n)],
                    (np.r_[np.arange(nC), np.arange(nC), np.full(n, nC)], np.r_[n + np.arange(nC), jj, np.arange(n)])),
                   shape=(nC + 1, n + nC)).tocsr()
    bounds = np.column_stack([np.zeros(n + nC), np.r_[np.full(n, np.inf), Dm[dd, jj]]])
    res = linprog(np.r_[np.zeros(n), -Pm[jj] / n_days], A_ub=A, b_ub=np.r_[np.zeros(nC), cap], bounds=bounds, method="highs")
    assert res.status == 0, res.message
    return res.x[:n]

rows, alloc = [], {}
for cp in CAPS:
    cap = cp * mu.sum()
    q_opt = production(Dv, Pv, cap)
    q_avg = (mu / mu.sum() * cap).values
    w = mu * Ptr
    q_rev = (w / w.sum() * cap).values
    te_o, te_a, te_r = (exp_rev(q, Dt, Pt) for q in (q_opt, q_avg, q_rev))
    rows.append({"capacity_%": int(cp * 100), "units_per_day": cap,
                 "train_opt_rev": exp_rev(q_opt, Dv, Pv), "test_opt_rev": te_o,
                 "test_prop_demand_rev": te_a, "test_prop_revenue_rev": te_r,
                 "test_uplift_vs_demand_%": (te_o / te_a - 1) * 100,
                 "test_unmet_units_%": np.maximum(Dt - q_opt[None, :], 0).sum() / Dt.sum() * 100,
                 "test_demand_ceiling_rev": (Dt * Pt).sum() / len(Dt)})
    alloc[cp] = q_opt
m2 = pd.DataFrame(rows)
print(f"\nMODEL 2: PRODUCTION ALLOCATION (K = {K_PROD} products, expected revenue per trading day)")
print(m2.round(2).to_string(index=False))
A = pd.DataFrame({f"{int(cp * 100)}%": alloc[cp] for cp in CAPS}, index=S).assign(mean_demand=mu, price=Ptr)
print(A.sort_values("100%", ascending=False).head(10).round(1).to_string())

SEASON = {12: "low", 1: "low", 2: "low", 10: "low", 11: "low", 3: "shoulder", 4: "shoulder", 5: "shoulder",
          6: "shoulder", 9: "shoulder", 7: "peak", 8: "peak"}

def segment(dates):
    d = pd.DatetimeIndex(dates)
    return pd.Series([f"{SEASON[m]}|{'weekend' if w >= 5 else 'weekday'}" for m, w in zip(d.month, d.dayofweek)], index=d)

seg_tr, seg_te = segment(Dtr.index), segment(Dte.index)
print("\nTraining days per segment:", seg_tr.value_counts().sort_index().to_dict())

tot_tr, tot_te = Dtr.sum(axis=1), Dte.sum(axis=1)
f_seg = seg_te.map(tot_tr.groupby(seg_tr.values).mean()).values
mae = pd.Series({"overall mean forecast": (tot_te - tot_tr.mean()).abs().mean(),
                 "season x day-type forecast": (tot_te - f_seg).abs().mean()})
print("\nDEMAND FORECAST (total daily units of the 30 products, test period)")
print(pd.DataFrame({"MAE_units": mae, "MAE_%_of_mean": mae / tot_te.mean() * 100}).round(1).to_string())

rows = []
for cp in CAPS:
    cap = cp * mu.sum()
    q_single = alloc[cp]
    q_seg, q_segp = {}, {}
    for s_ in sorted(set(seg_tr)):
        m = (seg_tr == s_).values
        q_seg[s_] = production(Dv[m], Pv, cap)
        mu_s = pd.Series(Dv[m].mean(axis=0), index=S)
        q_segp[s_] = (mu_s / mu_s.sum() * cap).values
    def test_plan(plans):
        qs = np.array([plans.get(g, q_single) for g in seg_te])
        return (np.minimum(Dt, qs) * Pt).sum() / len(Dt), np.maximum(Dt - qs, 0).sum() / Dt.sum() * 100
    r_single, u_single = exp_rev(q_single, Dt, Pt), np.maximum(Dt - q_single[None, :], 0).sum() / Dt.sum() * 100
    r_segp, _ = test_plan(q_segp)
    r_seg, u_seg = test_plan(q_seg)
    rows.append({"capacity_%": int(cp * 100), "single_plan_rev": r_single, "seasonal_prop_demand_rev": r_segp,
                 "seasonal_opt_rev": r_seg, "uplift_vs_single_%": (r_seg / r_single - 1) * 100,
                 "unmet_single_%": u_single, "unmet_seasonal_%": u_seg})
m3 = pd.DataFrame(rows)
print("\nMODEL 2 EXTENSION: SEASONAL PRODUCTION PLAN (test period, expected revenue per trading day)")
print(m3.round(2).to_string(index=False))
