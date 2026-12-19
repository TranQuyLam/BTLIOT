#pragma once
#include <Arduino.h>

// OTA qua CoreIOT: nhận shared attributes fw_title / fw_version, tải bản mới bằng HTTP Device API
// (/api/v1/<token>/firmware?title=..&version=..) rồi ghi vào phân vùng OTA và khởi động lại.
void otaOnSharedAttributes(const String &title, const String &version);  // gọi từ MQTT callback
void otaLoop();                                                          // thực thi trong loop()
void otaReportBootResult();                                              // sau reboot: báo UPDATED/FAILED
