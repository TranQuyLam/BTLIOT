"""Vẽ các hình minh hoạ dùng trong báo cáo (kích thước theo inch, chèn vào trang A4 gần như 1:1).

    python docs/make_figures.py        # xuất PNG vào docs/figures/
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)
plt.rcParams["font.family"] = "DejaVu Sans"

C = {"edge": "#334155", "node": "#e0f2fe", "gw": "#fef3c7", "cloud": "#dcfce7", "user": "#f1f5f9",
     "ai": "#fce7f3", "arrow": "#475569", "txt": "#0f172a", "red": "#b91c1c", "green": "#15803d"}
FS = 7.4   # cỡ chữ thân (pt)


def box(ax, x, y, w, h, text, fc, fs=FS, bold=False, ec=None, lw=1.0, ha="center"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.06", fc=fc,
                                ec=ec or C["edge"], lw=lw))
    if text:
        tx = x + w / 2 if ha == "center" else x + 0.1
        ax.text(tx, y + h / 2, text, ha=ha, va="center", fontsize=fs, color=C["txt"],
                fontweight="bold" if bold else "normal", linespacing=1.3)


def arrow(ax, p, q, text="", fs=6.6, both=False, color=None, off=(0, 0.04), va="bottom"):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=color or C["arrow"],
                                                     lw=1.1, shrinkA=1, shrinkB=1))
    if text:
        ax.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], text, ha="center", va=va, fontsize=fs,
                color=color or C["arrow"], linespacing=1.2, bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)
    return fig, ax


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=220, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("đã vẽ", name)


# ----------------------------------------------------------------------------- Hình 2.1
def fig_architecture():
    W, H = 7.15, 5.5
    fig, ax = canvas(W, H)
    ax.add_patch(FancyBboxPatch((0.05, 0.55), 4.9, 4.38, boxstyle="round,pad=0.01,rounding_size=0.08", fc="#f8fafc",
                                ec="#94a3b8", lw=0.9, ls="--"))
    ax.text(0.15, 0.68, "Mạng cục bộ (Wi-Fi / LAN)", fontsize=6.8, color="#64748b", va="center")
    box(ax, 0.15, 2.85, 1.75, 1.8, "Kho mát 1 (mô hình)\nYoloUNO ESP32-S3\n(esp32s3_01)\nDHT20, máy lạnh, NeoPixel\nWebserver cục bộ (T07)\nOTA, RPC, thuộc tính", C["node"], 7)
    box(ax, 0.15, 0.85, 1.75, 1.6, "Kho mát 2, 3\n(giả lập bằng Python)\nsim_02 rau củ, sim_03 thịt cá\nchỉ kết nối qua Gateway", C["node"], 7)
    box(ax, 2.65, 0.75, 2.2, 4.1, "", C["gw"])
    ax.text(3.75, 4.62, "IoT Gateway trên PC\n(Python / FastAPI)", ha="center", va="center", fontsize=7.6, fontweight="bold")
    for i, (t, c) in enumerate([("Tổng hợp + hàng đợi lệnh (T08)", "white"), ("AI Isolation Forest (T09)", C["ai"]),
                                ("SQLite: telemetry + sự kiện", "white"), ("Giao diện local (T10, N06)", "white"),
                                ("Liên kết CoreIOT (T15)", "white")]):
        box(ax, 2.78, 3.65 - i * 0.7, 1.94, 0.52, t, c, 6.9)
    box(ax, 5.6, 0.75, 1.5, 4.1, "", C["cloud"])
    ax.text(6.35, 4.62, "Server\nCoreIOT", ha="center", va="center", fontsize=7.6, fontweight="bold")
    for i, t in enumerate(["Thiết bị +\nGateway", "Dashboard\n(T11)", "RuleChain\n(T12)", "Notification\n(T13)", "OTA\nfirmware (T14)"]):
        box(ax, 5.7, 3.65 - i * 0.7, 1.3, 0.52, t, "white", 6.7)
    arrow(ax, (1.9, 4.1), (2.65, 4.1), "HTTP POST\n/api/ingest", off=(0, 0.03))
    arrow(ax, (2.65, 3.2), (1.9, 3.2), "lệnh trong\nphản hồi", color=C["red"], off=(0, -0.38), va="bottom")
    arrow(ax, (1.9, 1.65), (2.65, 1.65), "HTTP POST", off=(0, 0.03))
    arrow(ax, (4.85, 1.45), (5.6, 1.45), "MQTT\nv1/gateway/*", both=True, off=(0, 0.03))
    ax.plot([1.0, 1.0, 6.35, 6.35], [4.67, 5.12, 5.12, 4.87], color=C["green"], lw=1.3)
    ax.annotate("", xy=(1.0, 4.66), xytext=(1.0, 4.85), arrowprops=dict(arrowstyle="-|>", color=C["green"], lw=1.3))
    ax.annotate("", xy=(6.35, 4.86), xytext=(6.35, 5.05), arrowprops=dict(arrowstyle="-|>", color=C["green"], lw=1.3))
    ax.text(3.7, 5.34, "Kết nối trực tiếp: MQTT v1/devices/me/* (telemetry, RPC, thuộc tính) + HTTP tải OTA",
            ha="center", fontsize=6.8, color=C["green"])
    box(ax, 2.95, 0.12, 1.6, 0.4, "Trình duyệt (UI local)", C["user"], 6.7)
    box(ax, 5.7, 0.12, 1.3, 0.4, "Người dùng", C["user"], 6.7)
    arrow(ax, (3.75, 0.52), (3.75, 0.75), color="#64748b")
    arrow(ax, (6.35, 0.52), (6.35, 0.75), color="#64748b")
    save(fig, "hinh_2_1_kien_truc.png")


# ----------------------------------------------------------------------------- Hình 2.2
def fig_decomposition():
    W = 7.1
    fig, ax = canvas(W, 6.15)
    box(ax, 1.55, 5.62, 4.0, 0.45, "Hệ thống giám sát kho lạnh bảo quản thực phẩm", "#e2e8f0", 8.2, bold=True)
    feats = [
        ("F01  Đo nhiệt độ, độ ẩm", ["Đọc DHT20 qua I2C (0x38)", "Gắn thời gian, làm tròn", "Mô phỏng khi thiếu cảm biến"], C["node"]),
        ("F02  Điều khiển máy lạnh", ["Tự động theo ngưỡng (trễ 2 °C)", "Điều khiển tay (web, dashboard)", "NeoPixel báo trạng thái"], C["node"]),
        ("F03  Webserver cục bộ (T07)", ["Hiển thị số liệu + biểu đồ", "Điều khiển máy lạnh, đặt ngưỡng", "Nút mất lạnh / mở cửa để demo"], C["node"]),
        ("F04  Gateway tổng hợp (T08)", ["Nhận dữ liệu nhiều kho", "Phân phối lệnh cho node", "Chuyển tiếp lên CoreIOT"], C["gw"]),
        ("F05  AI bất thường (T09)", ["Trích đặc trưng (độ lệch, dT/dt)", "Isolation Forest + khử nhiễu", "Gửi kết quả lên CoreIOT"], C["ai"]),
        ("F06  Giao diện local (T10, N06)", ["Dashboard thời gian thực", "Ghi nhận sự kiện (SQLite)", "Xuất CSV telemetry"], C["gw"]),
        ("F07  Giám sát từ xa (T11–T13)", ["Dashboard CoreIOT", "RuleChain → báo động", "Notification khi vượt ngưỡng"], C["cloud"]),
        ("F08  OTA + đồng bộ (T14, T15)", ["OTA firmware qua CoreIOT", "Đồng bộ cấu hình Gateway", "RPC điều khiển từ xa"], C["cloud"]),
    ]
    w, h, gx, gy = 3.4, 1.15, 0.2, 0.2
    x0 = (W - (2 * w + gx)) / 2
    for i, (name, subs, col) in enumerate(feats):
        r, c = divmod(i, 2)
        x = x0 + c * (w + gx)
        y = 4.2 - r * (h + gy)
        box(ax, x, y, w, h, "", col)
        ax.text(x + 0.12, y + h - 0.2, name, ha="left", va="center", fontsize=7.8, fontweight="bold")
        for j, t in enumerate(subs):
            ax.text(x + 0.15, y + h - 0.5 - j * 0.24, "• " + t, ha="left", va="center", fontsize=7.2)
    ax.plot([W / 2, W / 2], [5.62, 5.4], color=C["arrow"], lw=1)
    save(fig, "hinh_2_2_phan_ra_chuc_nang.png")


# ----------------------------------------------------------------------------- Hình 3.1
def fig_wiring():
    W, H = 6.4, 3.3
    fig, ax = canvas(W, H)
    box(ax, 2.35, 0.55, 1.9, 2.55, "", "#e0f2fe", lw=1.5)
    ax.text(3.3, 2.9, "YoloUNO (ESP32-S3)", ha="center", fontsize=8, fontweight="bold")
    left = [("3V3", 2.45, "#dc2626", "VCC"), ("GND", 2.05, "#111827", "GND"), ("GPIO11 (SDA)", 1.65, "#2563eb", "SDA"),
            ("GPIO12 (SCL)", 1.25, "#16a34a", "SCL")]
    for name, y, col, _ in left:
        ax.plot([2.25, 2.35], [y, y], color=C["edge"], lw=2.2)
        ax.text(2.45, y, name, va="center", fontsize=7.2)
        ax.plot([1.5, 2.25], [y, y], color=col, lw=1.8)
    box(ax, 0.1, 1.05, 1.4, 1.65, "Cảm biến\nDHT20\n(I2C, 0x38)\nVCC | GND |\nSDA | SCL", C["node"], 7.2)
    for name, y in [("GPIO48", 1.2), ("GPIO45", 0.8)]:
        ax.plot([4.25, 4.35], [y, y], color=C["edge"], lw=2.2)
        ax.text(4.15, y, name, va="center", ha="right", fontsize=7.2)
    box(ax, 4.9, 1.0, 1.4, 0.8, "Máy lạnh (relay)\n(LED GPIO48 làm\nchỉ thị máy lạnh)", "#fee2e2", 6.8)
    box(ax, 4.9, 0.1, 1.4, 0.6, "NeoPixel trạng thái\n(trên board)", "#ede9fe", 6.8)
    ax.plot([4.35, 4.9], [1.2, 1.4], color="#b45309", lw=1.8)
    ax.plot([4.35, 4.9], [0.8, 0.4], color="#7c3aed", lw=1.8)
    box(ax, 2.0, 0.02, 2.6, 0.38, "USB-C: nguồn + nạp + Serial 115200", C["user"], 6.8)
    save(fig, "hinh_3_1_dau_noi.png")


# ----------------------------------------------------------------------------- OTA sequence
def fig_ota():
    W, H = 7.0, 4.1
    fig, ax = canvas(W, H)
    cols = {"Người dùng": 0.85, "CoreIOT": 3.5, "ESP32-S3 (node)": 6.15}
    for n, x in cols.items():
        box(ax, x - 0.75, 3.7, 1.5, 0.36, n, "#e2e8f0", 7.8, bold=True)
        ax.plot([x, x], [0.1, 3.7], color="#94a3b8", lw=0.9, ls="--")
    steps = [
        (3.4, "Người dùng", "CoreIOT", "1. Tải firmware.bin (COLD_NODE v1.0.1)"),
        (3.0, "Người dùng", "CoreIOT", "2. Gán gói cho thiết bị"),
        (2.6, "CoreIOT", "ESP32-S3 (node)", "3. Shared attributes: fw_title, fw_version"),
        (2.2, "ESP32-S3 (node)", "CoreIOT", "4. Telemetry fw_state = DOWNLOADING"),
        (1.8, "ESP32-S3 (node)", "CoreIOT", "5. HTTP GET /api/v1/<token>/firmware"),
        (1.4, "CoreIOT", "ESP32-S3 (node)", "6. Trả file nhị phân (ghi phân vùng OTA)"),
        (1.0, "ESP32-S3 (node)", "CoreIOT", "7. fw_state: DOWNLOADED → VERIFIED → UPDATING"),
        (0.6, "ESP32-S3 (node)", "CoreIOT", "8. Khởi động lại; UPDATED, current_fw_version=1.0.1"),
    ]
    for y, a, b, t in steps:
        xa, xb = cols[a], cols[b]
        arrow(ax, (xa, y), (xb, y), color=C["arrow"])
        ax.text((xa + xb) / 2, y + 0.05, t, ha="center", va="bottom", fontsize=7, color=C["txt"])
    save(fig, "hinh_3_ota_tuan_tu.png")


# ----------------------------------------------------------------------------- Đồng bộ T15
def fig_sync():
    W, H = 7.0, 3.5
    fig, ax = canvas(W, H)
    box(ax, 0.05, 0.1, 2.6, 3.3, "", C["cloud"])
    ax.text(1.35, 3.17, "CoreIOT: thiết bị Gateway", ha="center", fontsize=7.8, fontweight="bold")
    box(ax, 0.17, 2.0, 2.36, 0.88, "Shared attributes:\ntemp_high, temp_crit,\nhum_high, publish_interval_s,\nai_enabled", "white", 6.7)
    box(ax, 0.17, 1.2, 2.36, 0.6, "Thiết bị con (sim_02, sim_03)\n+ RPC", "white", 6.9)
    box(ax, 0.17, 0.22, 2.36, 0.78, "Client attributes + telemetry:\ncfg_*, nodes, nodes_online,\nanomaly_count, ai_score_*", "white", 6.7)
    box(ax, 4.35, 0.1, 2.6, 3.3, "", C["gw"])
    ax.text(5.65, 3.17, "IoT Gateway local (PC)", ha="center", fontsize=7.8, fontweight="bold")
    box(ax, 4.47, 2.0, 2.36, 0.88, "Chính sách hiệu lực\n(áp dụng + kiểm tra\ngiới hạn)", "white", 6.9)
    box(ax, 4.47, 1.2, 2.36, 0.6, "Hàng đợi lệnh theo node\n→ phân phối", "white", 6.9)
    box(ax, 4.47, 0.22, 2.36, 0.78, "Bộ đệm store-and-forward\n(khi mất kết nối cloud)", "white", 6.9)
    arrow(ax, (2.65, 2.45), (4.35, 2.45), "① Cloud → Local\ncấu hình (shared attrs)", off=(0, 0.03))
    arrow(ax, (4.35, 1.5), (2.65, 1.5), "② RPC → node\n+ phản hồi", both=True, off=(0, 0.03))
    arrow(ax, (4.35, 0.6), (2.65, 0.6), "③ Local → Cloud:\ntelemetry, cfg_*,\nkết quả AI", off=(0, 0.03))
    save(fig, "hinh_3_dong_bo_t15.png")


# ----------------------------------------------------------------------------- AI pipeline + confusion
def fig_ai():
    rp = os.path.join(HERE, "..", "ai", "report.json")
    rep = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else None
    fig = plt.figure(figsize=(7.0, 2.9))
    ax = fig.add_axes([0.0, 0.0, 0.64, 1.0])
    ax.set_xlim(0, 4.5)
    ax.set_ylim(0, 2.9)
    ax.axis("off")
    ax.text(2.25, 2.65, "Quy trình AI trên IoT Gateway (T09)", ha="center", fontsize=8.2, fontweight="bold")
    stages = [("Mẫu (T, H)\ntừ node", C["user"]), ("Đặc trưng:\nΔT, ΔH,\ndT/dt", "white"), ("Isolation\nForest\n(200 cây)", C["ai"]),
              ("Cổng biên\nđộ + khử\nnhiễu (2/3)", "white"), ("Sự kiện +\ngửi\nCoreIOT", C["cloud"])]
    bw, gap = 0.7, 0.18
    for i, (s, c) in enumerate(stages):
        x = 0.04 + i * (bw + gap)
        box(ax, x, 1.1, bw, 1.15, s, c, 6.8)
        if i:
            ax.annotate("", xy=(x - 0.01, 1.68), xytext=(x - gap + 0.01, 1.68),
                        arrowprops=dict(arrowstyle="-|>", color=C["arrow"], lw=1.1))
    ax.text(2.25, 0.55, "Đường nền T_nền, H_nền: trung bình mũ, chỉ học từ mẫu bình thường\n→ một mô hình dùng chung cho nhiều kho",
            ha="center", va="center", fontsize=6.7, color="#475569")
    ax2 = fig.add_axes([0.70, 0.2, 0.28, 0.58])
    if rep:
        cm = rep["confusion"]
        mat = [[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]]
        ax2.imshow(mat, cmap="Blues")
        for i in range(2):
            for j in range(2):
                ax2.text(j, i, str(mat[i][j]), ha="center", va="center", fontsize=9,
                         color="white" if mat[i][j] > max(map(max, mat)) / 2 else "black")
        ax2.set_xticks([0, 1], ["Dự đoán\nbình thường", "Dự đoán\nbất thường"], fontsize=6.3)
        ax2.set_yticks([0, 1], ["Thực tế\nbình thường", "Thực tế\nbất thường"], fontsize=6.3)
        ax2.tick_params(length=0)
        fig.text(0.84, 0.93, f"Ma trận nhầm lẫn (dữ liệu mô phỏng)\nF1 = {rep['f1']:.2f}, recall = {rep['recall']:.2f}, "
                 f"{rep['episodes_detected']}/{rep['episodes']} sự cố", ha="center", va="top", fontsize=6.8)
    save(fig, "hinh_3_ai.png")


if __name__ == "__main__":
    fig_architecture()
    fig_decomposition()
    fig_wiring()
    fig_ota()
    fig_sync()
    fig_ai()
