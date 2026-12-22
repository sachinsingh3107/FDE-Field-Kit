"""Turn a shop's message (or a voice-note transcript) into a structured order (Episode 14).

Two modes:
  --mock  a simple rule-based reader that runs offline, so you can follow the series without a model
  default calls a language model through a local Ollama server (OLLAMA_HOST, default http://localhost:11434)

Examples:
  python extract.py --mock "2 cases of the 50p digestives and 1 case of veg oil"
  python extract.py "hi, can I get 10 sugar and 5 salt please"
"""
import argparse
import json
import os
import re
import urllib.request

from catalog import load_catalog
from rules import apply
from schema import Order, OrderLine

NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "twenty": 20}
UNIT_WORDS = {"case": "case", "cases": "case", "box": "case", "boxes": "case", "dozen": "dozen",
              "strip": "strip", "strips": "strip", "single": "single", "singles": "single"}


# ------------------------------------------------------------------ mock reader
def _alias_index(catalog):
    pairs = []
    for sku, item in catalog.items():
        for alias in item["aliases"]:
            pairs.append((alias, sku))
    return sorted(pairs, key=lambda p: -len(p[0]))  # longest alias first


def _to_int(tok):
    if tok.isdigit():
        return int(tok)
    return NUMBER_WORDS.get(tok)


def _read_segment(words, catalog, index):
    """Find catalogue nicknames in one segment, then attach the nearest quantity and unit."""
    used = [False] * len(words)
    hits = []
    for alias, sku in index:
        a = alias.split()
        for i in range(len(words) - len(a) + 1):
            if words[i:i + len(a)] == a and not any(used[i:i + len(a)]):
                for k in range(i, i + len(a)):
                    used[k] = True
                hits.append((i, i + len(a), sku))
    hits.sort()
    lines = []
    for n, (start, end, sku) in enumerate(hits):
        lo = hits[n - 1][1] if n else 0
        hi = hits[n + 1][0] if n + 1 < len(hits) else len(words)
        qty, unit = None, "single"
        # numbers that are not part of a nickname, closest to this item first
        cands = [j for j in range(lo, hi) if not used[j] and _to_int(words[j]) is not None]
        cands.sort(key=lambda j: min(abs(j - start), abs(j - (end - 1))))
        if cands:
            j = cands[0]
            qty = _to_int(words[j])
            used[j] = True
            for k in (j + 1, j - 1):
                if lo <= k < hi and words[k] in UNIT_WORDS:
                    unit = UNIT_WORDS[words[k]]
                    break
        if sku.startswith("SHP-SAC") and unit == "single":
            unit = "strip"
        lines.append(OrderLine(sku=sku, qty=qty or 1, unit=unit))
    return lines


def mock_extract(message, catalog, message_id=""):
    """Deliberately simple and fully offline. Good enough to follow the episodes, not for production."""
    index = _alias_index(catalog)
    segments = re.split(r",|\.|\n|\band\b|\bplus\b|&", message.lower())
    lines = []
    for seg in segments:
        words = re.sub(r"[^\w\s]", " ", seg).split()
        if words:
            found = _read_segment(words, catalog, index)
            lines.extend(found)
    confidence = 0.95 if lines else 0.6
    return Order(message_id=message_id, lines=lines, confidence=confidence)


# ------------------------------------------------------------------ model reader
SYSTEM = """You read order messages sent by small convenience stores to a grocery wholesaler.
Messages are short and informal. Fill the JSON schema exactly. Rules:
- Use only SKUs from the catalogue. Match nicknames using the aliases given.
- unit is one of: single, dozen, case, strip (a strip of sachets).
- If the message refers to an earlier order ("same as last week", "the usual"), do not
  guess the old items: add only the new items and explain in notes.
- confidence is your probability (0 to 1) that every line is exactly right.
Return JSON only, with keys: lines (list of {sku, qty, unit}), notes, confidence."""


def model_extract(message, catalog, message_id=""):
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    if not host.startswith("http"):
        host = "http://" + host
    host = host.replace("0.0.0.0", "localhost")  # a server bind address, not one a client can reach
    cat = [{"sku": s, "product": i["product"], "pack": i["pack"], "price_pence": i["price"],
            "aliases": i["aliases"]} for s, i in catalog.items()]
    body = {
        "model": os.environ.get("FDE_MODEL", "qwen2.5:3b"),
        "stream": False,
        "format": "json",
        "options": {"num_predict": 800},
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": "Catalogue:\n" + json.dumps(cat, ensure_ascii=False)
                      + "\n\nMessage:\n" + message}],
    }
    req = urllib.request.Request(host + "/api/chat", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        resp = json.loads(r.read().decode("utf-8"))
    raw = resp["message"]["content"].strip()
    raw = raw[raw.find("{"): raw.rfind("}") + 1]
    data = json.loads(raw)
    return Order(message_id=message_id, lines=[OrderLine(**l) for l in data.get("lines", [])],
                 notes=data.get("notes", ""), confidence=float(data.get("confidence", 0)))


def extract(message, mock=False, message_id="", catalog=None):
    catalog = catalog or load_catalog()
    order = (mock_extract if mock else model_extract)(message, catalog, message_id)
    return apply(order, message, catalog)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("message")
    p.add_argument("--mock", action="store_true", help="offline rule-based reader, no model needed")
    args = p.parse_args()
    print(extract(args.message, mock=args.mock).model_dump_json(indent=2))
