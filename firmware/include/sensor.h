#pragma once
#include <Arduino.h>

void sensorBegin();           // dò DHT20 (I2C 0x38); không thấy -> chế độ mô phỏng
void sensorSample();          // đọc/mô phỏng -> g.temperature, g.humidity (+ độ lệch demo)
void controlFan();            // tự động bật/tắt máy lạnh theo ngưỡng (có trễ 2 °C)
void applyFan(bool on);       // xuất ra chân PIN_FAN
const char* sensorName();
