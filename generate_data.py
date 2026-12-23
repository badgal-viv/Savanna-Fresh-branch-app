"""Generate the synthetic source CSVs the pipeline loads.

10 branches, 182 days to 21 Dec 2026, seeded for reproducibility.  Volumes are
scaled to KES 24M perishable stock/year at ~12% spoilage (Week 12 figures).

Planted scenarios:
  - Nakuru cold-room failure: spoilage triples over the last 6 days, room
    temperature climbs past 8 °C on the final morning.
  - Farmer F024 relocates Nakuru → Nyandarua on 1 Jul (exercises SCD2).
"""
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path(__file__).parent / "data" / "raw"
END = pd.Timestamp("2026-12-21")
DAYS = 182
SCALE = 0.965

# (id, name, county, relative_size)
BRANCHES = [
    ("B01", "Nakuru", "Nakuru", 1.15),
    ("B02", "Westlands", "Nairobi", 1.40),
    ("B03", "Thika", "Kiambu", 1.05),
    ("B04", "Kiambu", "Kiambu", 0.95),
    ("B05", "Kisumu", "Kisumu", 1.00),
    ("B06", "Eldoret", "Uasin Gishu", 0.95),
    ("B07", "Nyeri", "Nyeri", 0.75),
    ("B08", "Machakos", "Machakos", 0.80),
    ("B09", "Mombasa", "Mombasa", 1.20),
    ("B10", "Naivasha", "Nakuru", 0.75),
]

# (id, name, category, unit, perishable, cost, price, base_daily, spoil_share)
PRODUCTS = [
    ("P01", "Tomatoes", "Vegetables", "kg", 1, 70, 105, 17, 0.17),
    ("P02", "Sukuma wiki", "Vegetables", "kg", 1, 35, 58, 16, 0.15),
    ("P03", "Spinach", "Vegetables", "kg", 1, 45, 72, 11, 0.15),
    ("P04", "Bananas", "Fruit", "kg", 1, 60, 92, 14, 0.11),
    ("P05", "Avocado", "Fruit", "kg", 1, 80, 125, 10, 0.10),
    ("P06", "Fresh milk", "Dairy", "litre", 1, 55, 72, 24, 0.08),
    ("P07", "Mangoes", "Fruit", "kg", 1, 75, 118, 9, 0.12),
    ("P08", "Cabbage", "Vegetables", "kg", 1, 30, 48, 14, 0.08),
    ("P09", "Maize flour", "Dry goods", "kg", 0, 62, 78, 22, 0),
    ("P10", "Dry beans", "Dry goods", "kg", 0, 120, 158, 8, 0),
]

# weekday demand weights, Mon–Sun
WEEKDAY = np.array([0.88, 0.86, 0.92, 0.98, 1.15, 1.28, 0.93])

SALES_COLUMNS = ["quantity", "unit_price", "gross_revenue", "discount_amount", "returns_amount", "cogs"]
POS_COLUMNS = ["line_id", "receipt_no", "sale_date", "product_id", "branch_name", "farmer_id"] + SALES_COLUMNS
APP_COLUMNS = ["line_id", "order_no", "sale_date", "product_id", "branch_id", "farmer_id", "customer_id"] + SALES_COLUMNS


def simulate_trading(rng):
    """Simulate daily stock movements, sales, spoilage and logistics for all branches."""
    dates = pd.date_range(end=END, periods=DAYS)
    pos, app, stock, spoilage, trips = [], [], [], [], []
    line_no = 0

    for b, (branch_id, branch_name, _county, size) in enumerate(BRANCHES):
        branch_spoilage = rng.uniform(0.88, 1.12)
        units_sold_by_day = np.zeros(DAYS)

        for p, (product_id, *_, perishable, cost, price, base, spoil_share) in enumerate(PRODUCTS):
            farmer_id = f"F{(b * 3 + p) % 23 + 1:03d}"
            if branch_id == "B01" and product_id == "P01":
                farmer_id = "F024"  # exercises the SCD2 join
            level = base * size * SCALE * rng.uniform(0.9, 1.1)
            opening = 0

            for d, day in enumerate(dates):
                expected = level * WEEKDAY[day.day_of_week] * (1 + 0.05 * np.sin(d / 29))
                demand = max(1, rng.poisson(expected * rng.gamma(60, 1 / 60)))
                received = max(0, int(round(expected * (1.36 if perishable else 1.6))) - opening)
                available = opening + received
                if available == 0:
                    continue
                sold = min(available, demand)

                rate = spoil_share * branch_spoilage
                if branch_id == "B01" and d >= DAYS - 6:
                    rate *= 3.1  # planted cold-room failure
                spoiled = min(available - sold, rng.binomial(available, min(rate, 0.8))) if perishable else 0
                closing = available - sold - spoiled

                stock.append((day.date(), product_id, branch_id, opening, received, sold, -spoiled, closing, round(level)))
                if spoiled:
                    spoilage.append((day.date(), product_id, branch_id, farmer_id, spoiled, round(spoiled * cost, 2)))
                units_sold_by_day[d] += sold

                # ~14% of units go through the app channel
                app_units = rng.binomial(sold, 0.14)
                for channel, units in (("POS", sold - app_units), ("APP", app_units)):
                    while units > 0:
                        qty = min(units, int(rng.integers(1, 7)))
                        units -= qty
                        line_no += 1
                        gross = qty * price
                        discount = round(gross * 0.05, 2) if rng.random() < 0.12 else 0
                        returned = float(price) if rng.random() < 0.006 else 0
                        if channel == "POS":
                            name = branch_name if rng.random() > 0.02 else f" {branch_name.upper()} "  # dirty data for silver
                            receipt = f"R{branch_id}{d:03d}{int(rng.integers(1, 60)):03d}"
                            pos.append((f"S{line_no:07d}", receipt, day.date(), product_id, name, farmer_id,
                                        qty, price, gross, discount, returned, qty * cost))
                        else:
                            customer = f"C{int(rng.integers(1, 401)):04d}"
                            app.append((f"A{line_no:07d}", f"O{line_no:07d}", day.date(), product_id, branch_id,
                                        farmer_id, customer, qty, price, gross, discount, returned, qty * cost))
                opening = closing

        for d, day in enumerate(dates):
            trip_cost = 650 * size + 5.2 * units_sold_by_day[d] + rng.normal(0, 40)
            trips.append((day.date(), branch_id, round(trip_cost, 2)))

    return pos, app, stock, spoilage, trips


def farmers():
    rows = []
    towns = ["Nakuru", "Nyandarua", "Kiambu", "Meru", "Kirinyaga", "Machakos", "Kisii", "Uasin Gishu"]
    for i in range(1, 24):
        status = "Certified" if i % 3 else "Pending"
        category = "Smallholder" if i % 4 else "Cooperative"
        rows.append((f"F{i:03d}", f"Farmer {i:03d}", towns[i % 8], status, category, "2025-01-01"))
    # SCD2 change history
    rows += [
        ("F024", "Farmer 024", "Nakuru", "Certified", "Smallholder", "2025-01-01"),
        ("F024", "Farmer 024", "Nyandarua", "Certified", "Smallholder", "2026-07-01"),
        ("F003", "Farmer 003", "Meru", "Certified", "Smallholder", "2026-09-15"),
    ]
    return pd.DataFrame(rows, columns=["farmer_id", "farmer_name", "location", "certification_status",
                                       "supplier_category", "changed_on"])


def cold_room_readings(rng):
    """5-minute readings overnight; all rooms ~4 °C except Nakuru's (planted failure)."""
    times = pd.date_range("2026-12-21 19:00", "2026-12-22 07:00", freq="5min")
    rows = []
    for branch_id, *_ in BRANCHES:
        phase = rng.uniform(0, 6)
        temps = 4 + 0.5 * np.sin(np.arange(len(times)) / 9 + phase) + rng.normal(0, 0.15, len(times))
        if branch_id == "B01":
            temps[-22:] = np.linspace(4.6, 11.2, 22) + rng.normal(0, 0.1, 22)
        rows += [(t, branch_id, round(temp, 1)) for t, temp in zip(times, temps)]
    return pd.DataFrame(rows, columns=["reading_time", "branch_id", "temp_c"])


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2401)
    pos, app, stock, spoilage, trips = simulate_trading(rng)

    # inject duplicates and broken rows so bronze → silver cleaning is exercised
    pos = pd.DataFrame(pos, columns=POS_COLUMNS)
    duplicates = pos.sample(70, random_state=1)
    broken = pos.sample(18, random_state=2).copy()
    broken["line_id"] = "X" + broken["line_id"]
    broken["product_id"] = None
    pd.concat([pos, duplicates, broken]).sample(frac=1, random_state=3).to_csv(RAW / "pos_sales.csv", index=False)

    pd.DataFrame(app, columns=APP_COLUMNS).to_csv(RAW / "app_orders.csv", index=False)
    pd.DataFrame(stock, columns=["stock_date", "product_id", "branch_id", "opening_qty", "received_qty", "sold_qty",
                                 "adjustment_qty", "closing_qty", "reorder_level"]).to_csv(RAW / "inventory.csv", index=False)
    pd.DataFrame(spoilage, columns=["spoil_date", "product_id", "branch_id", "farmer_id", "spoiled_qty",
                                    "spoilage_cost"]).to_csv(RAW / "spoilage.csv", index=False)
    pd.DataFrame(trips, columns=["trip_date", "branch_id", "logistics_cost"]).to_csv(RAW / "logistics.csv", index=False)
    pd.DataFrame([b[:3] for b in BRANCHES], columns=["branch_id", "branch_name", "county"]).to_csv(
        RAW / "branches.csv", index=False)
    pd.DataFrame([p[:7] for p in PRODUCTS], columns=["product_id", "product_name", "category", "unit_of_measure",
                                                     "perishable_flag", "unit_cost", "unit_price"]).to_csv(
        RAW / "products.csv", index=False)

    segments = np.array(["Household", "Hotel and restaurant", "Institution"])
    pd.DataFrame({
        "customer_id": [f"C{i:04d}" for i in range(1, 401)],
        "customer_segment": segments[rng.choice(3, 400, p=[0.8, 0.14, 0.06])],
    }).to_csv(RAW / "customers.csv", index=False)

    farmers().to_csv(RAW / "farmers.csv", index=False)
    cold_room_readings(rng).to_csv(RAW / "cold_room.csv", index=False)


if __name__ == "__main__":
    main()
