#pragma once
#include <Arduino.h>

// Trạng thái dùng chung của node (một luồng chính -> không cần mutex).
struct NodeState {
  float temperature = NAN;
  float humidity = NAN;
  bool fan = false;
  bool autoMode = true;          // tự bật máy lạnh (đầu ra GPIO48) khi vượt ngưỡng
  float threshold = 4.0f;        // °C (kho mát: bật lạnh > 4, tắt < 2), đồng bộ từ CoreIOT (thuộc tính shared tempThreshold)
  uint32_t intervalMs = 3000;    // chu kỳ đo + gửi (thuộc tính shared sampleIntervalS)

  bool sensorSimulated = false;  // true: không có DHT20 -> dữ liệu mô phỏng
  float simOffset = 0;           // độ lệch nhiệt "sự cố" dùng cho demo (lệnh simHeat/simSpike)
  int simHeatTicks = 0;
  int simSpikeTicks = 0;

  bool wifiOk = false;
  bool mqttOk = false;
  bool gatewayOk = false;
  bool otaBusy = false;
  uint32_t gwFail = 0;
  String ip;
  int rssi = 0;
};

extern NodeState g;
extern volatile bool g_rebootRequested;   // lệnh reboot: main thực hiện sau khi đã phản hồi

// Lịch sử ngắn để vẽ biểu đồ trên webserver của thiết bị (T07)
constexpr int HIST_LEN = 60;
extern float histT[HIST_LEN];
extern float histH[HIST_LEN];
extern int histCount;
void histPush(float t, float h);
