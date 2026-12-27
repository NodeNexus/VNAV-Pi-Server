FROM node:24-alpine AS page
WORKDIR /page
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.13-slim
# ps, free, uptime, ip and ss for the page "Commands"
RUN apt-get update && apt-get install -y --no-install-recommends procps iproute2 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action ignore -r requirements.txt
COPY backend/app ./app
COPY --from=page /page/dist ./web
RUN python -m compileall -q app
ENV WEB_DIR=/srv/web DATA_DIR=/data PYTHONUNBUFFERED=1
EXPOSE 3050
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT') or 3050}/api/health\", timeout=4)"]
CMD ["python", "-m", "app"]
