"""Giả lập các node kho lạnh (sim_02, sim_03...) gửi dữ liệu tới IoT Gateway.

Dùng khi chưa đủ phần cứng; hành vi giống firmware thật:
  * gửi POST /api/ingest mỗi `--interval` giây, nhận lệnh trong phản hồi
  * lệnh hỗ trợ: setFan, setAuto, setThreshold, simHeat, simSpike, reboot
  * máy lạnh (khóa "fan") tự động bật khi nhiệt độ > ngưỡng, tắt khi thấp hơn 2 °C (trễ)
  * simHeat = mất lạnh (dàn lạnh/máy nén hỏng, máy lạnh không còn hiệu quả); simSpike = mở cửa kho

    python simulator.py --nodes sim_02,sim_03 --gateway http://127.0.0.1:8080
Phím trong console:  h = mất lạnh node sim đầu tiên, s = mở cửa kho, q = thoát
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import threading
import time
import urllib.error
import urllib.request


class SimNode(threading.Thread):
    def __init__(self, node_id: str, gateway: str, interval: float, base_t: float, base_h: float,
                 key: str = ""):
        super().__init__(daemon=True, name=node_id)
        self.node_id, self.gateway, self.interval, self.key = node_id, gateway.rstrip("/"), interval, key
        self.base_t, self.base_h = base_t, base_h
        self.offset = 0.0           # độ lệch nhiệt do sự cố mô phỏng
        self.heat_ticks = 0
        self.spike_ticks = 0
        self.fan, self.auto, self.threshold = False, True, 4.0
        self.stop_evt = threading.Event()
        self.t0 = time.time()
        self.rng = random.Random(sum(map(ord, node_id)))
        self.ok, self.fail = 0, 0

    # ----------------------------------------------------------------- mô hình
    def step(self) -> tuple[float, float]:
        wave = 0.6 * math.sin((time.time() - self.t0) / 90.0)
        if self.heat_ticks > 0:
            self.offset = min(self.offset + 0.9, 12.0)
            self.heat_ticks -= 1
        else:
            self.offset *= 0.85
        if self.fan and self.heat_ticks == 0:   # đang mất lạnh thì máy lạnh không hạ được nhiệt
            self.offset *= 0.80
        spike = 8.0 if self.spike_ticks > 0 else 0.0
        if self.spike_ticks > 0:
            self.spike_ticks -= 1
        temp = self.base_t + wave + self.offset + spike + self.rng.gauss(0, 0.08)
        hum = self.base_h - 0.8 * self.offset + 1.5 * math.sin((time.time() - self.t0) / 120.0) + self.rng.gauss(0, 0.3)
        if self.auto:
            if temp > self.threshold:
                self.fan = True
            elif temp < self.threshold - 2.0:
                self.fan = False
        return temp, max(5.0, min(99.0, hum))

    def handle(self, cmd: dict) -> None:
        m, p = cmd.get("method"), cmd.get("params")
        print(f"[{self.node_id}] nhận lệnh {m}({p})")
        if m == "setFan":
            self.fan, self.auto = bool(p), False
        elif m == "setAuto":
            self.auto = bool(p)
        elif m == "setThreshold":
            self.threshold = float(p)
        elif m == "simHeat":
            self.heat_ticks = max(3, int(float(p or 40) / self.interval))
        elif m == "simSpike":
            self.spike_ticks = 3
        elif m == "reboot":
            self.offset, self.heat_ticks, self.spike_ticks = 0.0, 0, 0

    # ------------------------------------------------------------------ vòng lặp
    def run(self) -> None:
        while not self.stop_evt.is_set():
            temp, hum = self.step()
            body = {"node": self.node_id, "type": "ColdRoom-Sim-Node", "fw": "sim-1.0", "sensor": "simulated",
                    "temperature": round(temp, 2), "humidity": round(hum, 2), "fan": self.fan,
                    "auto": self.auto, "threshold": self.threshold, "rssi": -50 - self.rng.randint(0, 8),
                    "uptime": int(time.time() - self.t0)}
            try:
                req = urllib.request.Request(self.gateway + "/api/ingest", data=json.dumps(body).encode(),
                                             headers={"Content-Type": "application/json",
                                                      **({"X-Api-Key": self.key} if self.key else {})})
                with urllib.request.urlopen(req, timeout=3) as r:
                    resp = json.loads(r.read())
                self.ok += 1
                for c in resp.get("commands", []):
                    self.handle(c)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                self.fail += 1
                print(f"[{self.node_id}] không gửi được tới gateway: {exc}")
            self.stop_evt.wait(self.interval)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="http://127.0.0.1:8080")
    ap.add_argument("--nodes", default="sim_02,sim_03")
    ap.add_argument("--interval", type=float, default=3.0)
    ap.add_argument("--key", default="")
    ap.add_argument("--no-keys", action="store_true", help="không đọc phím (chạy nền)")
    a = ap.parse_args()
    nodes = []
    for i, nid in enumerate(a.nodes.split(",")):
        n = SimNode(nid.strip(), a.gateway, a.interval, 3.0 - i * 1.5, 90.0 - i * 4, a.key)
        n.start()
        nodes.append(n)
    print(f"Đang giả lập {len(nodes)} node -> {a.gateway}. Phím: h=mất lạnh, s=mở cửa, q=thoát")
    try:
        if a.no_keys or not sys.stdin.isatty():
            while True:
                time.sleep(1)
        for line in sys.stdin:
            c = line.strip().lower()
            if c == "h":
                nodes[0].handle({"method": "simHeat", "params": 40})
            elif c == "s":
                nodes[0].handle({"method": "simSpike"})
            elif c == "q":
                break
    except KeyboardInterrupt:
        pass
    for n in nodes:
        n.stop_evt.set()


if __name__ == "__main__":
    main()
