FROM python:3.14-slim

WORKDIR /app

# Install dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src/ src/

# Create non-root user and necessary directories
RUN addgroup --system --gid 1000 app && \
    adduser --system --uid 1000 --gid 1000 app && \
    mkdir -p /app/credentials /app/data && \
    chown -R 1000:1000 /app

# Switch to non-root user
USER 1000:1000

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import os; os.kill(1, 0)" || exit 1

# Run application
CMD ["python", "-u", "-m", "src"]