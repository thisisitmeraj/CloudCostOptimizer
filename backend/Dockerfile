FROM python:3.12-slim AS base

WORKDIR /app

ARG INSTALL_AZURE_ML=false
COPY requirements*.txt ./
RUN pip install --no-cache-dir pip==26.3.1 && pip install --no-cache-dir -r requirements.txt && \
    if [ "$INSTALL_AZURE_ML" = "true" ]; then pip install --no-cache-dir -r requirements-azure-ml.txt; fi

COPY . .

RUN adduser --disabled-password --gecos '' appuser && mkdir -p /tmp/reports && chown -R appuser:appuser /app /tmp/reports
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
