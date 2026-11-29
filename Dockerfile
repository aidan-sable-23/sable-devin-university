FROM python:3.12-slim

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app

ENV TASKBOARD_DB=/data/taskboard.db
EXPOSE 8000
CMD ["sh", "-c", "flask --app app init-db && gunicorn -b 0.0.0.0:8000 'app:create_app()'"]
