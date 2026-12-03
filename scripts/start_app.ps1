[CmdletBinding()]
param(
    [int]$Port = 8080,
    [switch]$NoBrowser,
    [switch]$Restart,
    [switch]$Background
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectRoot 'backend'
$VenvPython = Join-Path $BackendDir '.venv\Scripts\python.exe'
$DataDir = Join-Path $ProjectRoot 'data'
$OllamaModelsDir = 'D:\kalori-takip-models'
$OllamaUrl = 'http://127.0.0.1:11434'

function Write-Banner {
    Write-Host ''
    Write-Host '============================================================' -ForegroundColor DarkCyan
    Write-Host '               KALORİ TAKİP — BAŞLATICI                     ' -ForegroundColor Green
    Write-Host '============================================================' -ForegroundColor DarkCyan
}

function Find-OllamaExe {
    $cmd = Get-Command 'ollama' -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'),
        (Join-Path $env:ProgramFiles 'Ollama\ollama.exe')
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    return $null
}

function Test-HttpOk {
    param([string]$Url, [int]$TimeoutSec = 2)
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec $TimeoutSec -ErrorAction Stop
        return ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400)
    } catch {
        return $false
    }
}

function Get-LanIPv4Addresses {
    $ips = @()
    try {
        $routes = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
            Sort-Object RouteMetric, InterfaceMetric
        $preferredIfaces = @($routes | Select-Object -ExpandProperty InterfaceIndex -Unique)

        $adapters = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Where-Object {
                $_.IPAddress -notlike '127.*' -and
                $_.IPAddress -notlike '169.254.*' -and
                $_.InterfaceAlias -notmatch 'vEthernet|WSL|Hyper-V|VirtualBox|VMware|Loopback|Docker|Tailscale|ZeroTier'
            }

        foreach ($idx in $preferredIfaces) {
            foreach ($a in ($adapters | Where-Object { $_.InterfaceIndex -eq $idx })) {
                if ($ips -notcontains $a.IPAddress) { $ips += $a.IPAddress }
            }
        }
        foreach ($a in $adapters) {
            if ($ips -notcontains $a.IPAddress) { $ips += $a.IPAddress }
        }
    } catch {
        # Fallback using .NET DNS
        $hostIps = [System.Net.Dns]::GetHostAddresses([System.Net.Dns]::GetHostName()) |
            Where-Object { $_.AddressFamily -eq 'InterNetwork' -and $_.IPAddressToString -notlike '127.*' -and $_.IPAddressToString -notlike '169.254.*' }
        foreach ($ip in $hostIps) {
            $ips += $ip.IPAddressToString
        }
    }
    return $ips
}

function Ensure-OllamaRunning {
    $provider = if ($env:AI_PROVIDER) { $env:AI_PROVIDER.Trim().ToLowerInvariant() } else { '' }
    if ($provider -in @('gemini', 'openai_compat')) {
        Write-Host "[BİLGİ] AI sağlayıcısı '$provider' olarak ayarlı; yerel Ollama başlatması atlandı." -ForegroundColor Cyan
        return
    }

    if (-not (Test-Path $OllamaModelsDir)) {
        try { New-Item -ItemType Directory -Force -Path $OllamaModelsDir | Out-Null } catch {}
    }
    $env:OLLAMA_MODELS = $OllamaModelsDir
    $userEnv = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'User')
    if ($userEnv -ne $OllamaModelsDir) {
        try {
            [Environment]::SetEnvironmentVariable('OLLAMA_MODELS', $OllamaModelsDir, 'User')
        } catch {}
    }

    if (Test-HttpOk "$OllamaUrl/api/tags" 2) {
        Write-Host '[OK] Yerel AI (Ollama) zaten çalışıyor.' -ForegroundColor Green
        return
    }

    $ollamaExe = Find-OllamaExe
    if (-not $ollamaExe) {
        Write-Host '[UYARI] Ollama bulunamadı. Uygulama AI olmadan veya harici API ile çalışmaya devam edebilir.' -ForegroundColor Yellow
        return
    }

    Write-Host "[...] Ollama başlatılıyor (Modeller: $OllamaModelsDir)..." -ForegroundColor Cyan
    try {
        Start-Process -FilePath $ollamaExe -ArgumentList 'serve' -WindowStyle Hidden
        $ready = $false
        for ($i = 0; $i -lt 15; $i++) {
            Start-Sleep -Milliseconds 500
            if (Test-HttpOk "$OllamaUrl/api/tags" 2) {
                $ready = $true
                break
            }
        }
        if ($ready) {
            Write-Host '[OK] Ollama yerel AI sunucusu hazır.' -ForegroundColor Green
        } else {
            Write-Host '[UYARI] Ollama henüz yanıt vermedi; arka planda açılmaya devam ediyor.' -ForegroundColor Yellow
        }
    } catch {
        Write-Host "[UYARI] Ollama başlatılamadı: $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

function Import-DotEnvFile {
    param([string]$EnvPath)
    if (-not (Test-Path $EnvPath)) {
        return
    }
    $loadedCount = 0
    try {
        $lines = Get-Content -Path $EnvPath -Encoding UTF8 -ErrorAction Stop
        foreach ($rawLine in $lines) {
            if ($null -eq $rawLine) { continue }
            $line = $rawLine.TrimStart([char]0xFEFF).Trim()
            if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith('#')) {
                continue
            }
            if ($line -cmatch '^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
                $key = $Matches[1]
                $val = $Matches[2].Trim()
                if ($val.Length -ge 2 -and (($val.StartsWith('"') -and $val.EndsWith('"')) -or ($val.StartsWith("'") -and $val.EndsWith("'")))) {
                    $quote = $val[0]
                    $val = $val.Substring(1, $val.Length - 2)
                    if ($quote -eq '"') {
                        $val = $val.Replace('\"', '"')
                    }
                } else {
                    $val = ($val -replace '\s+#.*$', '').Trim()
                }
                if ($val.Length -eq 0) {
                    continue
                }
                [Environment]::SetEnvironmentVariable($key, $val, 'Process')
                $loadedCount++
            }
        }
        if ($loadedCount -gt 0) {
            Write-Host "[OK] .env dosyası yüklendi ($loadedCount ortam değişkeni)." -ForegroundColor Green
        }
    } catch {
        Write-Host "[UYARI] .env dosyası okunamadı: $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

Write-Banner

Import-DotEnvFile -EnvPath (Join-Path $ProjectRoot '.env')
if (-not [string]::IsNullOrWhiteSpace($env:OLLAMA_MODELS)) {
    $OllamaModelsDir = $env:OLLAMA_MODELS
}

if (-not (Test-Path $DataDir)) {
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
}

if (-not (Test-Path $VenvPython)) {
    Write-Host "[HATA] Python sanal ortamı bulunamadı: $VenvPython" -ForegroundColor Red
    Write-Host 'Lütfen backend\.venv kurulumunu kontrol edin.' -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path (Join-Path $BackendDir 'app\main.py'))) {
    Write-Host "[HATA] Backend giriş dosyası bulunamadı: $(Join-Path $BackendDir 'app\main.py')" -ForegroundColor Red
    exit 1
}

if ($Restart) {
    $stopScript = Join-Path $PSScriptRoot 'stop_app.ps1'
    if (Test-Path $stopScript) {
        & $stopScript -Port $Port
    }
}

# 8080 port kontrolü
$existing = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($existing) {
    Ensure-OllamaRunning
    $lanIps = @(Get-LanIPv4Addresses)
    if (Test-HttpOk "http://127.0.0.1:$Port/api/health" 2) {
        Write-Host "[BİLGİ] Kalori Takip zaten $Port portunda çalışıyor (PID: $($existing.OwningProcess))." -ForegroundColor Green
        Write-Host "  PC Adresi      : http://localhost:$Port" -ForegroundColor White
        foreach ($ip in $lanIps) {
            Write-Host "  iPhone 17 Wi-Fi: http://${ip}:$Port" -ForegroundColor Cyan
        }
        if (-not $NoBrowser) {
            Start-Process "http://localhost:$Port"
        }
        if (-not $NoBrowser -and -not $Background) {
            Write-Host ''
            Write-Host 'Uygulama zaten açık. Kapatmak için scripts\stop_app.ps1 kullanabilirsiniz.' -ForegroundColor DarkGray
            Read-Host 'Bu pencereyi kapatmak için Enter tuşuna basın' | Out-Null
        }
        exit 0
    } else {
        Write-Host "[HATA] Port $Port başka bir uygulama tarafından kullanılıyor (PID: $($existing.OwningProcess))." -ForegroundColor Red
        Write-Host 'Kapatmak için scripts\stop_app.ps1 (veya yabancı süreçse -Force) kontrol edin.' -ForegroundColor Yellow
        exit 1
    }
}

Ensure-OllamaRunning

$lanIps = @(Get-LanIPv4Addresses)
$primaryLanIp = if ($lanIps.Count -gt 0) { $lanIps[0] } else { '<PC-IP-ADRESI>' }

Write-Host ''
Write-Host '------------------------------------------------------------' -ForegroundColor DarkGray
Write-Host "  PC Tarayıcı    : http://localhost:$Port" -ForegroundColor White
if ($lanIps.Count -gt 0) {
    foreach ($ip in $lanIps) {
        Write-Host "  iPhone 17 (LAN): http://${ip}:$Port" -ForegroundColor Green
    }
} else {
    Write-Host '  iPhone 17 (LAN): Wi-Fi IP adresi tespit edilemedi (ipconfig ile kontrol edin).' -ForegroundColor Yellow
}
Write-Host '------------------------------------------------------------' -ForegroundColor DarkGray
Write-Host ''
Write-Host 'iPhone 17 Kurulum (Ana Ekrana Ekle):' -ForegroundColor Cyan
Write-Host '  1. PC ve iPhone 17 aynı Wi-Fi ağında olsun.'
Write-Host "  2. iPhone Safari'de şu adresi aç: http://${primaryLanIp}:$Port"
Write-Host '  3. Alttaki Paylaş (kare+ok) ikonuna dokun -> "Ana Ekrana Ekle" -> "Ekle".'
Write-Host '  * iPhone bağlanamıyorsa scripts\iphone_izin_ver.bat dosyasına çift tıklayın' -ForegroundColor DarkGray
Write-Host '    (detaylar: docs\KURULUM_VE_IPHONE.md).' -ForegroundColor DarkGray
Write-Host ''

# Güvenlik duvarı kuralı hızlı hatırlatma (yönetici yetkisi gerekmez)
try {
    $fwRule = Get-NetFirewallPortFilter -Protocol TCP -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -eq "$Port" } | Select-Object -First 1
    if (-not $fwRule) {
        Write-Host "[İPUCU] TCP $Port için güvenlik duvarı kuralı henüz görünmüyor. iPhone erişimi için scripts\iphone_izin_ver.bat dosyasını çift tıklayabilirsiniz." -ForegroundColor Yellow
    }
} catch {}

if (-not $NoBrowser) {
    # Sunucu ayağa kalkar kalkmaz tarayıcıyı açan hafif arka plan tetikleyici
    $openerCmd = @"
`$url = 'http://localhost:$Port'
`$health = 'http://127.0.0.1:$Port/api/health'
for (`$i = 0; `$i -lt 30; `$i++) {
    Start-Sleep -Milliseconds 500
    try {
        `$r = Invoke-WebRequest -Uri `$health -UseBasicParsing -TimeoutSec 1 -ErrorAction Stop
        if (`$r.StatusCode -ge 200 -and `$r.StatusCode -lt 400) {
            Start-Process `$url
            break
        }
    } catch {}
}
"@
    Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile', '-WindowStyle', 'Hidden', '-Command', $openerCmd) -WindowStyle Hidden | Out-Null
}

$env:PYTHONUNBUFFERED = '1'
$env:OLLAMA_MODELS = $OllamaModelsDir

if ($Background) {
    Write-Host "[...] Kalori Takip sunucusu arka planda başlatılıyor (0.0.0.0:$Port)..." -ForegroundColor Cyan
    $proc = Start-Process -FilePath $VenvPython `
        -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', "$Port") `
        -WorkingDirectory $BackendDir `
        -WindowStyle Hidden `
        -PassThru
    $started = $false
    for ($i = 0; $i -lt 25; $i++) {
        Start-Sleep -Milliseconds 400
        if (Test-HttpOk "http://127.0.0.1:$Port/api/health" 1) {
            $started = $true
            break
        }
    }
    if ($started) {
        Write-Host "[OK] Kalori Takip arka planda çalışıyor (PID: $($proc.Id)). Kapatmak için scripts\stop_app.ps1 kullanın." -ForegroundColor Green
        exit 0
    } else {
        Write-Host "[UYARI] Sunucu başlatıldı (PID: $($proc.Id)) ancak /api/health henüz yanıt vermedi." -ForegroundColor Yellow
        exit 0
    }
}

Write-Host "Sunucu başlatılıyor (0.0.0.0:$Port)... Kapatmak için Ctrl+C veya pencereyi kapatın." -ForegroundColor DarkCyan
Write-Host ''
Push-Location $BackendDir
try {
    & $VenvPython -m uvicorn app.main:app --host 0.0.0.0 --port $Port
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
