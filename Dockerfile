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
    mkdir -p /app/credentials && \
    chown -R 1000:1000 /app

# Switch to non-root user
USER 1000:1000

# Build information shown by /hallo (set by CI; local builds report "dev")
ARG APP_VERSION=dev
ARG GIT_SHA=
ARG BUILD_DATE=
ENV POLLENDAR_VERSION=${APP_VERSION} \
    POLLENDAR_COMMIT=${GIT_SHA} \
    POLLENDAR_BUILD_DATE=${BUILD_DATE}

# Run application
CMD ["python", "-u", "-m", "src"]