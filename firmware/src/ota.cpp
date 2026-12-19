#include "ota.h"

#include <HTTPClient.h>
#include <HTTPUpdate.h>
#include <Preferences.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>

#include "alarm_io.h"
#include "app_state.h"
#include "config.h"
#include "coreiot.h"

static bool pending = false;
static String pendTitle, pendVersion;

static String urlEncode(const String &s) {
  String out;
  const char *hex = "0123456789ABCDEF";
  for (size_t i = 0; i < s.length(); i++) {
    char c = s[i];
    if (isalnum((unsigned char)c) || c == '-' || c == '_' || c == '.' || c == '~') {
      out += c;
    } else {
      out += '%';
      out += hex[(c >> 4) & 0xF];
      out += hex[c & 0xF];
    }
  }
  return out;
}

// Được gọi trong callback MQTT: chỉ đặt cờ, việc tải thực hiện ở otaLoop() (tránh chặn MQTT).
void otaOnSharedAttributes(const String &title, const String &version) {
  if (title == FW_TITLE && version == FW_VERSION) return;  // đã là bản này
  if (title != FW_TITLE) {
    Serial.printf("[ota] bo qua: title '%s' khong khop '%s'\n", title.c_str(), FW_TITLE);
    return;
  }
  if (g.otaBusy || pending) return;
  pendTitle = title;
  pendVersion = version;
  pending = true;
  Serial.printf("[ota] co ban moi: %s %s (dang chay %s)\n", title.c_str(), version.c_str(), FW_VERSION);
}

static String lastError;

static bool tryDownload(const String &base, const String &path) {
  String url = base + path;
  Serial.printf("[ota] tai tu %s\n", base.c_str());
  httpUpdate.rebootOnUpdate(false);
  httpUpdate.setFollowRedirects(HTTPC_STRICT_FOLLOW_REDIRECTS);
  httpUpdate.onProgress([](int cur, int total) {
    static int lastPct = -1;
    int pct = total > 0 ? cur * 100 / total : 0;
    if (pct / 10 != lastPct / 10) {
      Serial.printf("[ota] %d%% (%d/%d)\n", pct, cur, total);
      lastPct = pct;
    }
  });
  t_httpUpdate_return ret;
  if (base.startsWith("https")) {
    WiFiClientSecure c;
    c.setInsecure();  // môi trường học tập: không kiểm tra chứng chỉ (xem phần hạn chế trong báo cáo)
    ret = httpUpdate.update(c, url);
  } else {
    WiFiClient c;
    ret = httpUpdate.update(c, url);
  }
  if (ret == HTTP_UPDATE_OK) return true;
  lastError = httpUpdate.getLastErrorString();
  Serial.printf("[ota] that bai: (%d) %s\n", httpUpdate.getLastError(), lastError.c_str());
  return false;
}

void otaLoop() {
  if (!pending || g.otaBusy) return;
  pending = false;
  g.otaBusy = true;
  alarmShowMessage("OTA UPDATE", "Downloading...");
  coreiotReportFwState("DOWNLOADING");

  String path = String("/api/v1/") + COREIOT_TOKEN + "/firmware?title=" + urlEncode(pendTitle) +
                "&version=" + urlEncode(pendVersion);
  static const char *bases[] = COREIOT_OTA_BASES;
  bool ok = false;
  for (const char *b : bases) {
    if (tryDownload(String(b), path)) {
      ok = true;
      break;
    }
  }
  if (!ok) {
    coreiotReportFwState("FAILED", lastError.c_str());
    g.otaBusy = false;
    alarmShowMessage("OTA FAILED", "Keep old firmware");
    alarmIoRefresh();
    return;
  }
  Preferences p;
  p.begin("coldnode", false);
  p.putString("ota_target", pendVersion);
  p.end();
  coreiotReportFwState("DOWNLOADED");
  coreiotReportFwState("VERIFIED");
  coreiotReportFwState("UPDATING");
  alarmShowMessage("OTA UPDATE", "Done, rebooting");
  delay(500);
  Serial.println("[ota] xong -> khoi dong lai");
  ESP.restart();
}

// Sau khi khởi động: nếu vừa OTA thì báo UPDATED (đúng bản) hoặc FAILED (sai bản).
void otaReportBootResult() {
  Preferences p;
  p.begin("coldnode", false);
  String target = p.getString("ota_target", "");
  if (target.length()) p.remove("ota_target");
  p.end();
  if (target.length() && target != FW_VERSION) {
    coreiotReportFwState("FAILED", "version sau cap nhat khong khop");
  } else {
    coreiotReportFwState("UPDATED");
  }
}
