#!/usr/bin/env python3
"""Serve the latest PLC/solar telemetry through a JSON API."""

from __future__ import annotations

import csv
import os
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import Flask, jsonify


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOG_DIR = PROJECT_ROOT / "data" / "logs"
LOG_DIR = Path(os.environ.get("PLC_PI_LOG_DIR", DEFAULT_LOG_DIR))
MAX_ROWS = int(os.environ.get("PLC_PI_MAX_ROWS", "50"))

app = Flask(__name__)


def get_latest_data(
    log_dir: Path | str = LOG_DIR,
    *,
    now: datetime | None = None,
    max_rows: int = MAX_ROWS,
) -> list[dict[str, Any]]:
    """Read the newest rows from today's CSV without loading the whole file."""
    date_str = (now or datetime.now()).strftime("%Y-%m-%d")
    path = Path(log_dir) / f"{date_str}_ina219_log.csv"
    if not path.exists():
        return []

    try:
        with path.open(newline="", encoding="utf-8") as csv_file:
            rows = deque(csv.DictReader(csv_file), maxlen=max_rows)
    except (OSError, csv.Error):
        app.logger.exception("Failed to read telemetry log: %s", path)
        return []

    result: list[dict[str, Any]] = []
    for row in rows:
        cleaned = {key: (value if value not in (None, "") else None) for key, value in row.items()}
        cleaned["time_str"] = cleaned.get("current_time")
        result.append(cleaned)
    return result


@app.get("/")
def index():
    return jsonify(
        {
            "service": "plc-solar-system",
            "frontend": "not included in the original project files",
            "endpoints": ["/api/data", "/api/health"],
        }
    )


@app.get("/api/data")
def data():
    return jsonify(get_latest_data())


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "log_dir": str(LOG_DIR)})


if __name__ == "__main__":
    port = int(os.environ.get("PLC_PI_WEB_PORT", "1234"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
