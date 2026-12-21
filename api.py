"""Local, read-only API with a stateless marketing scenario endpoint."""

from functools import lru_cache
from typing import Literal
from pathlib import Path
import json
import pandas as pd
from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, ConfigDict
from planner import allocate, summary

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
app = FastAPI(title="RevenueIQ", version="1.0.0")


@lru_cache
def pool():
    return pd.read_csv(OUT / "scores.csv.gz")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(ROOT / "RevenueIQ.html")


@app.get("/health")
def health():
    return {
        "rows": len(pool()),
        "source": json.loads((OUT / "quality.json").read_text())["sha256"],
    }


@app.get("/results/{name}")
def report(
    name: Literal[
        "arm",
        "cohorts",
        "effects",
        "models",
        "uplift",
        "policies",
        "paired",
        "power",
        "shap",
    ],
):
    return pd.read_csv(OUT / f"{name}.csv").to_dict("records")


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    budget: float = Field(300, ge=0, le=1e6, multiple_of=0.01)
    cost: float = Field(0.05, ge=0, le=100, multiple_of=0.01)
    margin: float = Field(0.4, ge=0, le=1)
    cap: int = Field(6000, ge=0, le=16000)
    campaign: Literal["Auto", "Men", "Women"] = "Auto"
    cohort: Literal[
        "All", "Recent / high", "Recent / light", "Lapsed / high", "Lapsed / light"
    ] = "All"
    minimum: float = Field(
        -1,
        ge=-1,
        le=1,
        description="Minimum estimated conversion lift in proportion units",
    )


@app.post("/plan")
def plan(p: Plan, csv: bool = False):
    a = allocate(pool(), **p.model_dump())
    contacts = a[a.action != "Control"].sort_values(
        "profit", ascending=False, kind="stable"
    )
    if csv:
        return Response(
            contacts.to_csv(index=False),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="contacts.csv"'},
        )
    return {**summary(a, p.cost), "preview": contacts.head(10).to_dict("records")}


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    history: float = Field(150, ge=0, le=1e7)
    recency: int = Field(5, ge=1, le=12)
    mens: Literal[0, 1] = 1
    womens: Literal[0, 1] = 0
    newbie: Literal[0, 1] = 0
    area: Literal["Suburban", "Urban", "Rural"] = "Urban"
    channel: Literal["Phone", "Web", "Multichannel"] = "Web"


@lru_cache
def booster():
    import xgboost as xgb

    model = xgb.Booster()
    model.load_model(OUT / "xgboost.json")
    return model, json.loads((OUT / "calibration.json").read_text())


@app.post("/predict")
def predict(row: Profile):
    """Calibrated XGBoost benchmark, averaged over randomized assignment."""
    import numpy as np
    import xgboost as xgb

    model, cal = booster()
    f = pd.DataFrame([row.model_dump()])
    f.history = np.log1p(f.history)
    data = pd.get_dummies(f, dtype=float).reindex(columns=cal["features"], fill_value=0)
    raw = float(model.predict(xgb.DMatrix(data), output_margin=True)[0])
    return {
        "model": "XGBoost",
        "purchase_probability": float(
            1 / (1 + np.exp(-(raw * cal["slope"] + cal["intercept"])))
        ),
    }
