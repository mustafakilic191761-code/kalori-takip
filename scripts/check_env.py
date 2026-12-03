"""Kalori Takip — Ortam, SQLite FTS5, Ollama, GPU ve Disk Sağlık Kontrol Betiği."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "kalori_takip.db"
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist" / "index.html"
EXPECTED_OLLAMA_MODELS_DIR = Path(r"D:\kalori-takip-models")
OLLAMA_URL = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
EXPECTED_MODEL = "qwen2.5:7b"

REQUIRED_MODULES = [
    ("fastapi", "fastapi"),
    ("uvicorn", "uvicorn"),
    ("pydantic", "pydantic"),
    ("httpx", "httpx"),
    ("pytest", "pytest"),
    ("python-multipart", "multipart"),
    ("beautifulsoup4", "bs4"),
]


def get_windows_user_env(name: str) -> str | None:
    if sys.platform != "win32":
        return os.environ.get(name)
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
            val, _ = winreg.QueryValueEx(key, name)
            return str(val)
    except OSError:
        return None


def http_get_json(url: str, timeout: float = 3.0) -> tuple[bool, Any]:
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return False, str(exc)


def find_ollama_exe() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Ollama" / "ollama.exe",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def check_python() -> dict[str, Any]:
    missing: list[str] = []
    versions: dict[str, str] = {}
    for pkg_name, mod_name in REQUIRED_MODULES:
        try:
            mod = importlib.import_module(mod_name)
            versions[pkg_name] = getattr(mod, "__version__", "ok")
        except Exception:
            missing.append(pkg_name)

    web_search_pkg = None
    for pkg_name, mod_name in [("ddgs", "ddgs"), ("duckduckgo-search", "duckduckgo_search")]:
        try:
            mod = importlib.import_module(mod_name)
            web_search_pkg = f"{pkg_name}=={getattr(mod, '__version__', 'ok')}"
            break
        except Exception:
            continue
    if not web_search_pkg:
        missing.append("ddgs (veya duckduckgo-search)")

    in_venv = Path(sys.executable).resolve() == VENV_PYTHON.resolve() if VENV_PYTHON.exists() else False
    ok = sys.version_info >= (3, 11) and len(missing) == 0
    return {
        "ok": ok,
        "version": sys.version.split()[0],
        "executable": sys.executable,
        "using_project_venv": in_venv,
        "venv_exists": VENV_PYTHON.exists(),
        "packages": versions,
        "web_search_package": web_search_pkg,
        "missing": missing,
    }


def check_sqlite() -> dict[str, Any]:
    fts5_ok = False
    wal_ok = False
    error = None
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE _fts_test USING fts5(content)")
        conn.execute("INSERT INTO _fts_test VALUES ('kalori takip test')")
        row = conn.execute("SELECT content FROM _fts_test WHERE _fts_test MATCH 'kalori'").fetchone()
        fts5_ok = row is not None
        conn.close()
    except Exception as exc:
        error = str(exc)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    probe_db = DATA_DIR / ".check_env_probe.db"
    try:
        conn = sqlite3.connect(probe_db)
        mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()
        wal_ok = bool(mode and str(mode[0]).lower() == "wal")
        conn.close()
    except Exception as exc:
        error = f"{error or ''} {exc}".strip()
    finally:
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{probe_db}{suffix}")
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass

    return {
        "ok": fts5_ok and wal_ok,
        "sqlite_version": sqlite3.sqlite_version,
        "fts5": fts5_ok,
        "wal_writable": wal_ok,
        "db_exists": DB_PATH.exists(),
        "db_size_kb": round(DB_PATH.stat().st_size / 1024, 1) if DB_PATH.exists() else 0.0,
        "error": error,
    }


def check_ollama() -> dict[str, Any]:
    exe = find_ollama_exe()
    env_process = os.environ.get("OLLAMA_MODELS")
    env_user = get_windows_user_env("OLLAMA_MODELS")
    models_dir_ok = EXPECTED_OLLAMA_MODELS_DIR.exists()

    tags_ok, tags_data = http_get_json(f"{OLLAMA_URL}/api/tags", timeout=3.0)
    models: list[str] = []
    if tags_ok and isinstance(tags_data, dict):
        models = [m.get("name", "") for m in tags_data.get("models", []) if isinstance(m, dict)]

    has_expected_model = any(
        m == EXPECTED_MODEL or m.startswith(f"{EXPECTED_MODEL}:") or m.split(":")[0] == EXPECTED_MODEL.split(":")[0]
        and EXPECTED_MODEL in m
        for m in models
    )

    ps_ok, ps_data = http_get_json(f"{OLLAMA_URL}/api/ps", timeout=3.0)
    running_models: list[dict[str, Any]] = []
    if ps_ok and isinstance(ps_data, dict):
        for m in ps_data.get("models", []):
            if isinstance(m, dict):
                size = m.get("size", 0) or 0
                vram = m.get("size_vram", 0) or 0
                gpu_pct = round((vram / size) * 100, 1) if size else 0.0
                running_models.append(
                    {
                        "name": m.get("name"),
                        "size_mb": round(size / (1024 * 1024), 1),
                        "vram_mb": round(vram / (1024 * 1024), 1),
                        "gpu_percent": gpu_pct,
                    }
                )

    env_ok = (env_user or env_process or "").rstrip("\\/").lower() == str(EXPECTED_OLLAMA_MODELS_DIR).lower()
    return {
        "ok": bool(exe and tags_ok and has_expected_model and models_dir_ok and env_ok),
        "executable": exe,
        "api_url": OLLAMA_URL,
        "api_reachable": tags_ok,
        "models_dir": str(EXPECTED_OLLAMA_MODELS_DIR),
        "models_dir_exists": models_dir_ok,
        "env_user_OLLAMA_MODELS": env_user,
        "env_process_OLLAMA_MODELS": env_process,
        "models_env_ok": env_ok,
        "installed_models": models,
        "has_expected_model": has_expected_model,
        "running_models": running_models,
        "error": None if tags_ok else str(tags_data),
    }


def check_gpu() -> dict[str, Any]:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return {"ok": False, "error": "nvidia-smi bulunamadı"}
    try:
        out = subprocess.check_output(
            [
                smi,
                "--query-gpu=name,memory.total,memory.used,memory.free,driver_version",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=5,
        ).strip()
        gpus = []
        for line in out.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 5:
                gpus.append(
                    {
                        "name": parts[0],
                        "vram_total_mb": int(float(parts[1])),
                        "vram_used_mb": int(float(parts[2])),
                        "vram_free_mb": int(float(parts[3])),
                        "driver_version": parts[4],
                    }
                )
        return {"ok": len(gpus) > 0, "gpus": gpus}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def check_disks() -> dict[str, Any]:
    drives: dict[str, Any] = {}
    all_ok = True
    for letter in ("C:\\", "D:\\"):
        if os.path.exists(letter):
            usage = shutil.disk_usage(letter)
            free_gb = round(usage.free / (1024**3), 2)
            total_gb = round(usage.total / (1024**3), 2)
            low = free_gb < 10.0
            if low:
                all_ok = False
            drives[letter] = {
                "free_gb": free_gb,
                "total_gb": total_gb,
                "low_space": low,
            }
        else:
            drives[letter] = {"missing": True}
            all_ok = False
    return {"ok": all_ok, "drives": drives}


def check_network_and_app() -> dict[str, Any]:
    lan_ips: list[str] = []
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        primary_ip = sock.getsockname()[0]
        sock.close()
        if primary_ip and not primary_ip.startswith("127."):
            lan_ips.append(primary_ip)
    except OSError:
        pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and not ip.startswith("169.254.") and ip not in lan_ips:
                lan_ips.append(ip)
    except OSError:
        pass

    backend_up, backend_health = http_get_json("http://127.0.0.1:8080/api/health", timeout=2.0)
    return {
        "lan_ips": lan_ips,
        "iphone_urls": [f"http://{ip}:8080" for ip in lan_ips],
        "backend_running": backend_up,
        "backend_health": backend_health if backend_up else None,
        "frontend_dist_ready": FRONTEND_DIST.exists(),
    }


def render_report(report: dict[str, Any]) -> None:
    def badge(ok: bool, warn: bool = False) -> str:
        if ok:
            return "[OK]"
        return "[UYARI]" if warn else "[HATA]"

    print("=" * 62)
    print("  KALORİ TAKİP — SİSTEM & ORTAM SAĞLIK RAPORU")
    print("=" * 62)

    py = report["python"]
    print(f"{badge(py['ok'])} Python       : {py['version']} ({py['executable']})")
    if not py["using_project_venv"]:
        print(f"       İpucu       : Önerilen yorumlayıcı -> {VENV_PYTHON}")
    print(f"       Web Arama   : {py['web_search_package'] or 'YOK'}")
    if py["missing"]:
        print(f"       Eksik       : {', '.join(py['missing'])}")

    sq = report["sqlite"]
    print(f"{badge(sq['ok'])} SQLite       : v{sq['sqlite_version']} | FTS5={'OK' if sq['fts5'] else 'HATA'} | WAL={'OK' if sq['wal_writable'] else 'HATA'}")
    print(f"       Veritabanı  : {'Var (' + str(sq['db_size_kb']) + ' KB)' if sq['db_exists'] else 'Henüz oluşturulmadı (ilk açılışta oluşur)'}")

    gpu = report["gpu"]
    if gpu["ok"]:
        g = gpu["gpus"][0]
        print(f"{badge(True)} NVIDIA GPU   : {g['name']} ({g['vram_free_mb']}/{g['vram_total_mb']} MB boş, sürücü {g['driver_version']})")
    else:
        print(f"{badge(False, warn=True)} NVIDIA GPU   : {gpu.get('error', 'Bulunamadı')}")

    ol = report["ollama"]
    print(f"{badge(ol['ok'])} Ollama AI    : API={'Açık' if ol['api_reachable'] else 'Kapalı'} | Model({EXPECTED_MODEL})={'Hazır' if ol['has_expected_model'] else 'Yok'}")
    print(f"       Model Dizini: {ol['env_user_OLLAMA_MODELS'] or ol['env_process_OLLAMA_MODELS'] or 'Ayarlanmamış'} (Beklenen: {ol['models_dir']})")
    if ol["installed_models"]:
        print(f"       Kurulu      : {', '.join(ol['installed_models'])}")
    if ol["running_models"]:
        for rm in ol["running_models"]:
            print(f"       Aktif VRAM  : {rm['name']} -> {rm['vram_mb']} MB / {rm['size_mb']} MB (%{rm['gpu_percent']} GPU)")

    dk = report["disks"]
    parts = []
    for drv, info in dk["drives"].items():
        if info.get("missing"):
            parts.append(f"{drv} YOK")
        else:
            parts.append(f"{drv} {info['free_gb']} GB boş / {info['total_gb']} GB")
    print(f"{badge(dk['ok'])} Disk Alanı   : " + " | ".join(parts))

    net = report["network"]
    urls = ", ".join(net["iphone_urls"]) if net["iphone_urls"] else "LAN IP bulunamadı"
    print(f"[BİLGİ] iPhone LAN : {urls}")
    print(f"[BİLGİ] Backend    : {'Çalışıyor (8080)' if net['backend_running'] else 'Kapalı'} | Frontend dist: {'Hazır' if net['frontend_dist_ready'] else 'Henüz build edilmedi'}")
    print("=" * 62)
    print(f"Genel Durum: {'HAZIR' if report['all_ok'] else 'EKSİK / UYARI VAR'}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Kalori Takip ortam sağlık kontrolü")
    parser.add_argument("--json", action="store_true", help="Çıktıyı JSON olarak yazdır")
    args = parser.parse_args()

    report: dict[str, Any] = {
        "python": check_python(),
        "sqlite": check_sqlite(),
        "gpu": check_gpu(),
        "ollama": check_ollama(),
        "disks": check_disks(),
        "network": check_network_and_app(),
    }
    report["all_ok"] = all(
        [
            report["python"]["ok"],
            report["sqlite"]["ok"],
            report["ollama"]["ok"],
            report["disks"]["ok"],
        ]
    )

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        render_report(report)

    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
