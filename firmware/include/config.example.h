// Sao chép file này thành include/config.h rồi điền thông tin thật.
// config.h nằm trong .gitignore: KHÔNG commit Wi-Fi / token thật lên GitHub.
#pragma once

// ---- Wi-Fi (2.4 GHz) ----
#define WIFI_SSID        "TEN_WIFI_2.4GHZ"
#define WIFI_PASSWORD    "MAT_KHAU_WIFI"

// ---- CoreIOT (kết nối trực tiếp, mô hình 1) ----
#define COREIOT_HOST     "app.coreiot.io"
#define COREIOT_PORT     1883
#define COREIOT_TOKEN    "DAN_ACCESS_TOKEN_CUA_THIET_BI"

// Địa chỉ HTTP(S) để tải firmware OTA (HTTP Device API: /api/v1/<token>/firmware?title=..&version=..).
// Firmware thử lần lượt từng địa chỉ cho tới khi tải được.
#define COREIOT_OTA_BASES { "https://app.coreiot.io", "http://app.coreiot.io" }

// ---- IoT Gateway cục bộ trên PC (để trống "" nếu chưa dùng) ----
#define GATEWAY_URL         "http://192.168.x.x:8080"   // IP của PC chạy gateway
#define GATEWAY_API_KEY  ""                            // trùng gateway.ingest_key nếu có đặt

// ---- Định danh ----
#define NODE_ID          "esp32s3_01"                  // trùng khóa trong gateway/config.yaml
#define FW_TITLE         "COLD_NODE"                    // trùng Title của gói OTA trên CoreIOT
#define MDNS_NAME        "coldnode"                     // http://coldnode.local

// ---- Chân YoloUNO ----
#define PIN_I2C_SDA      11
#define PIN_I2C_SCL      12
#define PIN_FAN          48     // LED trên board đóng vai trò máy lạnh/máy nén (có thể nối relay/quạt vào chân này)
#define PIN_NEO          45     // NeoPixel trạng thái

// 1 = luôn dùng dữ liệu mô phỏng (không cần cảm biến DHT20); 0 = tự dò DHT20, không thấy thì mô phỏng
#define FORCE_SIMULATED_SENSOR  0
