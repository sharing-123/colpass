"""Revenue from two shops, one selling in dollars and one in rupiah."""

import pandas as pd

import colpass as cp

austin = cp.tag(
    pd.DataFrame({"sku": ["mug", "tray"], "qty": [3, 1], "price": [12.0, 30.0]}),
    {"price": "USD"}, source="austin.csv",
)
bandung = cp.tag(
    pd.DataFrame({"sku": ["mug", "tray"], "qty": [10, 4], "price": [95_000.0, 210_000.0]}),
    {"price": "IDR"}, source="bandung.csv",
)

try:
    cp.concat([austin, bandung])
except cp.CurrencyMismatch as exc:
    print(exc)

rate = cp.Rate("USD", "IDR", 16_000, "2026-12-01")  # an invented rate, for the example
orders = cp.concat([austin, bandung.convert(price="USD", rate=rate)]).tag({"qty": "1"})
revenue = orders.assign(revenue=orders["qty"] * orders["price"]).agg("sku", revenue=("revenue", "sum"))
print(revenue)
print(revenue.native)
print(revenue.passports["revenue"].rates[0])
