FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    IRE_HTTP_BIND=0.0.0.0 IRE_HTTP_PORT=8080 IRE_DB_PATH=/data/players.json
WORKDIR /srv/ire
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt \
    && mkdir /data && chown 10001:10001 /data
COPY . .
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=4s --start-period=10s --retries=3 \
 CMD ["python", "-c", "import urllib.request as u; assert u.urlopen('http://127.0.0.1:8080/healthz',timeout=3).status == 200"]
CMD ["python", "ire_server.py"]
