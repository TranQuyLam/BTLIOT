"""Nạp cấu hình YAML + ghi đè bằng biến môi trường."""
from __future__ import annotations

import copy
import os
from typing import Any

import yaml

DEFAULTS: dict[str, Any] = {
    "gateway": {
        "name": "ColdStore-Gateway-01",
        "http_host": "0.0.0.0",
        "http_port": 8080,
        "db_path": "data/gateway.db",
        "ingest_key": "",          # rỗng = không kiểm tra X-Api-Key
        "model_path": "../ai/model.joblib",
    },
    "coreiot": {
        "enabled": True,
        "host": "app.coreiot.io",
        "port": 1883,
        "gateway_token": "",       # access token của thiết bị Gateway trên CoreIOT
        "device_prefix": "",       # tiền tố tên thiết bị con trên CoreIOT
        "device_type": "ColdRoom-Node", # device profile cho thiết bị con
        "buffer_max": 5000,        # số bản tin tối đa lưu khi mất mạng
    },
    # node_id -> thuộc tính. Node không khai báo sẽ được tự đăng ký với mặc định.
    "nodes": {
        "esp32s3_01": {
            "description": "Kho mát mô hình – YoloUNO ESP32-S3 (trực tiếp CoreIOT)",
            "cloud_forward": False,
        },
        "sim_02": {"description": "Kho mát 02 – rau củ (giả lập)", "cloud_forward": True},
        "sim_03": {"description": "Kho mát 03 – thịt cá (giả lập)", "cloud_forward": True},
    },
    "policy": {
        "temp_high": 5.0,           # °C: cảnh báo (kho mát thực phẩm: > 5 °C là vùng nguy hiểm)
        "temp_crit": 8.0,           # °C: nghiêm trọng (nguy cơ hỏng/ngộ độc thực phẩm)
        "hum_high": 95.0,           # %RH (đọng sương, nấm mốc khi vượt mức này)
        "publish_interval_s": 5,    # chu kỳ tối thiểu gửi telemetry/nút lên CoreIOT
        "offline_after_s": 15,      # quá thời gian này không có dữ liệu => offline
        "status_interval_s": 10,    # chu kỳ gửi trạng thái gateway lên CoreIOT
        "ai_enabled": True,
    },
}

# Các khóa chính sách cho phép đồng bộ từ CoreIOT (shared attributes) / UI.
POLICY_SPEC: dict[str, tuple[type, float, float]] = {
    "temp_high": (float, -20.0, 100.0),
    "temp_crit": (float, -20.0, 120.0),
    "hum_high": (float, 0.0, 100.0),
    "publish_interval_s": (int, 1, 3600),
    "offline_after_s": (int, 3, 3600),
    "ai_enabled": (bool, 0, 1),
}


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k != "nodes":
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_config(path: str | None = None) -> dict[str, Any]:
    cfg = copy.deepcopy(DEFAULTS)
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            cfg = _merge(cfg, yaml.safe_load(f) or {})
    # biến môi trường tiện cho demo / không để token trong file
    env = os.environ
    if env.get("COREIOT_GATEWAY_TOKEN"):
        cfg["coreiot"]["gateway_token"] = env["COREIOT_GATEWAY_TOKEN"]
    if env.get("COREIOT_HOST"):
        cfg["coreiot"]["host"] = env["COREIOT_HOST"]
    if env.get("COREIOT_PORT"):
        cfg["coreiot"]["port"] = int(env["COREIOT_PORT"])
    if env.get("GATEWAY_DISABLE_CLOUD") == "1":
        cfg["coreiot"]["enabled"] = False
    if not cfg["coreiot"]["gateway_token"]:
        cfg["coreiot"]["enabled"] = False
    return cfg


def coerce_policy(key: str, value: Any) -> Any:
    """Ép kiểu + kiểm tra giới hạn; ném ValueError nếu không hợp lệ."""
    if key not in POLICY_SPEC:
        raise ValueError(f"khóa không hỗ trợ: {key}")
    typ, lo, hi = POLICY_SPEC[key]
    if typ is bool:
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "on")
        return bool(value)
    v = typ(float(value))
    if not (lo <= v <= hi):
        raise ValueError(f"{key} ngoài khoảng [{lo}, {hi}]")
    return v
