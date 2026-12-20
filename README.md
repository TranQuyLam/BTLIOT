# Hệ thống giám sát kho lạnh bảo quản thực phẩm

Bài tập lớn môn Internet vạn vật (CO3037), Trường ĐH Bách Khoa – ĐHQG-HCM.

| | |
|---|---|
| Sinh viên | Trần Quý Lâm – MSSV 2411851 – Lớp L02 (làm một mình) |
| Giảng viên | TS. Lê Trọng Nhân |
| Báo cáo | `CO3037_2411851_Report.pdf` (nộp trên LMS) |
| Video demo | <https://www.youtube.com/watch?v=OREJxZ5RXsg> |

## Bài toán

Kho mát bảo quản rau củ, thịt, cá, sữa phải giữ nhiệt độ ổn định, thường trong khoảng 0–5 °C. Trên 5 °C kéo dài là vùng nguy hiểm cho thực phẩm. Hai sự cố hay gặp là mở cửa kho (nhiệt tăng đột ngột) và mất lạnh (máy lạnh hỏng, nhiệt tăng dần).

Hệ thống gồm ba phần:

- **Node YoloUNO ESP32-S3** đo nhiệt độ, độ ẩm bằng DHT20, điều khiển máy lạnh (GPIO48), hiển thị trên LCD 1602 và chạy webserver cục bộ.
- **IoT Gateway** chạy trên PC (Python, FastAPI) tổng hợp dữ liệu nhiều kho, phát hiện bất thường bằng Isolation Forest, lưu sự kiện vào SQLite và có giao diện giám sát.
- **CoreIOT** (nền tảng ThingsBoard) nhận dữ liệu để vẽ dashboard, chạy RuleChain tạo cảnh báo và gửi thông báo.

Về phần cứng và dữ liệu, cần biết rõ:

- Chỉ có **một board thật** (`esp32s3_01`). Kho thứ 2 và 3 (`sim_02` rau củ, `sim_03` thịt cá) là **trình giả lập Python**, dùng để minh họa gateway nhiều kho.
- Kho lạnh thật được thay bằng **mô hình thu nhỏ**: xô đá chứa đá viên, cảm biến đặt bên trong.
- Board đã phải trả trước khi quay xong, nên dữ liệu của các cảnh T11–T13 trên CoreIOT được **gửi tay** qua HTTP Device API. Báo cáo có ghi rõ điều này.
- Nút "Giả lập mất lạnh / mở cửa" (lệnh `simHeat`, `simSpike`) chỉ tiêm số liệu mô phỏng để demo.

## Các mục đăng ký điểm

| Mục | Nội dung | Mã nguồn / tài liệu |
|-----|----------|---------------------|
| T07 | Webserver trên thiết bị: xem số liệu, điều khiển máy lạnh, đặt ngưỡng | `firmware/src/webui.cpp`, `firmware/include/web_page.h` |
| T08 | Gateway trên PC: nhận dữ liệu nhiều node, phân phối lệnh | `gateway/gw/core.py`, `gateway/gw/app.py` |
| T09 | AI trên gateway (Isolation Forest) | `gateway/gw/ai.py`, `gateway/gw/features.py`, `ai/train_baseline.py` |
| T10 | Giao diện local của gateway | `gateway/static/index.html` |
| T11 | Dashboard CoreIOT | `docs/COREIOT_SETUP.md` (mục 4) |
| T12 | RuleChain CoreIOT | `docs/COREIOT_SETUP.md` (mục 5), `docs/ColdStore_Alarm.rulechain.json` |
| T13 | Thông báo (Notification) | `docs/COREIOT_SETUP.md` (mục 5) |
| T15 | Đồng bộ Gateway ↔ CoreIOT: thuộc tính chia sẻ, RPC, đệm khi mất mạng | `gateway/gw/cloud.py` |
| N06 | Giao diện riêng phát hiện và ghi lại sự kiện | `gateway/static/index.html`, bảng `events` trong SQLite |

**T14 (OTA firmware) không đăng ký.** Mã OTA có trong `firmware/src/ota.cpp` nhưng chưa được kiểm chứng đầu–cuối trên CoreIOT nên không dùng để tính điểm. Bằng chứng cho từng mục (hình, mốc thời gian trong video) nằm trong báo cáo.

## Kiến trúc

```
YoloUNO ──HTTP POST /api/ingest──► Gateway (PC) ──MQTT Gateway API──► CoreIOT
   │  ◄── lệnh (trong phản hồi) ───┘     │  AI · SQLite · Web UI :8080       ▲
   └────────── MQTT v1/devices/me/* (kết nối trực tiếp) ─────────────────────┘
sim_02, sim_03 ──HTTP──► Gateway ── (thiết bị con trên CoreIOT)
```

- Node thật nối **trực tiếp** với CoreIOT (telemetry, RPC, thuộc tính chia sẻ) và đồng thời gửi dữ liệu cho gateway để gateway giám sát và chạy AI. Với node này `cloud_forward: false`, nên dữ liệu không lên CoreIOT hai lần.
- Hai node giả lập được gateway chuyển tiếp lên CoreIOT dưới dạng thiết bị con.

## Chạy thử nhanh (chỉ cần PC)

Không cần board, không cần CoreIOT. Yêu cầu Python 3.10 trở lên.

```bash
cd gateway
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp config.example.yaml config.yaml                      # Windows: copy config.example.yaml config.yaml
python ../ai/train_baseline.py --synthetic              # tạo ai/model.joblib (vài chục giây)
./run_demo.sh                                           # Windows: run_demo.bat
```

Mở <http://localhost:8080>: hai node giả lập xuất hiện. Bấm **Giả lập mất lạnh** hoặc **Giả lập mở cửa** trên một kho để thấy AI cảnh báo và sự kiện được ghi lại. Khi chưa điền token, gateway tự tắt phần cloud và chỉ chạy cục bộ.

Trên Windows, cho phép Python qua tường lửa ở cổng 8080 để board truy cập được gateway.

## Nạp firmware cho YoloUNO

1. Cài PlatformIO (VS Code hoặc CLI).
2. `cd firmware && cp include/config.example.h include/config.h`, rồi điền Wi-Fi, token thiết bị và IP của PC chạy gateway.
3. `pio run -e yolo_uno -t upload`, sau đó `pio device monitor` (115200).
4. Không có DHT20 vẫn chạy được: firmware tự chuyển sang dữ liệu mô phỏng (hoặc đặt `FORCE_SIMULATED_SENSOR 1`).
5. Webserver cục bộ: `http://coldnode.local` hoặc địa chỉ IP in ra Serial.

Đấu nối: DHT20 và LCD dùng chung bus I2C (SDA GPIO11, SCL GPIO12), máy lạnh (LED) ở GPIO48, NeoPixel ở GPIO45.

## Cấu hình và bảo mật

`gateway/config.yaml` và `firmware/include/config.h` chứa token thiết bị và mật khẩu Wi-Fi nên **không được commit** (đã có trong `.gitignore`). Repo chỉ có hai file mẫu là `gateway/config.example.yaml` và `firmware/include/config.example.h`, với giá trị giữ chỗ.

Gateway cũng đọc token từ biến môi trường `COREIOT_GATEWAY_TOKEN` nếu không điền trong file.

## Ngưỡng mặc định

| Thông số | Giá trị | Ý nghĩa |
|----------|---------|---------|
| Máy lạnh bật / tắt | > 4 °C / < 2 °C | node tự điều khiển (trễ 2 °C); đổi bằng lệnh `setThreshold` hoặc thuộc tính `tempThreshold` |
| `temp_high` | 5 °C | cảnh báo ở gateway |
| `temp_crit` | 8 °C | nghiêm trọng |
| `hum_high` | 95 %RH | nguy cơ đọng sương, nấm mốc |

Khi demo ở nhiệt độ phòng (không có đá), nút **Chế độ demo (nhiệt độ phòng)** trên giao diện gateway đặt ngưỡng theo nhiệt độ đang đo (+2 / +5 °C) rồi gửi `setThreshold` cho các node. Nút **Ngưỡng kho mát** trả về bảng trên. Khi quay video, ngưỡng của node thật được đặt 29 °C.

## Kết nối CoreIOT

Làm theo `docs/COREIOT_SETUP.md`: tạo thiết bị, thuộc tính, dashboard, RuleChain và thông báo. Rule chain `ColdStore Alarm` tạo alarm `HighTemperature` khi nhiệt độ vượt `tempThreshold` + 1 °C. Token điền vào `gateway/config.yaml` và `firmware/include/config.h`.

## AI (T09)

Isolation Forest (scikit-learn) chạy trên các đặc trưng tương đối so với đường nền: lệch nhiệt độ, lệch độ ẩm, tốc độ đổi nhiệt độ. Có cổng biên độ và khử nhiễu (2 mẫu để bật, 3 mẫu để tắt). Mô hình chạy trên gateway, không phải TinyML trên board.

`python ai/train_baseline.py --synthetic` huấn luyện lại và ghi `ai/report.json`. Các chỉ số trong báo cáo đo trên **dữ liệu mô phỏng**. Muốn số liệu thật, thu dữ liệu từ board rồi chạy với `--from-db`.

## Kiểm thử và đo đạc

```bash
python tests/e2e_test.py                                      # gateway + CoreIOT giả (amqtt), 19 kiểm tra
python tools/bench_gateway.py                                 # thông lượng, độ trễ gateway
python tools/run_experiment.py                                # chạy gateway + 2 kho giả lập khoảng 7 phút, in số đo cho Chương 4
python tools/analyze_events.py --db gateway/data/gateway.db   # độ trễ lệnh, độ trễ phát hiện của AI
python tools/stats.py <file.csv> --col 2 --skip-header        # cột 2 = temperature trong CSV xuất từ /api/export.csv
```

## Giới hạn đã biết

- Kiểm thử tự động dùng broker CoreIOT giả. Phía CoreIOT thật chỉ có quan sát khi quay demo, chưa đo độ trễ định lượng.
- Độ trễ gateway đo trên máy phát triển, chưa qua Wi-Fi.
- OTA chưa kiểm chứng; khi dùng qua HTTPS, firmware gọi `setInsecure()` (không kiểm tra chứng chỉ) và chưa xác minh checksum.
- Gateway không có xác thực người dùng, chỉ nên chạy trong mạng LAN tin cậy (có thể đặt `ingest_key`).
- Khi quay, node thật không có đợt vượt ngưỡng 29 °C nên LCD chưa được ghi lại ở mức cảnh báo.

## Công cụ AI đã dùng

Mã nguồn (firmware, gateway, AI), tài liệu, sơ đồ và báo cáo được soạn với sự hỗ trợ của trợ lý AI Claude (Anthropic): đề xuất kiến trúc, viết và kiểm thử mã, soạn cấu hình CoreIOT, vẽ sơ đồ và biên tập nội dung. AI không được dùng để tạo số liệu đo.

Sinh viên nối dây và nạp firmware lên board, dựng mô hình xô đá, thiết lập và sửa lỗi trên CoreIOT, chạy gateway, thực hiện các phép thử trên phần cứng, quay video, đưa mã lên GitHub và kiểm tra nội dung nộp. Chi tiết nằm ở Phụ lục A của báo cáo.

## Giấy phép

Thư viện `firmware/lib/DHT20` do Rob Tillaart viết (MIT), lấy từ mẫu của giảng viên.
