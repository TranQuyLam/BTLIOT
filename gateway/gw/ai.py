"""AI chạy trên IoT Gateway (T09): phát hiện bất thường nhiệt độ - độ ẩm.

* Mô hình chính : Isolation Forest (scikit-learn) huấn luyện bằng ai/train_baseline.py
                  trên đặc trưng [lệch nhiệt độ so với nền, lệch độ ẩm so với nền, tốc độ đổi nhiệt °C/phút].
* Dự phòng      : nếu chưa có file model, dùng z-score trên trung bình trượt (EWMA) để
                  hệ thống vẫn chạy được khi demo lần đầu.
* Khử nhiễu     : cần `on_count` mẫu bất thường liên tiếp mới bật cờ, `off_count` mẫu bình
                  thường liên tiếp mới tắt cờ.
"""
from __future__ import annotations

import logging
import math
import os
from dataclasses import dataclass, field

from .features import FeatureWindow, significant

log = logging.getLogger("gw.ai")

WARMUP = 10        # số mẫu bình thường tối thiểu trước khi mô hình được phép kết luận
RELEARN_AFTER = 60  # cờ bất thường kéo dài quá số mẫu này -> coi là trạng thái mới, học lại đường nền


@dataclass
class _NodeState:
    window: FeatureWindow = field(default_factory=FeatureWindow)
    bad: int = 0
    good: int = 0
    flag: bool = False
    flag_len: int = 0
    # EWMA cho phương án dự phòng
    mean_t: float | None = None
    var_t: float = 0.25
    n: int = 0


class AnomalyDetector:
    def __init__(self, model_path: str | None, on_count: int = 2, off_count: int = 3):
        self.on_count = on_count
        self.off_count = off_count
        self.model = None
        self.meta: dict = {}
        self.method = "zscore"
        self._nodes: dict[str, _NodeState] = {}
        self.load(model_path)

    # ------------------------------------------------------------------ model
    def load(self, path: str | None) -> bool:
        if not path or not os.path.exists(path):
            log.warning("Chưa có model AI (%s) -> dùng z-score dự phòng. "
                        "Chạy `python ../ai/train_baseline.py` để tạo model.", path)
            self.model, self.meta, self.method = None, {}, "zscore"
            return False
        try:
            import joblib

            bundle = joblib.load(path)
            self.model = bundle["model"]
            self.meta = bundle.get("meta", {})
            self.method = "isolation_forest"
            log.info("Đã nạp model AI %s (%s mẫu huấn luyện)", path, self.meta.get("n_samples"))
            return True
        except Exception as exc:  # noqa: BLE001
            log.error("Không nạp được model %s: %s", path, exc)
            self.model, self.meta, self.method = None, {}, "zscore"
            return False

    # --------------------------------------------------------------- analysis
    def analyze(self, node: str, ts_ms: int, temp: float, hum: float) -> dict:
        st = self._nodes.setdefault(node, _NodeState())
        st.window.push(ts_ms, temp)
        feats = st.window.features(temp, hum)
        if self.model is not None:
            score, raw_bad = self._score_iforest(feats)
            raw_bad = raw_bad and significant(feats)
            if st.window.n < WARMUP:       # đường nền chưa ổn định: chưa kết luận
                raw_bad = False
        else:
            score, raw_bad = self._score_zscore(st, temp)
        if not raw_bad:                    # chỉ học đường nền từ mẫu bình thường
            st.window.update_baseline(temp, hum)

        if raw_bad:
            st.bad += 1
            st.good = 0
        else:
            st.good += 1
            st.bad = 0
        changed = relearned = False
        if not st.flag and st.bad >= self.on_count:
            st.flag, changed, st.flag_len = True, True, 0
        elif st.flag and st.good >= self.off_count:
            st.flag, changed = False, True
        if st.flag:
            st.flag_len += 1
            if st.flag_len >= RELEARN_AFTER:   # bất thường kéo dài -> chấp nhận làm "bình thường mới"
                st.window.base_t, st.window.base_h = temp, hum
                st.flag, changed, relearned = False, True, True
                st.bad = st.good = 0
        return {
            "score": round(score, 4),
            "anomaly": st.flag,
            "changed": changed,
            "relearned": relearned,
            "method": self.method,
            "dtemp": round(feats[2], 3),
        }

    def _score_iforest(self, feats: list[float]) -> tuple[float, bool]:
        import numpy as np

        raw = float(self.model.score_samples(np.array([feats]))[0])  # càng âm càng bất thường
        decision = raw - float(self.model.offset_)                    # = decision_function; < 0 => bất thường
        return -raw, decision < 0                                     # điểm ~0.45 (bình thường) .. 0.7+ (lạ)

    def _score_zscore(self, st: _NodeState, temp: float) -> tuple[float, bool]:
        if st.mean_t is None:
            st.mean_t = temp
        std = math.sqrt(max(st.var_t, 0.04))
        z = abs(temp - st.mean_t) / std
        bad = st.n >= 10 and z > 4.0
        if not bad:  # chỉ cập nhật thống kê bằng mẫu bình thường
            a = 0.05
            d = temp - st.mean_t
            st.mean_t += a * d
            st.var_t = (1 - a) * (st.var_t + a * d * d)
        st.n += 1
        return z / 10.0, bad

    def reset(self, node: str | None = None) -> None:
        if node:
            self._nodes.pop(node, None)
        else:
            self._nodes.clear()
