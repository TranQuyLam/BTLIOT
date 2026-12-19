#include "webui.h"

#include <ArduinoJson.h>
#include <ESPmDNS.h>
#include <WebServer.h>

#include "app_state.h"
#include "commands.h"
#include "config.h"
#include "web_page.h"

static WebServer server(80);

float histT[HIST_LEN];
float histH[HIST_LEN];
int histCount = 0;

void histPush(float t, float h) {
  if (histCount < HIST_LEN) {
    histT[histCount] = t;
    histH[histCount] = h;
    histCount++;
  } else {
    memmove(histT, histT + 1, (HIST_LEN - 1) * sizeof(float));
    memmove(histH, histH + 1, (HIST_LEN - 1) * sizeof(float));
    histT[HIST_LEN - 1] = t;
    histH[HIST_LEN - 1] = h;
  }
}

static void sendJson(const JsonDocument &d, int code = 200) {
  String out;
  serializeJson(d, out);
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(code, "application/json", out);
}

static void handleData() {
  JsonDocument d;
  fillState(d);
  JsonArray ht = d["histT"].to<JsonArray>();
  JsonArray hh = d["histH"].to<JsonArray>();
  for (int i = 0; i < histCount; i++) {
    ht.add(roundf(histT[i] * 10) / 10.0f);
    hh.add(roundf(histH[i] * 10) / 10.0f);
  }
  sendJson(d);
}

// GET /api/control?cmd=setFan&value=1   (dùng chung applyCommand với RPC của CoreIOT)
static void handleControl() {
  String cmd = server.arg("cmd");
  String v = server.arg("value");
  JsonDocument params;
  if (v == "true") params.set(true);
  else if (v == "false") params.set(false);
  else if (v.length() && (isdigit(v[0]) || v[0] == '-' || v[0] == '.')) params.set(v.toFloat());
  else if (v.length()) params.set(v);
  JsonDocument res;
  bool ok = applyCommand(cmd.c_str(), params, res);
  JsonDocument out;
  out["ok"] = ok;
  out["result"] = res;
  sendJson(out, ok ? 200 : 400);
}

void webBegin() {
  if (MDNS.begin(MDNS_NAME)) {
    MDNS.addService("http", "tcp", 80);
    Serial.printf("[web] http://%s.local\n", MDNS_NAME);
  }
  server.on("/", HTTP_GET, []() { server.send_P(200, "text/html; charset=utf-8", WEB_PAGE); });
  server.on("/api/data", HTTP_GET, handleData);
  server.on("/api/control", HTTP_GET, handleControl);
  server.onNotFound([]() { server.send(404, "text/plain", "not found"); });
  server.begin();
}

void webLoop() { server.handleClient(); }
