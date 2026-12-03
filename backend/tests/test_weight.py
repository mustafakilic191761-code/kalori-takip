"""Tests for weight logs, 7-day rolling average, water retention detection, and 10-14d plateau detector."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def test_weight_rolling_avg_water_flag_and_plateau(client: TestClient) -> None:
    start = date(2026, 4, 1)
    # Log 14 days of flat weight (~80.0 kg) to trigger plateau detection
    flat_weights = [
        80.1, 80.0, 79.9, 80.1, 80.0, 80.0, 79.9,
        80.0, 80.1, 79.9, 80.0, 80.0, 79.9, 80.8,  # Day 14 spikes +0.9kg!
    ]
    for i, w in enumerate(flat_weights):
        d = (start + timedelta(days=i)).isoformat()
        res = client.post("/api/weight", json={"date": d, "weight_kg": w, "notes": f"Gün {i+1}"})
        assert res.status_code == 201

    # Mark day 13 as high salt + short sleep to verify water retention trigger
    day13 = (start + timedelta(days=12)).isoformat()
    client.put(
        "/api/nutrition/metrics",
        json={"date": day13, "salt_level": "high", "sleep_hours": 5.2},
    )

    summary = client.get("/api/weight", params={"days": 60}).json()
    assert len(summary["logs"]) == 14
    assert summary["latest_weight"] == 80.8
    assert summary["rolling_7d_avg"] is not None
    # Day 14 spike (+0.9kg with high salt & short sleep) MUST flag water_flag=True
    assert summary["logs"][-1]["water_flag"] is True
    assert "su" in summary["water_retention_analysis"].lower()
    # Flat 14-day trend MUST detect plateau and give actionable suggestions
    assert summary["plateau_detected"] is True
    assert summary["plateau_days"] >= 10
    assert len(summary["plateau_suggestions"]) >= 3

    # Delete a weight log
    first_id = summary["logs"][0]["id"]
    del_res = client.delete(f"/api/weight/{first_id}")
    assert del_res.status_code == 200
