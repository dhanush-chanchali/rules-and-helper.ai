# Stage 1: Build the React frontend
FROM node:22-slim AS frontend-build
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python backend + pre-downloaded ML models + pre-built document index
FROM python:3.13-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Install CPU-only PyTorch first to avoid pulling multi-GB CUDA wheels
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r /app/backend/requirements.txt

# Copy backend code, source PDF/tables, evaluation cases, and built frontend
COPY backend /app/backend
COPY data/source /app/data/source
COPY evaluation /app/evaluation
COPY --from=frontend-build /frontend/dist /app/frontend/dist
RUN mkdir -p /app/data/documents /app/data/chroma_db

# Pre-download embedding/reranker models and build the official document index
WORKDIR /app/backend
RUN python -m app.ingestion

# Use cached models at runtime for fast, reliable startup
ENV HF_HUB_OFFLINE=1

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
