FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MINE_AI_API_MODEL=/app/models/large/synthetic_model2_cnn_int8.tflite \
    MINE_AI_API_META=/app/models/large/synthetic_model2_meta.json

WORKDIR /app
COPY requirements-api.txt ./requirements-api.txt
RUN pip install --no-cache-dir -r requirements-api.txt

COPY config.py features.py ./
COPY api ./api
COPY models/benchmarks/large/synthetic_model2_cnn_int8.tflite ./models/large/
COPY models/benchmarks/large/synthetic_model2_meta.json ./models/large/

CMD ["sh", "-c", "uvicorn api.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
