"""Analyst workbench using the same reporting and optimization functions as FastAPI."""

import streamlit as st
import pandas as pd
import plotly.express as px
from api import pool, report, predict, Profile, OUT
from planner import allocate, summary

st.set_page_config(page_title="RevenueIQ", page_icon="📈", layout="wide")
st.sidebar.title("RevenueIQ")
section = st.sidebar.radio(
    "Analysis",
    ["Overview", "Customers", "Campaigns", "Experiment", "Model lab", "Planner"],
)
st.sidebar.caption(
    "Hillstrom • 2008 • 14 days • USD\n\nCampaign labels describe merchandise."
)
st.title(section)
colors = {"Control": "#8b9bb1", "Men": "#008576", "Women": "#6466c7"}


def read(name):
    return pd.DataFrame(report(name))


def metrics(data):
    for col, (name, value) in zip(st.columns(len(data)), data.items()):
        col.metric(name, value)


if section in ["Overview", "Customers", "Campaigns"]:
    df = pd.read_csv(OUT / "customers.csv.gz")
    for field in ["cohort", "channel", "area"]:
        pick = st.sidebar.multiselect(field.title(), sorted(df[field].unique()))
        if pick:
            df = df[df[field].isin(pick)]
    if df.empty:
        st.warning("No matching customers.")
        st.stop()
    metrics(
        {
            "Customers": f"{len(df):,}",
            "Visits": f"{df.visit.sum():,}",
            "Conversion": f"{df.conversion.mean():.2%}",
            "Sales": f"${df.spend.sum():,.2f}",
        }
    )
    group = {"Overview": "recency", "Customers": "cohort", "Campaigns": "channel"}[
        section
    ]
    data = (
        df.groupby([group, "arm"])
        .agg(
            n=("customer_id", "size"),
            rate=("conversion", "mean"),
            rpc=("spend", "mean"),
            sales=("spend", "sum"),
        )
        .reset_index()
    )
    metric = st.selectbox("Outcome", ["rate", "rpc", "sales", "n"])
    fig = px.bar(
        data, x=group, y=metric, color="arm", barmode="group", color_discrete_map=colors
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "rate = purchase probability, rpc = sales per assigned customer, n = customers. Subgroup differences are exploratory."
    )
    st.dataframe(data, hide_index=True)
    st.download_button("Export selection", data.to_csv(index=False), "campaign.csv")
elif section == "Experiment":
    st.caption(
        "Full sample. Conversion differences are proportions. Sales differences are USD per customer."
    )
    e = read("effects")
    e["pair"] = e.arm + " vs " + e.reference
    st.plotly_chart(
        px.scatter(
            e,
            x="rpc",
            y="pair",
            error_x=e.rpc_high - e.rpc,
            error_x_minus=e.rpc - e.rpc_low,
            title="Incremental sales and 95% bootstrap intervals",
        )
    )
    st.dataframe(e, hide_index=True)
    st.subheader("Sample size per arm at 80% power")
    st.dataframe(read("power"), hide_index=True)
elif section == "Model lab":
    st.subheader("Propensity benchmarks")
    st.dataframe(read("models"), hide_index=True)
    st.plotly_chart(
        px.bar(
            read("shap"),
            x="mean_abs_log_odds",
            y="feature",
            orientation="h",
            title="XGBoost SHAP importance",
        )
    )
    with st.expander("Score a customer with the XGBoost benchmark"):
        profile = Profile(
            history=st.number_input("Prior spend", 0.0, 1e7, 150.0),
            recency=st.slider("Recency (months)", 1, 12, 5),
            area=st.selectbox("Area", ["Suburban", "Urban", "Rural"]),
            channel=st.selectbox("Channel", ["Phone", "Web", "Multichannel"]),
            mens=int(st.checkbox("Prior menswear", True)),
            womens=int(st.checkbox("Prior womenswear")),
            newbie=int(st.checkbox("New customer")),
        )
        st.metric(
            "Purchase probability", f"{predict(profile)['purchase_probability']:.2%}"
        )
    arm = st.radio("Email", ["Men", "Women"], horizontal=True)
    g = pd.read_csv(OUT / "gains.csv")
    st.plotly_chart(
        px.line(
            g[g.arm == arm],
            x="percent",
            y="gain",
            color="model",
            title="Cumulative incremental purchases per eligible customer",
        )
    )
    st.dataframe(read("uplift"), hide_index=True)
else:
    st.caption(
        "16,000 held-out customers. Profit projections depend on the assumed margin and cost."
    )
    a, b, c = st.columns(3)
    budget = a.number_input("Budget ($)", 0.0, 1e6, 300.0)
    cost = b.number_input("Send cost ($)", 0.0, 100.0, 0.05, step=0.01)
    margin = c.slider("Gross margin (%)", 0, 100, 40) / 100
    cap = a.slider("Contact cap", 0, 16000, 6000)
    campaign = b.selectbox("Email", ["Auto", "Men", "Women"])
    cohort = c.selectbox("Segment", ["All", *sorted(pool().cohort.unique())])
    minimum = (
        st.slider(
            "Minimum conversion lift (percentage points)",
            -100.0,
            100.0,
            -100.0,
            step=0.01,
        )
        / 100
    )
    plan = allocate(pool(), budget, cost, margin, cap, campaign, cohort, minimum)
    st.json(summary(plan, cost))
    send = plan[plan.action != "Control"].sort_values("profit", ascending=False)
    st.dataframe(send.head(100), hide_index=True)
    st.download_button(
        "Export all recommendations", send.to_csv(index=False), "contacts.csv"
    )
    st.subheader("Fixed policy benchmarks")
    st.caption(
        "Test-set estimates at $0.05 cost and 40% margin. These benchmarks stay fixed as the scenario changes."
    )
    st.dataframe(read("policies"), hide_index=True)
