FROM python:3.11-slim

# Install system dependencies (ffmpeg for media processing, and build tools)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ffmpeg \
       build-essential \
       curl \
       ca-certificates \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && update-ca-certificates

WORKDIR /app

# Prevent Python from writing .pyc files and enable unbuffered logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Copy requirements and install
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy application code
COPY app /app/app

# Expose port
EXPOSE 8000

# Default environment values suitable for docker network
ENV DATABASE_URL=postgresql://tpot_radio:password@db:5432/tpot_radio \
    REDIS_URL=redis://redis:6379 \
    API_V1_PREFIX=/api/v1

# Create media directories inside container
RUN mkdir -p /app/media/downloads /app/media/streams /app/media/branding /app/media/sources

# Start the FastAPI app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]



