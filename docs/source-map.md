# 기존 파일 대응표

최초 커밋 `2e6623f`의 세 파일은 다음 위치로 이름과 역할을 정리했습니다. Git 이력에서 원본 내용을 그대로 확인할 수 있습니다.

| 기존 파일 | 정리된 위치 | 역할 |
|---|---|---|
| `app.py` | `raspberry_pi/web/app.py` | Flask API와 대시보드 서버 |
| `log.py` | `raspberry_pi/collector.py` | Arduino 직렬 수집과 CSV 저장 |
| `plc-pi-uno.ino` | `arduino/plc_pi_uno/plc_pi_uno.ino` | 센서, 서보, PLC 신호 펌웨어 |

정리 과정에서 Arduino의 잘못된 `#` 주석을 C++ `//` 주석으로 바꾸고, 누락돼 있던 웹 템플릿·의존성·실행 문서·자동 테스트를 추가했습니다.
