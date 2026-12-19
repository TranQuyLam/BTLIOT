"""Điểm khởi chạy IoT Gateway.

    python main.py --config config.yaml
"""
import argparse
import logging
import os
import sys

import uvicorn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gw.app import create_app  # noqa: E402
from gw.config import load_config  # noqa: E402
from gw.core import GatewayCore  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="IoT Gateway cục bộ - BTL IoT")
    ap.add_argument("--config", default="config.yaml", help="đường dẫn file cấu hình YAML")
    ap.add_argument("--port", type=int, default=None, help="ghi đè cổng HTTP")
    ap.add_argument("--no-cloud", action="store_true", help="chạy local-only, không kết nối CoreIOT")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    here = os.path.dirname(os.path.abspath(__file__))
    cfg_path = args.config if os.path.isabs(args.config) else os.path.join(here, args.config)
    if not os.path.exists(cfg_path):
        logging.warning("Không thấy %s - dùng cấu hình mặc định (local-only). "
                        "Sao chép config.example.yaml -> config.yaml và điền token.", cfg_path)
    cfg = load_config(cfg_path)
    if args.no_cloud:
        cfg["coreiot"]["enabled"] = False
    # đường dẫn tương đối tính từ thư mục gateway/
    for k in ("db_path", "model_path"):
        p = cfg["gateway"][k]
        if not os.path.isabs(p):
            cfg["gateway"][k] = os.path.normpath(os.path.join(here, p))
    port = args.port or int(cfg["gateway"]["http_port"])

    core = GatewayCore(cfg)
    app = create_app(core)
    logging.info("Giao diện local: http://localhost:%d  |  node gửi dữ liệu tới POST /api/ingest", port)
    uvicorn.run(app, host=cfg["gateway"]["http_host"], port=port, log_level="warning")


if __name__ == "__main__":
    main()
