"""Produce the audited customer grain, full-sample estimates and training splits."""

import hashlib, logging, os, urllib.request
from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)
RAW = ROOT / "data/hillstrom.csv.gz"
URL = "https://github.com/maks-sh/scikit-uplift-data/releases/download/hillstrom-v1/hillstorm_no_indices.csv.gz"
DIGEST = "bab6578f60db5d792f1c2372c502f029152a5249cf5ea84390f3b7f885d7234f"
ARMS = ["Control", "Men", "Women"]
SEED = 217
FEATURES = ["recency", "history", "mens", "womens", "newbie", "channel", "area"]


def validate(d):
    checks = {
        "records": len(d) == 64000,
        "unique keys": d.customer_id.is_unique,
        "nulls": not d.isna().any().any(),
        "arms": set(d.arm) == set(ARMS),
        "recency": d.recency.between(1, 12).all(),
        "binary": d[["mens", "womens", "newbie", "visit", "conversion"]]
        .isin([0, 1])
        .all()
        .all(),
        "money": (d[["history", "spend"]] >= 0).all().all(),
        "purchase flags": ((d.spend > 0) == d.conversion).all(),
        "funnel": (d.visit >= d.conversion).all(),
    }
    if not all(checks.values()):
        raise ValueError([k for k, v in checks.items() if not v])
    return checks


def ingest():
    RAW.parent.mkdir(exist_ok=True)
    b = (
        RAW.read_bytes()
        if RAW.exists()
        else urllib.request.urlopen(URL, timeout=90).read()
    )
    if hashlib.sha256(b).hexdigest() != DIGEST:
        raise ValueError("Unexpected dataset revision")
    if not RAW.exists():
        RAW.write_bytes(b)
    d = pd.read_csv(RAW).rename(columns={"zip_code": "area", "segment": "arm"})
    repeated = d.duplicated().sum()
    d.insert(0, "customer_id", np.arange(1, len(d) + 1))
    d.area = d.area.replace({"Surburban": "Suburban"})
    d.arm = d.arm.map(
        {"No E-Mail": "Control", "Mens E-Mail": "Men", "Womens E-Mail": "Women"}
    )
    checks = validate(d)
    pd.Series(
        {
            **checks,
            "rows": len(d),
            "repeated_profiles_retained": int(repeated),
            "sha256": DIGEST,
        }
    ).to_json(OUT / "quality.json", indent=2)
    train, test = train_test_split(
        d.index, test_size=0.25, stratify=d.arm, random_state=SEED
    )
    fit, val = train_test_split(
        train, test_size=0.2, stratify=d.arm[train], random_state=SEED
    )
    for name, idx in [("train", fit), ("validation", val), ("test", test)]:
        d.loc[idx, "split"] = name
    return d


def rollup(d, keys):
    t = (
        d.groupby(keys, observed=True)
        .agg(
            customers=("customer_id", "size"),
            visits=("visit", "sum"),
            buyers=("conversion", "sum"),
            sales=("spend", "sum"),
            rpc=("spend", "mean"),
            rate=("conversion", "mean"),
            prior=("history", "mean"),
            months=("recency", "mean"),
        )
        .reset_index()
    )
    t["visit_rate"] = t.visits / t.customers
    t["per_buyer"] = t.sales / t.buyers.replace(0, np.nan)
    return t


def bootstrap(a, b, rng, n=3000):
    # Resample whole customers in each arm, including zero spenders.
    def draw(x):
        values, counts = np.unique(x, return_counts=True)
        return rng.multinomial(len(x), counts / len(x), size=n) @ values / len(x)

    return np.quantile(draw(a) - draw(b), [0.025, 0.975])


def experiment(d):
    rng = np.random.default_rng(SEED)
    rows = []
    for t, c in [("Men", "Control"), ("Women", "Control"), ("Men", "Women")]:
        a, b = [d[d.arm == k] for k in (t, c)]
        p, q = a.conversion.mean(), b.conversion.mean()
        m, n = len(a), len(b)
        pooled = (a.conversion.sum() + b.conversion.sum()) / (m + n)
        z = (p - q) / np.sqrt(pooled * (1 - pooled) * (1 / m + 1 / n))
        lo, hi = bootstrap(a.spend, b.spend, rng)
        l, h = bootstrap(a.conversion, b.conversion, rng)
        rows.append(
            dict(
                arm=t,
                reference=c,
                delta=p - q,
                relative=p / q - 1,
                low=l,
                high=h,
                z=z,
                p=2 * stats.norm.sf(abs(z)),
                rpc=a.spend.mean() - b.spend.mean(),
                rpc_low=lo,
                rpc_high=hi,
            )
        )
    r = pd.DataFrame(rows).sort_values("p")
    r["holm"] = (r.p * np.arange(len(r), 0, -1)).cummax().clip(upper=1)
    r.sort_index().to_csv(OUT / "effects.csv", index=False)
    # Balanced two-arm normal approximation with control baseline. Planning only.
    p = d[d.arm == "Control"].conversion.mean()
    sizes = []
    for diff in [0.001, 0.002, 0.003, 0.005]:
        q = p + diff
        u = (p + q) / 2
        size = (
            (
                stats.norm.ppf(1 - 0.05 / 6) * np.sqrt(2 * u * (1 - u))
                + stats.norm.ppf(0.8) * np.sqrt(p * (1 - p) + q * (1 - q))
            )
            / diff
        ) ** 2
        sizes.append(dict(absolute_lift=diff, n_per_arm=int(np.ceil(size)), power=0.8))
    pd.DataFrame(sizes).to_csv(OUT / "power.csv", index=False)
    chi, pval, *_ = stats.chi2_contingency(pd.crosstab(d.arm, d.conversion))
    pd.Series(
        dict(
            chi2=chi,
            p=pval,
            assignment_balance_p=stats.chisquare(d.arm.value_counts()).pvalue,
        )
    ).to_json(OUT / "omnibus.json", indent=2, double_precision=15)
    for key in ["arm", "channel", "recency", "area", "history_segment", "newbie"]:
        rollup(d, ["arm", key] if key != "arm" else ["arm"]).to_csv(
            OUT / f"{key}.csv", index=False
        )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    os.chdir(ROOT)
    d = ingest()
    logging.info("Verified %d customer rows", len(d))
    experiment(d)
    from training import segment, predict

    X = pd.get_dummies(d[FEATURES], dtype=float)
    X.history = np.log1p(X.history)
    segment(d, X)
    d.to_csv(OUT / "customers.csv.gz", index=False)
    logging.info("Customer segmentation complete")
    scores = predict(d, X)
    logging.info("Calibrated purchase models evaluated")
    from uplift import evaluate

    evaluate(d, X, scores)
    logging.info("Policy evaluation complete")
