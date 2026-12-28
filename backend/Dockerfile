FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml .
COPY --chown=10001:10001 app ./app
COPY --chown=10001:10001 alembic ./alembic
COPY --chown=10001:10001 alembic.ini .
COPY --chown=10001:10001 scripts ./scripts
RUN pip install --no-cache-dir .
USER 10001:10001
EXPOSE 8000
# Render injects PORT (normally 10000). Oracle Compose leaves it unset, so the app keeps port 8000 there.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
