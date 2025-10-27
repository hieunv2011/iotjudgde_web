@echo off
chcp 65001 >nul
echo ====== AUTO RELOAD BLE WS SERVER ======

cd /d "%~dp0"

REM Kích hoạt môi trường ảo
if exist .venv\Scripts\activate (
    call .venv\Scripts\activate
) else (
    echo ❌ Không tìm thấy môi trường ảo .venv
    echo Hãy tạo bằng lệnh: python -m venv .venv
    pause
    exit /b
)

REM Biến lưu thời gian sửa file cuối cùng
set "lastModified="

:watch_loop
for %%F in (ble_ws_server.py) do set "currentModified=%%~tF"

if "%currentModified%" NEQ "%lastModified%" (
    set "lastModified=%currentModified%"
    echo.
    echo 🔁 Phát hiện thay đổi trong ble_ws_server.py — khởi động lại server...
    taskkill /FI "WINDOWTITLE eq BLE_WS_SERVER" >nul 2>&1
    start "BLE_WS_SERVER" cmd /c python ble_ws_server.py
)

REM Đợi 2 giây rồi kiểm tra lại
timeout /t 2 >nul
goto watch_loop
