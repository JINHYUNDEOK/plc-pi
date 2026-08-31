#!/usr/bin/env python3
"""Collect Arduino serial telemetry into one CSV file per day."""

from __future__ import annotations

import argparse
import csv
import glob
import os
import signal
import sys
import threading
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # Parser tests can run before Raspberry Pi dependencies are installed.
    serial = None
    list_ports = None


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOG_DIR = PROJECT_ROOT / "data" / "logs"
LOG_DIR = Path(os.environ.get("PLC_PI_LOG_DIR", DEFAULT_LOG_DIR))
BAUD = int(os.environ.get("PLC_PI_SERIAL_BAUD", "115200"))
PRINT_INTERVAL = 1.0
RECONNECT_WAIT = 3.0
CSV_HEADER = [
    "current_time",
    "bus_voltage_V",
    "load_voltage_V",
    "current_mA",
    "power_mW",
    "lux_lx",
]

stop_event = threading.Event()
latest_lux: float | None = None
latest_lux_ts = 0.0


def find_arduino_port(preferred: str | None = None) -> str | None:
    """Return an explicitly selected port or the first common Arduino serial port."""
    if preferred:
        return preferred

    candidates = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
    if not candidates and list_ports is not None:
        ports = [port.device for port in list_ports.comports()]
        candidates = [
            port for port in ports if "ttyacm" in port.lower() or "ttyusb" in port.lower()
        ]
    return candidates[0] if candidates else None


def open_log_writer(
    date_str: str,
    log_dir: Path | str = LOG_DIR,
) -> tuple[TextIO, Any, Path]:
    """Open a daily CSV file and write its header when it is new."""
    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{date_str}_ina219_log.csv"
    is_new = not path.exists() or path.stat().st_size == 0

    csv_file = path.open("a", newline="", encoding="utf-8")
    writer = csv.writer(csv_file)
    if is_new:
        writer.writerow(CSV_HEADER)
        csv_file.flush()
    return csv_file, writer, path


def parse_main_line(line: str) -> tuple[float, float, float, float] | None:
    """Parse millis,bus_V,load_V,current_mA,power_mW telemetry."""
    parts = [part.strip() for part in line.split(",")]
    if len(parts) != 5 or parts[1].upper() == "ERR":
        return None
    try:
        bus_v, load_v, current_ma, power_mw = (float(value) for value in parts[1:])
        return bus_v, load_v, current_ma, power_mw
    except ValueError:
        return None


def parse_lux_line(line: str) -> float | None:
    """Parse LUX,lux_lx telemetry."""
    if not line.startswith("LUX,"):
        return None
    try:
        return float(line.split(",", 1)[1].strip())
    except ValueError:
        return None


def serial_reader_loop(port_hint: str | None = None, show_raw: bool = False) -> None:
    global latest_lux, latest_lux_ts

    if serial is None:
        raise RuntimeError("pyserial is required; run: pip install -r requirements.txt")

    current_date: str | None = None
    csv_file: TextIO | None = None
    csv_writer = None
    last_print = 0.0

    try:
        while not stop_event.is_set():
            port = find_arduino_port(port_hint)
            if not port:
                print("Arduino serial port not found; retrying...", flush=True)
                stop_event.wait(RECONNECT_WAIT)
                continue

            print(f"Connected: {port}", flush=True)
            try:
                with closing(serial.Serial(port, BAUD, timeout=2.0)) as serial_port:
                    time.sleep(2.0)
                    serial_port.reset_input_buffer()

                    while not stop_event.is_set():
                        raw = serial_port.readline().decode("utf-8", errors="ignore").strip()
                        if not raw:
                            continue
                        if show_raw:
                            print(f"RAW: {raw}")

                        lux_value = parse_lux_line(raw)
                        if lux_value is not None:
                            latest_lux = lux_value
                            latest_lux_ts = time.time()
                            continue

                        data = parse_main_line(raw)
                        if data is None:
                            continue

                        new_date = datetime.now().strftime("%Y-%m-%d")
                        if new_date != current_date:
                            if csv_file is not None:
                                csv_file.close()
                            csv_file, csv_writer, _ = open_log_writer(new_date)
                            current_date = new_date

                        now_str = datetime.now().strftime("%H:%M:%S")
                        bus_v, load_v, current_ma, power_mw = data
                        lux_to_log: float | str = (
                            latest_lux
                            if latest_lux is not None and time.time() - latest_lux_ts < 10.0
                            else ""
                        )

                        assert csv_writer is not None and csv_file is not None
                        csv_writer.writerow(
                            [now_str, bus_v, load_v, current_ma, power_mw, lux_to_log]
                        )
                        csv_file.flush()

                        if time.time() - last_print >= PRINT_INTERVAL:
                            last_print = time.time()
                            if power_mw >= 1000.0:
                                power_value, unit = power_mw / 1000.0, "W"
                            elif power_mw >= 1.0:
                                power_value, unit = power_mw, "mW"
                            else:
                                power_value, unit = power_mw * 1000.0, "uW"

                            lux_display = (
                                f"{lux_to_log:.1f} lx"
                                if isinstance(lux_to_log, float)
                                else "--"
                            )
                            print(
                                f"[{now_str}] bus={bus_v:.3f} V | load={load_v:.3f} V | "
                                f"current={current_ma:.3f} mA | power={power_value:.3f} {unit} | "
                                f"lux={lux_display}",
                                flush=True,
                            )
            except (OSError, serial.SerialException) as exc:
                print(f"Serial error: {exc}; reconnecting...", file=sys.stderr, flush=True)
                stop_event.wait(RECONNECT_WAIT)
    finally:
        if csv_file is not None:
            csv_file.close()


def handle_signal(_signal_number, _frame) -> None:
    stop_event.set()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-p", "--port", help="Serial port, for example /dev/ttyACM0")
    parser.add_argument("--raw", action="store_true", help="Print every received serial line")
    args = parser.parse_args()

    if serial is None:
        parser.error("pyserial is not installed; run: pip install -r requirements.txt")

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    stop_event.clear()
    serial_reader_loop(port_hint=args.port, show_raw=args.raw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
