#!/usr/bin/env python3
"""Synthetic game/simulation performance telemetry server.

The server exposes Prometheus metrics at /metrics and stores every sample in SQLite.
It uses only the Python standard library so the project is easy to run and inspect.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sqlite3
import threading
import time
from dataclasses import dataclass, asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


@dataclass
class TelemetrySample:
    timestamp: float
    scenario: str
    frame_time_ms: float
    fps: float
    cpu_frame_ms: float
    gpu_frame_ms: float
    memory_mb: float
    latency_ms: float
    hitches_total: int
    draw_calls: int
    active_entities: int
    build_id: str


class TelemetryStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=10)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS telemetry_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    scenario TEXT NOT NULL,
                    frame_time_ms REAL NOT NULL,
                    fps REAL NOT NULL,
                    cpu_frame_ms REAL NOT NULL,
                    gpu_frame_ms REAL NOT NULL,
                    memory_mb REAL NOT NULL,
                    latency_ms REAL NOT NULL,
                    hitches_total INTEGER NOT NULL,
                    draw_calls INTEGER NOT NULL,
                    active_entities INTEGER NOT NULL,
                    build_id TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp ON telemetry_samples(timestamp)")

    def insert(self, sample: TelemetrySample) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO telemetry_samples (
                    timestamp, scenario, frame_time_ms, fps, cpu_frame_ms, gpu_frame_ms,
                    memory_mb, latency_ms, hitches_total, draw_calls, active_entities, build_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sample.timestamp,
                    sample.scenario,
                    sample.frame_time_ms,
                    sample.fps,
                    sample.cpu_frame_ms,
                    sample.gpu_frame_ms,
                    sample.memory_mb,
                    sample.latency_ms,
                    sample.hitches_total,
                    sample.draw_calls,
                    sample.active_entities,
                    sample.build_id,
                ),
            )

    def count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM telemetry_samples").fetchone()
            return int(row[0])


class SimulationTelemetry:
    def __init__(self, scenario: str, store: TelemetryStore, interval_seconds: float) -> None:
        self.scenario = scenario
        self.store = store
        self.interval_seconds = interval_seconds
        self._lock = threading.Lock()
        self._sample = TelemetrySample(
            timestamp=time.time(),
            scenario=scenario,
            frame_time_ms=16.67,
            fps=60.0,
            cpu_frame_ms=8.0,
            gpu_frame_ms=10.0,
            memory_mb=1400.0,
            latency_ms=35.0,
            hitches_total=0,
            draw_calls=1800,
            active_entities=120,
            build_id="local-dev",
        )
        self._tick = 0
        self._rng = random.Random(42)
        self._stop_event = threading.Event()

    def start(self) -> threading.Thread:
        thread = threading.Thread(target=self._run, name="telemetry-generator", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        self._stop_event.set()

    def current_sample(self) -> TelemetrySample:
        with self._lock:
            return TelemetrySample(**asdict(self._sample))

    def _run(self) -> None:
        while not self._stop_event.is_set():
            sample = self._next_sample()
            with self._lock:
                self._sample = sample
            self.store.insert(sample)
            self._stop_event.wait(self.interval_seconds)

    def _next_sample(self) -> TelemetrySample:
        self._tick += 1
        t = self._tick

        if self.scenario == "cpu-bound":
            scene_complexity = 0.65 + 0.25 * math.sin(t / 14.0)
            cpu_base = 12.5
            gpu_base = 7.5
        elif self.scenario == "gpu-bound":
            scene_complexity = 0.65 + 0.25 * math.sin(t / 16.0)
            cpu_base = 8.5
            gpu_base = 13.0
        elif self.scenario == "network-heavy":
            scene_complexity = 0.45 + 0.15 * math.sin(t / 20.0)
            cpu_base = 8.0
            gpu_base = 9.5
        else:
            scene_complexity = 0.55 + 0.30 * math.sin(t / 18.0)
            cpu_base = 9.5
            gpu_base = 10.0

        hitch = 1 if self._rng.random() < 0.035 else 0
        hitch_penalty = self._rng.uniform(12.0, 35.0) if hitch else 0.0

        cpu_frame_ms = max(1.0, cpu_base + scene_complexity * 9.0 + self._rng.gauss(0.0, 0.8) + hitch_penalty * 0.55)
        gpu_frame_ms = max(1.0, gpu_base + scene_complexity * 11.0 + self._rng.gauss(0.0, 1.0) + hitch_penalty * 0.45)
        frame_time_ms = max(cpu_frame_ms, gpu_frame_ms)
        fps = min(240.0, 1000.0 / frame_time_ms)

        latency_base = 35.0 if self.scenario != "network-heavy" else 70.0
        latency_ms = max(1.0, latency_base + 10.0 * math.sin(t / 9.0) + self._rng.gauss(0.0, 4.0) + hitch_penalty * 0.25)

        memory_mb = max(400.0, self._sample.memory_mb + self._rng.uniform(-4.0, 6.0) + scene_complexity * 1.5)
        draw_calls = int(1600 + scene_complexity * 900 + self._rng.gauss(0.0, 80.0))
        active_entities = int(90 + scene_complexity * 120 + self._rng.gauss(0.0, 12.0))
        hitches_total = self._sample.hitches_total + hitch

        return TelemetrySample(
            timestamp=time.time(),
            scenario=self.scenario,
            frame_time_ms=round(frame_time_ms, 3),
            fps=round(fps, 3),
            cpu_frame_ms=round(cpu_frame_ms, 3),
            gpu_frame_ms=round(gpu_frame_ms, 3),
            memory_mb=round(memory_mb, 3),
            latency_ms=round(latency_ms, 3),
            hitches_total=hitches_total,
            draw_calls=draw_calls,
            active_entities=active_entities,
            build_id=os.getenv("BUILD_ID", "local-dev"),
        )


def prometheus_metrics(sample: TelemetrySample) -> str:
    labels = f'scenario="{sample.scenario}",build_id="{sample.build_id}"'
    metrics = [
        "# HELP game_frame_time_ms Simulated end-to-end frame time in milliseconds.",
        "# TYPE game_frame_time_ms gauge",
        f"game_frame_time_ms{{{labels}}} {sample.frame_time_ms}",
        "# HELP game_fps Simulated frames per second.",
        "# TYPE game_fps gauge",
        f"game_fps{{{labels}}} {sample.fps}",
        "# HELP game_cpu_frame_ms Simulated CPU frame time in milliseconds.",
        "# TYPE game_cpu_frame_ms gauge",
        f"game_cpu_frame_ms{{{labels}}} {sample.cpu_frame_ms}",
        "# HELP game_gpu_frame_ms Simulated GPU frame time in milliseconds.",
        "# TYPE game_gpu_frame_ms gauge",
        f"game_gpu_frame_ms{{{labels}}} {sample.gpu_frame_ms}",
        "# HELP game_memory_mb Simulated game process memory usage in megabytes.",
        "# TYPE game_memory_mb gauge",
        f"game_memory_mb{{{labels}}} {sample.memory_mb}",
        "# HELP game_latency_ms Simulated service or network latency in milliseconds.",
        "# TYPE game_latency_ms gauge",
        f"game_latency_ms{{{labels}}} {sample.latency_ms}",
        "# HELP game_hitches_total Total simulated frame hitches.",
        "# TYPE game_hitches_total counter",
        f"game_hitches_total{{{labels}}} {sample.hitches_total}",
        "# HELP game_draw_calls Simulated draw call count.",
        "# TYPE game_draw_calls gauge",
        f"game_draw_calls{{{labels}}} {sample.draw_calls}",
        "# HELP game_active_entities Simulated active entity count.",
        "# TYPE game_active_entities gauge",
        f"game_active_entities{{{labels}}} {sample.active_entities}",
    ]
    return "\n".join(metrics) + "\n"


def make_handler(simulation: SimulationTelemetry, store: TelemetryStore) -> type[BaseHTTPRequestHandler]:
    class MetricsHandler(BaseHTTPRequestHandler):
        def _send(self, status: int, content: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
            sample = simulation.current_sample()
            if self.path == "/metrics":
                self._send(200, prometheus_metrics(sample).encode("utf-8"), "text/plain; version=0.0.4")
                return

            if self.path == "/health":
                payload = {"status": "ok", "samples_stored": store.count()}
                self._send(200, json.dumps(payload).encode("utf-8"), "application/json")
                return

            if self.path in {"/", "/latest"}:
                payload: dict[str, Any] = asdict(sample)
                payload["samples_stored"] = store.count()
                self._send(200, json.dumps(payload, indent=2).encode("utf-8"), "application/json")
                return

            self._send(404, b"Not found\n", "text/plain")

        def log_message(self, format: str, *args: Any) -> None:
            return

    return MetricsHandler


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Synthetic game performance telemetry server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="data/telemetry.sqlite")
    parser.add_argument("--scenario", default=os.getenv("SIM_SCENARIO", "mixed"), choices=["mixed", "cpu-bound", "gpu-bound", "network-heavy"])
    parser.add_argument("--interval", type=float, default=float(os.getenv("SIM_INTERVAL_SECONDS", "1.0")))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    store = TelemetryStore(Path(args.db))
    simulation = SimulationTelemetry(args.scenario, store, args.interval)
    simulation.start()

    server = ThreadingHTTPServer((args.host, args.port), make_handler(simulation, store))
    print(f"Telemetry server running at http://{args.host}:{args.port}")
    print(f"Prometheus metrics: http://{args.host}:{args.port}/metrics")
    print(f"SQLite database: {args.db}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down...")
    finally:
        simulation.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
