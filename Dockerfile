# TruyenCuaToi Reader - 24/7 Cloud Backend Container
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    ENV=production

WORKDIR /app

# Install system dependencies for web scraping & SSL
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend code, data, frontend, and entrypoint
COPY backend ./backend
COPY frontend ./frontend
COPY run.py .

# Expose default port (overridden by $PORT on Render/Koyeb/Fly.io)
EXPOSE 8000

# Start server
CMD ["python", "run.py"]
