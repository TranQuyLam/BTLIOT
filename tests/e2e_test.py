"""Kiểm thử end-to-end IoT Gateway với "CoreIOT giả" (broker MQTT amqtt chạy cục bộ).

Không cần mạng/CoreIOT thật. Kiểm tra các yêu cầu T08 / T09 / T10 / T15:
  1. node qua Gateway được khai báo + gửi telemetry theo MQTT Gateway API
  2. node kết nối trực tiếp (esp32s3_01) KHÔNG bị chuyển tiếp trùng
  3. đồng bộ cấu hình Cloud -> Local (shared attributes) và báo ngược Local -> Cloud (cfg_*)
  4. RPC từ cloud tới thiết bị con được phân phối cho node + có phản hồi
  5. AI phát hiện spike và kết quả được gửi lên cloud, sự kiện được ghi nhận
  6. mất kết nối cloud -> đệm -> gửi lại khi kết nối lại

Chạy:  python tests/e2e_test.py
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.request

import paho.mqtt.client as mqtt
import uvicorn

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gateway"))

from gw.app import create_app  # noqa: E402
from gw.config import load_config  # noqa: E402
from gw.core import GatewayCore  # noqa: E402
from simulator import SimNode  # noqa: E402

MQTT_PORT, HTTP_PORT = 18830, 18080
TOKEN = "TEST_GATEWAY_TOKEN"
results: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append((name, bool(cond), detail))
    print(("  [PASS] " if cond else "  [FAIL] ") + name + (f"  -> {detail}" if detail else ""))


# ----------------------------------------------------------------- broker giả
class BrokerThread(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.loop = asyncio.new_event_loop()
        self.broker = None
        self.ready = threading.Event()

    def run(self):
        from amqtt.broker import Broker

        asyncio.set_event_loop(self.loop)
        cfg = {"listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{MQTT_PORT}"}},
               "plugins": {"amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True}}}

        async def boot():
            self.broker = Broker(cfg)
            await self.broker.start()

        self.loop.run_until_complete(boot())
        self.ready.set()
        self.loop.run_forever()

    def stop(self):
        fut = asyncio.run_coroutine_threadsafe(self.broker.shutdown(), self.loop)
        fut.result(timeout=10)
        self.loop.call_soon_threadsafe(self.loop.stop)


def http(path, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:{HTTP_PORT}{path}",
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def wait_for(fn, timeout=15.0, step=0.2):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step)
    return None


def main() -> int:
    tmp = tempfile.mkdtemp()
    model = os.path.join(ROOT, "ai", "model.joblib")
    if not os.path.exists(model):      # model không được commit -> huấn luyện nhanh (vài giây)
        import subprocess
        subprocess.run([sys.executable, os.path.join(ROOT, "ai", "train_baseline.py"), "--synthetic"],
                       check=True, stdout=subprocess.DEVNULL)
    broker = BrokerThread()
    broker.start()
    assert broker.ready.wait(10), "broker không khởi động"

    # --- quan sát phía "cloud"
    seen: list[tuple[str, dict, float]] = []
    obs = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    obs.on_message = lambda c, u, m: seen.append((m.topic, _j(m.payload), time.time()))
    obs.connect("127.0.0.1", MQTT_PORT)
    obs.subscribe("#", qos=1)
    obs.loop_start()

    cfg = load_config(None)
    cfg["coreiot"].update(enabled=True, host="127.0.0.1", port=MQTT_PORT, gateway_token=TOKEN)
    cfg["gateway"].update(db_path=os.path.join(tmp, "gw.db"),
                          model_path=os.path.join(ROOT, "ai", "model.joblib"))
    cfg["policy"].update(publish_interval_s=1, status_interval_s=2)
    core = GatewayCore(cfg)
    server = uvicorn.Server(uvicorn.Config(create_app(core), host="127.0.0.1", port=HTTP_PORT, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    assert wait_for(lambda: _up(), 10), "gateway HTTP không lên"

    sims = [SimNode("sim_02", f"http://127.0.0.1:{HTTP_PORT}", 0.5, 3.0, 90),
            SimNode("sim_03", f"http://127.0.0.1:{HTTP_PORT}", 0.5, 1.5, 86)]
    for s in sims:
        s.start()
    http("/api/ingest", {"node": "esp32s3_01", "temperature": 3.1, "humidity": 90.0, "fan": False,
                         "fw": "1.0.0", "sensor": "dht20"})

    print("\n1) Chuyển tiếp qua MQTT Gateway API")
    time.sleep(6)
    topics = [t for t, _, _ in seen]
    connects = [p.get("device") for t, p, _ in seen if t == "v1/gateway/connect"]
    check("Khai báo thiết bị con sim_02, sim_03", {"sim_02", "sim_03"} <= set(connects), str(connects))
    check("Node trực tiếp esp32s3_01 không bị chuyển tiếp", "esp32s3_01" not in connects)
    tel = [p for t, p, _ in seen if t == "v1/gateway/telemetry" and "sim_02" in p]
    check("Telemetry sim_02 có temperature/humidity/ai_score",
          bool(tel) and all(k in tel[-1]["sim_02"][0]["values"] for k in ("temperature", "humidity", "ai_score")))
    check("Gateway gửi telemetry tổng hợp (nodes_online)",
          any(t == "v1/devices/me/telemetry" and "nodes_online" in p for t, p, _ in seen))
    check("Gateway yêu cầu shared attributes khi kết nối", "v1/devices/me/attributes/request/1" in topics)

    print("\n2) Đồng bộ cấu hình Cloud -> Local -> Cloud")
    obs.publish("v1/devices/me/attributes", json.dumps({"temp_high": 6.5, "publish_interval_s": 2}), qos=1)
    ok = wait_for(lambda: http("/api/state")["policy"]["temp_high"] == 6.5)
    check("Gateway áp dụng temp_high=6.5 từ CoreIOT", ok)
    rep = wait_for(lambda: any(t == "v1/devices/me/attributes" and p.get("cfg_temp_high") == 6.5 for t, p, _ in seen))
    check("Gateway báo cấu hình hiệu lực ngược lên (cfg_temp_high)", rep)
    obs.publish("v1/devices/me/attributes", json.dumps({"temp_high": 999}), qos=1)   # không hợp lệ
    time.sleep(1.0)
    check("Giá trị ngoài khoảng bị từ chối", http("/api/state")["policy"]["temp_high"] == 6.5)

    print("\n3) RPC từ CoreIOT -> thiết bị con -> node")
    obs.publish("v1/gateway/rpc", json.dumps({"device": "sim_02", "data": {"id": 7, "method": "setFan", "params": True}}), qos=1)
    check("Node sim_02 nhận lệnh setFan và bật máy lạnh", wait_for(lambda: sims[0].fan is True, 8))
    check("Gateway phản hồi RPC id=7 lên cloud",
          wait_for(lambda: any(t == "v1/gateway/rpc" and p.get("id") == 7 and p["data"].get("success") for t, p, _ in seen), 8))
    obs.publish("v1/devices/me/rpc/request/55", json.dumps({"method": "getStatus", "params": {}}), qos=1)
    check("RPC getStatus tới chính Gateway có phản hồi",
          wait_for(lambda: any(t == "v1/devices/me/rpc/response/55" and "nodes_online" in p for t, p, _ in seen), 8))

    print("\n4) AI phát hiện bất thường (T09)")
    time.sleep(8)                                     # cho đường nền ổn định (warm-up)
    http("/api/command", {"node": "sim_03", "method": "simSpike", "params": None})
    ev = wait_for(lambda: [e for e in http("/api/events?kind=ai_anomaly")["events"]
                           if e["node"] == "sim_03" and e["severity"] == "critical"], 15)
    check("Sự kiện ai_anomaly (critical) được ghi nhận", bool(ev), ev[0]["message"] if ev else "")
    check("Kết quả AI được gửi lên cloud (ai_anomaly=true)",
          wait_for(lambda: any(t == "v1/gateway/telemetry" and "sim_03" in p
                               and p["sim_03"][0]["values"].get("ai_anomaly") is True for t, p, _ in seen), 10))
    check("Gateway gửi ai_score của node trực tiếp (ai_score_esp32s3_01)",
          any(t == "v1/devices/me/telemetry" and "ai_score_esp32s3_01" in p for t, p, _ in seen))

    print("\n5) Mất kết nối cloud -> đệm -> gửi lại")
    time.sleep(8)
    broker.stop()
    check("Gateway phát hiện mất kết nối", wait_for(lambda: http("/api/state")["cloud"]["connected"] is False, 20))
    t_down = time.time()
    time.sleep(6)
    buf = http("/api/state")["cloud"]["buffered"]
    check("Bản tin được đệm khi mất mạng", buf > 0, f"buffered={buf}")
    seen.clear()
    broker2 = BrokerThread()
    broker2.start()
    broker2.ready.wait(10)
    obs.reconnect() if False else None
    obs2 = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    obs2.on_message = lambda c, u, m: seen.append((m.topic, _j(m.payload), time.time()))
    obs2.connect("127.0.0.1", MQTT_PORT)
    obs2.subscribe("#", qos=1)
    obs2.loop_start()
    check("Gateway tự kết nối lại", wait_for(lambda: http("/api/state")["cloud"]["connected"], 45))
    time.sleep(3)
    # observer mới chỉ thấy bản tin sau khi đăng ký: bản tin đệm có ts < thời điểm kết nối lại
    replay = [p for t, p, _ in seen if t == "v1/gateway/telemetry" and "sim_02" in p
              and p["sim_02"][0]["ts"] / 1000 < time.time() - 2 and p["sim_02"][0]["ts"] / 1000 > t_down - 3]
    check("Bản tin đệm được gửi lại (ts cũ) sau khi kết nối lại", len(replay) > 0, f"{len(replay)} bản tin")
    check("Thiết bị con được khai báo lại sau reconnect",
          any(t == "v1/gateway/connect" for t, _, _ in seen))

    for s in sims:
        s.stop_evt.set()
    server.should_exit = True
    obs.loop_stop()
    obs2.loop_stop()
    core.stop()
    shutil.rmtree(tmp, ignore_errors=True)

    failed = [r for r in results if not r[1]]
    print(f"\nKẾT QUẢ: {len(results) - len(failed)}/{len(results)} kiểm tra đạt")
    return 1 if failed else 0


def _up() -> bool:
    try:
        return http("/healthz")["ok"]
    except Exception:  # noqa: BLE001
        return False


def _j(b: bytes) -> dict:
    try:
        v = json.loads(b.decode())
        return v if isinstance(v, dict) else {"_": v}
    except Exception:  # noqa: BLE001
        return {}


if __name__ == "__main__":
    sys.exit(main())
