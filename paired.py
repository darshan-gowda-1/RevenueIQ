"""Paired policy contrasts on the same eligible population."""

from pipeline import OUT
from planner import allocate
import numpy as np
import pandas as pd


def compare():
    d = pd.read_csv(OUT / "scores.csv.gz")
    rows = []
    for share in [0.2, 0.5, 1.0]:
        k = int(len(d) * share)
        proposed = allocate(d, budget=10000, cap=k).action.values
        alt = np.full(len(d), "Control", dtype="<U7")
        alt[np.argsort(-d.propensity.values)[:k]] = "Men"
        weight = 3 * d.spend.values
        revenue = weight * (
            (d.arm.values == proposed).astype(int) - (d.arm.values == alt).astype(int)
        )
        savings = 0.05 * (
            (alt != "Control").astype(int) - (proposed != "Control").astype(int)
        )
        profit = 0.4 * revenue + savings
        half = 1.96 * profit.std(ddof=1) / np.sqrt(len(d))
        rows.append(
            dict(
                cap=share,
                comparator="All Men" if share == 1 else "Purchase score",
                sales_difference=revenue.mean(),
                profit_difference=profit.mean(),
                lower=profit.mean() - half,
                upper=profit.mean() + half,
            )
        )
    pd.DataFrame(rows).to_csv(OUT / "paired.csv", index=False)


if __name__ == "__main__":
    compare()
