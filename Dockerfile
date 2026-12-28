FROM python:3.11-slim

LABEL com.azure.containerizationassist.createdby="Pradeep"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code and set ownership to non-root user
# Create a non-root user with UID 10001 and set as the current user
# Ensure the application files are owned by this user
COPY --chown=10001:10001 . .
RUN useradd --create-home --uid 10001 appuser

EXPOSE 8000

# # Set up health check for the application
# HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz/')"]

# Switch to non-root user for running the application
USER appuser

# Run the application with Gunicorn using the non-root user
CMD ["gunicorn", "app.main:app", "--worker-class", "uvicorn.workers.UvicornWorker", "--workers", "4", "--bind", "0.0.0.0:8000", "--config", "gunicorn_conf.py", "--preload"]