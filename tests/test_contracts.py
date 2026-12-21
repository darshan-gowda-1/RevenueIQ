import pandas as pd
import numpy as np
from api import pool
from planner import allocate
from pipeline import OUT, ROOT
import pytest


def test_paired_difference():
    d = pool()
    a = allocate(d, budget=10000, cap=len(d))
    change = (
        3 * d.spend * ((d.arm == a.action).astype(int) - (d.arm == "Men").astype(int))
    )
    profit = 0.4 * change + 0.05 * (a.action == "Control")
    ref = pd.read_csv(OUT / "paired.csv").iloc[-1]
    assert profit.mean() == pytest.approx(ref.profit_difference)
    assert ref.upper == pytest.approx(
        profit.mean() + 1.96 * profit.std() / np.sqrt(len(profit))
    )


def test_html_is_self_contained():
    text = (ROOT / "RevenueIQ.html").read_text(encoding="utf8")
    assert "/*DATA*/" not in text and "<script src=" not in text
    assert "Historical policy check" in text
