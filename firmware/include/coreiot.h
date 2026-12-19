#pragma once
#include <Arduino.h>

// Kết nối trực tiếp CoreIOT bằng MQTT (access token): telemetry, thuộc tính, RPC, OTA.
void coreiotBegin();
void coreiotLoop();                       // gọi thường xuyên trong loop()
bool coreiotPublishTelemetry();           // gửi dữ liệu hiện tại
void coreiotPublishRaw(const char *topic, const String &payload);
void coreiotReportFwState(const char *state, const char *error = nullptr);
void coreiotRequestShared();              // yêu cầu lại thuộc tính shared (kiểm tra OTA, ngưỡng...)
