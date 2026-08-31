import csv

from raspberry_pi.collector import CSV_HEADER, open_log_writer, parse_lux_line, parse_main_line


def test_parse_main_line_accepts_power_telemetry():
    assert parse_main_line("128500,5.12,5.14,84.6,433.2") == (5.12, 5.14, 84.6, 433.2)


def test_parse_main_line_rejects_debug_and_invalid_values():
    assert parse_main_line("DEBUG >> Stop(D2):1") is None
    assert parse_main_line("128500,ERR,0,0,0") is None
    assert parse_main_line("128500,5.12,invalid,84.6,433.2") is None


def test_parse_lux_line():
    assert parse_lux_line("LUX,742.3") == 742.3
    assert parse_lux_line("LUX,invalid") is None
    assert parse_lux_line("128500,5.12,5.14,84.6,433.2") is None


def test_open_log_writer_creates_one_header(tmp_path):
    first_file, first_writer, path = open_log_writer("2026-08-31", tmp_path)
    first_writer.writerow(["12:00:00", 5.1, 5.2, 80, 408, 700])
    first_file.close()

    second_file, _, _ = open_log_writer("2026-08-31", tmp_path)
    second_file.close()

    with path.open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.reader(csv_file))
    assert rows[0] == CSV_HEADER
    assert len(rows) == 2
