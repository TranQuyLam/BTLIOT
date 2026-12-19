#pragma once
#include <Arduino.h>

// Cảnh báo tại chỗ cho node kho lạnh:
//   - Module đèn giao thông ACLAB (cắm cổng D3-D4 -> GPIO6/GPIO7): xanh = bình thường,
//     vàng = vượt ngưỡng, đỏ nhấp nháy = nguy hiểm (vượt ngưỡng + ALARM_CRIT_DELTA)
//   - LCD 16x2 I2C (PCF8574) dùng chung bus I2C với DHT20 (GPIO11/12): nhiệt độ, độ ẩm, trạng thái
enum AlarmLevel : uint8_t { ALARM_OK = 0, ALARM_WARN = 1, ALARM_CRIT = 2 };

void alarmIoBegin();                                   // gọi sau sensorBegin() (đã có Wire.begin)
void alarmIoLoop();                                    // gọi liên tục trong loop(), không chặn
AlarmLevel alarmLevel();                               // mức hiện tại (có trễ 0.3 °C chống chập chờn)
void alarmShowMessage(const char *l0, const char *l1);  // in ngay 2 dòng lên LCD (OTA...)
void alarmIoRefresh();                                 // buộc vẽ lại màn hình ở lần loop kế tiếp
