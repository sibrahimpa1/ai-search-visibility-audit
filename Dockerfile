FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi==0.128.8" "uvicorn==0.39.0" \
 && useradd --system --uid 10001 --create-home sightline \
 && mkdir -p /app/var && chown sightline /app/var
COPY sightline ./sightline
ENV PYTHONUNBUFFERED=1 SIGHTLINE_SERVICE=1 SIGHTLINE_DB=/app/var/service.db
USER sightline
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/readyz', timeout=2)"
CMD ["uvicorn", "sightline.api:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "20"]
