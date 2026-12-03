[CmdletBinding()]
param(
    [int]$Port = 8080,
    [switch]$IncludeOllama,
    [switch]$Force
)

$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Test-IsKaloriBackendProcess {
    param(
        [string]$ProcessName,
        [string]$CommandLine,
        [string]$ParentCommandLine
    )
    $nameOk = ($ProcessName -match '^python(\d+(\.\d+)?)?(\.exe)?$') -or ($ProcessName -match '^uvicorn(\.exe)?$')
    $cmdCombined = "$CommandLine $ParentCommandLine"
    $cmdOk = ($cmdCombined -match 'uvicorn') -or ($cmdCombined -match 'app\.main:app') -or ($cmdCombined -match 'kalori-takip')
    return ($nameOk -and ($cmdOk -or [string]::IsNullOrWhiteSpace($CommandLine)))
}

Write-Host "Kalori Takip ($Port portu) durduruluyor..." -ForegroundColor Cyan

$pids = @()

# 1. Get-NetTCPConnection ile port dinleyen PID'leri bul
$conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($conns) {
    $pids += ($conns | Select-Object -ExpandProperty OwningProcess -Unique)
}

# 2. Yedek: netstat -ano taraması
if ($pids.Count -eq 0) {
    $lines = netstat -ano | Select-String -Pattern ":$Port\s+.*LISTENING\s+(\d+)$"
    foreach ($m in $lines) {
        if ($m.Line -match '(\d+)\s*$') {
            $pidVal = [int]$Matches[1]
            if ($pidVal -gt 0 -and $pids -notcontains $pidVal) {
                $pids += $pidVal
            }
        }
    }
}

$pids = @($pids | Where-Object { $_ -gt 0 } | Select-Object -Unique)

$skippedForeign = $false

if ($pids.Count -eq 0) {
    Write-Host "[BİLGİ] $Port portunda çalışan bir sunucu bulunamadı." -ForegroundColor Yellow
} else {
    foreach ($procId in $pids) {
        $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
        $procName = if ($proc) { $proc.ProcessName } else { 'Bilinmeyen' }
        $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $procId" -ErrorAction SilentlyContinue
        $cmdLine = if ($cim) { [string]$cim.CommandLine } else { '' }

        $parent = $null
        $parentCmd = ''
        if ($cim -and $cim.ParentProcessId) {
            $parent = Get-CimInstance Win32_Process -Filter "ProcessId = $($cim.ParentProcessId)" -ErrorAction SilentlyContinue
            if ($parent) { $parentCmd = [string]$parent.CommandLine }
        }

        $isKalori = Test-IsKaloriBackendProcess -ProcessName $procName -CommandLine $cmdLine -ParentCommandLine $parentCmd
        if (-not $isKalori -and -not $Force) {
            $skippedForeign = $true
            Write-Host "[UYARI] Port $Port üzerindeki süreç Kalori Takip (Python/uvicorn) gibi görünmüyor; güvenlik için durdurulmadı!" -ForegroundColor Yellow
            Write-Host "  Süreç      : $procName (PID: $procId)" -ForegroundColor White
            if ($cmdLine) {
                Write-Host "  Komut      : $cmdLine" -ForegroundColor DarkGray
            }
            Write-Host "  Zorla kapatmak isterseniz: .\scripts\stop_app.ps1 -Port $Port -Force" -ForegroundColor Cyan
            continue
        }

        Write-Host "  Durduruluyor: $procName (PID: $procId)..." -ForegroundColor White

        # Varsa reload/uv üst python sürecini de yakala
        if ($parent -and $parent.CommandLine -match 'uvicorn' -and $parent.CommandLine -match 'app\.main:app') {
            Write-Host "  Üst süreç durduruluyor: $($parent.Name) (PID: $($parent.ProcessId))..." -ForegroundColor White
            Stop-Process -Id $parent.ProcessId -Force -ErrorAction SilentlyContinue
        }

        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    }

    if ($skippedForeign) {
        exit 1
    }

    # Portun serbest kaldığını doğrula
    $freed = $false
    for ($i = 0; $i -lt 10; $i++) {
        Start-Sleep -Milliseconds 300
        $still = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if (-not $still) {
            $freed = $true
            break
        }
    }

    if ($freed) {
        Write-Host "[OK] Port $Port temiz bir şekilde kapatıldı." -ForegroundColor Green
    } else {
        Write-Host "[UYARI] Port $Port hala kullanımda görünüyor. Görev Yöneticisi'nden kontrol edin." -ForegroundColor Red
        exit 1
    }
}

if ($IncludeOllama) {
    $ollamaProcs = Get-Process -Name 'ollama', 'ollama app' -ErrorAction SilentlyContinue
    if ($ollamaProcs) {
        $ollamaProcs | Stop-Process -Force -ErrorAction SilentlyContinue
        Write-Host '[OK] Ollama süreçleri de durduruldu.' -ForegroundColor Green
    } else {
        Write-Host '[BİLGİ] Çalışan Ollama süreci bulunamadı.' -ForegroundColor Yellow
    }
}

exit 0
