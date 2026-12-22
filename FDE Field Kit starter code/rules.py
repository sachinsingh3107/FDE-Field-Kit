"""Validation rules (Episodes 14, 16 and 20).

The model does the reading. These rules decide whether we trust it.
"""
import os
import re

THRESHOLD = float(os.environ.get("FDE_REVIEW_THRESHOLD", "0.90"))
MAX_CASES = int(os.environ.get("FDE_MAX_CASES", "40"))  # rule 2: per-SKU maximum is 40 cases of that SKU
PAST_ORDER_PATTERNS = [        # rule 4: references to an old order always go to review
    r"same as", r"last (week|time|order)", r"the usual", r"usual order", r"same order", r"like before",
]
PRICE_POINT = re.compile(r"(?:\b(\d{1,3})p\b|£(\d{1,3})(?:\.(\d{2}))?)")


def _prices_in_text(text):
    """Price points mentioned in a message, in pence: '50p' -> 50, '£2' -> 200, '£1.99' -> 199."""
    out = set()
    for pence, pounds, decimals in PRICE_POINT.findall(text):
        out.add(int(pence) if pence else int(pounds) * 100 + int(decimals or 0))
    return out


def _fmt(pence):
    return f"{pence}p" if pence < 100 else f"£{pence / 100:.2f}"


def check(order, message, catalog, price_rule_on=True):
    """Return a list of reasons this order needs a human. Empty list means it can pass."""
    from catalog import pieces
    reasons = []
    text = message.lower()

    if not order.lines:
        reasons.append("no order lines found")
    for line in order.lines:
        item = catalog.get(line.sku)
        if item is None:                                                   # rule 0
            reasons.append(f"{line.sku}: not in catalogue")
            continue
        if line.unit not in item["units"]:                                 # rule 1
            reasons.append(f"{line.sku}: sold in {', '.join(item['units'])}, not {line.unit}")
        base = pieces(item, line.qty, line.unit)
        max_base = MAX_CASES * item["units_per_case"]                      # rule 2: per-SKU maximum
        if not 1 <= base <= max_base:
            reasons.append(f"{line.sku}: quantity {line.qty} {line.unit} out of range (max {MAX_CASES} cases)")
    if price_rule_on:                                                      # rule 3 (Episode 20)
        prices_in_text = _prices_in_text(text)
        for line in order.lines:
            item = catalog.get(line.sku)
            if not item or not prices_in_text:
                continue
            # only check SKUs whose product family has several price points in the catalogue
            family = [i for i in catalog.values() if i["product"] == item["product"]]
            family_prices = {i["price"] for i in family}
            mentioned = prices_in_text & family_prices
            if len(family) > 1 and mentioned and item["price"] not in mentioned:
                reasons.append(f"{line.sku}: message says {_fmt(sorted(mentioned)[0])} but SKU costs {_fmt(item['price'])}")
    if any(re.search(p, text) for p in PAST_ORDER_PATTERNS):               # rule 4
        reasons.append("refers to an earlier order")
    if order.confidence < THRESHOLD:                                       # Episode 16
        reasons.append(f"confidence {order.confidence:.2f} below {THRESHOLD:.2f}")
    return reasons


def apply(order, message, catalog, price_rule_on=True):
    """Rule 5: any failure sends the whole order to review, with the reasons attached."""
    reasons = check(order, message, catalog, price_rule_on)
    order.needs_review = bool(reasons)
    order.review_reason = "; ".join(reasons)
    return order
