# Kịch bản demo kho lạnh (≈ 9–10 phút)

Quay một lần liền mạch bằng OBS hoặc Game Bar, nói trực tiếp vào video. Chia màn hình: trình duyệt (UI gateway, CoreIOT) bên trái, Serial Monitor và ảnh/quay điện thoại hướng vào mô hình kho lạnh bên phải.

## Chuẩn bị mô hình kho lạnh mini (15 phút, tuỳ chọn nhưng nên làm)

Mục đích: có nhiệt độ **thật** thấp để cảnh báo 5 °C có ý nghĩa. Không bắt buộc; nếu không làm, xem "Phương án B" bên dưới.

- 1 thùng/hộp xốp có nắp (loại đựng đồ ăn, ≈ 5–10 lít).
- 1–2 túi gel lạnh (hoặc chai nước đã đông lạnh), để ngăn đá ≥ 6 giờ trước khi quay. Đặt dưới đáy hộp.
- DHT20 nối bằng dây dài (Grove/dupont 30 cm) luồn qua khe nắp, đặt **lơ lửng giữa hộp, không chạm đá/gel** và không để nước đọng chảy vào cảm biến (có thể bọc túi zip hở một đầu).
- Board YoloUNO để **bên ngoài** hộp. LED/relay ở GPIO48 đóng vai trò "máy lạnh" (nhìn thấy LED sáng là máy lạnh đang chạy).
- Đóng nắp 10–15 phút cho nhiệt độ ổn định (thường khoảng 3–8 °C tuỳ lượng gel). Ghi nhiệt độ ổn định vào báo cáo (Bảng 4.x).
- Chỉ có túi gel nên nhiệt độ có thể không xuống tới 0–4 °C. Nếu hộp ổn định ở 7–9 °C, dùng **Phương án B** hoặc đặt `tempThreshold` cao hơn mức ổn định ≈ 1 °C.

Phương án B – không có hộp lạnh: để board ở nhiệt độ phòng, mở UI gateway và bấm **🧪 Chế độ demo (nhiệt độ phòng)**: ngưỡng được đặt theo nhiệt độ đang đo (+2 / +5 °C), mọi tính năng còn lại giữ nguyên. Nói rõ trong video đây là chế độ demo, ngưỡng thật của kho mát là 5 / 8 °C. Trên CoreIOT đặt `tempThreshold` = nhiệt độ phòng + 1 để RuleChain dùng cùng ngưỡng (xem `COREIOT_SETUP.md` mục 5).

## Trước khi quay (10 phút)

- [ ] Board cắm USB, Wi-Fi 2.4 GHz, `config.h` đã điền, firmware **v1.0.0** đang chạy.
- [ ] PC và board cùng mạng; gateway chạy (`run_demo.bat`), thấy 3 kho xanh trên `http://localhost:8080`.
- [ ] CoreIOT: dashboard, RuleChain, gói OTA v1.0.1 đã tải sẵn nhưng **chưa gán**; hộp thư email mở sẵn.
- [ ] Model AI đã huấn luyện (`ai/model.joblib`); để gateway chạy ≥ 2 phút cho AI học đường nền.
- [ ] Mô hình kho lạnh đã ổn định nhiệt độ (hoặc đã bấm Chế độ demo).
- [ ] Tắt thông báo hệ thống, đóng tab thừa, xoá token khỏi tầm nhìn (che bằng tab riêng).
- [ ] Đã build sẵn `firmware.bin` v1.0.1.

## Dòng thời gian

| Phút | Việc làm | Mục điểm |
|------|----------|----------|
| 0:00–0:45 | Giới thiệu bài toán kho lạnh thực phẩm (5 °C là ngưỡng nguy hiểm), sơ đồ kiến trúc (hình 2.1), nêu rõ kho 2–3 là giả lập, làm một mình | – |
| 0:45–2:00 | Mở `http://coldnode.local`: nhiệt độ/độ ẩm trong hộp, bật/tắt máy lạnh, đổi ngưỡng; NeoPixel đổi màu. **Mở nắp hộp** vài giây cho thấy nhiệt độ thật tăng | T07 |
| 2:00–3:30 | UI gateway: 3 kho, biểu đồ, bảng sự kiện; bấm bật máy lạnh `sim_02` từ gateway, node giả lập đổi trạng thái | T08, T10 |
| 3:30–5:00 | Bấm **🔥 Giả lập mất lạnh** trên kho thật: nhiệt tăng, vượt 5 °C → cảnh báo, máy lạnh tự bật, AI báo bất thường, sự kiện ghi lại; nói rõ đây là số liệu mô phỏng được tiêm vào. Bấm tiếp **🚪 Giả lập mở cửa** để thấy AI bắt xung đột ngột | T09, N06 |
| 5:00–6:30 | CoreIOT: dashboard cập nhật theo thời gian thực; RuleChain đã tạo alarm; mở email thông báo | T11, T12, T13 |
| 6:30–8:00 | Đồng bộ: đổi `temp_high` trên CoreIOT → gateway đổi theo; đổi trên gateway → `cfg_temp_high` đổi; gọi RPC `setFan` cho `sim_02` | T15 |
| 8:00–9:30 | OTA: gán gói v1.0.1 → xem `fw_state`, board khởi động lại, đèn nháy kiểu mới, `current_fw_version=1.0.1` | T14 |
| 9:30–10:00 | Tóm tắt, nêu hạn chế (AI huấn luyện trên dữ liệu mô phỏng, kho 2–3 giả lập, hộp xốp chỉ là mô hình thu nhỏ) | – |

Quay OTA ở cuối vì mất vài chục giây tải; nếu mạng chậm, cắt tua nhanh nhưng giữ đồng hồ trên màn hình.

## Mẹo cho người làm một mình

- Dùng nút **Giả lập mất lạnh / mở cửa** để chủ động tạo sự cố, nhưng nói rõ đây là số liệu mô phỏng. Cảnh mở nắp hộp thật (nhiệt tăng thật vài °C) làm video thuyết phục hơn.
- Quay thử một lần trước; mỗi mục điểm nên có một cảnh quay rõ để giảng viên đối chiếu với bảng tự đánh giá.
- Ghi lại mốc thời gian từng phần vào `docs/CHECKLIST.md` để điền vào báo cáo.
- Nếu hơi nước làm cảm biến đọc ẩm sát 100 %, đó là bình thường trong hộp lạnh; ngưỡng ẩm 95 % có thể kêu liên tục, khi đó nâng `hum_high` lên 100 trên UI.

## Sự cố thường gặp

| Hiện tượng | Cách xử lý |
|-----------|-----------|
| Board không vào Wi-Fi | Dùng mạng 2.4 GHz, kiểm tra SSID/mật khẩu, dùng điểm phát của điện thoại |
| Gateway không nhận dữ liệu từ board | Sai `GATEWAY_URL`; mở cổng 8080 trong tường lửa Windows; ping PC từ điện thoại cùng mạng |
| CoreIOT không nhận dữ liệu | Sai token; thử `mosquitto_pub` hoặc xem Serial; kiểm tra `COREIOT_HOST` |
| Không có email | Kiểm tra cấu hình mail server trong CoreIOT; dùng thông báo trong ứng dụng làm bằng chứng thay thế |
| OTA báo FAILED | Xem Serial lỗi HTTP; thử địa chỉ http/https khác; kiểm tra Title/Version khớp gói |
| AI báo liên tục | Gọi `curl -X POST http://localhost:8080/api/ai/reset` rồi đợi 2 phút |
| Cảnh báo > 5 °C liên tục dù không có sự cố | Hộp chưa đủ lạnh hoặc đang ở nhiệt độ phòng: bấm **🧪 Chế độ demo** |
| Không có DHT20 | Firmware tự mô phỏng (kho giả ≈ 3 °C); đặt `FORCE_SIMULATED_SENSOR 1` cho ổn định |
