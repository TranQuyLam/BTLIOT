#include "alarm_io.h"

#include <Wire.h>

#include "app_state.h"
#include "config.h"

// ---- Cấu hình phần cứng (có thể ghi đè bằng #define trong config.h) ----
#ifndef PIN_TL_A
#define PIN_TL_A 6  // cổng D3 trên YoloUNO -> bit 0 của mã đèn
#endif
#ifndef PIN_TL_B
#define PIN_TL_B 7  // cổng D4 trên YoloUNO -> bit 1 của mã đèn
#endif
// Module đèn ACLAB có mạch giải mã 2 bit: 00 = tắt, 11 = đỏ. Hai mã còn lại là xanh / vàng.
// Chạy thử khi khởi động sẽ nháy lần lượt mã 1, 2, 3: nếu màu bị đảo thì hoán đổi hai dòng dưới.
#ifndef TL_CODE_OFF
#define TL_CODE_OFF 0
#endif
#ifndef TL_CODE_GREEN
#define TL_CODE_GREEN 1
#endif
#ifndef TL_CODE_YELLOW
#define TL_CODE_YELLOW 2
#endif
#ifndef TL_CODE_RED
#define TL_CODE_RED 3
#endif
#ifndef TL_SELFTEST
#define TL_SELFTEST 1  // 1: khi khởi động nháy thử từng mã đèn và hiện mã lên LCD
#endif
#ifndef ALARM_CRIT_DELTA
#define ALARM_CRIT_DELTA 1.0f  // °C trên ngưỡng -> NGUY HIEM (khớp rule chain CoreIOT: vượt ngưỡng + 1)
#endif
#ifndef ALARM_HYST
#define ALARM_HYST 0.3f  // °C trễ khi hạ mức cảnh báo
#endif
#ifndef LCD_I2C_ADDR
#define LCD_I2C_ADDR 0  // 0 = tự dò (0x21, 0x27, 0x3F, 0x20, 0x22..0x26)
#endif

// ---------------- Đèn giao thông ----------------
static uint8_t tlCode = 255;

static void tlSet(uint8_t code) {
  if (code == tlCode) return;
  tlCode = code;
  digitalWrite(PIN_TL_A, code & 1);
  digitalWrite(PIN_TL_B, (code >> 1) & 1);
}

// ---------------- LCD 1602 qua PCF8574 (4-bit) ----------------
// Chân PCF8574 chuẩn: P0=RS, P1=RW, P2=EN, P3=đèn nền, P4..P7=D4..D7
static uint8_t lcdAddr = 0;
static const uint8_t LCD_BL = 0x08;
static String lcdShadow[2];

static bool i2cPresent(uint8_t a) {
  Wire.beginTransmission(a);
  return Wire.endTransmission() == 0;
}

static void pcfWrite(uint8_t v) {
  Wire.beginTransmission(lcdAddr);
  Wire.write(v | LCD_BL);
  Wire.endTransmission();
}

static void lcdNibble(uint8_t nib, bool rs) {
  uint8_t v = (nib & 0xF0) | (rs ? 1 : 0);
  pcfWrite(v | 0x04);  // EN = 1
  delayMicroseconds(2);
  pcfWrite(v & ~0x04);  // EN = 0
  delayMicroseconds(60);
}

static void lcdSend(uint8_t val, bool rs) {
  lcdNibble(val & 0xF0, rs);
  lcdNibble((val << 4) & 0xF0, rs);
}

static void lcdCmd(uint8_t c) {
  lcdSend(c, false);
  if (c <= 0x03) delay(3);  // clear / home chậm
}

static bool lcdBegin() {
  uint8_t cand[] = {0x21, 0x27, 0x3F, 0x20, 0x22, 0x23, 0x24, 0x25, 0x26};
  lcdAddr = 0;
  if (LCD_I2C_ADDR) {
    if (i2cPresent(LCD_I2C_ADDR)) lcdAddr = LCD_I2C_ADDR;
  } else {
    for (uint8_t a : cand)
      if (i2cPresent(a)) {
        lcdAddr = a;
        break;
      }
  }
  if (!lcdAddr) return false;
  delay(50);
  lcdNibble(0x30, false);
  delay(5);
  lcdNibble(0x30, false);
  delay(1);
  lcdNibble(0x30, false);
  delay(1);
  lcdNibble(0x20, false);  // chuyển sang 4-bit
  lcdCmd(0x28);            // 4-bit, 2 dòng, font 5x8
  lcdCmd(0x0C);            // bật hiển thị, tắt con trỏ
  lcdCmd(0x06);
  lcdCmd(0x01);
  lcdShadow[0] = "";
  lcdShadow[1] = "";
  return true;
}

// Ghi cả dòng (đệm khoảng trắng đủ 16 ký tự); chỉ ghi khi nội dung đổi để màn hình không nhấp nháy.
static void lcdLine(uint8_t row, const char *text) {
  if (!lcdAddr) return;
  char buf[17];
  size_t n = strlen(text);
  for (uint8_t i = 0; i < 16; i++) buf[i] = (i < n && text[i] >= 32 && text[i] < 127) ? text[i] : ' ';
  buf[16] = 0;
  if (lcdShadow[row] == buf) return;
  lcdShadow[row] = buf;
  lcdCmd(0x80 | (row ? 0x40 : 0x00));
  for (uint8_t i = 0; i < 16; i++) lcdSend(buf[i], true);
}

void alarmShowMessage(const char *l0, const char *l1) {
  lcdLine(0, l0);
  lcdLine(1, l1);
}

// ---------------- Mức cảnh báo ----------------
static AlarmLevel cur = ALARM_OK;

AlarmLevel alarmLevel() {
  if (isnan(g.temperature)) return ALARM_WARN;  // chưa có số đo / mất cảm biến
  float t = g.temperature, thr = g.threshold;
  AlarmLevel up = t > thr + ALARM_CRIT_DELTA ? ALARM_CRIT : (t > thr ? ALARM_WARN : ALARM_OK);
  AlarmLevel down =
      t > thr + ALARM_CRIT_DELTA - ALARM_HYST ? ALARM_CRIT : (t > thr - ALARM_HYST ? ALARM_WARN : ALARM_OK);
  if (up > cur) cur = up;
  else if (down < cur) cur = down;
  return cur;
}

static bool forceRefresh = true;
void alarmIoRefresh() { forceRefresh = true; }

static const char *levelText(AlarmLevel l) {
  return l == ALARM_CRIT ? "CRITICAL" : (l == ALARM_WARN ? "WARNING" : "NORMAL");
}

void alarmIoBegin() {
  pinMode(PIN_TL_A, OUTPUT);
  pinMode(PIN_TL_B, OUTPUT);
  tlSet(TL_CODE_OFF);
  bool ok = lcdBegin();
  Serial.printf("[alarm] den giao thong GPIO%d/GPIO%d, LCD %s", PIN_TL_A, PIN_TL_B, ok ? "OK @0x" : "KHONG thay");
  if (ok) Serial.printf("%02X", lcdAddr);
  Serial.println();

  char l1[17];
  snprintf(l1, sizeof(l1), "FW %s", FW_VERSION);
  alarmShowMessage("COLD NODE START", l1);
#if TL_SELFTEST
  // Nháy thử từng mã để đối chiếu màu thực tế với TL_CODE_* (xem README/hướng dẫn)
  const uint8_t codes[3] = {TL_CODE_GREEN, TL_CODE_YELLOW, TL_CODE_RED};
  const char *names[3] = {"GREEN", "YELLOW", "RED"};
  for (int i = 0; i < 3; i++) {
    snprintf(l1, sizeof(l1), "Test %s code=%u", names[i], codes[i]);
    alarmShowMessage("TRAFFIC LIGHT", l1);
    tlSet(codes[i]);
    delay(700);
  }
  tlSet(TL_CODE_OFF);
#else
  delay(800);
#endif
  forceRefresh = true;
}

void alarmIoLoop() {
  static AlarmLevel last = ALARM_OK;
  static uint32_t lastLcd = 0;
  static uint32_t lastBlink = 0;
  static bool blinkOn = true;
  uint32_t now = millis();

  AlarmLevel lv = alarmLevel();
  if (lv != last) {
    Serial.printf("[alarm] muc canh bao: %s (T=%.2f thr=%.1f)\n", levelText(lv), g.temperature, g.threshold);
    last = lv;
    forceRefresh = true;
  }

  // Đèn: xanh = bình thường, vàng = vượt ngưỡng, đỏ nhấp nháy = nguy hiểm
  if (now - lastBlink >= 400) {
    lastBlink = now;
    blinkOn = !blinkOn;
  }
  if (lv == ALARM_CRIT) tlSet(blinkOn ? TL_CODE_RED : TL_CODE_OFF);
  else if (lv == ALARM_WARN) tlSet(TL_CODE_YELLOW);
  else tlSet(TL_CODE_GREEN);

  // LCD: làm mới mỗi 1 giây hoặc khi mức cảnh báo đổi
  if (!forceRefresh && now - lastLcd < 1000) return;
  forceRefresh = false;
  lastLcd = now;
  if (g.otaBusy) return;  // trong lúc OTA giữ nguyên thông báo OTA

  char l0[24], l1[24];
  // Trang 1 (4 s) nhiệt độ/độ ẩm + trạng thái, trang 2 (2 s) mạng + ngưỡng; báo động thì chỉ hiện trang 1
  bool page2 = (lv == ALARM_OK) && ((now / 1000) % 6 >= 4);
  if (!page2) {
    if (isnan(g.temperature)) snprintf(l0, sizeof(l0), "T=--.-C H=--%%");
    else snprintf(l0, sizeof(l0), "T=%.1fC H=%.0f%%", g.temperature, isnan(g.humidity) ? 0.0f : g.humidity);
    snprintf(l1, sizeof(l1), "%-8s FAN:%s", levelText(lv), g.fan ? "ON" : "OFF");
  } else {
    snprintf(l0, sizeof(l0), "Thr=%.1fC %s", g.threshold, g.sensorSimulated ? "SIM" : "DHT20");
    snprintf(l1, sizeof(l1), "WiFi:%s IoT:%s", g.wifiOk ? "OK" : "--", g.mqttOk ? "OK" : "--");
  }
  alarmShowMessage(l0, l1);
}
