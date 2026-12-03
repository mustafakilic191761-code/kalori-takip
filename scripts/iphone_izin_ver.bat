@echo off
title Kalori Takip - iPhone 17 Guvenlik Duvari Izni

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Yonetici izni isteniyor...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b 0
)

echo ============================================================
echo   Kalori Takip - iPhone 17 Port 8080 Guvenlik Duvari Izni
echo ============================================================
echo.
echo TCP 8080 gelen baglanti kurali ekleniyor...

powershell -NoProfile -ExecutionPolicy Bypass -Command "Remove-NetFirewallRule -DisplayName 'Kalori Takip (Port 8080)' -ErrorAction SilentlyContinue; New-NetFirewallRule -DisplayName 'Kalori Takip (Port 8080)' -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -Profile Private | Select-Object DisplayName, Enabled, Direction, Action, Profile | Format-Table -AutoSize"

if %errorlevel% equ 0 (
    echo [OK] "Kalori Takip (Port 8080)" guvenlik duvari kurali basariyla eklendi!
    echo.
    echo Not: Wi-Fi ag profilinizin Windows Ayarlar icinde "Ozel ag (Private)"
    echo secili oldugundan emin olun.
) else (
    echo [HATA] Guvenlik duvari kurali eklenemedi. Yonetici yetkisiyle tekrar deneyin.
)

echo.
pause
