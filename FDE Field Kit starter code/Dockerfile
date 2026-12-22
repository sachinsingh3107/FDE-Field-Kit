# Episode 18: package the service so it runs the same on any machine
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# The model runs in Ollama on the host machine:
#   docker run -e OLLAMA_HOST=http://host.docker.internal:11434 -p 8000:8000 hartwell-orders
# Offline demo without Ollama:
#   docker run -e FDE_MOCK=1 -p 8000:8000 hartwell-orders
# Config (Episode 18): review threshold from Episode 16, catalogue path, per-SKU maximum
ENV FDE_REVIEW_THRESHOLD=0.90 \
    FDE_CATALOG=/app/data/catalog.csv \
    FDE_MAX_CASES=40
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
