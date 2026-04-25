#!/usr/bin/env python3
"""Export stored SQLite telemetry samples to CSV."""
from __future__ import annotations

import argparse
import csv
import sqlite3
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Export telemetry SQLite database to CSV")
    parser.add_argument("--db", default="data/telemetry.sqlite")
    parser.add_argument("--out", default="data/telemetry_export.csv")
    args = parser.parse_args()

    db_path = Path(args.db)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn, out_path.open("w", newline="", encoding="utf-8") as f:
        rows = conn.execute(
            """
            SELECT timestamp, scenario, frame_time_ms, fps, cpu_frame_ms, gpu_frame_ms,
                   memory_mb, latency_ms, hitches_total, draw_calls, active_entities, build_id
            FROM telemetry_samples
            ORDER BY timestamp
            """
        )
        writer = csv.writer(f)
        writer.writerow([
            "timestamp", "scenario", "frame_time_ms", "fps", "cpu_frame_ms", "gpu_frame_ms",
            "memory_mb", "latency_ms", "hitches_total", "draw_calls", "active_entities", "build_id"
        ])
        writer.writerows(rows)

    print(f"Exported telemetry to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
