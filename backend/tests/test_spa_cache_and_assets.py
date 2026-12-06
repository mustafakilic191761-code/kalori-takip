"""Tests for SPA index.html no-cache headers and 404 handling for missing static assets."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import FRONTEND_DIST_DIR
from app.main import _mount_spa


def _assert_no_cache_headers(response) -> None:
    cache_control = response.headers.get("cache-control", "").lower()
    assert "no-cache" in cache_control
    assert "no-store" in cache_control
    assert "must-revalidate" in cache_control
    assert response.headers.get("pragma", "").lower() == "no-cache"
    assert response.headers.get("expires") == "0"


@pytest.mark.parametrize("path", ["/", "/index.html", "/nutrition", "/coach", "/settings"])
def test_spa_index_html_has_no_cache_headers(raw_client: TestClient, path: str) -> None:
    res = raw_client.get(path)
    assert res.status_code == 200
    if (FRONTEND_DIST_DIR / "index.html").is_file():
        assert "text/html" in res.headers.get("content-type", "").lower()
        _assert_no_cache_headers(res)


@pytest.mark.parametrize(
    "path",
    [
        "/assets/missing-chunk.js",
        "/missing-script.js",
        "/missing-module.mjs",
        "/missing-style.css",
        "/missing.png",
        "/missing.svg",
        "/missing.json",
        "/missing.ico",
        "/missing.map",
        "/missing.woff",
        "/missing.woff2",
    ],
)
def test_missing_static_assets_return_404(raw_client: TestClient, path: str) -> None:
    res = raw_client.get(path)
    assert res.status_code == 404
    assert "text/html" not in res.headers.get("content-type", "").lower()


def test_existing_static_files_still_served(raw_client: TestClient) -> None:
    manifest = FRONTEND_DIST_DIR / "manifest.json"
    if manifest.is_file():
        res = raw_client.get("/manifest.json")
        assert res.status_code == 200

    icon = FRONTEND_DIST_DIR / "icon.svg"
    if icon.is_file():
        res = raw_client.get("/icon.svg")
        assert res.status_code == 200

    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        asset_files = [p for p in assets_dir.iterdir() if p.is_file()]
        if asset_files:
            res = raw_client.get(f"/assets/{asset_files[0].name}")
            assert res.status_code == 200


def test_mount_spa_isolated_dist_cache_and_404(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<!doctype html><html><body>SPA</body></html>", encoding="utf-8")
    (dist_dir / "manifest.json").write_text('{"name":"Kalori"}', encoding="utf-8")
    (dist_dir / "icon.svg").write_text("<svg></svg>", encoding="utf-8")
    (assets_dir / "app-123.js").write_text("console.log('ok');", encoding="utf-8")

    test_app = FastAPI()
    _mount_spa(test_app, dist_dir)

    with TestClient(test_app) as tc:
        for spa_path in ("/", "/index.html", "/nutrition", "/coach", "/settings"):
            r = tc.get(spa_path)
            assert r.status_code == 200
            assert "SPA" in r.text
            _assert_no_cache_headers(r)

        assert tc.get("/manifest.json").status_code == 200
        assert tc.get("/icon.svg").status_code == 200
        assert tc.get("/assets/app-123.js").status_code == 200

        for missing in (
            "/assets/missing-chunk.js",
            "/missing-script.js",
            "/missing-style.css",
            "/missing.png",
            "/missing.svg",
            "/missing.json",
        ):
            r_miss = tc.get(missing)
            assert r_miss.status_code == 404
            assert "SPA" not in r_miss.text


def test_mount_spa_assets_catchall_without_assets_dir_returns_404(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<!doctype html><html><body>SPA</body></html>", encoding="utf-8")

    test_app = FastAPI()
    _mount_spa(test_app, dist_dir)

    with TestClient(test_app) as tc:
        r_assets_root = tc.get("/assets")
        assert r_assets_root.status_code == 404
        assert r_assets_root.json()["detail"] == "Static asset not found."

        r_assets_child = tc.get("/assets/missing-chunk.js")
        assert r_assets_child.status_code == 404
        assert r_assets_child.json()["detail"] == "Static asset not found."
