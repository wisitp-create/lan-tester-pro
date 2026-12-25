#!/bin/bash

cd /home/pi/lan-tester

export DISPLAY=:0
export XAUTHORITY=/home/pi/.Xauthority

# ปิดตัวเก่า
pkill -9 -f "/home/pi/lan-tester/app.py" 2>/dev/null || true
pkill -9 -f "/home/pi/lan-tester/screen.py" 2>/dev/null || true

sleep 1

# X11 permission
xhost +SI:localuser:pi >/dev/null 2>&1 || true

# เปิด Flask
python3 /home/pi/lan-tester/app.py &
APP_PID=$!

# รอ Flask
sleep 3

# เปิดหน้าจอ Kiosk
python3 /home/pi/lan-tester/screen.py

# เมื่อ screen ปิด ค่อยปิด Flask
kill "$APP_PID" 2>/dev/null || true

exit 0
