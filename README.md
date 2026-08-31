# PLC Solar Tracking System

PLC의 운전 신호와 Arduino 기반 태양광 추적 장치를 연결하고, Raspberry Pi에서 발전 데이터를 수집하는 프로젝트입니다.

## 시스템 구성

```mermaid
flowchart LR
    PLC[PLC X0 / X1] --> ISO[PC817 절연 입력]
    ISO --> UNO[Arduino Uno]
    LUX[BH1750 조도 센서] --> UNO
    POWER[INA219 전력 센서] --> UNO
    UNO --> SERVO[태양광 패널 서보]
    UNO --> LCD[20x4 I2C LCD]
    UNO -->|USB Serial 115200| PI[Raspberry Pi]
    PI --> CSV[일별 CSV 로그]
    CSV --> API[Flask 데이터 API]
```

PLC 정지·가동 신호는 PC817을 거쳐 Arduino D2·D3에 Active LOW로 입력됩니다. Arduino는 밝기를 스캔해 최적 패널 각도를 찾고 전압·전류·전력·조도를 직렬 포트로 전송합니다. Raspberry Pi는 이를 일별 CSV로 저장하며, Flask 코드는 최근 측정값을 JSON으로 제공합니다. 원본 자료에는 대시보드용 HTML이 포함되어 있지 않습니다.

## 저장소 구조

```text
arduino/plc_pi_uno/          Arduino Uno 펌웨어
raspberry_pi/collector.py    USB 직렬 데이터 수집기
raspberry_pi/web/            Flask 데이터 API
data/logs/                   실행 중 생성되는 CSV 위치
docs/                        배선, 프로토콜, 설치 문서
tests/                       Python 파서와 웹 API 테스트
```

## 빠른 실행

### 1. Arduino

Arduino IDE에서 [`arduino/plc_pi_uno/plc_pi_uno.ino`](arduino/plc_pi_uno/plc_pi_uno.ino)를 열고 다음 라이브러리를 설치한 뒤 Uno에 업로드합니다.

- `INA219_WE`
- `LiquidCrystal I2C`
- `BH1750`
- `Servo`

### 2. Raspberry Pi

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
sudo usermod -aG dialout "$USER"
```

그룹 변경을 적용하려면 로그아웃 후 다시 로그인합니다. 이어서 터미널 두 개에서 실행합니다.

```bash
python raspberry_pi/collector.py
python raspberry_pi/web/app.py
```

`http://<Raspberry-Pi-IP>:1234/api/data`에서 최근 측정값 JSON을 확인합니다. 원본 자료에는 이를 시각화하는 프런트엔드가 없습니다. 포트 자동 탐색이 실패하면 수집기를 `python raspberry_pi/collector.py --port /dev/ttyACM0`처럼 실행합니다.

## 환경 변수

| 변수 | 기본값 | 설명 |
|---|---:|---|
| `PLC_PI_LOG_DIR` | `data/logs` | CSV 저장·조회 경로 |
| `PLC_PI_SERIAL_BAUD` | `115200` | Arduino 직렬 통신 속도 |
| `PLC_PI_WEB_PORT` | `1234` | Flask 웹 포트 |
| `PLC_PI_MAX_ROWS` | `50` | API가 반환할 최근 행 수 |

## 문서

- [하드웨어와 배선](docs/hardware.md)
- [직렬 통신 및 CSV 형식](docs/serial-protocol.md)
- [Raspberry Pi 설치와 점검](docs/setup.md)
- [기존 파일 대응표](docs/source-map.md)

## 안전 주의

PLC 출력과 Arduino GPIO를 직접 연결하지 마십시오. 반드시 프로젝트의 PC817 절연 회로 또는 정격에 맞는 인터페이스를 사용하고, 배선을 변경하기 전 전원을 차단하십시오.
