# Use official slim Python base image
FROM python:3.10-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    poppler-utils \
    libpoppler-cpp-dev \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    tesseract-ocr \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# Set working directory
WORKDIR /app

# Copy requirements first to use Docker cache effectively
COPY requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

# Create temp and output folders
RUN mkdir -p /app/src/tmp && chmod -R 777 /app/src/tmp
RUN mkdir -p /app/title_and_address_images && chmod -R 777 /app/title_and_address_images

# Copy project code
COPY src /app/src
COPY .env /app/.env

# Set Python path
ENV PYTHONPATH=/app/src

# Expose API port
EXPOSE 8080

# Start FastAPI server
CMD ["uvicorn", "src.fastapi_project_title_and_address_extraction:app", "--host", "0.0.0.0", "--port", "8080"]
