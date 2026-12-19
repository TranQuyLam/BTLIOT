@echo off
REM Chay thu nhanh toan bo phan PC: gateway + 2 node gia lap (Windows)
cd /d %~dp0
if not exist ..\ai\model.joblib python ..\ai\train_baseline.py --synthetic
start "IoT Gateway" cmd /k python main.py --config config.yaml
timeout /t 3 >nul
start "Simulator" cmd /k python simulator.py --nodes sim_02,sim_03
timeout /t 2 >nul
start http://localhost:8080
