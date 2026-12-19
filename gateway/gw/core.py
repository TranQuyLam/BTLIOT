"""Lõi IoT Gateway: tổng hợp dữ liệu node, AI, sự kiện, lệnh điều khiển, đồng bộ CoreIOT.

Luồng dữ liệu:
  Node --HTTP POST /api/ingest--> Gateway --(AI, ngưỡng, lưu SQLite)--> UI local
                                      |--MQTT Gateway API--> CoreIOT (nếu node cloud_forward)
Luồng điều khiển:
  CoreIOT RPC / UI local --> hàng đợi lệnh của node --> trả về trong phản hồi /api/ingest kế tiếp
"""
from __future__ import annotations

import logging
import math
import socket
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from . import __version__
from .ai import AnomalyDetector
from .cloud import CloudLink
from .config import POLICY_SPEC, coerce_policy
from .store import Store

log = logging.getLogger("gw.core")

ALLOWED_COMMANDS = {"setFan", "setAuto", "setThreshold", "simHeat", "simSpike", "reboot"}


@dataclass
class Node:
    id: str
    description: str = ""
    cloud_forward: bool = True
    fw: str = ""
    sensor: str = ""
    ntype: str = "ColdRoom-Node"
    online: bool = False
    first_seen: int = 0
    last_seen: int = 0
    last: dict = field(default_factory=dict)
    ai: dict = field(default_factory=dict)
    alarm: str = "normal"            # normal | warning | critical
    pending: list = field(default_factory=list)
    last_forward: int = 0
    rx_count: int = 0
    hum_alarm: bool = False


def now_ms() -> int:
    return int(time.time() * 1000)


def _num(v: Any) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if (math.isnan(f) or math.isinf(f)) else f


class GatewayCore:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.started = now_ms()
        self.policy = dict(cfg["policy"])
        self.store = Store(cfg["gateway"]["db_path"])
        self.ai = AnomalyDetector(cfg["gateway"].get("model_path"))
        self.nodes: dict[str, Node] = {}
        self.lock = threading.RLock()
        self.cmd_log: list[dict] = []
        self.last_local_cfg_change: int | None = None
        for nid, nc in cfg.get("nodes", {}).items():
            self.nodes[nid] = Node(id=nid, description=nc.get("description", ""),
                                   cloud_forward=bool(nc.get("cloud_forward", True)))
        self.cloud = CloudLink(cfg["coreiot"], self._on_cloud_config,
                               self._on_cloud_node_rpc, self._on_cloud_gateway_rpc)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="gw-tick", daemon=True)
        self._last_status = 0

    # ------------------------------------------------------------ lifecycle
    def start(self) -> None:
        self.cloud.start()
        self._thread.start()
        self.store.add_event(None, "system", "info",
                             f"Gateway {self.cfg['gateway']['name']} v{__version__} khởi động "
                             f"(AI: {self.ai.method}, CoreIOT: {'bật' if self.cloud.enabled else 'tắt'})")

    def stop(self) -> None:
        self._stop.set()
        self.cloud.stop()

    def _loop(self) -> None:
        while not self._stop.wait(2.0):
            try:
                self.tick()
            except Exception:  # noqa: BLE001
                log.exception("tick lỗi")

    # ---------------------------------------------------------------- ingest
    def handle_ingest(self, p: dict) -> dict:
        nid = str(p.get("node", "")).strip()
        if not nid or len(nid) > 64:
            raise ValueError("thiếu/không hợp lệ: node")
        temp, hum = _num(p.get("temperature")), _num(p.get("humidity"))
        if temp is None or hum is None:
            raise ValueError("temperature/humidity không hợp lệ")
        ts = now_ms()
        with self.lock:
            node = self.nodes.get(nid)
            if node is None:
                node = Node(id=nid, description="(tự đăng ký)")
                self.nodes[nid] = node
                self.store.add_event(nid, "node", "info", f"Node mới tự đăng ký: {nid}")
            was_online = node.online
            node.online, node.last_seen = True, ts
            node.first_seen = node.first_seen or ts
            node.fw = str(p.get("fw", node.fw))
            node.sensor = str(p.get("sensor", node.sensor))
            node.ntype = str(p.get("type", node.ntype))
            node.rx_count += 1
            fan = bool(p.get("fan", False))
            node.last = {"temperature": round(temp, 2), "humidity": round(hum, 2), "fan": fan,
                         "auto": bool(p.get("auto", True)), "rssi": p.get("rssi"),
                         "threshold": p.get("threshold"), "uptime": p.get("uptime"), "ts": ts}
            if not was_online and node.rx_count > 1:
                self.store.add_event(nid, "online", "info", f"{nid} trực tuyến trở lại")
            # --- AI (T09)
            ai = {"score": None, "anomaly": None, "method": "off", "dtemp": 0.0, "changed": False}
            if self.policy.get("ai_enabled", True):
                ai = self.ai.analyze(nid, ts, temp, hum)
                if ai["changed"]:
                    if ai["anomaly"]:
                        self.store.add_event(nid, "ai_anomaly", "critical",
                                             f"AI ({ai['method']}) phát hiện bất thường: "
                                             f"T={temp:.1f}°C, H={hum:.0f}%, dT={ai['dtemp']:+.2f}°C/phút, "
                                             f"điểm={ai['score']}", ai["score"])
                    elif ai.get("relearned"):
                        self.store.add_event(nid, "ai_anomaly", "info",
                                             f"AI: {nid} bất thường kéo dài -> hiệu chuẩn lại đường nền", ai["score"])
                    else:
                        self.store.add_event(nid, "ai_anomaly", "info",
                                             f"AI: {nid} trở lại bình thường", ai["score"])
            node.ai = ai
            # --- ngưỡng (ghi nhận sự kiện)
            hyst = 1.0   # trễ 1 °C khi trở về bình thường để tránh nhấp nháy quanh ngưỡng
            hi, cr = self.policy["temp_high"], self.policy["temp_crit"]
            if node.alarm == "critical":
                cr -= hyst
            if node.alarm in ("warning", "critical"):
                hi -= hyst
            level = "critical" if temp >= cr else "warning" if temp >= hi else "normal"
            if level != node.alarm:
                sev = {"normal": "info", "warning": "warning", "critical": "critical"}[level]
                msg = {"normal": f"{nid}: nhiệt độ về mức bình thường ({temp:.1f}°C)",
                       "warning": f"{nid}: nhiệt độ {temp:.1f}°C vượt ngưỡng {self.policy['temp_high']}°C",
                       "critical": f"{nid}: nhiệt độ {temp:.1f}°C vượt ngưỡng nghiêm trọng "
                                   f"{self.policy['temp_crit']}°C"}[level]
                self.store.add_event(nid, "threshold", sev, msg, temp)
                node.alarm = level
            hum_bad = hum >= self.policy["hum_high"]
            if hum_bad and not node.hum_alarm:
                self.store.add_event(nid, "threshold", "warning",
                                     f"{nid}: độ ẩm {hum:.0f}% vượt ngưỡng {self.policy['hum_high']}%", hum)
            node.hum_alarm = hum_bad
            self.store.add_telemetry(ts, nid, temp, hum, fan, ai["score"], ai["anomaly"],
                                     {"rssi": p.get("rssi"), "fw": node.fw, "sensor": node.sensor})
            # --- chuyển tiếp lên CoreIOT (mô hình qua Gateway)
            if node.cloud_forward and self.cloud.enabled:
                self.cloud.register_device(nid)
                if ts - node.last_forward >= self.policy["publish_interval_s"] * 1000:
                    node.last_forward = ts
                    vals = {"temperature": round(temp, 2), "humidity": round(hum, 2), "fan": fan,
                            "rssi": p.get("rssi"), "alarm_level": node.alarm,
                            "ai_score": ai["score"], "ai_anomaly": ai["anomaly"],
                            "gw_rx_ts": ts}
                    self.cloud.forward_telemetry(nid, {k: v for k, v in vals.items() if v is not None}, ts)
                if node.rx_count == 1 or (p.get("fw") and node.rx_count % 50 == 1):
                    self.cloud.forward_attributes(nid, {"fw_version": node.fw, "sensor": node.sensor,
                                                        "node_type": node.ntype})
            cmds = self._pop_commands(node)
        return {"ok": True, "commands": cmds, "server_time": ts,
                "policy": {"temp_high": self.policy["temp_high"]}}

    # ---------------------------------------------------------------- lệnh
    def queue_command(self, node_id: str, method: str, params: Any = None,
                      source: str = "local", rpc_id: Any = None) -> dict:
        if method not in ALLOWED_COMMANDS:
            raise ValueError(f"lệnh không hỗ trợ: {method}")
        with self.lock:
            node = self.nodes.get(node_id)
            if node is None:
                raise KeyError(f"node không tồn tại: {node_id}")
            cmd = {"id": uuid.uuid4().hex[:8], "method": method, "params": params,
                   "source": source, "rpc_id": rpc_id, "queued": now_ms()}
            node.pending.append(cmd)
            self.store.add_event(node_id, "command", "info",
                                 f"Lệnh {method}({params}) từ {source} -> {node_id} (chờ phân phối)")
        return cmd

    def _pop_commands(self, node: Node) -> list[dict]:
        out = []
        for c in node.pending:
            out.append({"id": c["id"], "method": c["method"], "params": c["params"]})
            self.store.add_event(node.id, "command", "info",
                                 f"Đã phân phối lệnh {c['method']}({c['params']}) tới {node.id} "
                                 f"(trễ {now_ms() - c['queued']} ms)")
            if c.get("rpc_id") is not None and c["source"] == "coreiot":
                self.cloud.reply_child_rpc(node.id, c["rpc_id"], {"success": True, "delivered": True})
        node.pending = []
        return out

    # ----------------------------------------------------- cấu hình / chính sách
    def apply_config(self, patch: dict, source: str) -> dict:
        applied: dict[str, Any] = {}
        for k, v in patch.items():
            try:
                val = coerce_policy(k, v)
            except (ValueError, TypeError) as exc:
                log.warning("Bỏ qua cấu hình %s=%r từ %s: %s", k, v, source, exc)
                continue
            if self.policy.get(k) != val:
                applied[k] = val
            self.policy[k] = val
        if applied:
            self.last_local_cfg_change = now_ms()
            self.store.add_event(None, "config", "info", f"Cấu hình cập nhật từ {source}: {applied}")
        self.report_config()
        return applied

    def report_config(self) -> None:
        """Báo cấu hình hiệu lực lên CoreIOT (Local -> Cloud)."""
        attrs = {f"cfg_{k}": self.policy[k] for k in POLICY_SPEC}
        attrs["cfg_updated_at"] = now_ms()
        self.cloud.gateway_attributes(attrs)

    # ------------------------------------------------ callback từ CoreIOT
    def _on_cloud_config(self, attrs: dict, source: str) -> dict:
        return self.apply_config(attrs, source)

    def _on_cloud_node_rpc(self, node_id: str, method: str, params: Any, rpc_id: Any) -> None:
        try:
            self.queue_command(node_id, method, params, source="coreiot", rpc_id=rpc_id)
        except (ValueError, KeyError) as exc:
            log.warning("RPC tới %s bị từ chối: %s", node_id, exc)
            self.cloud.reply_child_rpc(node_id, rpc_id, {"success": False, "error": str(exc)})

    def _on_cloud_gateway_rpc(self, method: str, params: Any) -> Any:
        if method == "getStatus":
            return self.status_summary()
        if method == "setPolicy" and isinstance(params, dict):
            return {"applied": self.apply_config(params, "coreiot-rpc")}
        if method == "reloadAI":
            ok = self.ai.load(self.cfg["gateway"].get("model_path"))
            self.ai.reset()
            return {"reloaded": ok, "method": self.ai.method}
        return {"error": f"method không hỗ trợ: {method}"}

    # ------------------------------------------------------------- định kỳ
    def tick(self) -> None:
        t = now_ms()
        with self.lock:
            for node in self.nodes.values():
                if node.online and t - node.last_seen > self.policy["offline_after_s"] * 1000:
                    node.online = False
                    node.alarm = "normal"
                    self.ai.reset(node.id)
                    self.store.add_event(node.id, "offline", "warning",
                                         f"{node.id} mất kết nối (không có dữ liệu "
                                         f"> {self.policy['offline_after_s']} s)")
                    if node.cloud_forward:
                        self.cloud.disconnect_device(node.id)
        if t - self._last_status >= self.policy["status_interval_s"] * 1000:
            self._last_status = t
            self.publish_status()

    def status_summary(self) -> dict:
        with self.lock:
            online = [n for n in self.nodes.values() if n.online]
            temps = [n.last["temperature"] for n in online if n.last]
            return {
                "gateway": self.cfg["gateway"]["name"], "version": __version__,
                "uptime_s": (now_ms() - self.started) // 1000,
                "nodes_total": len(self.nodes), "nodes_online": len(online),
                "avg_temperature": round(sum(temps) / len(temps), 2) if temps else None,
                "max_temperature": max(temps) if temps else None,
                "anomaly_nodes": [n.id for n in online if n.ai.get("anomaly")],
                "policy": dict(self.policy),
            }

    def publish_status(self) -> None:
        """Gateway -> CoreIOT: telemetry tổng hợp + kết quả AI + thuộc tính (T08, T09, T15)."""
        if not self.cloud.enabled:
            return
        s = self.status_summary()
        vals: dict[str, Any] = {
            "nodes_online": s["nodes_online"], "nodes_total": s["nodes_total"],
            "gw_uptime_s": s["uptime_s"], "anomaly_count": len(s["anomaly_nodes"]),
            "anomaly_nodes": ",".join(s["anomaly_nodes"]),
            "ai_events_total": self.store.count_events("ai_anomaly"),
        }
        if s["avg_temperature"] is not None:
            vals["avg_temperature"], vals["max_temperature"] = s["avg_temperature"], s["max_temperature"]
        with self.lock:
            for n in self.nodes.values():      # kết quả AI của node kết nối trực tiếp (không chuyển tiếp)
                if n.online and not n.cloud_forward and n.ai.get("score") is not None:
                    vals[f"ai_score_{n.id}"] = n.ai["score"]
                    vals[f"ai_anomaly_{n.id}"] = bool(n.ai["anomaly"])
        self.cloud.gateway_telemetry(vals)
        self.cloud.gateway_attributes({
            "gateway_name": self.cfg["gateway"]["name"], "gateway_version": __version__,
            "host": socket.gethostname(), "ai_method": self.ai.method,
            "nodes": ",".join(self.nodes), "started_at": self.started,
            **{f"cfg_{k}": self.policy[k] for k in POLICY_SPEC},
        })

    # ------------------------------------------------------------------ UI
    def snapshot(self) -> dict:
        t = now_ms()
        with self.lock:
            nodes = []
            for n in self.nodes.values():
                nodes.append({
                    "id": n.id, "description": n.description, "online": n.online,
                    "cloud_forward": n.cloud_forward, "fw": n.fw, "sensor": n.sensor,
                    "alarm": n.alarm, "last": n.last, "ai": n.ai,
                    "age_s": round((t - n.last_seen) / 1000, 1) if n.last_seen else None,
                    "pending": len(n.pending),
                })
        return {"now": t, "gateway": self.status_summary(), "policy": dict(self.policy),
                "nodes": nodes, "cloud": dict(self.cloud.status), "ai_method": self.ai.method,
                "model_meta": self.ai.meta}
