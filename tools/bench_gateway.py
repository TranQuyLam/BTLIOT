"""Đo thời gian phản hồi của Gateway (POST /api/ingest) - chỉ số 'độ trễ node -> gateway'.

    python tools/bench_gateway.py --gateway http://127.0.0.1:8080 --n 200
Dùng node tên bench_node (tự đăng ký, có thể xoá sau). In TB / min / max / P95 (ms).
"""
import argparse
import json
import statistics as st
import time
import urllib.request


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="http://127.0.0.1:8080")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--key", default="")
    a = ap.parse_args()
    lat = []
    for i in range(a.n):
        body = json.dumps({"node": "bench_node", "temperature": 3 + (i % 5) * 0.01, "humidity": 90,
                           "fan": False, "fw": "bench", "sensor": "bench"}).encode()
        req = urllib.request.Request(a.gateway + "/api/ingest", data=body,
                                     headers={"Content-Type": "application/json",
                                              **({"X-Api-Key": a.key} if a.key else {})})
        t0 = time.perf_counter()
        urllib.request.urlopen(req, timeout=5).read()
        lat.append((time.perf_counter() - t0) * 1000)
        time.sleep(0.02)
    s = sorted(lat)
    print(f"n={a.n}  TB={st.mean(lat):.2f} ms  min={s[0]:.2f}  max={s[-1]:.2f}  P95={s[int(0.95*(len(s)-1))]:.2f}")


if __name__ == "__main__":
    main()
