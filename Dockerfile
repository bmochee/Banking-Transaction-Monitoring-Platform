# Multi-stage build for optimized image size
FROM python:3.10-slim as builder

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --user -r requirements.txt

# Final stage
FROM python:3.10-slim

# Set working directory
WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security (do this BEFORE copying packages)
RUN useradd -m -u 1000 banking

# Copy Python dependencies from builder to banking user's home directory
COPY --from=builder /root/.local /home/banking/.local

# Change ownership of the copied packages to banking user
RUN chown -R banking:banking /home/banking/.local

# Copy application code
COPY src/ /app/src/
COPY config/ /app/config/

# Change ownership of application code
RUN chown -R banking:banking /app

# Create directories for data, models, and logs
RUN mkdir -p /app/data/raw /app/data/cleaned /app/data/curated /app/models /app/logs && \
    chown -R banking:banking /app/data /app/models /app/logs

# Switch to non-root user
USER banking

# Make sure scripts in .local are usable for banking user
ENV PATH=/home/banking/.local/bin:$PATH

# Expose port for API
EXPOSE 8000

# Default command (can be overridden in docker-compose)
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
