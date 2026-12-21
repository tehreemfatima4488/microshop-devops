FROM python:3.12-slim

WORKDIR /app

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# Version is shown in /health and used for the rolling-update demo
ARG VERSION=v1
ENV APP_VERSION=$VERSION

# Run as a non-root user for security
RUN useradd -m appuser
USER appuser

EXPOSE 5001

CMD ["gunicorn", "-w", "1", "--threads", "4", "-b", "0.0.0.0:5001", "app:app"]
