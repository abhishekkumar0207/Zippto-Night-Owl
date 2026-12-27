"""
Zippto Night Owl - reproducible analysis
Run from the project folder:
    python analysis.py
Requires: pandas
Outputs: generated/answer_table.csv and generated/cleaned_order_summary.csv
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "generated"
OUT.mkdir(exist_ok=True)

orders = pd.read_csv(DATA / "orders.csv")
customers = pd.read_csv(DATA / "customers.csv")
stores = pd.read_csv(DATA / "stores.csv")
riders = pd.read_csv(DATA / "riders.csv")
assignments = pd.read_csv(DATA / "experiment_assignment.csv")
costs = pd.read_csv(DATA / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]
cost_sheet = __import__("json").loads((DATA / "cost_sheet.json").read_text())

def to_ist(value):
    ts = pd.Timestamp(value)
    return ts.tz_convert("Asia/Kolkata") if ts.tzinfo else ts.tz_localize("Asia/Kolkata")

orders["utc_stamped"] = orders["created_at"].astype(str).str.endswith("Z")
orders["created_ist"] = pd.to_datetime(orders["created_at"].map(to_ist).tolist())
raw_utc_rows = int(orders["utc_stamped"].sum())
raw_rows = len(orders)
# Same order_id appears once per source in some cases; prefer app row after converting both to IST.
orders["_prefer_app"] = orders["source_system"].eq("app").astype(int)
orders = orders.sort_values("_prefer_app").drop_duplicates("order_id", keep="last").copy()
duplicate_rows_removed = raw_rows - len(orders)

def clean_city(value):
    value = str(value).strip().lower()
    aliases = {
        "blr":"Bengaluru", "bangalore":"Bengaluru", "bengaluru":"Bengaluru",
        "bombay":"Mumbai", "mumbai":"Mumbai",
        "gurgaon":"Gurugram", "gurugram":"Gurugram",
        "hyd":"Hyderabad", "hyderabad":"Hyderabad"
    }
    return aliases.get(value, value.title())

orders["city_clean"] = orders["city"].map(clean_city)
orders["night"] = orders["created_ist"].dt.hour.between(0, 3)
orders["order_date"] = orders["created_ist"].dt.date
launch = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")
delivered = orders[(orders["status"] == "DELIVERED") & (~orders["is_test"])].copy()
since = delivered[delivered["created_ist"] >= launch].copy()
since["hour"] = since["created_ist"].dt.hour
since["rider_cost"] = since["hour"].map(costs)
since["net_revenue"] = cost_sheet["gross_margin_on_goods"] * (since["gmv"] - since["discount"]) + since["delivery_fee"]
since["pre_store_contribution"] = since["net_revenue"] - since["rider_cost"] - cost_sheet["packaging_cost_per_order"]

refunds = orders[(orders["status"] == "REFUNDED") & (~orders["is_test"])].copy()
refunds["parent_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
parent_cols = delivered[["order_id","created_ist","city_clean","night"]].rename(
    columns={"created_ist":"parent_created_ist","city_clean":"parent_city","night":"parent_night"}
)
refunds = refunds.merge(parent_cols, left_on="parent_order_id", right_on="order_id", how="inner")
refunds = refunds[refunds["parent_created_ist"] >= launch].copy()

city_net = since.groupby("city_clean")["gmv"].sum().add(
    refunds.groupby("parent_city")["gmv"].sum(), fill_value=0
).sort_values(ascending=False)

night_orders = int(since["night"].sum())
total_orders = len(since)
night_share = night_orders / total_orders * 100
aov = since.groupby("night")["gmv"].mean()
on_time = (since["delivered_minutes"] <= since["promised_minutes"]).groupby(since["night"]).mean()
refund_gmv = refunds.groupby("parent_night")["gmv"].sum()
gross_gmv = since.groupby("night")["gmv"].sum()
refund_rate = -refund_gmv / gross_gmv * 100

# Include every calendar night since launch through the last order date, even store-nights with no orders.
last_date = since["created_ist"].max().date()
night_count = len(pd.date_range(launch.date(), last_date, freq="D"))
stores["city_clean"] = stores["city"].map(clean_city)
night_enabled = stores[stores["night_enabled"].astype(bool)]
fixed_cost_total = cost_sheet["night_store_cost_per_store_per_night_inr"] * len(night_enabled) * night_count
night_cm = (since.loc[since["night"],"pre_store_contribution"].sum() - fixed_cost_total) / night_orders
day_cm = since.loc[~since["night"],"pre_store_contribution"].mean()
city_night_orders = since[since["night"]].groupby("city_clean").size()
city_pre_store = since[since["night"]].groupby("city_clean")["pre_store_contribution"].sum()
stores_per_city = night_enabled.groupby("city_clean").size()
city_fixed = stores_per_city * night_count * cost_sheet["night_store_cost_per_store_per_night_inr"]
city_cm = ((city_pre_store - city_fixed) / city_night_orders).sort_values()

customer_nights = since[since["night"]].groupby("customer_id").size()
repeat_rate = (customer_nights >= 2).sum() / len(customer_nights) * 100
assignment_counts = assignments.merge(customer_nights.rename("night_orders"), left_on="customer_id", right_index=True, how="left")
assignment_counts["night_orders"] = assignment_counts["night_orders"].fillna(0)
per_user = assignment_counts.groupby("experiment_group")["night_orders"].mean()
lift = (per_user["free_delivery"] / per_user["control"] - 1) * 100

results = [
    ["1", f"{len(delivered):,}", "Cleaned delivered orders after order_id deduplication and test-order exclusion."],
    ["2", "; ".join(f"{i+1}. {k}: ₹{v:,.2f}" for i,(k,v) in enumerate(city_net.items())), "Delivered GMV plus linked negative refund GMV by parent order city since launch."],
    ["3", f"{night_share:.2f}% ({night_orders:,}/{total_orders:,})", "Night orders (IST 00:00-03:59) / all delivered orders since launch."],
    ["4", f"Night ₹{aov[True]:.2f}; Day ₹{aov[False]:.2f}", "Average delivered-order GMV by night/day since launch."],
    ["5", f"Night {on_time[True]*100:.2f}%; Day {on_time[False]*100:.2f}%", "Delivered within promised_minutes / delivered orders by night/day."],
    ["6", f"Night ₹{night_cm:.2f}/order; Day ₹{day_cm:.2f}/order", "Net revenue less rider and packaging; night additionally bears all enabled store-night costs."],
    ["7", f"{city_cm.index[0]}: ₹{city_cm.iloc[0]:.2f}/night order", "City-level night contribution after all enabled store-night costs, divided by city night orders."],
    ["8", f"{repeat_rate:.2f}% ({(customer_nights>=2).sum():,}/{len(customer_nights):,})", "Customers with 2+ night orders / customers with 1+ night order."],
    ["9", f"Night {refund_rate[True]:.2f}%; Day {refund_rate[False]:.2f}%", "Absolute linked refund GMV / delivered GMV by parent order night/day."],
    ["10", f"{duplicate_rows_removed:,}", "Raw row count less unique order_id count."],
    ["11", f"{raw_utc_rows:,}", "Raw created_at values ending in Z."],
    ["12", f"Free delivery {per_user['free_delivery']:.4f}; Control {per_user['control']:.4f}; lift {lift:.2f}%", "Night orders per assigned user; all assigned users retained, including zero-order users."]
]
pd.DataFrame(results, columns=["Question","Answer","Query / calculation used"]).to_csv(OUT/"answer_table.csv", index=False)
since.to_csv(OUT/"cleaned_order_summary.csv", index=False)
print(pd.DataFrame(results, columns=["Question","Answer","Query / calculation used"]).to_string(index=False))
