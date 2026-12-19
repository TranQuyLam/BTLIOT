"""Lưu trữ SQLite: telemetry lịch sử + nhật ký sự kiện (phục vụ N06: detect & record)."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER NOT NULL,
    node TEXT NOT NULL,
    temperature REAL, humidity REAL, fan INTEGER,
    ai_score REAL, ai_anomaly INTEGER, extra TEXT
);
CREATE INDEX IF NOT EXISTS ix_tel_node_ts ON telemetry(node, ts);
CREATE TABLE IF NOT EXISTS events(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER NOT NULL,
    node TEXT, kind TEXT NOT NULL, severity TEXT NOT NULL,
    message TEXT NOT NULL, value REAL
);
CREATE INDEX IF NOT EXISTS ix_ev_ts ON events(ts);
"""


class Store:
    def __init__(self, path: str):
        d = os.path.dirname(os.path.abspath(path))
        os.makedirs(d, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def add_telemetry(self, ts: int, node: str, temp: float, hum: float, fan: bool,
                      ai_score: float | None, ai_anomaly: bool | None,
                      extra: dict[str, Any] | None = None) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO telemetry(ts,node,temperature,humidity,fan,ai_score,ai_anomaly,extra)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (ts, node, temp, hum, int(bool(fan)), ai_score,
                 None if ai_anomaly is None else int(ai_anomaly),
                 json.dumps(extra or {}, ensure_ascii=False)),
            )
            self._conn.commit()

    def add_event(self, node: str | None, kind: str, severity: str, message: str,
                  value: float | None = None, ts: int | None = None) -> dict:
        ts = ts or int(time.time() * 1000)
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO events(ts,node,kind,severity,message,value) VALUES(?,?,?,?,?,?)",
                (ts, node, kind, severity, message, value),
            )
            self._conn.commit()
            eid = cur.lastrowid
        return {"id": eid, "ts": ts, "node": node, "kind": kind,
                "severity": severity, "message": message, "value": value}

    def history(self, node: str, since_ms: int, limit: int = 2000) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT ts,temperature,humidity,fan,ai_score,ai_anomaly FROM telemetry"
                " WHERE node=? AND ts>=? ORDER BY ts ASC LIMIT ?",
                (node, since_ms, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def events(self, limit: int = 100, kind: str | None = None) -> list[dict]:
        q = "SELECT id,ts,node,kind,severity,message,value FROM events"
        args: list[Any] = []
        if kind:
            q += " WHERE kind=?"
            args.append(kind)
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        with self._lock:
            rows = self._conn.execute(q, args).fetchall()
        return [dict(r) for r in rows]

    def count_events(self, kind: str) -> int:
        with self._lock:
            r = self._conn.execute("SELECT COUNT(*) c FROM events WHERE kind=?", (kind,)).fetchone()
        return int(r["c"])

    def export_rows(self, node: str | None = None) -> list[sqlite3.Row]:
        q = "SELECT ts,node,temperature,humidity,fan,ai_score,ai_anomaly FROM telemetry"
        args: list[Any] = []
        if node:
            q += " WHERE node=?"
            args.append(node)
        q += " ORDER BY ts ASC"
        with self._lock:
            return self._conn.execute(q, args).fetchall()
