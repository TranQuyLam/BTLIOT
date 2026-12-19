"""Thống kê nhanh một cột số: số lần đo, trung bình, min/max, độ lệch chuẩn, P95.

    python tools/stats.py measurements.csv --col 1 --name "Độ trễ cảm biến -> dashboard (ms)"
File: mỗi dòng một giá trị, hoặc CSV nhiều cột (--col đếm từ 0; --skip-header nếu có tiêu đề).
"""
import argparse
import csv
import statistics as st
import sys


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--col", type=int, default=0)
    ap.add_argument("--skip-header", action="store_true")
    ap.add_argument("--name", default="chỉ số")
    a = ap.parse_args()
    vals = []
    with open(a.file, newline="", encoding="utf-8") as f:
        rows = csv.reader(f)
        if a.skip_header:
            next(rows, None)
        for r in rows:
            try:
                vals.append(float(r[a.col]))
            except (ValueError, IndexError):
                continue
    if not vals:
        sys.exit("không có dữ liệu số")
    vals_sorted = sorted(vals)
    p95 = vals_sorted[min(len(vals) - 1, int(round(0.95 * (len(vals) - 1))))]
    print(f"{a.name}: n={len(vals)}  TB={st.mean(vals):.2f}  min={min(vals):.2f}  max={max(vals):.2f}  "
          f"std={(st.pstdev(vals)):.2f}  P95={p95:.2f}")


if __name__ == "__main__":
    main()
