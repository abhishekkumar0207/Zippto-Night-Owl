import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
NIGHT_COST, NIGHT_STORES_PER_CITY, LAUNCH = 2300, 4, pd.Timestamp("2026-09-28")

@st.cache_data
def load():
    return pd.read_csv("dash_data.csv.gz", parse_dates=["date"])

df = load()
st.title("🦉 Zippto Night Owl")
st.caption("Night = 00:00–04:00 IST. Delivered orders, cleaned. Night delivery launched 28 Sep 2026.")

s = st.sidebar
s.header("Filters")
dates = s.date_input("Dates", (LAUNCH, df.date.max()), min_value=df.date.min(), max_value=df.date.max())
cities = s.multiselect("City", sorted(df.city.unique()), default=sorted(df.city.unique()))
periods = s.multiselect("Period", ["night", "day"], default=["night", "day"])
groups = s.multiselect("Experiment group", sorted(df.grp.unique()), default=sorted(df.grp.unique()))
if len(dates) != 2 or not (cities and periods and groups):
    st.info("Pick a start and end date, and at least one option in each filter.")
    st.stop()

base = df[df.date.between(pd.Timestamp(dates[0]), pd.Timestamp(dates[1])) & df.city.isin(cities)]
view = base[base.period.isin(periods) & base.grp.isin(groups)]
if view.empty:
    st.info("No orders match these filters.")
    st.stop()

# Night store cost covers every store-night, and is shared by the selected share of night orders
nights = max((pd.Timestamp(dates[1]) - max(pd.Timestamp(dates[0]), LAUNCH)).days + 1, 0)
full_cost = NIGHT_COST * NIGHT_STORES_PER_CITY * len(cities) * nights

def summary(v, all_orders):
    night_all = all_orders[all_orders.period == "night"].orders.sum()
    night_sel = v[v.period == "night"].orders.sum()
    cost = full_cost * night_sel / night_all if night_all else 0
    n = v.orders.sum()
    return dict(orders=n, net=v.gmv.sum() - v.refunds.sum(), aov=v.gmv.sum() / n,
                on_time=100 * v.on_time.sum() / n, refund=100 * v.refunds.sum() / v.gmv.sum(),
                cm=(v.var_cm.sum() - cost) / n, total=v.var_cm.sum() - cost)

k = summary(view, base)
cols = st.columns(3)
cols[0].metric("Delivered orders", f"{k['orders']:,}")
cols[1].metric("Net GMV", f"₹{k['net']/1e7:,.2f} cr")
cols[2].metric("Average order value", f"₹{k['aov']:,.0f}")
cols = st.columns(3)
cols[0].metric("Contribution per order", f"₹{k['cm']:,.2f}")
cols[1].metric("On-time", f"{k['on_time']:.1f}%")
cols[2].metric("Refund rate", f"{k['refund']:.2f}%")

st.subheader("Night vs day")
rows = {p: summary(view[view.period == p], base) for p in periods if (view.period == p).any()}
st.dataframe(pd.DataFrame(rows).T.rename(columns={"orders": "Orders", "net": "Net GMV ₹", "aov": "AOV ₹",
    "on_time": "On-time %", "refund": "Refund %", "cm": "Contribution/order ₹", "total": "Total contribution ₹"}).round(2))

st.subheader("Contribution per order by city (₹)")
saved, full_cost = full_cost, full_cost / len(cities)
by_city = {c: summary(view[view.city == c], base[base.city == c])["cm"] for c in cities if (view.city == c).any()}
full_cost = saved
st.bar_chart(pd.Series(by_city, name="₹ per order"))

st.subheader("Night orders per week by experiment group")
night = view[view.period == "night"]
if night.empty:
    st.write("No night orders in this selection.")
else:
    week = night.date - pd.to_timedelta(night.date.dt.weekday, unit="D")
    st.line_chart(night.assign(week=week).pivot_table(index="week", columns="grp", values="orders", aggfunc="sum"))
    st.caption("The free-delivery lift is large in week 1 and almost gone by week 8.")

st.subheader("Orders by hour (IST)")
st.bar_chart(view.groupby("hr").orders.sum())
st.download_button("Download filtered data (CSV)", view.to_csv(index=False), "filtered.csv", "text/csv")
