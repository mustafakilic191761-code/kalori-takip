@echo off
chcp 65001 >nul
title Kalori Takip - Baslatici
set "SCRIPT_DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%scripts\start_app.ps1" %*
if errorlevel 1 (
    echo.
    echo [HATA] Kalori Takip baslatilirken bir sorun olustu. Yukaridaki mesaji kontrol edin.
    pause
)
