#!/usr/bin/env bash
# Chạy thử nhanh phần PC: gateway + 2 node giả lập (Linux/macOS)
cd "$(dirname "$0")"
[ -f ../ai/model.joblib ] || python3 ../ai/train_baseline.py --synthetic
python3 main.py --config config.yaml &
GW=$!
sleep 3
python3 simulator.py --nodes sim_02,sim_03 --no-keys &
SIM=$!
trap "kill $GW $SIM 2>/dev/null" EXIT
echo "Mở http://localhost:8080  (Ctrl+C để dừng)"
wait
