#pragma once
#include <Arduino.h>
#include <ArduinoJson.h>

// Cấu hình lưu bền trong NVS (sống sót qua reset / OTA)
void settingsLoad();
void settingsSave();

// Thực thi một lệnh điều khiển; dùng chung cho: RPC từ CoreIOT, lệnh từ IoT Gateway, webserver.
// Lệnh: setFan/setValue(bool), getFan/getValue, setAuto(bool), setThreshold(số), setInterval(giây),
//       simHeat(giây), simSpike, getState, reboot
// Trả về false nếu lệnh không hợp lệ; `result` chứa phản hồi gửi lại.
bool applyCommand(const char *method, JsonVariantConst params, JsonDocument &result);

// Điền trạng thái hiện tại vào JSON (dùng cho RPC getState, webserver, gateway)
void fillState(JsonDocument &doc);
