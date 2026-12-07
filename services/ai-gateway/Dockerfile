FROM python:3.12-slim
ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir --timeout 180 --retries 5 .
USER 10001:10001
EXPOSE 8001
CMD ["uvicorn", "cnciq_ai.main:app", "--host", "0.0.0.0", "--port", "8001"]
