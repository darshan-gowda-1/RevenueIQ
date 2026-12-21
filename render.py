"""Compile the portable dashboard. No client-side downloads or tracking."""

import json
import pandas as pd
from pipeline import OUT, ROOT, rollup


def compile_dashboard():
    df = pd.read_csv(OUT / "customers.csv.gz")
    inputs = rollup(df, ["channel", "cohort", "arm", "recency", "area"])
    payload = {
        name: pd.read_csv(OUT / f"{name}.csv").to_dict("records")
        for name in ["uplift", "effects", "models", "policies", "shap", "power", "arm"]
    }
    payload["cube"] = (
        inputs[
            [
                "channel",
                "cohort",
                "arm",
                "recency",
                "area",
                "customers",
                "visits",
                "buyers",
                "sales",
                "prior",
            ]
        ]
        .round(6)
        .values.tolist()
    )
    scores = pd.read_csv(OUT / "scores.csv.gz")
    payload["pool"] = scores[
        [
            "customer_id",
            "cohort",
            "value_Men",
            "value_Women",
            "lift_Men",
            "lift_Women",
            "arm",
            "spend",
        ]
    ].values.tolist()
    template = (ROOT / "app/dashboard.html").read_text(encoding="utf8")
    (ROOT / "RevenueIQ.html").write_text(
        template.replace(
            "/*DATA*/", json.dumps(payload, separators=(",", ":"), allow_nan=False)
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    compile_dashboard()
