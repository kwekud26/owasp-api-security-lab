FROM python:3.14-alpine

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv/lab
RUN apk upgrade --no-cache \
    && addgroup -g 10001 lab && adduser -D -H -u 10001 -G lab lab \
    && mkdir /srv/lab/data && chown lab:lab /srv/lab/data
COPY requirements.txt constraints.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip==26.3 \
    && python -m pip install -r requirements.txt \
    && python -m pip check
# The application and migrations do not require a runtime package installer.
RUN python -m pip uninstall -y pip
COPY alembic.ini ./
COPY app ./app
COPY migrations ./migrations
COPY scripts/seed_database.py ./scripts/seed_database.py
ENV LAB_DATABASE_URL=sqlite:////srv/lab/data/helpdesk.sqlite3
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=4 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).close()"]
CMD ["sh", "-c", "python -m alembic upgrade head && exec python -m uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000 --no-access-log --no-proxy-headers --no-server-header"]
