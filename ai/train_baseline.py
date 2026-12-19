"""Huấn luyện mô hình phát hiện bất thường (Isolation Forest) cho AI trên IoT Gateway (T09).

Hai nguồn dữ liệu huấn luyện:
  1) --synthetic         : sinh dữ liệu "bình thường" mô phỏng (chạy lần đầu, chưa có dữ liệu thật)
  2) --from-db <sqlite>  : dùng dữ liệu thật gateway đã ghi (bảng telemetry), loại mẫu bị AI/ngưỡng gắn cờ

Sau khi huấn luyện, script đánh giá nhanh trên tập kiểm tra có chèn bất thường (spike, tăng nhiệt
nhanh) và in ma trận nhầm lẫn + ghi ai/report.json (dùng làm số liệu cho Chương 4 của báo cáo).

    python train_baseline.py --synthetic
    python train_baseline.py --from-db ../gateway/data/gateway.db --nodes esp32s3_01,sim_02 --hours 2
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sqlite3
import sys
import time

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "gateway"))
from gw.features import FEATURE_NAMES, FeatureWindow, significant  # noqa: E402

STEP_MS = 3000  # chu kỳ lấy mẫu giả định 3 s


def synth_series(n: int, seed: int, base_t=3.0, base_h=90.0, anomalies=False):
    """Sinh chuỗi (ts, T, H, label). label=1 là bất thường (chỉ khi anomalies=True)."""
    rng = random.Random(seed)
    ts0 = 1_700_000_000_000
    rows, off, heat, spike = [], 0.0, 0, 0
    for i in range(n):
        label = 0
        if anomalies:
            if heat == 0 and spike == 0 and rng.random() < 0.004:
                heat = rng.randint(8, 16)       # sự cố nóng dần
            if heat == 0 and spike == 0 and rng.random() < 0.004:
                spike = 3                        # xung đột ngột
        if heat > 0:
            off, heat, label = min(off + 0.9, 12.0), heat - 1, 1
        else:
            off *= 0.85
        sp = 0.0
        if spike > 0:
            sp, spike, label = 8.0, spike - 1, 1
        if off > 0.25:
            label = 1
        t = base_t + 0.6 * math.sin(i * STEP_MS / 1000 / 90) + off + sp + rng.gauss(0, 0.08)
        h = base_h - 0.8 * off + 1.5 * math.sin(i * STEP_MS / 1000 / 120) + rng.gauss(0, 0.3)
        rows.append((ts0 + i * STEP_MS, t, h, label))
    return rows


def to_features(rows):
    fw = FeatureWindow()
    X, y = [], []
    for ts, t, h, lab in rows:
        fw.push(ts, t)
        f = fw.features(t, h)
        if fw.n >= 10:                     # bỏ giai đoạn warm-up của đường nền
            X.append(f)
            y.append(lab)
        if not lab:
            fw.update_baseline(t, h)
    return np.array(X), np.array(y)


def rows_from_db(path: str, nodes: list[str], hours: float, t_limit: float):
    con = sqlite3.connect(path)
    since = int((time.time() - hours * 3600) * 1000)
    out = {}
    for n in nodes:
        q = ("SELECT ts,temperature,humidity,ai_anomaly FROM telemetry "
             "WHERE node=? AND ts>=? ORDER BY ts")
        r = [(ts, t, h, 0) for ts, t, h, a in con.execute(q, (n, since))
             if not a and t is not None and t < t_limit]
        if r:
            out[n] = r
    con.close()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--from-db")
    ap.add_argument("--nodes", default="esp32s3_01,sim_02,sim_03")
    ap.add_argument("--hours", type=float, default=2.0)
    ap.add_argument("--temp-limit", type=float, default=30.0, help="bỏ mẫu >= ngưỡng này khi huấn luyện")
    ap.add_argument("--out", default=os.path.join(HERE, "model.joblib"))
    ap.add_argument("--contamination", type=float, default=0.003)
    a = ap.parse_args()
    if not a.synthetic and not a.from_db:
        ap.error("chọn --synthetic hoặc --from-db")

    X_parts, source = [], ""
    if a.from_db:
        data = rows_from_db(a.from_db, a.nodes.split(","), a.hours, a.temp_limit)
        for n, rows in data.items():
            X, _ = to_features(rows)
            X_parts.append(X)
            print(f"  {n}: {len(rows)} mẫu thật")
        source = f"db:{os.path.basename(a.from_db)}"
        if sum(len(x) for x in X_parts) < 200:
            print("Dữ liệu thật < 200 mẫu — bổ sung dữ liệu tổng hợp để mô hình ổn định.")
            X_parts.append(to_features(synth_series(2500, 1))[0])
            source += "+synthetic"
    else:
        for seed, (bt, bh) in enumerate([(3.0, 90.0), (1.5, 86.0), (4.0, 82.0)]):
            X_parts.append(to_features(synth_series(2500, seed + 1, bt, bh))[0])
        source = "synthetic"
    X_train = np.vstack(X_parts)

    model = IsolationForest(n_estimators=200, contamination=a.contamination, random_state=42)
    model.fit(X_train)

    # ---- đánh giá trên tập kiểm tra tổng hợp có chèn bất thường (khác seed với tập huấn luyện)
    rows = synth_series(6000, seed=999, anomalies=True)
    X_test, y_test = to_features(rows)
    raw = ((model.decision_function(X_test) < 0) & np.array([significant(f) for f in X_test])).astype(int)
    # khử nhiễu giống gateway: bật cờ sau 2 mẫu xấu liên tiếp, tắt sau 3 mẫu tốt liên tiếp
    pred, bad, good, flag = np.zeros_like(raw), 0, 0, False
    for i, r in enumerate(raw):
        bad, good = (bad + 1, 0) if r else (0, good + 1)
        if not flag and bad >= 2:
            flag = True
        elif flag and good >= 3:
            flag = False
        pred[i] = int(flag)
    tp = int(((pred == 1) & (y_test == 1)).sum())
    fp = int(((pred == 1) & (y_test == 0)).sum())
    fn = int(((pred == 0) & (y_test == 1)).sum())
    tn = int(((pred == 0) & (y_test == 0)).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    acc = (tp + tn) / len(y_test)
    # mức sự kiện: mỗi đoạn bất thường liên tiếp là 1 sự kiện; phát hiện nếu cờ bật trong đoạn
    episodes, i = [], 0
    while i < len(y_test):
        if y_test[i] == 1:
            j = i
            while j + 1 < len(y_test) and y_test[j + 1] == 1:
                j += 1
            episodes.append((i, j))
            i = j + 1
        else:
            i += 1
    detected = sum(1 for a0, b0 in episodes if pred[a0:b0 + 1].any())
    # báo động giả: số lần cờ bật mà thời điểm bật nằm ngoài mọi đoạn (cho phép trễ 5 mẫu)
    false_alarms, prev = 0, 0
    for k in range(len(pred)):
        if pred[k] == 1 and prev == 0 and not y_test[max(0, k - 5):k + 1].any():
            false_alarms += 1
        prev = pred[k]
    hours = len(y_test) * STEP_MS / 3.6e6
    report = {
        "features": FEATURE_NAMES, "n_train": int(len(X_train)), "source": source,
        "n_test": int(len(y_test)), "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "accuracy": round(acc, 4), "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4),
        "episodes": len(episodes), "episodes_detected": detected,
        "false_alarms": false_alarms, "false_alarms_per_hour": round(false_alarms / hours, 3),
        "note": "Đánh giá trên dữ liệu mô phỏng; số liệu thật cần đo trên node vật lý (xem Chương 4).",
    }
    meta = {"n_samples": int(len(X_train)), "source": source, "features": FEATURE_NAMES,
            "trained_at": int(time.time()), "report": report}
    joblib.dump({"model": model, "meta": meta}, a.out)
    with open(os.path.join(HERE, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"Đã lưu model -> {a.out}")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
