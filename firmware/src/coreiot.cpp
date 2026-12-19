#include "coreiot.h"

#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <WiFi.h>

#include "alarm_io.h"
#include "app_state.h"
#include "commands.h"
#include "config.h"
#include "ota.h"
#include "sensor.h"

static WiFiClient net;
static PubSubClient mqtt(net);
static uint32_t lastTry = 0;
static bool bootReported = false;

static const char *SHARED_KEYS =
    "tempThreshold,sampleIntervalS,autoFan,fw_title,fw_version,fw_size,fw_checksum,fw_checksum_algorithm";

void coreiotPublishRaw(const char *topic, const String &payload) {
  if (mqtt.connected()) mqtt.publish(topic, payload.c_str());
}

void coreiotReportFwState(const char *state, const char *error) {
  JsonDocument d;
  d["current_fw_title"] = FW_TITLE;
  d["current_fw_version"] = FW_VERSION;
  d["fw_state"] = state;
  if (error) d["fw_error"] = error;
  String out;
  serializeJson(d, out);
  coreiotPublishRaw("v1/devices/me/telemetry", out);
  Serial.printf("[ota] fw_state=%s %s\n", state, error ? error : "");
  mqtt.loop();
}

void coreiotRequestShared() {
  if (!mqtt.connected()) return;
  String req = String("{\"sharedKeys\":\"") + SHARED_KEYS + "\"}";
  mqtt.publish("v1/devices/me/attributes/request/1", req.c_str());
}

bool coreiotPublishTelemetry() {
  if (!mqtt.connected() || isnan(g.temperature)) return false;
  JsonDocument d;
  d["temperature"] = roundf(g.temperature * 100) / 100.0f;
  d["humidity"] = roundf(g.humidity * 100) / 100.0f;
  d["fan"] = g.fan;
  d["alarmLevel"] = (int)alarmLevel();
  d["autoMode"] = g.autoMode;
  d["threshold"] = g.threshold;
  d["rssi"] = g.rssi;
  d["uptime"] = millis() / 1000;
  d["sensor"] = sensorName();
  d["fw_version"] = FW_VERSION;
  char buf[384];
  size_t n = serializeJson(d, buf, sizeof(buf));
  return mqtt.publish("v1/devices/me/telemetry", (const uint8_t *)buf, n, false);
}

// ---- thuộc tính shared: ngưỡng, chu kỳ, chế độ tự động, firmware (OTA) ----
static void handleShared(JsonObjectConst a) {
  bool changed = false;
  if (a["tempThreshold"].is<float>()) {
    g.threshold = a["tempThreshold"].as<float>();
    changed = true;
  }
  if (a["sampleIntervalS"].is<int>()) {
    int s = a["sampleIntervalS"].as<int>();
    if (s >= 1 && s <= 600) {
      g.intervalMs = (uint32_t)s * 1000;
      changed = true;
    }
  }
  if (a["autoFan"].is<bool>()) {
    g.autoMode = a["autoFan"].as<bool>();
    changed = true;
  }
  if (changed) {
    settingsSave();
    Serial.printf("[coreiot] shared: threshold=%.1f interval=%lus auto=%d\n", g.threshold,
                  (unsigned long)(g.intervalMs / 1000), g.autoMode);
  }
  if (a["fw_title"].is<const char *>() && a["fw_version"].is<const char *>()) {
    otaOnSharedAttributes(a["fw_title"].as<String>(), a["fw_version"].as<String>());
  }
}

static void handleRpc(const String &id, JsonDocument &req) {
  const char *method = req["method"] | "";
  JsonDocument res;
  bool ok = applyCommand(method, req["params"], res);
  String out;
  serializeJson(res, out);
  String topic = "v1/devices/me/rpc/response/" + id;
  mqtt.publish(topic.c_str(), out.c_str());
  Serial.printf("[rpc] %s -> %s (%s)\n", method, out.c_str(), ok ? "ok" : "loi");
  coreiotPublishTelemetry();  // cập nhật dashboard ngay
}

static void onMessage(char *topic, byte *payload, unsigned int len) {
  String t(topic);
  JsonDocument doc;
  if (deserializeJson(doc, payload, len)) return;
  if (t.startsWith("v1/devices/me/rpc/request/")) {
    handleRpc(t.substring(t.lastIndexOf('/') + 1), doc);
  } else if (t.startsWith("v1/devices/me/attributes")) {
    JsonObjectConst obj = doc["shared"].is<JsonObject>() ? doc["shared"].as<JsonObjectConst>()
                                                         : doc.as<JsonObjectConst>();
    handleShared(obj);
  }
}

static bool connectMqtt() {
  String cid = String("coldnode-") + String((uint32_t)ESP.getEfuseMac(), HEX);
  if (!mqtt.connect(cid.c_str(), COREIOT_TOKEN, nullptr)) {
    Serial.printf("[coreiot] ket noi that bai, rc=%d\n", mqtt.state());
    return false;
  }
  Serial.println("[coreiot] da ket noi");
  mqtt.subscribe("v1/devices/me/rpc/request/+");
  mqtt.subscribe("v1/devices/me/attributes");
  mqtt.subscribe("v1/devices/me/attributes/response/+");
  JsonDocument a;
  a["firmware_title"] = FW_TITLE;
  a["firmware_version"] = FW_VERSION;
  a["ip"] = g.ip;
  a["sensor"] = sensorName();
  a["node_id"] = NODE_ID;
  String out;
  serializeJson(a, out);
  coreiotPublishRaw("v1/devices/me/attributes", out);
  if (!bootReported) {
    bootReported = true;
    otaReportBootResult();
  }
  coreiotRequestShared();
  return true;
}

void coreiotBegin() {
  mqtt.setServer(COREIOT_HOST, COREIOT_PORT);
  mqtt.setCallback(onMessage);
  mqtt.setBufferSize(1024);
  mqtt.setKeepAlive(30);
  mqtt.setSocketTimeout(5);
}

void coreiotLoop() {
  if (!g.wifiOk) {
    g.mqttOk = false;
    return;
  }
  if (!mqtt.connected()) {
    g.mqttOk = false;
    if (millis() - lastTry > 5000 || lastTry == 0) {
      lastTry = millis();
      g.mqttOk = connectMqtt();
    }
    return;
  }
  g.mqttOk = true;
  mqtt.loop();
}
