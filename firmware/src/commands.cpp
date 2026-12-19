#include "commands.h"

#include <Preferences.h>

#include "alarm_io.h"
#include "app_state.h"
#include "config.h"
#include "sensor.h"

static Preferences prefs;

void settingsLoad() {
  prefs.begin("coldnode", true);
  g.threshold = prefs.getFloat("thr", g.threshold);
  g.autoMode = prefs.getBool("auto", g.autoMode);
  g.intervalMs = prefs.getUInt("ivl", g.intervalMs);
  prefs.end();
}

void settingsSave() {
  prefs.begin("coldnode", false);
  prefs.putFloat("thr", g.threshold);
  prefs.putBool("auto", g.autoMode);
  prefs.putUInt("ivl", g.intervalMs);
  prefs.end();
}

void fillState(JsonDocument &doc) {
  doc["node"] = NODE_ID;
  doc["fw"] = FW_VERSION;
  doc["sensor"] = sensorName();
  if (!isnan(g.temperature)) doc["temperature"] = roundf(g.temperature * 100) / 100.0f;
  if (!isnan(g.humidity)) doc["humidity"] = roundf(g.humidity * 100) / 100.0f;
  doc["fan"] = g.fan;
  doc["alarmLevel"] = (int)alarmLevel();  // 0 = bình thường, 1 = vượt ngưỡng, 2 = nguy hiểm
  doc["auto"] = g.autoMode;
  doc["threshold"] = g.threshold;
  doc["interval_s"] = g.intervalMs / 1000;
  doc["rssi"] = g.rssi;
  doc["uptime"] = millis() / 1000;
  doc["mqtt"] = g.mqttOk;
  doc["gateway"] = g.gatewayOk;
  doc["ip"] = g.ip;
}

bool applyCommand(const char *method, JsonVariantConst params, JsonDocument &result) {
  String m(method);
  if (m == "setFan" || m == "setValue") {
    g.autoMode = false;  // điều khiển tay -> tắt tự động
    applyFan(params.as<bool>());
    settingsSave();
    result["fan"] = g.fan;
  } else if (m == "getFan" || m == "getValue") {
    // Trả về giá trị đơn: widget Switch của CoreIOT/ThingsBoard đọc trực tiếp giá trị này
    result.set(g.fan);
  } else if (m == "setAuto") {
    g.autoMode = params.as<bool>();
    settingsSave();
    result["auto"] = g.autoMode;
  } else if (m == "setThreshold") {
    float v = params.as<float>();
    if (v < -20 || v > 100) {
      result["error"] = "threshold ngoai khoang";
      return false;
    }
    g.threshold = v;
    settingsSave();
    result["threshold"] = g.threshold;
  } else if (m == "setInterval") {
    int s = params.as<int>();
    if (s < 1 || s > 600) {
      result["error"] = "interval 1..600 s";
      return false;
    }
    g.intervalMs = (uint32_t)s * 1000;
    settingsSave();
    result["interval_s"] = s;
  } else if (m == "simHeat") {  // chỉ phục vụ demo: mô phỏng mất lạnh (dàn lạnh/máy nén hỏng)
    int s = params.isNull() ? 40 : params.as<int>();
    g.simHeatTicks = max(3, (int)(s * 1000 / (int)g.intervalMs));
    result["simHeat"] = s;
  } else if (m == "simSpike") {
    g.simSpikeTicks = 3;
    result["simSpike"] = true;
  } else if (m == "getState") {
    fillState(result);
  } else if (m == "reboot") {
    result["reboot"] = true;
    // reset được thực hiện bởi main sau khi đã trả lời
    g_rebootRequested = true;
  } else {
    result["error"] = String("lenh khong ho tro: ") + m;
    return false;
  }
  return true;
}
