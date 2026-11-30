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
COPY alembic.ini .
COPY migrations ./migrations
COPY app ./app
COPY --from=frontend /srv/app/static ./app/static

EXPOSE 8000
# Apply any new migrations, then serve.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app:create_app --factory --host 0.0.0.0 --port 8000"]
