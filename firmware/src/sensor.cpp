#include "sensor.h"

#include <DHT20.h>
#include <Wire.h>

#include "app_state.h"
#include "config.h"

static DHT20 dht20;
static float simBaseT = 3.0f;
static float simBaseH = 90.0f;

const char* sensorName() { return g.sensorSimulated ? "simulated" : "dht20"; }

void applyFan(bool on) {
  g.fan = on;
  digitalWrite(PIN_FAN, on ? HIGH : LOW);
}

void sensorBegin() {
  pinMode(PIN_FAN, OUTPUT);
  applyFan(false);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
#if FORCE_SIMULATED_SENSOR
  g.sensorSimulated = true;
#else
  dht20.begin();
  g.sensorSimulated = !dht20.isConnected();
#endif
  Serial.printf("[sensor] %s\n", g.sensorSimulated ? "KHONG thay DHT20 -> du lieu mo phong" : "DHT20 OK (0x38)");
}

// Mô hình mô phỏng đơn giản: sóng chậm + nhiễu; máy lạnh bật làm nguội nhanh hơn.
static void simulate(float &t, float &h) {
  float wave = 0.6f * sinf(millis() / 90000.0f);
  t = simBaseT + wave + ((float)random(-8, 9)) / 100.0f;
  h = simBaseH + 1.5f * sinf(millis() / 120000.0f) + ((float)random(-30, 31)) / 100.0f;
}

void sensorSample() {
  float t, h;
  if (g.sensorSimulated) {
    simulate(t, h);
  } else {
    int rc = dht20.read();
    if (rc != DHT20_OK) {
      Serial.printf("[sensor] doc DHT20 loi: %d\n", rc);
      return;  // giữ giá trị cũ
    }
    t = dht20.getTemperature();
    h = dht20.getHumidity();
  }
  // Sự cố "demo" (mất lạnh / mở cửa): cộng thêm độ lệch để kích hoạt cảnh báo mà không cần làm nóng thật.
  if (g.simHeatTicks > 0) {
    g.simOffset = min(g.simOffset + 0.9f, 12.0f);
    g.simHeatTicks--;
  } else {
    g.simOffset *= 0.88f;
  }
  if (g.fan && g.simHeatTicks == 0) g.simOffset *= 0.80f;  // đang mất lạnh: máy lạnh không hạ được nhiệt
  float spike = 0;
  if (g.simSpikeTicks > 0) {
    spike = 8.0f;
    g.simSpikeTicks--;
  }
  t += g.simOffset + spike;
  h -= 0.8f * g.simOffset;
  g.temperature = t;
  g.humidity = h;
  histPush(t, h);
}

void controlFan() {
  if (!g.autoMode || isnan(g.temperature)) return;
  if (g.temperature > g.threshold && !g.fan) applyFan(true);
  else if (g.temperature < g.threshold - 2.0f && g.fan) applyFan(false);
}
