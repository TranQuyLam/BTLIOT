"""Chạy chuỗi bình thường mô phỏng dài (mặc định 2,5 giờ, 3 s/mẫu) qua bộ phát hiện AI và đếm cảnh báo sai.

    python tools/long_normal_test.py [--hours 2.5]

Hai chuỗi: kho mát 3,0 °C / 90 %RH và 1,5 °C / 86 %RH (không có sự cố nào được chèn vào).
Mọi lần AI bật cờ trong các chuỗi này đều là cảnh báo sai. Chạy offline, không cần gateway.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "gateway"))
sys.path.insert(0, os.path.join(HERE, "..", "ai"))
from gw.ai import AnomalyDetector  # noqa: E402
from train_baseline import STEP_MS, synth_series  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=2.5)
    a = ap.parse_args()
    n = int(a.hours * 3600 * 1000 / STEP_MS)
    det = AnomalyDetector(os.path.join(HERE, "..", "ai", "model.joblib"))
    print(f"phương pháp: {det.method}; mỗi chuỗi {n} mẫu ({a.hours} giờ)")
    total = 0
    for k, (bt, bh, seed) in enumerate([(3.0, 90.0, 101), (1.5, 86.0, 102)]):
        node = f"normal_{k}"
        flags = 0
        for ts, t, h, _ in synth_series(n, seed, bt, bh, anomalies=False):
            r = det.analyze(node, ts, t, h)
            if r.get("changed") and r.get("anomaly"):
                flags += 1
        print(f"chuỗi {k + 1} (nền {bt} °C): {flags} cảnh báo sai")
        total += flags
    print(f"Tổng cảnh báo sai: {total}")


if __name__ == "__main__":
    main()
