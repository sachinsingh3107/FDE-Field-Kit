# FDE Field Kit: starter code

Starter code for the build episodes of Forward Deployed: Zero to FDE (Fork Labs). It turns informal order messages from the fictional client Hartwell Distribution into structured orders, checks them with validation rules, scores them against a labelled eval set, and serves them through a small web service.

All data is synthetic. Hartwell Distribution and Northlight AI are fictional.

## Files

| File | Episode | What it does |
| --- | --- | --- |
| schema.py | 14 | The order schema: lines of SKU, quantity and unit (single, dozen, case, strip) |
| catalog.py | 14 | Loads the catalogue and the nicknames shopkeepers use |
| extract.py | 14 | Message to order, with a language model or an offline mock reader |
| rules.py | 14, 16, 20 | Validation rules and the review threshold |
| evaluate.py | 15 | Order-level and line-level accuracy on the eval set |
| app.py | 18 | Web service with a health check, logging, retries and duplicate protection |
| Dockerfile | 18 | Packages the service |
| data/ | all | catalog.csv, messages.csv, eval_gold.csv |

## Quick start (no API key needed)

```
pip install -r requirements.txt
python extract.py --mock "2 cases of the 50p digestives and 1 case of veg oil"
python evaluate.py --mock
FDE_MOCK=1 uvicorn app:app --port 8000
```

## With a language model

```
export ANTHROPIC_API_KEY=your_key
export FDE_MODEL=claude-sonnet-5-5      # any model name your account supports
python extract.py "hi, can I get 10 sugar and 5 salt please"
python evaluate.py
```

## With Docker

```
docker build -t hartwell-orders .
docker run -e FDE_MOCK=1 -p 8000:8000 hartwell-orders
curl localhost:8000/health
curl -X POST localhost:8000/orders -H "Content-Type: application/json" -d '{"message_id": "M01", "retailer": "Shaw\u0027s Corner Shop", "text": "2 cases of the 50p digestives and 1 case of veg oil"}'
```

## Things to try

- Episode 15: run evaluate.py in both modes and compare failure causes
- Episode 14: try "400 cases of plain flour" and watch rule 2 send it to review
- Episode 16: change FDE_REVIEW_THRESHOLD and watch how many orders go to review
- Episode 20: call rules.apply with price_rule_on=False on "50p digestives 12 cases" and a BIS-DIG-FAM line, then with it on
- Add your own messages to data/eval_gold.csv, including ones that should go to review

The mock reader is deliberately simple. It exists so you can follow the episodes offline, and it fails on messages like M05 ("the 50p biscuits") where the nickname is not in the catalogue. That failure is a useful thing to look at.
