import altair as alt
import pandas as pd
import streamlit as st


# -----------------------------
# Load & prepare data
# -----------------------------
@st.cache_data
def load_data():
    df = pd.read_csv("./data/transactions.csv")
    df["date"] = pd.to_datetime(df["date"])
    df["month"] = df["date"].dt.to_period("M").astype(str)
    return df


df = load_data()

st.title("💳 Personal Spending Dashboard")

# -----------------------------
# Sidebar filters
# -----------------------------
st.sidebar.header("Filters")

all_categories = sorted(df["category"].unique())

# Checkbox
select_all_categories = st.sidebar.checkbox("Select all categories")

# Multiselect
categories = st.sidebar.multiselect(
    "Category",
    all_categories,
    default=all_categories if select_all_categories else None
)

# If user manually changes the selection, uncheck the box
if set(categories) != set(all_categories) and select_all_categories:
    st.sidebar.warning("You modified the selection — unchecking 'Select all categories'.")

all_stores = sorted(df["store_raw"].unique())

# Checkbox
select_all_stores = st.sidebar.checkbox("Select all stores")

# Multiselect
stores = st.sidebar.multiselect(
    "Store_raw",
    all_stores,
    default=all_stores if select_all_stores else None
)

# If user manually deselects something, uncheck the box
if set(stores) != set(all_stores) and select_all_stores:
    st.sidebar.warning("You modified the selection — unchecking 'Select all stores'.")

df_filtered = df[
    df["category"].isin(categories) &
    df["store_raw"].isin(stores)
    ]

# -----------------------------
# Date range filter
# -----------------------------
min_date = df["date"].min()
max_date = df["date"].max()

start_date, end_date = st.sidebar.date_input(
    "Date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

# Ensure end_date is not before start_date
if start_date > end_date:
    st.sidebar.error("Start date must be before end date.")

df_filtered = df[
    (df["date"] >= pd.to_datetime(start_date)) &
    (df["date"] <= pd.to_datetime(end_date)) &
    df["category"].isin(categories) &
    df["store_raw"].isin(stores)
    ]

# -----------------------------
# Summary metrics
# -----------------------------
st.subheader("📊 Summary Metrics")

col1, col2, col3 = st.columns(3)

df_filtered["amount"] = pd.to_numeric(df_filtered["amount"], errors="coerce")
col1.metric("Total Spend", f"{df_filtered['amount'].sum():,.0f}")
col2.metric("Transactions", len(df_filtered))
col3.metric("Unique Stores", df_filtered["store_raw"].nunique())

# -----------------------------
# Spending over time
# -----------------------------
st.subheader("📈 Spending Over Time")

daily = df_filtered.groupby("date")["amount"].sum().reset_index()

line_chart = alt.Chart(daily).mark_line().encode(
    x="date:T",
    y="amount:Q",
    tooltip=["date:T", "amount:Q"]
).properties(height=300)

st.altair_chart(line_chart, width='stretch')

# -----------------------------
# Category breakdown
# -----------------------------
st.subheader("🍱 Spending by Category")

cat = df_filtered.groupby("category")["amount"].sum().reset_index()

bar = alt.Chart(cat).mark_bar().encode(
    x="amount:Q",
    y=alt.Y("category:N", sort="-x"),
    tooltip=["category", "amount"]
).properties(height=400)

st.altair_chart(bar, width='stretch')

# -----------------------------
# Monthly totals bar chart
# -----------------------------
st.subheader("📦 Monthly Total Spending")

monthly_totals = (
    df_filtered.groupby("month")["amount"]
    .sum()
    .reset_index()
    .sort_values("month")
)

monthly_bar = alt.Chart(monthly_totals).mark_bar().encode(
    x=alt.X("month:N", sort=None, title="Month"),
    y=alt.Y("amount:Q", title="Total Spending"),
    tooltip=["month", "amount"]
).properties(height=300)

st.altair_chart(monthly_bar, width='stretch')

# -----------------------------
# Top categories this month
# -----------------------------
st.subheader("🥇 Top Categories This Month")

active_month = pd.to_datetime(end_date).to_period("M").strftime("%Y-%m")

df_month = df_filtered[df_filtered["month"] == active_month]

if df_month.empty:
    st.info(f"No data available for {active_month}. Try adjusting the date range.")
else:
    top_cats = (
        df_month.groupby("category")["amount"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
    )

    cat_bar = alt.Chart(top_cats).mark_bar().encode(
        x="amount:Q",
        y=alt.Y("category:N", sort="-x"),
        tooltip=["category", "amount"]
    ).properties(height=300)

    st.altair_chart(cat_bar, width='stretch')

# -----------------------------
# Average cost + standard deviation
# -----------------------------
st.subheader("📐 Average Cost per Category by Month (with Std Dev)")

stats = (
    df_filtered
    .groupby(["month", "category"])["amount"]
    .agg(["mean", "std"])
    .reset_index()
    .sort_values("month")
)

base = alt.Chart(stats).encode(
    x=alt.X("month:N", title="Month", sort=None),
    y=alt.Y("mean:Q", title="Average Cost"),
    color="category:N",
    tooltip=["month", "category", "mean", "std"]
)

bars = base.mark_bar()

error_bars = base.mark_errorbar(extent="stdev")

chart = (bars + error_bars).properties(height=400)

st.altair_chart(chart, width='stretch')

# -----------------------------
# Average cost trend with std deviation band
# -----------------------------
st.subheader("📐 Average Cost Trend with Std Dev Band")

stats = (
    df_filtered
    .groupby(["month"])["amount"]
    .agg(["mean", "std"])
    .reset_index()
    .sort_values("month")
)

# Convert month to datetime for proper ordering
stats["month_dt"] = pd.to_datetime(stats["month"])

line = alt.Chart(stats).mark_line().encode(
    x=alt.X("month_dt:T", title="Month"),
    y=alt.Y("mean:Q", title="Average Cost"),

    tooltip=["month", "mean", "std"]
)

band = alt.Chart(stats).mark_area(opacity=0.2).encode(
    x="month_dt:T",
    y=alt.Y("mean:Q", title=""),
    y2=alt.Y2("mean:Q", stack=None),
).transform_calculate(
    lower="datum.mean - datum.std",
    upper="datum.mean + datum.std"
).encode(
    y="lower:Q",
    y2="upper:Q"
)

st.altair_chart((band + line).properties(height=400), width='stretch')

# -----------------------------
# Monthly heatmap
# -----------------------------
st.subheader("📅 Monthly Category Heatmap")

heat = df_filtered.groupby(["month", "category"])["amount"].sum().reset_index()

heatmap = alt.Chart(heat).mark_rect().encode(
    x="month:N",
    y="category:N",
    color="amount:Q",
    tooltip=["month", "category", "amount"]
).properties(height=500)

st.altair_chart(heatmap, width='stretch')

# -----------------------------
# Top stores
# -----------------------------
st.subheader("🏪 Top Stores")

top_stores = (
    df_filtered.groupby("store_raw")["amount"]
    .sum()
    .sort_values(ascending=False)
    .head(20)
    .reset_index()
)

store_bar = alt.Chart(top_stores).mark_bar().encode(
    x="amount:Q",
    y=alt.Y("store_raw:N", sort="-x"),
    tooltip=["store_raw", "amount"]
)

st.altair_chart(store_bar, width='stretch')

# -----------------------------
# Subscription tracking
# -----------------------------
st.subheader("🔁 Subscriptions")

subs = df[df["category"] == "Subscriptions"]
subs_monthly = subs.groupby("month")["amount"].sum().reset_index()

subs_chart = alt.Chart(subs_monthly).mark_line(point=True).encode(
    x="month:N",
    y="amount:Q",
    tooltip=["month", "amount"]
)

st.altair_chart(subs_chart, width='stretch')

# -----------------------------
# Raw data
# -----------------------------
st.subheader("📄 Raw Data")
st.dataframe(df_filtered)
