FROM python:3.12-slim

ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL}
WORKDIR /app
COPY services/api /app
COPY services/simulator /simulator
COPY services/anomaly /anomaly
RUN pip install --no-cache-dir --timeout 180 --retries 5 /simulator /anomaly \
    && pip install --no-cache-dir --timeout 180 --retries 5 ".[test]"
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
ENV ANOMALY_MODEL_PATH=/data/cnc-iforest.joblib
EXPOSE 8000
CMD ["sh", "-c", "if [ ! -f \"$ANOMALY_MODEL_PATH\" ]; then python -m cnciq_anomaly.train --output \"$ANOMALY_MODEL_PATH\"; fi && alembic upgrade head && uvicorn cnciq_api.main:app --host 0.0.0.0 --port 8000"]
