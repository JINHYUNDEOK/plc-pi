# Raspberry Pi 설치와 점검

## 1. 기본 패키지

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
git clone https://github.com/JINHYUNDEOK/plc-solar-system.git
cd plc-solar-system
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## 2. 직렬 포트 권한

```bash
ls -l /dev/ttyACM* /dev/ttyUSB* 2>/dev/null
sudo usermod -aG dialout "$USER"
```

로그아웃 후 다시 로그인하고 `groups` 출력에 `dialout`이 있는지 확인합니다.

## 3. 수집기 확인

```bash
python raspberry_pi/collector.py --raw
```

정상 연결이면 `Connected: /dev/ttyACM0` 이후 `LUX,...` 및 전력 원문이 표시됩니다. 포트를 직접 지정할 수도 있습니다.

```bash
python raspberry_pi/collector.py --port /dev/ttyACM0
```

## 4. Flask 데이터 API 확인

별도 터미널에서 가상환경을 활성화한 뒤 실행합니다.

```bash
source .venv/bin/activate
python raspberry_pi/web/app.py
curl http://127.0.0.1:1234/api/health
curl http://127.0.0.1:1234/api/data
```

같은 네트워크의 PC에서는 `http://<Raspberry-Pi-IP>:1234/api/data`로 요청합니다. 원본 자료에는 별도의 대시보드 HTML이 없으며 응답은 JSON입니다. IP는 `hostname -I`로 확인합니다.

## 문제 해결

| 증상 | 확인할 항목 |
|---|---|
| 직렬 포트를 찾지 못함 | USB 케이블, `dmesg -w`, `/dev/ttyACM*`, `dialout` 그룹 |
| CSV가 생성되지 않음 | Arduino가 5개 필드 전력 메시지를 보내는지 `--raw`로 확인 |
| API 응답이 빈 배열임 | 수집기와 Flask 서버의 `PLC_PI_LOG_DIR`가 같은지 확인 |
| LCD·센서가 응답하지 않음 | I2C 주소, SDA/SCL, 공통 GND, `i2cdetect -y 1` 확인 |
| 서보 동작 시 재부팅 | 별도 서보 전원과 전류 용량 확인 |
