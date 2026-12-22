"""A small web service around the extractor (Episode 18).

Run locally:   uvicorn app:app --port 8000
Health check:  curl localhost:8000/health
Send an order: curl -X POST localhost:8000/orders -H "Content-Type: application/json" \
                 -d '{"message_id": "M01", "retailer": "Shaw\u0027s Corner Shop", "text": "2 cases of the 50p digestives and 1 case of veg oil"}'
Set FDE_MOCK=1 to run without Ollama.
"""
import logging
import os
import time

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from catalog import load_catalog
from extract import extract

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("hartwell-orders")

MOCK = os.environ.get("FDE_MOCK", "0") == "1"
CATALOG = load_catalog()
SEEN = {}  # message_id -> order; a retry with the same ID never creates a second order

app = FastAPI(title="Hartwell order intake (FDE series starter)")


class Incoming(BaseModel):
    message_id: str
    retailer: str = ""
    text: str


@app.get("/health")
def health():
    return {"status": "OK", "mock": MOCK, "catalog_items": len(CATALOG)}


@app.post("/orders")
def create_order(msg: Incoming):
    if msg.message_id in SEEN:
        log.info("duplicate message_id=%s, returning existing draft", msg.message_id)
        return SEEN[msg.message_id]
    for attempt in range(3):  # safe retries: same input, same message ID
        try:
            order = extract(msg.text, mock=MOCK, message_id=msg.message_id, catalog=CATALOG)
            break
        except Exception as exc:  # model timeout, network error, bad JSON
            log.warning("message_id=%s attempt=%d failed: %s", msg.message_id, attempt + 1, exc)
            time.sleep(2 ** attempt)
    else:
        raise HTTPException(status_code=503, detail="extraction failed, send to manual entry")
    order.retailer = msg.retailer
    SEEN[msg.message_id] = order.model_dump()
    log.info("message_id=%s lines=%d confidence=%.2f needs_review=%s",
             msg.message_id, len(order.lines), order.confidence, order.needs_review)
    return SEEN[msg.message_id]
