# 직렬 통신과 로그 형식

Arduino와 Raspberry Pi는 USB 직렬 포트를 통해 `115200 bps`로 통신합니다. 한 줄이 하나의 메시지이며 Raspberry Pi 수집기는 알 수 없는 줄을 무시합니다.

## 메시지

### 조도

```text
LUX,742.3
```

두 번째 값은 `lux` 단위의 BH1750 측정값입니다.

### 전력

```text
128500,5.12,5.14,84.6,433.2
```

| 순서 | 값 | 단위 |
|---:|---|---|
| 1 | Arduino 가동 시간 | ms |
| 2 | 버스 전압 | V |
| 3 | 부하 전압 | V |
| 4 | 생산 전류 | mA |
| 5 | 생산 전력 | mW |

`KOREAN_SERIAL_MONITOR`가 `1`이면 사람이 확인할 수 있는 `DEBUG >>` 줄도 출력됩니다. 수집기는 이 줄을 자동으로 건너뜁니다.

## 일별 CSV

수집기는 가장 최근 10초 안에 받은 조도와 전력 메시지를 결합해 다음 형식으로 저장합니다.

```csv
current_time,bus_voltage_V,load_voltage_V,current_mA,power_mW,lux_lx
14:22:31,5.12,5.14,84.6,433.2,742.3
```

파일명은 `YYYY-MM-DD_ina219_log.csv`이며 기본 저장 위치는 `data/logs/`입니다. 날짜가 바뀌면 수집기가 새 파일을 자동으로 엽니다.
