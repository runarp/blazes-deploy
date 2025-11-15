FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
# Using lighter versions for faster builds on Mac
# Pin numpy to <2.0 to avoid compatibility issues
RUN pip install --no-cache-dir \
    "numpy<2.0" \
    fastapi==0.104.1 \
    uvicorn[standard]==0.24.0 \
    sentence-transformers==2.2.2 \
    torch==2.1.0 \
    transformers==4.35.0

# Copy server code
COPY server.py .

# Expose port
EXPOSE 8080

# Run server
CMD ["python", "server.py"]

