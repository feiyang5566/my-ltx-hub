FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    LTX_DB=/data/ltx_catalog.sqlite \
    LTX_DELAY=0.6 \
    LTX_API_DELAY=3.5 \
    LTX_AUTO_SYNC_INTERVAL=86400

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY run.py ./
COPY ltx_catalog ./ltx_catalog
COPY ltx_api_client.py ./ltx_api_client.py

VOLUME ["/data"]
EXPOSE 8000

CMD ["python", "run.py", "serve", "--host", "0.0.0.0", "--port", "8000"]
