import csv
from datetime import datetime

from raspberry_pi.collector import CSV_HEADER
from raspberry_pi.web.app import app, get_latest_data


def test_get_latest_data_returns_only_requested_tail(tmp_path):
    path = tmp_path / "2026-08-31_ina219_log.csv"
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(CSV_HEADER)
        writer.writerow(["12:00:00", 5.0, 5.1, 80, 400, 650])
        writer.writerow(["12:00:01", 5.1, 5.2, 82, 418.2, ""])
        writer.writerow(["12:00:02", 5.2, 5.3, 84, 436.8, 700])

    result = get_latest_data(
        tmp_path,
        now=datetime(2026, 8, 31, 12, 0, 2),
        max_rows=2,
    )

    assert [row["current_time"] for row in result] == ["12:00:01", "12:00:02"]
    assert result[0]["lux_lx"] is None
    assert result[1]["time_str"] == "12:00:02"


def test_health_endpoint():
    client = app.test_client()
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_root_describes_available_api():
    client = app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert response.get_json()["service"] == "plc-solar-system"
    assert response.get_json()["frontend"] == "not included in the original project files"
