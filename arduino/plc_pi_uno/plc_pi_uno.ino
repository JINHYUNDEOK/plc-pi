// Arduino PLC-Pi solar tracker firmware.
#include <Wire.h>
#include <INA219_WE.h>
#include <LiquidCrystal_I2C.h>
#include <BH1750.h>
#include <Servo.h>

// Set to 1 to include human-readable DEBUG lines in serial output.
#define KOREAN_SERIAL_MONITOR 1
#define SERIAL_BAUD_RATE 115200

// PLC command inputs through PC817 optocouplers. Active LOW.
#define PIN_STOP_CMD 2
#define PIN_START_CMD 3

#define INA_ADDR 0x40
const float R_SHUNT_OHMS = 0.1f;
const int SERVO_PIN_1 = 9;
const int SERVO_MIN_DEG = 30;
const int SERVO_MAX_DEG = 140;
const int SCAN_STEP_DEG = 5;
const uint32_t SCAN_MOVE_MS = 500;

const float RESCAN_LUX_THRESHOLD = 500.0;
const uint32_t TRACK_CHECK_MS = 5000;

INA219_WE ina219(INA_ADDR);
LiquidCrystal_I2C lcd(0x27, 20, 4);
BH1750 lightMeter;
Servo panelServo1;

bool ina_ok = false;
bool bh_ok = false;
bool isSystemStopped = false;

enum TrackerState { STATE_SCANNING, STATE_TRACKING };
TrackerState trackerState = STATE_SCANNING;

int currentScanAngle = SERVO_MIN_DEG;
int bestAngle = 90;
float maxLuxFound = -1.0f;
uint32_t lastScanMoveMs = 0;
uint32_t lastTrackCheckMs = 0;
unsigned long lastDisplayTime = 0;

static void printFixed(uint8_t col, uint8_t row, const String &text, uint8_t width) {
  lcd.setCursor(col, row);
  String output = text;
  while (output.length() < width) output += ' ';
  if (output.length() > width) output = output.substring(0, width);
  lcd.print(output);
}

void setup() {
  Wire.begin();
  Serial.begin(SERIAL_BAUD_RATE);

  pinMode(PIN_STOP_CMD, INPUT_PULLUP);
  pinMode(PIN_START_CMD, INPUT_PULLUP);

  lcd.init();
  lcd.backlight();
  lcd.clear();
  printFixed(0, 0, "Solar Tracker", 20);

  if (!ina219.init()) {
    printFixed(0, 2, "INA219 FAIL", 20);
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

static void updateServo(float lux) {
  if (!(bh_ok && lux >= 0)) return;
  uint32_t now = millis();

  if (trackerState == STATE_SCANNING) {
    if (now - lastScanMoveMs >= SCAN_MOVE_MS) {
      lastScanMoveMs = now;
      if (lux > maxLuxFound) {
        maxLuxFound = lux;
        bestAngle = currentScanAngle;
      }
      currentScanAngle += SCAN_STEP_DEG;

      if (currentScanAngle > SERVO_MAX_DEG) {
        trackerState = STATE_TRACKING;
        panelServo1.write(bestAngle);
        lastTrackCheckMs = now;
      } else {
        panelServo1.write(currentScanAngle);
      }
    }
  } else if (now - lastTrackCheckMs >= TRACK_CHECK_MS) {
    lastTrackCheckMs = now;
    if (lux <= RESCAN_LUX_THRESHOLD) {
      trackerState = STATE_SCANNING;
      currentScanAngle = SERVO_MIN_DEG;
      maxLuxFound = -1.0f;
      panelServo1.write(SERVO_MIN_DEG);
      lastScanMoveMs = now;
    }
  }
}

static void showLCD(float lux, float bus_V, float current_mA, float power_mW) {
  char timeBuffer[21];
  snprintf(timeBuffer, sizeof(timeBuffer), "Time:%lu", (unsigned long)millis());
  printFixed(0, 0, String(timeBuffer), 20);

  String row1 = "V:" + String(bus_V, 2) + "V I:" + String(current_mA, 0) + "mA";
  printFixed(0, 1, row1, 20);

  String row2 = "P:" + String(power_mW, 0) + "mW L:" + String(lux, 0) + "lx";
  printFixed(0, 2, row2, 20);

  String stateText;
  if (isSystemStopped) stateText = "STOP";
  else if (trackerState == STATE_SCANNING) stateText = "SCAN";
  else stateText = "TRK:" + String(bestAngle) + "d";
  printFixed(0, 3, stateText, 20);
}

void loop() {
  int stopState = digitalRead(PIN_STOP_CMD);
  int startState = digitalRead(PIN_START_CMD);

  // PLC X0 -> Y0 -> D2 stops; X1 -> Y1 -> D3 starts.
  if (stopState == LOW) {
    isSystemStopped = true;
  } else if (startState == LOW) {
    isSystemStopped = false;
  }

  float lux = -1.0f;
  if (bh_ok) lux = lightMeter.readLightLevel();

  float shunt_mV = 0.0f;
  float bus_V = 0.0f;
  float load_V = 0.0f;
  float current_mA = 0.0f;
  float power_mW = 0.0f;
  if (ina_ok) {
    shunt_mV = ina219.getShuntVoltage_mV();
    bus_V = ina219.getBusVoltage_V();
    current_mA = shunt_mV / R_SHUNT_OHMS;
    power_mW = bus_V * current_mA;
    load_V = bus_V + (shunt_mV / 1000.0f);
  }

  if (isSystemStopped) {
    if (panelServo1.attached()) panelServo1.detach();
  } else {
    if (!panelServo1.attached()) panelServo1.attach(SERVO_PIN_1);
    updateServo(lux);
  }

  if (millis() - lastDisplayTime >= 500) {
    lastDisplayTime = millis();

    Serial.print("LUX,");
    Serial.println(lux, 1);

    Serial.print(millis());
    Serial.print(',');
    Serial.print(bus_V, 2);
    Serial.print(',');
    Serial.print(load_V, 2);
    Serial.print(',');
    Serial.print(current_mA, 1);
    Serial.print(',');
    Serial.println(power_mW, 1);

#if KOREAN_SERIAL_MONITOR
    Serial.print("DEBUG >> Stop(D2):");
    Serial.print(stopState);
    Serial.print(" Start(D3):");
    Serial.print(startState);
    Serial.print(" | SysStop:");
    Serial.println(isSystemStopped ? "YES" : "NO");
#endif

    showLCD(lux, bus_V, current_mA, power_mW);
  }
}
