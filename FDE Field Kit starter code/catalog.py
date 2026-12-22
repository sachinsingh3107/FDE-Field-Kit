"""Load the client catalogue with the nicknames shopkeepers use."""
import csv
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def load_catalog(path=None):
    path = path or os.environ.get("FDE_CATALOG", os.path.join(DATA, "catalog.csv"))
    items = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            aliases = [a.strip().lower() for a in row["what_shopkeepers_call_it"].split(";") if a.strip()]
            items[row["sku"]] = {
                "sku": row["sku"],
                "product": row["product"],
                "pack": row["pack"],
                "price": int(round(float(row["price_gbp"]) * 100)),  # pence
                "units_per_case": int(row["units_per_case"]),
                "aliases": aliases,
                "units": ["strip", "case"] if row["sku"].startswith("SHP-SAC") else ["single", "dozen", "case"],
            }
    return items


def pieces(item, qty, unit):
    """Convert a quantity to base units (singles or strips)."""
    return {"single": qty, "strip": qty, "dozen": qty * 12, "case": qty * item["units_per_case"]}[unit]
