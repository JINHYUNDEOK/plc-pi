#아두이노 코드 B/C
#include <Wire.h>
#include <INA219_WE.h>
#include <LiquidCrystal_I2C.h>
#include <BH1750.h>
#include <Servo.h>

# [설정]
#define KOREAN_SERIAL_MONITOR 1   // 1: 디버깅 모드, 0: 파이썬 연결 모드
#define SERIAL_BAUD_RATE 115200

# [핀 설정]
#define PIN_STOP_CMD  2   // 정지 신호 (PC817 V1 -> D2)
#define PIN_START_CMD 3   // 가동 신호 (PC817 V2 -> D3)

# 하드웨어 설정
#define INA_ADDR          0x40
const float R_SHUNT_OHMS  = 0.1f;
const int SERVO_PIN_1     = 9;
const int SERVO_MIN_DEG   = 30;
const int SERVO_MAX_DEG   = 140;
const int SCAN_STEP_DEG   = 5;
const uint32_t SCAN_MOVE_MS = 500; // 모터 속도 조절

const float RESCAN_LUX_THRESHOLD = 500.0;
const uint32_t TRACK_CHECK_MS = 5000;

INA219_WE         ina219(INA_ADDR);
LiquidCrystal_I2C lcd(0x27, 20, 4);
BH1750            lightMeter;
Servo             panelServo1;

bool ina_ok = false, bh_ok = false;
bool isSystemStopped = false; 

enum TrackerState { STATE_SCANNING, STATE_TRACKING };
TrackerState trackerState = STATE_SCANNING;

int currentScanAngle = SERVO_MIN_DEG;
int bestAngle = 90;
float maxLuxFound = -1.0f;
uint32_t lastScanMoveMs = 0;
uint32_t lastTrackCheckMs = 0;
unsigned long lastDisplayTime = 0;

static void printFixed(uint8_t col, uint8_t row, const String& text, uint8_t width){
  lcd.setCursor(col, row);
  String s = text;
  if (s.length() < width) s += String(' ', width - s.length());
  else if (s.length() > width) s = s.substring(0, width);
  lcd.print(s);
}

void setup() {
  Wire.begin();
  Serial.begin(SERIAL_BAUD_RATE);

  # 입력 핀 설정 (풀업 저항 사용: 평소 HIGH, 신호 시 LOW)
  pinMode(PIN_STOP_CMD, INPUT_PULLUP);
  pinMode(PIN_START_CMD, INPUT_PULLUP);

  lcd.init(); lcd.backlight(); lcd.clear();
  printFixed(0,0,"Solar Tracker",20);
  
  if(!ina219.init()){
    printFixed(0,2,"INA219 FAIL",20); ina_ok = false;
  } else {
    ina_ok = true;
    ina219.setPGain(INA219_PG_40);
    ina219.setADCMode(INA219_BIT_MODE_12);
    ina219.setMeasureMode(INA219_CONTINUOUS);
    ina219.setBusRange(INA219_BRNG_16);
  }

  bh_ok = lightMeter.begin(BH1750::CONTINUOUS_HIGH_RES_MODE);
  
  panelServo1.attach(SERVO_PIN_1);
  panelServo1.write(SERVO_MIN_DEG);
  
  lastScanMoveMs = millis();
  lastTrackCheckMs = millis();
  lastDisplayTime = millis();
}

static void updateServo(float lux){
  if(!(bh_ok && lux >= 0)) return;
  uint32_t now = millis();

  # [모드 1] 스캔 중: 최적 각도 찾기
  if (trackerState == STATE_SCANNING) {
    if (now - lastScanMoveMs >= SCAN_MOVE_MS) {
      lastScanMoveMs = now;
      if (lux > maxLuxFound) { maxLuxFound = lux; bestAngle = currentScanAngle; }
      currentScanAngle += SCAN_STEP_DEG;
      
      if (currentScanAngle > SERVO_MAX_DEG) {
        trackerState = STATE_TRACKING; // 완료 시 트래킹 모드 전환
        panelServo1.write(bestAngle);
        lastTrackCheckMs = now;
      } else {
        panelServo1.write(currentScanAngle);
      }
    }
  } 
  # [모드 2] 트래킹 중: 대기 및 감시
  else if (trackerState == STATE_TRACKING) {
    if (now - lastTrackCheckMs >= TRACK_CHECK_MS) {
      lastTrackCheckMs = now;
      if (lux <= RESCAN_LUX_THRESHOLD) {
        trackerState = STATE_SCANNING; // 어두워지면 재스캔
        currentScanAngle = SERVO_MIN_DEG;
        maxLuxFound = -1.0f;
        lastScanMoveMs = now;
      }
    }
  }
}

static void showLCD(float lux, float bus_V, float load_V, float current_mA, float power_mW){
  char tbuf[14]; snprintf(tbuf, sizeof(tbuf), "Time:%lu", (unsigned long)millis());
  printFixed(0,0,String(tbuf),20);

  String row1 = "V:" + String(bus_V, 2) + "V I:" + String(current_mA, 0) + "mA";
  printFixed(0, 1, row1, 20);

  String row2 = "P:" + String(power_mW, 0) + "mW L:" + String(lux, 0) + "lx";
  printFixed(0, 2, row2, 20);
  
  String stateStr;
  if (isSystemStopped) stateStr = "STOP";
  else if (trackerState == STATE_SCANNING) stateStr = "SCAN";
  else stateStr = "TRK:" + String(bestAngle) + "d";
  printFixed(0, 3, stateStr, 20);
}

void loop() {
  # 1. 핀 상태 읽기
  int stopState = digitalRead(PIN_STOP_CMD);
  int startState = digitalRead(PIN_START_CMD);

  # 2. 상태 결정 (정지 신호 우선)
  # X0 누름 -> PLC Y0 켜짐 -> D2 LOW -> 정지
  if (stopState == LOW) { 
    isSystemStopped = true;
  } 
  # X1 누름 -> PLC Y1 켜짐 -> D3 LOW -> 가동
  else if (startState == LOW) {
    isSystemStopped = false;
  }

  # 3. 센서 읽기
  float lux = -1.0f;
  if(bh_ok) lux = lightMeter.readLightLevel();

  float shunt_mV = 0.0f, bus_V = 0.0f, load_V = 0.0f, current_mA = 0.0f, power_mW = 0.0f;
  if(ina_ok){
    shunt_mV = ina219.getShuntVoltage_mV();
    bus_V = ina219.getBusVoltage_V();
    current_mA = shunt_mV / R_SHUNT_OHMS;
    power_mW = bus_V * current_mA;
    load_V = bus_V + (shunt_mV / 1000.0f);
  }

  # 4. 동작 분기
  if (isSystemStopped) {
    // 정지 상태: 모터 멈춤
    if(panelServo1.attached()) panelServo1.detach();
  } else {
    # 가동 상태: 모터 연결 및 로직 실행
    if(!panelServo1.attached()) panelServo1.attach(SERVO_PIN_1);
    updateServo(lux);
  }

  # 5. 데이터 전송 (0.5초마다)
  if (millis() - lastDisplayTime >= 500) {
    lastDisplayTime = millis();
    
    # 조도 데이터
    Serial.print("LUX,");
    Serial.println(lux, 1);

    # 전력 데이터 (파이썬 로그용)
    Serial.print(millis());
    Serial.print(",");
    Serial.print(bus_V, 2);
    Serial.print(",");
    Serial.print(load_V, 2);
    Serial.print(",");
    Serial.print(current_mA, 1);
    Serial.print(",");
    Serial.println(power_mW, 1);

    # 디버그 정보
    Serial.print("DEBUG >> Stop(D2):"); Serial.print(stopState);
    Serial.print(" Start(D3):"); Serial.print(startState);
    Serial.print(" | SysStop:"); Serial.println(isSystemStopped ? "YES" : "NO");

    showLCD(lux, bus_V, load_V, current_mA, power_mW);
  }
}