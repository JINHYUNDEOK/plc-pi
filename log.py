#라즈베리파이 로그 출력 B/C
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import time
import csv
import os
import glob
import threading
import signal
from datetime import datetime
from contextlib import closing

# pyserial 라이브러리 확인
try:
    import serial
    from serial.tools import list_ports
except ImportError:
    print("Error: pyserial not found. Install: pip install pyserial")
    sys.exit(1)

# 설정 변수
BAUD = 115200
LOG_DIR = "./logs"
PRINT_INTERVAL = 1.0
RECONNECT_WAIT = 3.0

stop_event = threading.Event()
latest_lux = None
latest_lux_ts = 0.0


# 시리얼 포트 찾기
def find_arduino_port(preferred=None):
    """연결된 포트 탐색"""
    if preferred and os.path.exists(preferred):
        return preferred

    candidates = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
    if not candidates:
        ports = [p.device for p in list_ports.comports()]
        candidates = [p for p in ports if ("ttyacm" in p.lower() or "ttyusb" in p.lower())]

    return candidates[0] if candidates else None


# CSV 파일 관리
def open_log_writer(date_str):
    """오늘 날짜의 CSV 파일을 열거나 생성"""
    os.makedirs(LOG_DIR, exist_ok=True)
    path = os.path.join(LOG_DIR, f"{date_str}_ina219_log.csv")
    newfile = not os.path.exists(path)

    fh = open(path, "a", newline="", encoding="utf-8")
    w = csv.writer(fh)

    if newfile:
        w.writerow(["current_time", "bus_voltage_V", "load_voltage_V", "current_mA", "power_mW", "lux_lx"])
        fh.flush()

    return fh, w, path


# 데이터 파싱
def parse_main_line(line):
    """전력 데이터 문자열을 분해"""
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != 5: return None
    if parts[1].upper() == "ERR": return None
    try:
        bus = float(parts[1])
        load = float(parts[2])
        curr = float(parts[3])
        pwr = float(parts[4])
        return bus, load, curr, pwr
    except ValueError:
        return None

def parse_lux_line(line):
    """조도 데이터 문자열을 분해"""
    if not line.startswith("LUX,"): return None
    try:
        return float(line.split(",", 1)[1].strip())
    except ValueError: return None


# 메인 루프 (데이터 수집) 
def serial_reader_loop(port_hint=None, show_raw=False):
    global latest_lux, latest_lux_ts

    current_date = datetime.now().strftime("%Y-%m-%d")
    csv_file, csv_writer, _ = open_log_writer(current_date)
    last_print = 0.0

    while not stop_event.is_set():
        port = find_arduino_port(port_hint)
        if not port:
            time.sleep(RECONNECT_WAIT)
            continue

        print(f"연결됨: {port}")
        
        try:
            with closing(serial.Serial(port, BAUD, timeout=2.0)) as ser:
                time.sleep(2.0)  # 아두이노 리셋 대기
                ser.reset_input_buffer()
                
                while not stop_event.is_set():
                    raw = ser.readline().decode("utf-8", errors="ignore").strip()
                    if not raw: continue

                    # 1. 조도 데이터 처리
                    lux_val = parse_lux_line(raw)
                    if lux_val is not None:
                        latest_lux = lux_val
                        latest_lux_ts = time.time()
                        continue

                    # 2. 전력 데이터 처리
                    data = parse_main_line(raw)
                    if data is None: continue

                    now_str = datetime.now().strftime("%H:%M:%S")
                    bus_v, load_v, curr_ma, pwr_mw = data

                    # 날짜 변경 시 파일 교체
                    new_date = datetime.now().strftime("%Y-%m-%d")
                    if new_date != current_date:
                        csv_file.close()
                        csv_file, csv_writer, _ = open_log_writer(new_date)
                        current_date = new_date

                    # 조도 값 매칭 (10초 이내 유효)
                    if latest_lux is not None and (time.time() - latest_lux_ts) < 10.0:
                        lux_to_log = latest_lux
                    else:
                        lux_to_log = ""

                    # 3. 파일 저장
                    csv_writer.writerow([now_str, bus_v, load_v, curr_ma, pwr_mw, lux_to_log])
                    csv_file.flush()

                    # 4. 화면 출력 (1초 간격)
                    if time.time() - last_print >= PRINT_INTERVAL:
                        last_print = time.time()

                        if pwr_mw >= 1000.0: p_val, unit = (pwr_mw / 1000.0), "W"
                        elif pwr_mw >= 1.0: p_val, unit = pwr_mw, "mW"
                        else: p_val, unit = (pwr_mw * 1000.0), "uW"

                        lux_disp = f"{lux_to_log:.1f} lx" if isinstance(lux_to_log, float) else "--"
                        
                        print(
                            f"시간: [{now_str}] | 패널 전압: {bus_v:.3f} V | 부하 전압: {load_v:.3f} V | "
                            f"패널 생산전류: {curr_ma:.3f} mA | 패널 생산전력: {p_val:.3f} {unit} | 조도: {lux_disp}"
                        )

        except Exception as e:
            print(f"오류: {e}")
            time.sleep(RECONNECT_WAIT)

# 종료 처리 및 실행 
def handle_sig(sig, frame):
    stop_event.set()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("-p", "--port")
    parser.add_argument("--raw", action="store_true")
    args = parser.parse_args()
    
    signal.signal(signal.SIGINT, handle_sig)
    signal.signal(signal.SIGTERM, handle_sig)

    th = threading.Thread(target=serial_reader_loop, kwargs={"port_hint": args.port, "show_raw": args.raw}, daemon=True)
    th.start()
    
    stop_event.wait()
    th.join(timeout=2.0)