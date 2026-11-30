FROM node:24-slim AS frontend
WORKDIR /srv/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
# Vite writes the build to ../app/static.
RUN npm run build

# Same Python version as CI (.github/workflows/ci.yml).
FROM python:3.12-slim

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY --from=frontend /srv/app/static ./app/static

ENV TASKBOARD_DB=/data/taskboard.db
VOLUME /data
EXPOSE 8000
# init-db drops every table, so only run it when there is no database yet.
CMD ["sh", "-c", "[ -f \"$TASKBOARD_DB\" ] || flask --app app init-db; exec gunicorn -b 0.0.0.0:8000 'app:create_app()'"]
