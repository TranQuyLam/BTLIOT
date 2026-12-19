"""Trích đặc trưng dùng chung cho huấn luyện (ai/train_baseline.py) và suy luận (gateway).

Đặc trưng độc lập với "mức nền" của từng phòng/node:
    [ T - T_nền , H - H_nền , dT/dt (°C/phút) ]
với T_nền, H_nền là trung bình mũ (EWMA) chỉ được cập nhật bằng mẫu bình thường.
Nhờ đó cùng một mô hình dùng được cho nhiều node ở các môi trường khác nhau.
"""
from __future__ import annotations

from collections import deque

import numpy as np

FEATURE_NAMES = ["dev_temperature", "dev_humidity", "dtemp_per_min"]
BASELINE_ALPHA = 0.02   # ~50 mẫu (≈2.5 phút ở chu kỳ 3 s)


class FeatureWindow:
    """Cửa sổ trượt ~span_s giây (tốc độ đổi nhiệt) + đường nền EWMA của T và H."""

    def __init__(self, span_s: float = 30.0, maxlen: int = 40, alpha: float = BASELINE_ALPHA):
        self.span_s = span_s
        self.alpha = alpha
        self.buf: deque[tuple[float, float]] = deque(maxlen=maxlen)
        self.base_t: float | None = None
        self.base_h: float | None = None
        self.n = 0

    def push(self, ts_ms: int, temp: float) -> None:
        t = ts_ms / 1000.0
        self.buf.append((t, temp))
        while self.buf and t - self.buf[0][0] > self.span_s:
            self.buf.popleft()

    def slope_per_min(self) -> float:
        if len(self.buf) < 4:
            return 0.0
        ts = np.array([p[0] for p in self.buf])
        ys = np.array([p[1] for p in self.buf])
        if ts[-1] - ts[0] < 5.0:
            return 0.0
        slope = np.polyfit(ts - ts[0], ys, 1)[0]  # °C / s
        return float(slope * 60.0)

    def features(self, temp: float, hum: float) -> list[float]:
        bt = temp if self.base_t is None else self.base_t
        bh = hum if self.base_h is None else self.base_h
        return [float(temp - bt), float(hum - bh), self.slope_per_min()]

    def update_baseline(self, temp: float, hum: float) -> None:
        """Chỉ gọi với mẫu được coi là bình thường."""
        if self.base_t is None:
            self.base_t, self.base_h = temp, hum
        else:
            a = self.alpha
            self.base_t += a * (temp - self.base_t)
            self.base_h += a * (hum - self.base_h)
        self.n += 1


def significant(f: list[float]) -> bool:
    """Cổng biên độ: mô hình chỉ được kết luận 'bất thường' khi độ lệch đủ lớn về mặt vật lý
    (≥ 0.8 °C so với nền, hoặc đổi nhiệt ≥ 1.5 °C/phút, hoặc lệch ẩm ≥ 4 %RH).
    Tránh báo động giả do dao động rất nhỏ nằm ngoài vùng dữ liệu huấn luyện."""
    return abs(f[0]) >= 0.8 or abs(f[2]) >= 1.5 or abs(f[1]) >= 4.0
