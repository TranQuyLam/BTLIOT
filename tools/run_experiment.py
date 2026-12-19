"""Chạy tự động bộ phép đo phía gateway cho Chương 4 (không cần phần cứng, không cần CoreIOT).

    python tools/run_experiment.py [--quiet-s 120] [--port 8098]

Các bước (mặc định tổng ≈ 7 phút):
  1. Khởi động gateway (chế độ local-only, CSDL tạm) + 2 node giả lập, chu kỳ 3 s.
  2. Giai đoạn bình thường 120 s: đếm số cảnh báo AI sai (lúc này không có sự cố nào được tạo).
  3. 12 lệnh bật/tắt máy lạnh: đo độ trễ phân phối lệnh gateway -> node.
  4. Gây "mất lạnh" (simHeat 40 s) lần lượt trên sim_02, sim_03: đo thời gian AI phát hiện
     và thời gian vượt ngưỡng cảnh báo (5 °C).
  5. Đo thời gian xử lý /api/ingest (300 lần) và thời gian suy luận AI (480 mẫu).
In kết quả ra màn hình; các sự kiện nằm trong CSDL tạm in ở cuối để bạn xem lại.
"""
import argparse
import json
import os
import signal
import statistics as st
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
PY = sys.executable


def call(base, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def summ(name, vals, unit="ms"):
    if not vals:
        print(f"- {name}: (không có dữ liệu)")
        return
    s = sorted(vals)
    print(f"- {name}: n={len(vals)}  TB={st.mean(vals):.1f} {unit}  min={s[0]:.1f}  max={s[-1]:.1f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8098)
    ap.add_argument("--quiet-s", type=int, default=120)
    ap.add_argument("--heat-wait-s", type=int, default=80)
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="coldexp_")
    db = os.path.join(tmp, "gw.db")
    cfg = os.path.join(tmp, "config.yaml")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write(f"""gateway:
  http_port: {a.port}
  db_path: {db}
  model_path: {os.path.join(ROOT, 'ai', 'model.joblib')}
coreiot:
  enabled: false
nodes:
  sim_02: {{ description: "Kho mát 02 (giả lập)", cloud_forward: true }}
  sim_03: {{ description: "Kho mát 03 (giả lập)", cloud_forward: true }}
policy:
  temp_high: 5.0
  temp_crit: 8.0
  hum_high: 95.0
""")
    base = f"http://127.0.0.1:{a.port}"
    gw = subprocess.Popen([PY, os.path.join(ROOT, "gateway", "main.py"), "--config", cfg, "--no-cloud"],
                          stdout=open(os.path.join(tmp, "gw.log"), "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(40):
            try:
                call(base, "/healthz")
                break
            except Exception:
                time.sleep(0.5)
        sim = subprocess.Popen([PY, os.path.join(ROOT, "gateway", "simulator.py"), "--gateway", base,
                                "--nodes", "sim_02,sim_03", "--interval", "3", "--no-keys"],
                               stdout=open(os.path.join(tmp, "sim.log"), "w"), stderr=subprocess.STDOUT)
        t_start = time.time()
        print(f"[1/5] giai đoạn bình thường {a.quiet_s} s ...", flush=True)
        time.sleep(a.quiet_s)
        t_quiet_end = time.time()

        print("[2/5] 12 lệnh bật/tắt máy lạnh ...", flush=True)
        for i in range(12):
            call(base, "/api/command", {"node": "sim_02", "method": "setFan", "params": i % 2 == 0})
            time.sleep(6)

        for node in ("sim_02", "sim_03"):
            print(f"[3/5] mất lạnh trên {node} ...", flush=True)
            call(base, "/api/command", {"node": "sim_02" if node == "sim_02" else node,
                                        "method": "setAuto", "params": True})
            time.sleep(6)
            call(base, "/api/command", {"node": node, "method": "simHeat", "params": 40})
            time.sleep(a.heat_wait_s)
            time.sleep(30)  # cho nguội, AI trở lại bình thường

        print("[4/5] đo thời gian xử lý ingest ...", flush=True)
        out = subprocess.run([PY, os.path.join(HERE, "bench_gateway.py"), "--gateway", base, "--n", "300"],
                             capture_output=True, text=True).stdout.strip()
        print(out)

        print("[5/5] đo suy luận AI ...", flush=True)
        sys.path.insert(0, os.path.join(ROOT, "gateway"))
        from gw.ai import AnomalyDetector
        det = AnomalyDetector(os.path.join(ROOT, "ai", "model.joblib"))
        lat, t0 = [], 1_700_000_000_000
        for i in range(480):
            s = time.perf_counter()
            det.analyze("bench_ai", t0 + i * 3000, 3.0 + 0.05 * (i % 7), 90.0)
            lat.append((time.perf_counter() - s) * 1000)
        summ("Suy luận AI mỗi mẫu", lat)

        # đếm cảnh báo AI sai trong giai đoạn bình thường (trước khi gây sự cố)
        import sqlite3
        con = sqlite3.connect(db)
        q0, q1 = int(t_start * 1000), int(t_quiet_end * 1000)
        fa = con.execute("SELECT node,COUNT(*) FROM events WHERE kind='ai_anomaly' AND severity='critical' "
                         "AND ts BETWEEN ? AND ? GROUP BY node", (q0, q1)).fetchall()
        print(f"- Cảnh báo AI sai trong {a.quiet_s} s bình thường: {dict(fa) if fa else '0 (không có)'}")
        con.close()
        print("\n--- phân tích sự kiện ---")
        print(subprocess.run([PY, os.path.join(HERE, "analyze_events.py"), "--db", db],
                             capture_output=True, text=True).stdout)
        print("CSDL tạm:", db)
        sim.send_signal(signal.SIGTERM)
    finally:
        gw.send_signal(signal.SIGTERM)


if __name__ == "__main__":
    main()
