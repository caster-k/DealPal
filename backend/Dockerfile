FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app/backend
COPY backend/requirements-production.txt ./
COPY backend/requirements-tested.txt ./
RUN pip install --no-cache-dir --upgrade pip==26.2 setuptools==84.1.0 \
    && pip install --no-cache-dir -c requirements-tested.txt -r requirements-production.txt \
    && useradd --uid 10001 --create-home app
COPY backend/app ./app
COPY database /app/database
COPY docs/sources.json /app/docs/sources.json
COPY scripts/smoke_deployment.py /app/scripts/smoke_deployment.py
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-proxy-headers", "--limit-concurrency", "64", "--timeout-keep-alive", "5"]

