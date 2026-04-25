# Grafana Game / Simulation Performance Dashboard

A Dockerized telemetry dashboard that simulates game/runtime performance data, exposes Prometheus metrics, stores samples in SQLite, and visualizes frame time, FPS, CPU/GPU frame time, memory, latency, hitches, draw calls, and active entities in Grafana.

This project is designed to demonstrate Python automation, performance telemetry, metrics collection, SQLite storage, Prometheus scraping, and Grafana visualization.

## Architecture

```text
Python telemetry server -> /metrics endpoint -> Prometheus -> Grafana dashboard
                         -> SQLite storage -> CSV export script
```

## Metrics generated

- `game_fps`
- `game_frame_time_ms`
- `game_cpu_frame_ms`
- `game_gpu_frame_ms`
- `game_memory_mb`
- `game_latency_ms`
- `game_hitches_total`
- `game_draw_calls`
- `game_active_entities`

## Run with Docker Compose

```bash
docker compose up --build
```

Open:

- Grafana: <http://localhost:3000>
- Prometheus: <http://localhost:9090>
- Telemetry JSON: <http://localhost:8000/latest>
- Prometheus metrics: <http://localhost:8000/metrics>

Grafana login:

```text
username: admin
password: admin
```

The dashboard is provisioned automatically under the folder `Game Performance`.

## Run the Python telemetry server without Docker

```bash
python3 src/metrics_server.py --host 127.0.0.1 --port 8000 --scenario mixed --db data/telemetry.sqlite
```

Available scenarios:

```text
mixed
cpu-bound
gpu-bound
network-heavy
```

## Export SQLite telemetry to CSV

After running the telemetry server:

```bash
python3 src/export_telemetry.py --db data/telemetry.sqlite --out data/telemetry_export.csv
```

## Example resume bullet after you run it

Do not claim numbers until you run the project and capture your own dashboard screenshots/results.

> Built a Dockerized Python performance telemetry dashboard that simulates game/runtime metrics, stores samples in SQLite, exposes Prometheus metrics, and visualizes FPS, frame time, CPU/GPU timing, latency, memory, and hitches in Grafana.

## Suggested screenshots for GitHub README

1. Grafana dashboard showing FPS, frame time, and CPU/GPU frame timing.
2. Prometheus targets page showing the telemetry service as healthy.
3. `/metrics` endpoint output.
4. CSV export from SQLite telemetry data.

## Possible extensions

- Add alerts when frame time exceeds 33.3 ms.
- Import benchmark CSV/JSON from the C++ project and visualize it.
- Add scenario comparison dashboards for CPU-bound vs GPU-bound workloads.
- Add a small game-loop simulator that reads real benchmark output.
