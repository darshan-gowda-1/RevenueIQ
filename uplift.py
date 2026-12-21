"""Pairwise conversion uplift and policy value for a three-arm randomized trial."""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.tree import DecisionTreeRegressor
from sklearn.linear_model import LogisticRegression
from pipeline import OUT, SEED


def honest_forest(x, t, y, q, honest=True, trees=160):
    """Transformed-outcome partitions and within-leaf treatment contrasts.
    In honest mode, labels used for splitting never estimate the same tree's means.
    """
    rng = np.random.default_rng(SEED)
    z = 2 * (2 * t - 1) * y
    out = np.zeros(len(q))
    for i in range(trees):
        a, b = np.array_split(rng.permutation(len(x)), 2)
        if not honest:
            b = a
        model = DecisionTreeRegressor(
            max_depth=4, min_samples_leaf=700, max_features=0.7, random_state=SEED + i
        ).fit(x[a], z[a])
        leaves = model.apply(x[b])

        def mean(k):
            ids = leaves[t[b] == k]
            return np.bincount(
                ids, weights=y[b][t[b] == k], minlength=model.tree_.node_count
            ) / np.maximum(np.bincount(ids, minlength=model.tree_.node_count), 1)

        out += (mean(1) - mean(0))[model.apply(q)]
    return out / trees


def learners(x, t, y, q):
    def lr(u, v):
        return LogisticRegression(max_iter=1000, C=0.25).fit(u, v)

    s = lr(np.c_[x, t, x * t[:, None]], y)

    def sf(k):
        return s.predict_proba(np.c_[q, np.full(len(q), k), q * k])[:, 1]

    ma, mb = [lr(x[t == i], y[t == i]) for i in (0, 1)]

    def m(mod, x):
        return mod.predict_proba(x)[:, 1]

    def rf(idx, target):
        return (
            RandomForestRegressor(
                n_estimators=90,
                min_samples_leaf=500,
                max_features=0.7,
                n_jobs=3,
                random_state=SEED,
            )
            .fit(x[idx], target)
            .predict(q)
        )

    d1 = y[t == 1] - m(ma, x[t == 1])
    d0 = m(mb, x[t == 0]) - y[t == 0]
    return {
        "S": sf(1) - sf(0),
        "T": m(mb, q) - m(ma, q),
        "X": 0.5 * (rf(t == 1, d1) + rf(t == 0, d0)),
        "Honest forest": honest_forest(x, t, y, q),
        "Uplift forest": honest_forest(x, t, y, q, False),
    }


def gain(t, y, score):
    # Ties broken by shuffled input order. Pairwise assignment probability = 1/2.
    idx = np.argsort(-score, kind="stable")
    curve = np.r_[0, np.cumsum(2 * (2 * t[idx] - 1) * y[idx]) / len(t)]
    grid = np.linspace(0, 1, len(curve))
    area = np.trapezoid(curve, grid)
    return (
        area,
        area - curve[-1] / 2,
        np.interp(0.2, grid, curve) / 0.2,
        np.interp(np.linspace(0, 1, 101), grid, curve),
    )


def policy_value(actual, spend, choice):
    """Horvitz-Thompson estimate relative to no contact, with approximate 95% CI."""
    v = (
        3
        * spend
        * ((actual == choice).astype(float) - (actual == "Control").astype(float))
    )
    return v.mean(), 1.96 * v.std(ddof=1) / np.sqrt(len(v))


def evaluate(d, X, scores):
    test = d[d.split == "test"].sample(frac=1, random_state=SEED).copy()
    test["propensity"] = scores[test.index]
    q = X.loc[test.index].values
    rows = []
    curves = []
    for arm in ["Men", "Women"]:
        fit = d[(d.split != "test") & d.arm.isin([arm, "Control"])]
        x = X.loc[fit.index].values
        t = (fit.arm == arm).values.astype(int)
        estimators = learners(x, t, fit.conversion.values, q)
        test["lift_" + arm] = estimators["Honest forest"]
        test["value_" + arm] = honest_forest(x, t, fit.spend.values, q)
        use = test.arm.isin([arm, "Control"]).values
        for name, pred in {
            **estimators,
            "Purchase score": test.propensity.values,
        }.items():
            area, qini, top, curve = gain(
                (test.arm[use] == arm).values.astype(int),
                test.conversion[use].values,
                pred[use],
            )
            rows.append(
                dict(arm=arm, model=name, auuc=area, qini_area=qini, uplift20=top)
            )
            curves.extend(
                dict(arm=arm, model=name, percent=i, gain=g)
                for i, g in enumerate(curve)
            )
    pd.DataFrame(rows).to_csv(OUT / "uplift.csv", index=False)
    pd.DataFrame(curves).to_csv(OUT / "gains.csv", index=False)
    test.to_csv(OUT / "scores.csv.gz", index=False)
    from planner import allocate

    rows = []
    n = len(test)
    rng = np.random.default_rng(SEED)
    for label in [
        "No contact",
        "All Men",
        "All Women",
        "Random",
        "Purchase score",
        "Personalized",
    ]:
        for share in [1.0] if label.startswith(("All", "No")) else [0.2, 0.5, 1.0]:
            k = int(n * share)
            action = np.full(n, "Control", dtype="<U7")
            if label == "Personalized":
                action = allocate(test, cap=k, budget=10000).action.values
            elif label != "No contact":
                rank = (
                    np.argsort(-test.propensity.values)
                    if label == "Purchase score"
                    else rng.permutation(n)
                )
                action[rank[:k]] = "Women" if label == "All Women" else "Men"
            v, ci = policy_value(test.arm.values, test.spend.values, action)
            cost = 0.05 * np.mean(action != "Control")
            rows.append(
                dict(
                    policy=label,
                    cap=share,
                    contacts=int(sum(action != "Control")),
                    sales_per_eligible=v,
                    low=v - ci,
                    high=v + ci,
                    profit_per_eligible=v * 0.4 - cost,
                    profit_low=(v - ci) * 0.4 - cost,
                    profit_high=(v + ci) * 0.4 - cost,
                )
            )
    pd.DataFrame(rows).to_csv(OUT / "policies.csv", index=False)
