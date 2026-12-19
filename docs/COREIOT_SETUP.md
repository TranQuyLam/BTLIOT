# Hướng dẫn cấu hình CoreIOT

> Hướng dẫn viết theo kiến thức về giao diện ThingsBoard/CoreIOT, **chưa được kiểm tra trên server thật**. Tên menu có thể
> khác đôi chút; nếu khác, làm theo tinh thần và chụp ảnh màn hình làm bằng chứng.

## 1. Tài khoản và thiết bị

1. Đăng ký/đăng nhập CoreIOT (<https://app.coreiot.io>).
2. **Devices → Add device**, tạo 2 thiết bị:
   - `esp32s3_01` (profile mặc định hoặc `ColdRoom-Node`): node YoloUNO. Mở thiết bị → **Copy access token** → dán vào `firmware/include/config.h` (`COREIOT_TOKEN`).
   - `ColdStore-Gateway-01`: tick **Is gateway** khi tạo. Copy access token → dán vào `gateway/config.yaml` (`coreiot.gateway_token`).
3. Thiết bị con `sim_02`, `sim_03` sẽ tự xuất hiện khi gateway chạy (qua MQTT Gateway API). Không cần tạo tay.

Không đưa token thật vào Git.

## 2. Thuộc tính chia sẻ (shared attributes)

Trên thiết bị `esp32s3_01` (tab **Attributes → Shared**) có thể đặt:

| Khoá | Ý nghĩa |
|------|---------|
| `tempThreshold` | Ngưỡng bật máy lạnh tự động (°C); mặc định 4, tắt khi thấp hơn 2 °C |
| `sampleIntervalS` | Chu kỳ gửi telemetry (giây) |
| `autoFan` | `true`/`false` bật tắt chế độ tự động của máy lạnh |

Trên thiết bị `ColdStore-Gateway-01`: `temp_high`, `temp_crit`, `hum_high`, `publish_interval_s`, `offline_after_s`, `ai_enabled`.
Gateway tự kiểm tra giới hạn, giá trị ngoài khoảng bị từ chối và báo lại giá trị hiệu lực qua thuộc tính client `cfg_*`.

## 3. Telemetry sẽ thấy

- Node: `temperature`, `humidity`, `fan`, `autoMode`, `threshold`, `rssi`, `uptime`, `sensor`, `fw_version`; khi OTA thêm `fw_state`, `current_fw_title`, `current_fw_version`.
- Gateway: `nodes_online`, `anomaly_count`, `ai_score_<node>`, `ai_anomaly`, `ai_method`.

## 4. Dashboard (T11)

**Dashboards → Add → tên "Giám sát kho lạnh"**, thêm widget:

1. *Timeseries – Line chart*: `temperature`, `humidity` của `esp32s3_01`.
2. *Gauge/Digital gauge*: `temperature` (dải màu: ≤ 5 xanh, 5–8 vàng, > 8 đỏ; khi demo ở nhiệt độ phòng dời dải theo ngưỡng demo).
3. *Switch control* (RPC `setFan`) để bật/tắt máy lạnh từ xa.
4. *Alarms table* (hiện cảnh báo, mục 5).
5. *Timeseries*: `ai_score_esp32s3_01`, và *Entities table* các thiết bị con.

Chụp ảnh dashboard khi có dữ liệu sống.

## 5. RuleChain, cảnh báo và thông báo (T12, T13)

1. **Rule chains → Root Rule Chain → Add** (hoặc tạo chain riêng và đặt làm root cho device profile).
2. Nối: `Message Type Switch` (Post telemetry) → `Originator attributes` (Enrichment, lấy **shared attribute** `tempThreshold`, kết quả nằm trong `metadata.shared_tempThreshold`) → `Script filter` với nội dung:

   ```js
   var thr = parseFloat(metadata.shared_tempThreshold);
   if (isNaN(thr)) thr = 4;          // mặc định kho mát
   return msg.temperature > thr + 1;  // 4 °C + 1 = 5 °C: ngưỡng cảnh báo thực phẩm
   ```

   Cách này gắn ngưỡng cảnh báo với `tempThreshold` nên đổi một giá trị trên CoreIOT là đổi cả máy lạnh của node lẫn điều kiện cảnh báo (tiện khi demo ở nhiệt độ phòng: đặt `tempThreshold` = nhiệt độ phòng + 1). Nếu không dùng `Originator attributes`, thay bằng `return msg.temperature > 5;`.
3. Nhánh True → `Create alarm` (type `HighTemperature`, severity CRITICAL) → `Send email`/`Notification` (người nhận là email của bạn).
4. Nhánh tiếp theo → `RPC call request` với `{"method":"setFan","params":true}` để tự bật máy lạnh từ cloud (tuỳ chọn).
5. Thêm nhánh `Script filter`: `return msg.temperature <= thr;` (khai báo `thr` như trên) → `Clear alarm`.
6. Thông báo: vào **Notification center → Recipients/Rules** để gửi email hoặc thông báo trong ứng dụng khi có alarm.

Kiểm tra: bấm **🔥 Mất lạnh 40 s** → nhiệt độ vượt 5 °C → alarm xuất hiện trên dashboard → email đến. Lưu ảnh alarm, ảnh email, ảnh RuleChain.

## 6. OTA (T14)

1. `cd firmware && pio run -e yolo_uno_v101` → file `.pio/build/yolo_uno_v101/firmware.bin`.
2. **OTA updates → Add**: Title `COLD_NODE`, Version `1.0.1`, upload `firmware.bin`.
3. Gán gói cho `esp32s3_01` (tab **Device** hoặc qua Device profile).
4. Quan sát Serial và telemetry: `fw_state` đi qua DOWNLOADING → DOWNLOADED → VERIFIED → UPDATING → UPDATED, board khởi động lại, NeoPixel nháy kiểu v1.0.1, `current_fw_version = 1.0.1`.

Nếu tải thất bại, xem Serial: firmware thử `https://app.coreiot.io` rồi `http://app.coreiot.io`. Đổi địa chỉ trong `COREIOT_OTA_BASES` nếu CoreIOT dùng địa chỉ khác, và nhớ rằng `fw_state = FAILED` cũng được báo lên cloud.

## 7. Gateway và thiết bị con (T15)

1. Điền `gateway_token` rồi chạy gateway. Trên CoreIOT thấy `ColdStore-Gateway-01` online cùng `sim_02`, `sim_03`.
2. **Cloud → Local**: sửa `temp_high` (shared attribute của `ColdStore-Gateway-01`) → giao diện gateway cập nhật ngưỡng; thuộc tính `cfg_temp_high` trả về giá trị hiệu lực.
3. **Local → Cloud**: sửa ngưỡng trên giao diện gateway → `cfg_*` thay đổi trên CoreIOT.
4. **RPC**: từ dashboard gọi `setFan` tới `sim_02` → máy lạnh node giả lập bật, gateway phản hồi RPC.
5. **Mất mạng**: tắt Wi-Fi của PC 30 giây rồi bật lại → gateway đệm bản tin và gửi bù (timestamp cũ), khai báo lại thiết bị con.

Cách hiểu T15 (gateway là thiết bị CoreIOT, hai chiều qua thuộc tính + RPC + telemetry) nên được xác nhận với giảng viên.
