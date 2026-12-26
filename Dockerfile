FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

# Default command runs Railway Service A (FastAPI).
# Override start command for Railway Service B (1 replica):
#   python -m app.worker.scheduler
CMD ["sh", "-c", "uvicorn app.fastapi_app:app --host 0.0.0.0 --port ${PORT:-8000}"]
