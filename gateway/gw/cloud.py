"""Kết nối IoT Gateway <-> CoreIOT (ThingsBoard) bằng MQTT Gateway API (T08, T15).

Một kết nối MQTT duy nhất, xác thực bằng access token của thiết bị Gateway:

  Gateway -> Cloud   v1/gateway/connect | disconnect | telemetry | attributes | rpc
  Cloud   -> Gateway v1/gateway/rpc | v1/gateway/attributes
  Chính Gateway      v1/devices/me/telemetry | attributes | rpc/request/+ | attributes/response/+

Đồng bộ hai chiều (T15):
  * Cloud -> Local : shared attributes của thiết bị Gateway (temp_high, ...) được áp dụng cho
                     gateway cục bộ; RPC tới thiết bị con được phân phối cho node local.
  * Local -> Cloud : client attributes (cfg_*, danh sách node, trạng thái) + telemetry tổng hợp.
  * Mất mạng      : bản tin được đệm (store-and-forward) và gửi lại khi kết nối lại.
"""
from __future__ import annotations

import collections
import json
import logging
import threading
import time
from typing import Any, Callable

import paho.mqtt.client as mqtt

log = logging.getLogger("gw.cloud")

SHARED_KEYS = "temp_high,temp_crit,hum_high,publish_interval_s,offline_after_s,ai_enabled"


class CloudLink:
    def __init__(self, cfg: dict, on_config: Callable[[dict, str], dict],
                 on_node_rpc: Callable[[str, str, Any, Any], None],
                 on_gateway_rpc: Callable[[str, Any], Any]):
        self.cfg = cfg
        self.enabled = bool(cfg.get("enabled"))
        self._on_config = on_config
        self._on_node_rpc = on_node_rpc
        self._on_gateway_rpc = on_gateway_rpc
        self._prefix = cfg.get("device_prefix", "")
        self._dev_type = cfg.get("device_type", "ColdRoom-Node")
        self._buffer: collections.deque[tuple[str, str]] = collections.deque(maxlen=int(cfg.get("buffer_max", 5000)))
        self._announced: set[str] = set()
        self._known_devices: dict[str, str] = {}   # tên cloud -> node_id
        self._lock = threading.RLock()
        self._client: mqtt.Client | None = None
        self.connected = False
        self.status: dict[str, Any] = {
            "enabled": self.enabled, "connected": False, "host": cfg.get("host"),
            "last_connect": None, "last_disconnect": None, "last_sync": None,
            "last_sync_keys": [], "sent": 0, "buffered": 0, "last_error": None,
            "rpc_received": 0,
        }

    # ------------------------------------------------------------ vòng đời
    def start(self) -> None:
        if not self.enabled:
            log.info("CoreIOT: tắt (thiếu token hoặc enabled=false) - chạy chế độ local-only")
            return
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="", clean_session=True)
        c.username_pw_set(self.cfg["gateway_token"])
        c.on_connect = self._on_connect
        c.on_disconnect = self._on_disconnect
        c.on_message = self._on_message
        c.reconnect_delay_set(min_delay=1, max_delay=30)
        self._client = c
        try:
            c.connect_async(self.cfg["host"], int(self.cfg["port"]), keepalive=30)
            c.loop_start()
            log.info("CoreIOT: đang kết nối %s:%s ...", self.cfg["host"], self.cfg["port"])
        except Exception as exc:  # noqa: BLE001
            self.status["last_error"] = str(exc)
            log.error("CoreIOT connect lỗi: %s", exc)

    def stop(self) -> None:
        if self._client:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:  # noqa: BLE001
                pass

    # ---------------------------------------------------------- callbacks
    def _on_connect(self, client, userdata, flags, rc, props=None):
        if getattr(rc, "is_failure", False) or (isinstance(rc, int) and rc != 0):
            self.status["last_error"] = f"CONNACK {rc}"
            log.error("CoreIOT từ chối kết nối: %s (kiểm tra gateway_token)", rc)
            return
        with self._lock:
            self.connected = True
            self._announced.clear()
            self.status.update(connected=True, last_connect=_now(), last_error=None)
        log.info("CoreIOT: đã kết nối")
        for t in ("v1/gateway/rpc", "v1/gateway/attributes", "v1/devices/me/rpc/request/+",
                  "v1/devices/me/attributes", "v1/devices/me/attributes/response/+"):
            client.subscribe(t, qos=1)
        # yêu cầu cấu hình shared attributes (đồng bộ Cloud -> Local)
        client.publish("v1/devices/me/attributes/request/1",
                       json.dumps({"sharedKeys": SHARED_KEYS}), qos=1)
        # khai báo lại thiết bị con rồi xả bộ đệm
        with self._lock:
            names = list(self._known_devices)
        for name in names:
            self._announce(name)
        self._flush()

    def _on_disconnect(self, client, userdata, flags, rc, props=None):
        with self._lock:
            self.connected = False
            self.status.update(connected=False, last_disconnect=_now())
        log.warning("CoreIOT: mất kết nối (%s) - chuyển sang chế độ đệm", rc)

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        try:
            data = json.loads(msg.payload.decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001
            log.warning("Bản tin không phải JSON trên %s", topic)
            return
        try:
            if topic == "v1/gateway/rpc":
                self._handle_child_rpc(data)
            elif topic == "v1/gateway/attributes":
                log.info("Thuộc tính thiết bị con từ cloud: %s", data)
            elif topic.startswith("v1/devices/me/rpc/request/"):
                self._handle_gateway_rpc(topic.rsplit("/", 1)[1], data)
            elif topic.startswith("v1/devices/me/attributes/response/"):
                self._apply_shared(data.get("shared", data))
            elif topic == "v1/devices/me/attributes":
                self._apply_shared(data.get("shared", data))
        except Exception as exc:  # noqa: BLE001
            log.exception("Lỗi xử lý %s: %s", topic, exc)

    # --------------------------------------------------------- xử lý đến
    def _apply_shared(self, attrs: dict) -> None:
        keys = [k for k in attrs if k in SHARED_KEYS.split(",")]
        if not keys:
            return
        applied = self._on_config({k: attrs[k] for k in keys}, "coreiot")
        self.status.update(last_sync=_now(), last_sync_keys=keys)
        log.info("Đồng bộ cấu hình từ CoreIOT: %s -> áp dụng %s", keys, applied)

    def _handle_child_rpc(self, data: dict) -> None:
        name = data.get("device")
        body = data.get("data", {})
        if not isinstance(body, dict) or not body.get("method"):
            return  # phản hồi RPC do chính gateway gửi vọng lại (broker tổng quát) -> bỏ qua
        self.status["rpc_received"] += 1
        node_id = self._known_devices.get(name) or name
        if self._prefix and name and name.startswith(self._prefix):
            node_id = name[len(self._prefix):]
        self._on_node_rpc(node_id, body.get("method", ""), body.get("params"), body.get("id"))

    def _handle_gateway_rpc(self, req_id: str, data: dict) -> None:
        self.status["rpc_received"] += 1
        result = self._on_gateway_rpc(data.get("method", ""), data.get("params"))
        self._raw_publish(f"v1/devices/me/rpc/response/{req_id}", json.dumps(result))

    # ----------------------------------------------------------- gửi đi
    def device_name(self, node_id: str) -> str:
        return f"{self._prefix}{node_id}"

    def _announce(self, name: str) -> None:
        if name in self._announced:
            return
        self._raw_publish("v1/gateway/connect", json.dumps({"device": name, "type": self._dev_type}))
        self._announced.add(name)

    def register_device(self, node_id: str) -> None:
        name = self.device_name(node_id)
        with self._lock:
            self._known_devices[name] = node_id
        if self.connected:
            self._announce(name)

    def disconnect_device(self, node_id: str) -> None:
        name = self.device_name(node_id)
        with self._lock:
            self._announced.discard(name)
        if self.connected:
            self._raw_publish("v1/gateway/disconnect", json.dumps({"device": name}))

    def forward_telemetry(self, node_id: str, values: dict, ts_ms: int) -> None:
        if not self.enabled:
            return
        name = self.device_name(node_id)
        with self._lock:
            self._known_devices[name] = node_id
        self._send("v1/gateway/telemetry", json.dumps({name: [{"ts": ts_ms, "values": values}]}),
                   announce=name)

    def forward_attributes(self, node_id: str, attrs: dict) -> None:
        if not self.enabled:
            return
        name = self.device_name(node_id)
        self._send("v1/gateway/attributes", json.dumps({name: attrs}), announce=name)

    def reply_child_rpc(self, node_id: str, rpc_id: Any, result: Any) -> None:
        if not self.enabled or rpc_id is None:
            return
        self._send("v1/gateway/rpc", json.dumps(
            {"device": self.device_name(node_id), "id": rpc_id, "data": result}))

    def gateway_telemetry(self, values: dict, ts_ms: int | None = None) -> None:
        if not self.enabled:
            return
        payload = {"ts": ts_ms, "values": values} if ts_ms else values
        self._send("v1/devices/me/telemetry", json.dumps(payload))

    def gateway_attributes(self, attrs: dict) -> None:
        if not self.enabled:
            return
        self._send("v1/devices/me/attributes", json.dumps(attrs))

    # ------------------------------------------------------- bộ đệm / gửi
    def _send(self, topic: str, payload: str, announce: str | None = None) -> None:
        with self._lock:
            if self.connected:
                if announce:
                    self._announce(announce)
                self._raw_publish(topic, payload)
            else:
                self._buffer.append((topic, payload))
                self.status["buffered"] = len(self._buffer)

    def _raw_publish(self, topic: str, payload: str) -> None:
        if not self._client:
            return
        info = self._client.publish(topic, payload, qos=1)
        if info.rc == mqtt.MQTT_ERR_SUCCESS:
            self.status["sent"] += 1
        else:
            with self._lock:
                self._buffer.append((topic, payload))
                self.status["buffered"] = len(self._buffer)

    def _flush(self) -> None:
        with self._lock:
            items = list(self._buffer)
            self._buffer.clear()
            self.status["buffered"] = 0
        if items:
            log.info("CoreIOT: gửi lại %d bản tin đã đệm trong lúc mất mạng", len(items))
        for topic, payload in items:
            self._raw_publish(topic, payload)


def _now() -> int:
    return int(time.time() * 1000)
