"""REST API + giao diện giám sát/điều khiển cục bộ của IoT Gateway (T10, N06)."""
from __future__ import annotations

import csv
import io
import os
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Body, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .core import GatewayCore, now_ms

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")


def create_app(core: GatewayCore) -> FastAPI:
    key = core.cfg["gateway"].get("ingest_key") or ""

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        core.start()
        yield
        core.stop()

    app = FastAPI(title="IoT Gateway", version="1.0.0", lifespan=lifespan)

    # ---------------------------------------------------------- cho node
    @app.post("/api/ingest")
    def ingest(payload: dict = Body(...), x_api_key: str | None = Header(default=None)):
        if key and x_api_key != key:
            raise HTTPException(401, "sai X-Api-Key")
        try:
            return core.handle_ingest(payload)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    # ------------------------------------------------------------- cho UI
    @app.get("/api/state")
    def state():
        return core.snapshot()

    @app.get("/api/history")
    def history(node: str, minutes: int = Query(10, ge=1, le=1440)):
        since = now_ms() - minutes * 60_000
        return {"node": node, "points": core.store.history(node, since)}

    @app.get("/api/events")
    def events(limit: int = Query(60, ge=1, le=1000), kind: str | None = None):
        return {"events": core.store.events(limit, kind)}

    @app.post("/api/command")
    def command(body: dict = Body(...)):
        try:
            cmd = core.queue_command(str(body.get("node", "")), str(body.get("method", "")),
                                     body.get("params"), source="local-ui")
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"ok": True, "command": cmd["id"]}

    @app.post("/api/config")
    def config(body: dict = Body(...)):
        applied = core.apply_config(body, "local-ui")
        return {"ok": True, "applied": applied, "policy": core.policy}

    @app.post("/api/ai/reset")
    def ai_reset():
        core.ai.reset()
        return {"ok": True}

    @app.get("/api/export.csv")
    def export(node: str | None = None):
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["ts_ms", "iso_time", "node", "temperature", "humidity", "fan", "ai_score", "ai_anomaly"])
        for r in core.store.export_rows(node):
            w.writerow([r["ts"], time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["ts"] / 1000)),
                        r["node"], r["temperature"], r["humidity"], r["fan"], r["ai_score"], r["ai_anomaly"]])
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": "attachment; filename=telemetry.csv"})

    @app.get("/healthz")
    def health() -> dict[str, Any]:
        return {"ok": True, "uptime_s": core.status_summary()["uptime_s"]}

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))

    if os.path.isdir(STATIC_DIR):
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.exception_handler(Exception)
    async def _err(_, exc: Exception):  # noqa: ANN001
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=500)

    return app
