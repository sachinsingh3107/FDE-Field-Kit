"""Score the extractor against the labelled eval set (Episode 15).

  python evaluate.py --mock          # offline reader
  python evaluate.py                 # language model (needs local Ollama running)
"""
import argparse
import csv
import os
from collections import Counter

from catalog import load_catalog, pieces
from extract import extract

HERE = os.path.dirname(os.path.abspath(__file__))


def parse_gold(text):
    lines = set()
    for part in filter(None, [p.strip() for p in text.split(";")]):
        sku, rest = part.split(" x ")
        qty, unit = rest.split()
        lines.add((sku.strip(), int(qty), unit))
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--gold", default=os.path.join(HERE, "data", "eval_gold.csv"))
    args = ap.parse_args()
    catalog = load_catalog()
    norm = lambda s: {(sku, pieces(catalog[sku], q, u)) for sku, q, u in s if sku in catalog}

    orders_ok = lines_ok = gold_total = extra = review_ok = review_total = 0
    causes = Counter()
    for row in csv.DictReader(open(args.gold, newline="", encoding="utf-8")):
        gold = norm(parse_gold(row["gold"]))
        order = extract(row["message_text"], mock=args.mock, message_id=row["message_id"])
        got = norm({(l.sku, l.qty, l.unit) for l in order.lines})
        should_review = row.get("should_review", "no") == "yes"
        correct = got == gold or (should_review and order.needs_review)
        orders_ok += correct
        lines_ok += len(got & gold)
        gold_total += len(gold)
        extra += len(got - gold)
        if should_review:
            review_total += 1
            review_ok += order.needs_review
        if not correct:
            missing = {s for s, _ in gold} - {s for s, _ in got}
            causes["missed or wrong product" if missing else "wrong quantity or unit"] += 1
            print(f"{row['message_id']}: expected {sorted(gold)} got {sorted(got)}"
                  f"{'  [sent to review: ' + order.review_reason + ']' if order.needs_review else ''}")
    n = sum(1 for _ in open(args.gold)) - 1
    print(f"\nOrder-level accuracy: {orders_ok}/{n} = {orders_ok / n:.0%}")
    print(f"Line-level accuracy:  {lines_ok}/{gold_total} = {lines_ok / gold_total:.1%}")
    print(f"Invented lines:       {extra}")
    print(f"Review cases caught:  {review_ok}/{review_total}")
    print("Failure causes:", dict(causes))


if __name__ == "__main__":
    main()
