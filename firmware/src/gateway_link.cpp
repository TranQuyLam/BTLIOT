#include "gateway_link.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>

#include "app_state.h"
#include "commands.h"
#include "config.h"

void gatewayPost() {
  if (GATEWAY_URL[0] == '\0' || !g.wifiOk || isnan(g.temperature)) return;
  // Gateway không phản hồi -> giãn cách thử lại để không làm chậm vòng lặp chính
  static uint32_t nextTry = 0;
  if (g.gwFail >= 3 && millis() < nextTry) return;

  JsonDocument d;
  fillState(d);
  d["type"] = "ColdRoom-Node";
  String body;
  serializeJson(d, body);

  WiFiClient client;
  HTTPClient http;
  http.setConnectTimeout(1000);
  http.setTimeout(1500);
  http.begin(client, String(GATEWAY_URL) + "/api/ingest");
  http.addHeader("Content-Type", "application/json");
  if (GATEWAY_API_KEY[0]) http.addHeader("X-Api-Key", GATEWAY_API_KEY);
  int code = http.POST(body);
  if (code == 200) {
    g.gatewayOk = true;
    g.gwFail = 0;
    JsonDocument resp;
    if (!deserializeJson(resp, http.getString())) {
      for (JsonVariantConst c : resp["commands"].as<JsonArrayConst>()) {
        JsonDocument res;
        applyCommand(c["method"] | "", c["params"], res);
        Serial.printf("[gateway] lenh %s\n", (const char *)(c["method"] | "?"));
      }
    }
  } else {
    g.gatewayOk = false;
    g.gwFail++;
    nextTry = millis() + 15000;
    if (g.gwFail <= 3) Serial.printf("[gateway] POST loi %d (%s)\n", code, HTTPClient::errorToString(code).c_str());
  }
  http.end();
}
