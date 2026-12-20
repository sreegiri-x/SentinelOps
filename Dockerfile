FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SENTINELOPS_DB=/app/data/sentinelops.db
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && groupadd -g 10001 sentinel && useradd -u 10001 -g sentinel --no-create-home sentinel && mkdir -p /app/data && chown sentinel:sentinel /app/data
COPY sentinelops ./sentinelops
COPY samples ./samples
COPY knowledge ./knowledge
COPY --from=frontend /build/dist ./frontend/dist
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "sentinelops.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
