# Việc bạn cần làm trước khi nộp

## 1. Kiểm chứng trên máy thật (bắt buộc)

- [ ] `pio run -e yolo_uno` biên dịch thành công (firmware chưa từng được biên dịch trong môi trường làm bài này).
- [ ] Nạp board, Serial thấy kết nối Wi-Fi, CoreIOT, gateway.
- [ ] Từng mục T07–T15 chạy được; mục nào không chạy thì **đổi "Có" thành "Không"** trong bảng tự đánh giá. Điểm cao nhất vẫn đạt nếu còn ≥ 8 điểm.
- [ ] `python tests/e2e_test.py` đạt 19/19 trên máy bạn.

## 2. Thông tin cá nhân trong báo cáo (chỗ tô vàng)

- [ ] Họ tên, MSSV, mã lớp, mã nhóm, tên giảng viên
- [ ] Link GitHub, link video demo
- [ ] Sửa tiêu đề trang (header) “Nhóm [Mã nhóm]” nếu cần
- [ ] Đổi tên file PDF thành `[Mã lớp]_[Mã nhóm]_BaoCaoIoT.pdf`

## 3. Ảnh chụp cần có

- [ ] Ảnh mô hình kho lạnh mini (hộp xốp, túi gel, cảm biến bên trong) và board nối dây (ghi rõ DHT20 hay mô phỏng)
- [ ] Webserver cục bộ trên điện thoại/PC (T07)
- [ ] UI gateway: 3 kho, sự kiện AI, đồ thị (T08, T09, T10, N06)
- [ ] CoreIOT: danh sách thiết bị, dashboard, RuleChain, alarm, email (T11–T13)
- [ ] OTA: trang gói firmware, Serial/telemetry `fw_state` (T14)
- [ ] Đồng bộ: thuộc tính shared/client trước và sau khi đổi (T15)

## 4. Số đo thật cần điền

Chạy các công cụ trong `tools/` trên dữ liệu thật và thay vào các ô `[ĐIỀN]` của báo cáo:

- [ ] Độ trễ phân phối lệnh (gateway → node)
- [ ] Độ trễ phát hiện bất thường của AI, số cảnh báo sai trong thời gian chạy bình thường
- [ ] Nhiệt độ thực trong hộp xốp: ghi lại khi đặt túi gel (ổn định ở mấy °C, trong bao lâu) và khi mở nắp
- [ ] Thời gian OTA, mức dùng RAM/Flash (`pio run` in ra)

Chỉ số AI hiện có (F1, recall…) lấy từ **dữ liệu mô phỏng**. Không trình bày như số liệu thật.

## 5. Báo cáo

- [ ] Mở file .docx trong Word → Ctrl+A → F9 để cập nhật mục lục (số trang đã điền sẵn theo bản dựng thử, có thể lệch 1 trang).
- [ ] Xoá toàn bộ ô tô vàng và dòng “Lưu ý khi nộp” sau khi điền xong.
- [ ] Rà lại bảng tự đánh giá (tên mục, "Có/Không", bằng chứng khớp với video).
- [ ] Xuất PDF.

## 6. GitHub

- [ ] Kiểm tra không có token/Wi-Fi thật: `git grep -n "access" ` và xem `.gitignore` đã loại `config.h`, `config.yaml`.
- [ ] Repo có README, đặt chế độ Public hoặc mời giảng viên.

## 7. Video

- [ ] 5–10 phút, theo `docs/DEMO_SCRIPT.md`, ghi mốc thời gian từng mục vào mô tả.

## 8. Khai báo công cụ AI

Phụ lục báo cáo đã có mục khai báo; hãy sửa cho đúng với cách bạn thực sự dùng.
