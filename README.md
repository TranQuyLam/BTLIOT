# Hệ thống giám sát kho lạnh bảo quản thực phẩm (BTL IoT – HCMUT)

Sinh viên: Trần Quý Lâm – MSSV 2411851 – Lớp L02 – GVHD: TS. Lê Trọng Nhân

- Video demo: <https://www.youtube.com/watch?v=OREJxZ5RXsg>
- Báo cáo: `L02_2411851_BaoCaoIoT.pdf` (nộp trên LMS)

Bài toán: kho mát/kho lạnh bảo quản thực phẩm (rau củ, thịt, cá, sữa) phải giữ nhiệt độ ổn định, thường 0–5 °C; vượt 5 °C kéo
dài là vùng nguy hiểm cho thực phẩm. Sự cố hay gặp: **mở cửa kho** (nhiệt tăng đột ngột) và **mất lạnh** (dàn lạnh/máy nén hỏng, nhiệt tăng dần).

Node **YoloUNO ESP32-S3** đo nhiệt độ/độ ẩm trong kho (DHT20), điều khiển **máy lạnh** (đầu ra GPIO48: LED/relay), chạy webserver cục bộ;
**IoT Gateway** trên PC tổng hợp nhiều kho, chạy **AI phát hiện bất thường (Isolation Forest)**, có giao diện giám sát và đồng bộ hai chiều với
**CoreIOT** (dashboard, RuleChain, thông báo, OTA).

> Dự án làm **một mình**, nên chỉ cần 1 board YoloUNO + 1 máy tính. Kho mát thứ 2 và 3 (`sim_02` rau củ, `sim_03` thịt cá) là
> **trình giả lập** Python (ghi rõ trong báo cáo), dùng để minh hoạ gateway nhiều kho.
> Kho lạnh thật được thay bằng **mô hình thu nhỏ**: xô đá chứa đá viên, cảm biến đặt bên trong.
> Không có hộp lạnh vẫn demo được nhờ nút **🧪 Chế độ demo (nhiệt độ phòng)** trên giao diện gateway.

## Chức năng ↔ mã mục điểm

| Mục | Nội dung | Nằm ở đâu |
|-----|----------|-----------|
| T07 | Webserver trên thiết bị (xem số liệu, điều khiển máy lạnh, đặt ngưỡng) | `firmware/src/webui.cpp`, `firmware/include/web_page.h` |
| T08 | Gateway trên PC (nhận dữ liệu nhiều node, phân phối lệnh) | `gateway/gw/core.py`, `gateway/gw/app.py` |
| T09 | AI trên gateway (Isolation Forest) | `gateway/gw/ai.py`, `gateway/gw/features.py`, `ai/train_baseline.py` |
| T10 | Giao diện local của gateway | `gateway/static/index.html` |
| T11 | Dashboard CoreIOT | `docs/COREIOT_SETUP.md` (mục 4) |
| T12 | RuleChain CoreIOT | `docs/COREIOT_SETUP.md` (mục 5) |
| T13 | Thông báo (Notification) | `docs/COREIOT_SETUP.md` (mục 5) |
| T14 | OTA firmware qua CoreIOT (có mã, **không đăng ký** vì chưa kiểm chứng đầu–cuối) | `firmware/src/ota.cpp`, `docs/COREIOT_SETUP.md` (mục 6) |
| T15 | Đồng bộ Gateway ↔ CoreIOT (thuộc tính chia sẻ, RPC, đệm khi mất mạng) | `gateway/gw/cloud.py` |
| N06 | Dashboard riêng phát hiện và ghi lại sự kiện | `gateway/static/index.html`, bảng `events` trong SQLite |

Mỗi mục chỉ được khai "Có" khi đã chạy thật trên phần cứng và có bằng chứng (ảnh, log, video).

Đăng ký trong báo cáo: T07–T13, T15 và N06. **Không đăng ký T14.** Dữ liệu T11–T13 lúc quay demo được gửi tay lên CoreIOT vì board đã phải trả; điều này được nêu rõ trong báo cáo (Mục 3.6, 5.2 và Phụ lục A).

## Kiến trúc

```
YoloUNO ──HTTP POST /api/ingest──► Gateway (PC) ──MQTT Gateway API──► CoreIOT
   │  ◄── lệnh (trong phản hồi) ───┘     │  AI · SQLite · Web UI :8080       ▲
   └────────── MQTT v1/devices/me/* (kết nối trực tiếp) ─────────────────────┘
sim_02, sim_03 ──HTTP──► Gateway ── (thiết bị con trên CoreIOT)
```

- Node thật kết nối **trực tiếp** CoreIOT (telemetry, RPC, shared attributes, OTA) và đồng thời gửi dữ liệu cho gateway
  để gateway giám sát và chạy AI. Cấu hình `cloud_forward: false` cho node này nên dữ liệu không bị gửi lên CoreIOT hai lần.
- Node giả lập được gateway chuyển tiếp lên CoreIOT làm **thiết bị con** (ThingsBoard Gateway MQTT API).

## Chạy thử nhanh (chỉ cần PC, không cần board, không cần CoreIOT)

Yêu cầu **Python ≥ 3.10**.

```bash
cd gateway
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp config.example.yaml config.yaml                        # Windows: copy config.example.yaml config.yaml
python ../ai/train_baseline.py --synthetic                # tạo ai/model.joblib (vài chục giây)
./run_demo.sh                                             # Windows: run_demo.bat
```

Mở <http://localhost:8080>: 2 node giả lập xuất hiện. Bấm **🔥 Giả lập mất lạnh** (hoặc **🚪 Giả lập mở cửa**) trên một kho để thấy AI cảnh báo, máy lạnh tự bật,
sự kiện được ghi lại. Khi chưa điền token, gateway tự tắt phần cloud và chỉ chạy cục bộ.

Windows: cho phép Python qua tường lửa ở cổng 8080 để board truy cập được gateway.

## Nạp firmware cho YoloUNO

1. Cài PlatformIO (VS Code hoặc CLI).
2. `cd firmware && cp include/config.example.h include/config.h`, rồi điền Wi-Fi, token thiết bị, IP của PC chạy gateway.
   `config.h` nằm trong `.gitignore`, **không commit** thông tin thật.
3. `pio run -e yolo_uno -t upload` rồi `pio device monitor` (115200).
4. Không có DHT20 vẫn chạy được: firmware tự chuyển sang dữ liệu mô phỏng (hoặc đặt `FORCE_SIMULATED_SENSOR 1`).
5. Webserver cục bộ: `http://coldnode.local` hoặc IP in ra Serial.

Nút **Giả lập mất lạnh / Mất lạnh 40 s** (lệnh `simHeat`) và **Giả lập mở cửa** (lệnh `simSpike`) chỉ **tiêm số liệu mô phỏng** để demo; báo cáo ghi rõ điều này.

### Ngưỡng mặc định (kho mát thực phẩm)

| Thông số | Giá trị | Ý nghĩa |
|----------|---------|---------|
| Máy lạnh bật / tắt | > 4 °C / < 2 °C | node tự điều khiển (trễ 2 °C), đổi bằng `setThreshold` hoặc `tempThreshold` |
| `temp_high` | 5 °C | cảnh báo (gateway) |
| `temp_crit` | 8 °C | nghiêm trọng |
| `hum_high` | 95 %RH | đọng sương, nấm mốc |

Khi demo ở nhiệt độ phòng (không có hộp lạnh), bấm **🧪 Chế độ demo (nhiệt độ phòng)** trên UI gateway: ngưỡng được đặt theo
nhiệt độ đang đo (+2 / +5 °C) và gửi `setThreshold` cho các node; **❄️ Ngưỡng kho mát** trả về giá trị trên.

## Kết nối CoreIOT

Làm theo `docs/COREIOT_SETUP.md` (tạo thiết bị, thuộc tính, dashboard, RuleChain, thông báo, gói OTA). Token đặt trong
`gateway/config.yaml` (hoặc biến môi trường `COREIOT_GATEWAY_TOKEN`) và `firmware/include/config.h`.

## OTA (không đăng ký T14)

Phần này có mã nguồn nhưng chưa được kiểm chứng đầu–cuối trên CoreIOT nên không dùng để tính điểm.

Hai môi trường build: `yolo_uno` (v1.0.0) và `yolo_uno_v101` (v1.0.1, đèn nháy khác khi khởi động để nhìn thấy bản mới).
`pio run -e yolo_uno_v101` tạo `.pio/build/yolo_uno_v101/firmware.bin`; tải lên CoreIOT với Title `COLD_NODE`, Version `1.0.1`.

## AI (T09)

Isolation Forest (scikit-learn) trên đặc trưng tương đối so với đường nền: lệch nhiệt độ, lệch độ ẩm, tốc độ đổi nhiệt độ.
Có cổng biên độ và khử nhiễu (2 mẫu bật, 3 mẫu tắt). Chạy `python ai/train_baseline.py --synthetic` để huấn luyện lại và
sinh `ai/report.json`. Các chỉ số trong báo cáo là trên **dữ liệu mô phỏng**; muốn số thật, thu dữ liệu từ board rồi chạy
`--from-db`.

## Kiểm thử và đo đạc

```bash
python tests/e2e_test.py                                  # gateway + CoreIOT giả (amqtt), 19 kiểm tra
python tools/bench_gateway.py                             # thông lượng/độ trễ gateway
python tools/run_experiment.py                           # tự chạy gateway + 2 kho giả lập ≈ 7 phút, in số đo cho Chương 4
python tools/analyze_events.py --db gateway/data/gateway.db   # độ trễ lệnh, độ trễ phát hiện AI
python tools/stats.py <file.csv> --col 2 --skip-header   # cột 2 = temperature trong CSV xuất từ /api/export.csv
```

## Giới hạn đã biết

- Firmware được kiểm tra kiểu trên máy chủ nhưng cần được biên dịch và chạy trên board thật.
- Kết nối CoreIOT thật chưa được kiểm thử tự động (test dùng broker giả); tên menu trên giao diện CoreIOT có thể khác hướng dẫn.
- OTA qua HTTPS dùng `setInsecure()` (không kiểm tra chứng chỉ) và chưa xác minh checksum; chỉ phù hợp mục đích học tập.
- Gateway không có xác thực người dùng; chỉ chạy trong mạng LAN tin cậy (có thể đặt `ingest_key`).

## Công cụ AI đã dùng

Mã nguồn, tài liệu và báo cáo được soạn với sự hỗ trợ của Claude (Anthropic). Sinh viên chịu trách nhiệm kiểm tra, chạy
thử và hiểu nội dung nộp.

## Giấy phép

Thư viện `firmware/lib/DHT20` do Rob Tillaart viết (MIT), lấy từ mẫu của giảng viên.
