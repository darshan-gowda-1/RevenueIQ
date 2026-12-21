"""Budget-constrained allocation, common unit cost per contact."""

from decimal import Decimal
import numpy as np


def allocate(
    df,
    budget=300,
    cost=0.05,
    margin=0.4,
    cap=6000,
    campaign="Auto",
    cohort="All",
    minimum=-1.0,
):
    if (
        not all(np.isfinite([budget, cost, margin, cap, minimum]))
        or min(budget, cost, margin, cap) < 0
        or margin > 1
    ):
        raise ValueError("Invalid planning inputs")
    if campaign not in ("Auto", "Men", "Women"):
        raise ValueError("Unknown arm")
    if cohort != "All" and cohort not in set(df.cohort):
        raise ValueError("Unknown cohort")
    limit = min(cap, int(Decimal(str(budget)) // Decimal(str(cost)))) if cost else cap
    a = df[["customer_id", "cohort"]].copy()
    a["action"] = "Control"
    a["incremental_sales"] = 0.0
    a["incremental_buyers"] = 0.0
    eligible = (cohort == "All") | (df.cohort == cohort)
    for arm in ["Men", "Women"]:
        if campaign not in ("Auto", arm):
            continue
        v = df["value_" + arm]
        mask = (
            eligible
            & (df["lift_" + arm] >= minimum)
            & (v * margin > cost)
            & (v > a.incremental_sales)
        )
        a.loc[mask, "action"] = arm
        a.loc[mask, "incremental_sales"] = v[mask]
        a.loc[mask, "incremental_buyers"] = df.loc[mask, "lift_" + arm]
    keep = a.incremental_sales.nlargest(int(limit), keep="first").index
    a.loc[
        ~a.index.isin(keep), ["action", "incremental_sales", "incremental_buyers"]
    ] = ["Control", 0.0, 0.0]
    a["profit"] = a.incremental_sales * margin - cost * (a.action != "Control")
    return a


def summary(a, cost):
    selected = a[a.action != "Control"]
    spend = len(selected) * cost
    profit = float(a.profit.sum())
    return dict(
        contacts=len(selected),
        allocation=selected.action.value_counts().to_dict(),
        cost=spend,
        estimated_sales=float(a.incremental_sales.sum()),
        estimated_buyers=float(a.incremental_buyers.sum()),
        estimated_profit=profit,
        roi=profit / spend if spend else None,
    )
