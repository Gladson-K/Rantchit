FROM python:3.11-slim

WORKDIR /app

# Install runtime and build dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev curl && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code and migrations
COPY app ./app
COPY scripts ./scripts
COPY alembic.ini .
COPY alembic ./alembic
COPY docker-entrypoint.sh /usr/local/bin/rantchit-entrypoint
RUN chmod +x /usr/local/bin/rantchit-entrypoint

EXPOSE 8000

ENTRYPOINT ["/usr/local/bin/rantchit-entrypoint"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]