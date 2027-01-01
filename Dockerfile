FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install lightweight CPU/ONNX runtime dependencies by default.
# To use the full PyTorch DeBERTa-v2 detector instead, pass:
#   docker build --build-arg REQUIREMENTS_FILE=requirements.txt .
ARG REQUIREMENTS_FILE=requirements-render.txt
COPY requirements.txt requirements-render.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r "${REQUIREMENTS_FILE}"

COPY . .

# Fetch the pinned compact AI-text detector.
RUN python scripts/download_detector.py

# Persistent storage directories (mount volumes in docker-compose.yml)
RUN mkdir -p /app/data /app/storage

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)" || exit 1

CMD ["uvicorn", "ai_detector_api:app", "--host", "0.0.0.0", "--port", "8000"]
