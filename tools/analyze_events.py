"""Phân tích nhật ký sự kiện của gateway để lấy số liệu cho Chương 4.

  * Độ trễ phân phối lệnh (queue -> node nhận)      : đọc từ sự kiện "Đã phân phối lệnh ... (trễ N ms)"
  * Thời gian AI phát hiện sau khi gây sự cố demo   : từ lệnh simHeat/simSpike tới sự kiện ai_anomaly (critical)
  * Thời gian từ simHeat tới vượt ngưỡng cảnh báo   : lệnh simHeat -> sự kiện threshold (warning/critical)

    python tools/analyze_events.py --db gateway/data/gateway.db [--csv out.csv]
"""
import argparse
import csv
import re
import sqlite3
import statistics as st


def summarize(name, vals):
    if not vals:
        print(f"- {name}: (chưa có dữ liệu)")
        return
    s = sorted(vals)
    print(f"- {name}: n={len(vals)}  TB={st.mean(vals):.0f}  min={s[0]:.0f}  max={s[-1]:.0f}  "
          f"P95={s[int(0.95*(len(s)-1))]:.0f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="gateway/data/gateway.db")
    ap.add_argument("--csv")
    a = ap.parse_args()
    con = sqlite3.connect(a.db)
    ev = con.execute("SELECT id,ts,node,kind,severity,message FROM events ORDER BY ts").fetchall()

    cmd_lat = [int(m.group(1)) for _, _, _, k, _, msg in ev if k == "command"
               for m in [re.search(r"trễ (\d+) ms", msg)] if m]
    ai_delay, thr_delay, rows = [], [], []
    for i, (_, ts, node, k, _, msg) in enumerate(ev):
        if k == "command" and ("simHeat" in msg or "simSpike" in msg) and "chờ phân phối" in msg:
            ai = next((e for e in ev[i + 1:] if e[2] == node and e[3] == "ai_anomaly" and e[4] == "critical"), None)
            th = next((e for e in ev[i + 1:] if e[2] == node and e[3] == "threshold" and e[4] in ("warning", "critical")), None)
            d_ai = (ai[1] - ts) / 1000 if ai and ai[1] - ts < 180000 else None
            d_th = (th[1] - ts) / 1000 if th and th[1] - ts < 180000 else None
            if d_ai is not None:
                ai_delay.append(d_ai * 1000)
            if d_th is not None:
                thr_delay.append(d_th * 1000)
            rows.append([node, "simHeat" if "simHeat" in msg else "simSpike", d_ai, d_th])
    print("Kết quả phân tích sự kiện (đơn vị ms):")
    summarize("Độ trễ phân phối lệnh gateway -> node", cmd_lat)
    summarize("Từ sự cố demo tới AI phát hiện", ai_delay)
    summarize("Từ sự cố demo tới vượt ngưỡng cảnh báo", thr_delay)
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["node", "su_co", "tre_AI_s", "tre_nguong_s"])
            w.writerows(rows)
        print("đã ghi", a.csv)


if __name__ == "__main__":
    main()
