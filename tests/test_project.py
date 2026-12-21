import json, re, base64, zlib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from api import app, pool
from pipeline import OUT, ROOT, FEATURES, ingest, validate
from planner import allocate, summary
from uplift import gain, policy_value

client = TestClient(app)


@pytest.fixture(scope="module")
def data():
    return pd.read_csv(OUT / "customers.csv.gz")


def test_source(data):
    original = ingest()
    assert original.customer_id.is_unique and len(original) == 64000
    assert np.array_equal(original.spend, data.spend)
    assert data.conversion.sum() == 578 and data.visit.sum() == 9394
    assert round(data.spend.sum(), 2) == 67258.13


def test_validation_rejects_bad_record(data):
    with pytest.raises(ValueError):
        validate(data.assign(visit=0))


def test_no_leakage(data):
    assert not set(FEATURES) & {
        "arm",
        "visit",
        "spend",
        "conversion",
        "customer_id",
        "split",
    }
    test = data[data.split == "test"]
    assert set(pool().customer_id) == set(test.customer_id)
    assert len(test) == 16000 and len(data[data.split == "train"]) == 38400


def test_experiment(data):
    e = pd.read_csv(OUT / "effects.csv")
    assert (e.holm >= e.p).all() and (e.holm < 0.05).all()
    for r in e.itertuples():
        m = data.groupby("arm").spend.mean()
        assert r.rpc == pytest.approx(m[r.arm] - m[r.reference])
        assert r.low < r.delta < r.high and r.rpc_low < r.rpc < r.rpc_high


def test_segment_totals(data):
    t = pd.read_csv(OUT / "cohorts.csv")
    assert t.customers.sum() == len(data) and t.sales.sum() == pytest.approx(
        data.spend.sum()
    )
    assert len(t) == 12


def test_holdout_models():
    m = pd.read_csv(OUT / "models.csv")
    assert len(m) == 6 and m.validation_ap.is_monotonic_decreasing
    assert (m.tp + m.fn == 154).all() and (m.tn + m.fp == 15846).all()
    assert len(pd.read_csv(OUT / "uplift.csv")) == 12


@pytest.mark.parametrize(
    "budget,cost,cap",
    [
        (0, 0.05, 100),
        (1, 0.1, 8),
        (0.3, 0.1, 10),
        (0, 0, 100),
        (1, 5, 100),
        (35, 0.02, 0),
    ],
)
def test_limits(budget, cost, cap):
    a = allocate(pool(), budget, cost, 0.4, cap)
    s = summary(a, cost)
    assert s["contacts"] <= cap and s["cost"] <= budget + 1e-8 and a.profit.min() >= 0
    assert a.customer_id.is_unique
    if budget == 0.3:
        assert s["contacts"] == 3
    if not s["cost"]:
        assert s["roi"] is None


def test_cohort_action():
    a = allocate(pool(), campaign="Women", cohort="Recent / high")
    assert not any(a.action == "Men")
    assert set(a[a.action != "Control"].cohort) == {"Recent / high"}


def test_policy_independent_of_outcomes():
    a = allocate(pool())
    b = allocate(pool().assign(arm="Women", visit=0, conversion=1, spend=999))
    pd.testing.assert_frame_equal(a, b)


def test_ipw():
    a = np.array(["Control", "Men", "Women"])
    y = np.array([1.0, 3.0, 4.0])
    assert policy_value(a, y, np.array(["Men"] * 3))[0] == pytest.approx(2)
    assert policy_value(a, y, np.array(["Control"] * 3)) == (0.0, 0.0)
    assert gain(np.array([1, 0]), np.array([1, 1]), np.array([0.6, 0.2]))[1] > 0


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/health",
        "/results/arm",
        "/results/effects",
        "/results/models",
        "/results/policies",
        "/docs",
    ],
)
def test_endpoints(path):
    assert client.get(path).status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        {"cost": -1},
        {"budget": -1},
        {"campaign": "Other"},
        {"margin": 1.1},
        {"cap": 20000},
        {"spend": 999},
    ],
)
def test_invalid(payload):
    assert client.post("/plan", json=payload).status_code == 422


def test_plan_api():
    assert client.post("/plan", json={"budget": 5}).json()["contacts"] == 100
    assert len(client.post("/plan?csv=true", json={"cap": 5}).text.splitlines()) == 6


def test_scoring():
    p = client.post("/predict", json={}).json()
    assert 0 < p["purchase_probability"] < 1
    assert client.post("/predict", json={"conversion": 1}).status_code == 422


def test_powerbi():
    model = json.loads((ROOT / "powerbi/RevenueIQ.SemanticModel/model.bim").read_text())
    table = model["model"]["tables"][0]
    expr = table["partitions"][0]["source"]["expression"][1]
    raw = base64.b64decode("".join(re.findall(r'"([A-Za-z0-9+/=]+)"', expr)))
    rows = json.loads(zlib.decompress(raw, -15))
    assert sum(r[5] for r in rows) == 64000 and sum(r[6] for r in rows) == 578
    assert sum(r[8] for r in rows) == pytest.approx(67258.13)
    assert len(list((ROOT / "powerbi").rglob("visual.json"))) == 35


def test_sql_snapshots():
    assert len(list((OUT / "sql").glob("*.csv"))) == 35
    assert pd.read_csv(OUT / "sql/01.csv").sales[0] == pytest.approx(67258.13)
