FROM python:3.11-slim

WORKDIR /app
COPY src/ ./src/
RUN mkdir -p /app/data

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

CMD ["python", "src/metrics_server.py", "--host", "0.0.0.0", "--port", "8000", "--db", "/app/data/telemetry.sqlite"]
