// Node kho lạnh YoloUNO (ESP32-S3) - BTL IoT
//  - Đo nhiệt độ/độ ẩm (DHT20 I2C hoặc mô phỏng), điều khiển máy lạnh (đầu ra GPIO48) tự động theo ngưỡng
//  - Kết nối trực tiếp CoreIOT (MQTT): telemetry, RPC, thuộc tính shared, OTA        (T11-T14)
//  - Webserver cục bộ để xem/điều khiển                                                (T07)
//  - Gửi dữ liệu tới IoT Gateway cục bộ, nhận lệnh phân phối từ gateway               (T08)
#include <Adafruit_NeoPixel.h>
#include <WiFi.h>

#include "alarm_io.h"
#include "app_state.h"
#include "commands.h"
#include "config.h"
#include "coreiot.h"
#include "gateway_link.h"
#include "ota.h"
#include "sensor.h"
#include "webui.h"

NodeState g;
volatile bool g_rebootRequested = false;

static Adafruit_NeoPixel strip(1, PIN_NEO, NEO_GRB + NEO_KHZ800);
static uint32_t lastSample = 0;
static uint32_t lastWifiTry = 0;
static uint32_t lastShared = 0;

static void neo(uint8_t r, uint8_t gr, uint8_t b) {
  strip.setPixelColor(0, strip.Color(r, gr, b));
  strip.show();
}

// Màu trạng thái: đỏ = vượt ngưỡng, vàng = chưa kết nối CoreIOT, xanh lá = bình thường,
// tím = đang OTA, xanh dương = chưa có Wi-Fi
static void updateStatusLed() {
  if (g.otaBusy) neo(120, 0, 160);
  else if (!g.wifiOk) neo(0, 0, 120);
  else if (!isnan(g.temperature) && g.temperature > g.threshold) neo(160, 0, 0);
  else if (!g.mqttOk) neo(140, 90, 0);
  else neo(0, 110, 0);
}

static void bootBlink() {
#ifdef DEMO_NEW_FIRMWARE
  for (int i = 0; i < 3; i++) {  // bản 1.0.1: nháy tím 3 lần -> nhìn thấy ngay sau OTA
    neo(150, 0, 150);
    delay(180);
    neo(0, 0, 0);
    delay(180);
  }
#else
  neo(0, 80, 0);  // bản 1.0.0: nháy xanh lá 1 lần
  delay(300);
  neo(0, 0, 0);
#endif
}

static void wifiMaintain() {
  bool ok = WiFi.status() == WL_CONNECTED;
  if (ok && !g.wifiOk) {
    g.ip = WiFi.localIP().toString();
    Serial.printf("[wifi] da ket noi, IP %s\n", g.ip.c_str());
    static bool webStarted = false;
    if (!webStarted) {
      webStarted = true;
      webBegin();
    }
  }
  g.wifiOk = ok;
  if (ok) {
    g.rssi = WiFi.RSSI();
  } else if (millis() - lastWifiTry > 8000) {
    lastWifiTry = millis();
    Serial.println("[wifi] dang ket noi lai...");
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  }
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.printf("\n=== Node moi truong %s | %s fw %s ===\n", NODE_ID, FW_TITLE, FW_VERSION);
  strip.begin();
  strip.setBrightness(60);
  bootBlink();
  settingsLoad();
  sensorBegin();
  alarmIoBegin();
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  coreiotBegin();
  randomSeed(esp_random());
}

void loop() {
  wifiMaintain();
  if (g.wifiOk) webLoop();
  coreiotLoop();
  otaLoop();
  alarmIoLoop();

  if (g_rebootRequested) {
    delay(300);
    ESP.restart();
  }

  uint32_t now = millis();
  if (now - lastSample >= g.intervalMs) {
    lastSample = now;
    sensorSample();
    controlFan();
    if (!isnan(g.temperature)) {
      Serial.printf("[node] T=%.2f C  H=%.1f %%  fan=%d  auto=%d  thr=%.1f  mqtt=%d gw=%d\n", g.temperature,
                    g.humidity, g.fan, g.autoMode, g.threshold, g.mqttOk, g.gatewayOk);
    }
    coreiotPublishTelemetry();
    gatewayPost();
    updateStatusLed();
  }
  // Kiểm tra lại shared attributes mỗi 5 phút (phòng trường hợp mất thông báo OTA)
  if (g.mqttOk && now - lastShared > 300000UL) {
    lastShared = now;
    coreiotRequestShared();
  }
  delay(5);
}
