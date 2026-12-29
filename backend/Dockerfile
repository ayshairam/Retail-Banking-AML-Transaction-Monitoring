# CBA demo API (FastAPI). Includes an optional PySpark runtime (Java + pyspark) for the big-data ETL job.
#   docker build --build-arg INSTALL_SPARK=false ./backend   # smaller image without Spark
# Java 21 runtime for PySpark, copied from the official Eclipse Temurin image (no apt repositories needed).
FROM eclipse-temurin:21-jre AS java

FROM python:3.12-slim AS base
ARG INSTALL_SPARK=true
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    SPARK_LOCAL_IP=127.0.0.1 SPARK_OUTPUT_DIR=/app/storage/spark DATA_DIR=/data
WORKDIR /app

# Java runtime for PySpark 4 (needs Java 17 or 21). Copied even when INSTALL_SPARK=false (about 50 MB compressed);
# the Spark status endpoint then reports that PySpark itself is not installed.
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk PATH="/opt/java/openjdk/bin:${PATH}"

COPY requirements.txt requirements-spark.txt ./
RUN pip install -r requirements.txt && if [ "$INSTALL_SPARK" = "true" ]; then pip install -r requirements-spark.txt; fi
COPY app ./app
COPY scripts ./scripts
# Non-root user; storage is the only writable path (mount a volume or use S3).
RUN useradd --create-home --uid 10001 sentinel && mkdir -p /app/storage/spark /app/storage/evidence && chown -R sentinel /app/storage
USER sentinel
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health').status==200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
