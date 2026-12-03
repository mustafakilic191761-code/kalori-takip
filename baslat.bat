@echo off
chcp 65001 >nul
title Kalori Takip — Başlatıcı
set "SCRIPT_DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%scripts\start_app.ps1" %*
if errorlevel 1 (
    echo.
    echo [HATA] Kalori Takip başlatılırken bir sorun oluştu. Yukarıdaki mesajı kontrol edin.
    pause
)
