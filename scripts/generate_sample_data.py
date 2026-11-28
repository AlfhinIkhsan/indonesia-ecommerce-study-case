from pathlib import Path

import numpy as np
import pandas as pd


OUTPUT = Path(__file__).resolve().parents[1] / "data" / "Sales_Data_Analysis_Excel_Portfolio.xlsx"
RNG = np.random.default_rng(2026)

regions = ["Jakarta", "Bandung", "Surabaya", "Medan", "Makassar"]
cities = {
    "Jakarta": ["Jakarta Selatan", "Jakarta Timur"],
    "Bandung": ["Bandung", "Cimahi"],
    "Surabaya": ["Surabaya", "Sidoarjo"],
    "Medan": ["Medan", "Deli Serdang"],
    "Makassar": ["Makassar", "Gowa"],
}
categories = {
    "Elektronik": ["Laptop", "Smartphone", "Tablet", "Monitor"],
    "Perabotan": ["Meja", "Kursi", "Lemari", "Rak"],
    "Pakaian": ["Kemeja", "Celana", "Sepatu", "Jaket"],
    "Alat Tulis": ["Buku", "Pulpen", "Printer", "Folder"],
}
channels = ["Marketplace", "Retail", "Web", "Distributor"]

rows = []
dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
for index in range(1, 361):
    region = RNG.choice(regions)
    city = RNG.choice(cities[region])
    category = RNG.choice(list(categories))
    product = RNG.choice(categories[category])
    channel = RNG.choice(channels)
    order_date = RNG.choice(dates)
    quantity = int(RNG.integers(1, 8))
    price_ranges = {
        "Elektronik": (3500000, 12000000),
        "Perabotan": (500000, 3500000),
        "Pakaian": (150000, 900000),
        "Alat Tulis": (50000, 750000),
    }
    low, high = price_ranges[category]
    unit_price = int(RNG.integers(low, high + 1))
    discount = float(RNG.choice([0.0, 0.05, 0.10, 0.15]))
    unit_cost = int(unit_price * RNG.uniform(0.55, 0.82))
    gross = quantity * unit_price
    discount_amount = gross * discount
    net_sales = gross - discount_amount
    cogs = quantity * unit_cost
    profit = net_sales - cogs
    profit_margin = profit / net_sales if net_sales else 0
    rows.append([
        f"ORD-{index:04d}", order_date, pd.Timestamp(order_date).strftime("%B"),
        region, city, category, product, channel, quantity, unit_price,
        discount, unit_cost, gross, round(discount_amount),
        round(net_sales), cogs, round(profit), round(profit_margin, 6),
    ])

columns = [
    "Order ID", "Order Date", "Month", "Region", "City", "Category", "Product",
    "Sales Channel", "Quantity", "Unit Price (IDR)", "Discount Rate",
    "Unit Cost (IDR)", "Gross Sales (IDR)", "Discount Amount (IDR)",
    "Net Sales (IDR)", "COGS", "Profit", "Profit Margin",
]
frame = pd.DataFrame(rows, columns=columns)
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    frame.to_excel(writer, sheet_name="Sales_Data", index=False)
print(f"Created {OUTPUT} with {len(frame)} rows")
