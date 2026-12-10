"""Paket 5 tests: Live Lock Screen & Home Widget token API, rotation, live summary JSON, iOS Scriptable JS & isolation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

_TR_TZ = timezone(timedelta(hours=3))


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_widget_token_rotate_summary_and_ios_script(client: TestClient) -> None:
    tr_today = datetime.now(_TR_TZ).date().isoformat()

    # 1. Token auto-creation & idempotency
    r1 = client.get("/api/widget/token")
    assert r1.status_code == 200
    t1 = r1.json()
    assert len(t1["token"]) >= 20
    assert t1["summary_path"] == f"/api/widget/summary?wt={t1['token']}"
    assert t1["ios_script_path"] == f"/api/widget/ios-script?wt={t1['token']}"
    assert t1["rotated_at"]

    r2 = client.get("/api/widget/token")
    assert r2.status_code == 200
    assert r2.json()["token"] == t1["token"]

    # 2. Seed today's calories, protein, water & supplements
    client.put(
        "/api/profile",
        json={"manual_macros": True, "target_calories": 2100, "target_protein_g": 170, "target_carbs_g": 210, "target_fat_g": 60},
    )
    client.post(
        "/api/nutrition/entries",
        json={
            "date": tr_today,
            "meal_type": "ogle",
            "status": "eaten",
            "custom_name": "Tavuk Pilav",
            "grams": 400,
            "calories": 850,
            "protein_g": 70,
            "carbs_g": 95,
            "fat_g": 16,
        },
    )
    client.put(
        "/api/nutrition/metrics",
        json={"date": tr_today, "water_ml": 1750},
    )
    s1 = client.post(
        "/api/supplements/my",
        json={"name": "Hardline Kreatin", "dose": "5g", "timing_rule": "herhangi_ogun"},
    ).json()
    client.post(
        "/api/supplements/my",
        json={"name": "Ocean D3+K2", "dose": "1000 IU", "timing_rule": "yagli_ogunle"},
    )
    client.post(
        "/api/supplements/log",
        json={"user_supplement_id": s1["id"], "date": tr_today},
    )

    # 3. Public /api/widget/summary?wt=<token> returns live figures!
    sum_res = client.get(t1["summary_path"], headers={})
    assert sum_res.status_code == 200
    s = sum_res.json()
    assert s["date"] == tr_today
    assert s["calories_target"] == 2100
    assert s["calories_consumed"] == 850
    assert s["calories_left"] == 1250
    assert s["protein_target"] == 170
    assert s["protein_consumed"] == 70
    assert s["protein_left"] == 100
    assert s["water_liters"] == 1.75
    assert s["supplements_total"] == 2
    assert s["supplements_taken"] == 1
    assert s["supplements_pending"] == ["Ocean D3+K2"]
    assert "1250 kcal" in s["lockscreen_line"]
    assert "Ocean D3+K2" in s["lockscreen_line"]

    # 4. /api/widget/ios-script?wt=<token> returns valid Scriptable JS with embedded URL & accessoryRectangular!
    js_res = client.get(t1["ios_script_path"])
    assert js_res.status_code == 200
    assert "text/javascript" in js_res.headers.get("content-type", "")
    assert t1["token"] in js_res.text
    assert "accessoryRectangular" in js_res.text
    assert "/api/widget/summary?wt=" in js_res.text

    # 5. Rotate token -> old token immediately returns 401, new token returns 200!
    rot = client.post("/api/widget/token/rotate")
    assert rot.status_code == 200
    t_new = rot.json()["token"]
    assert t_new != t1["token"]
    assert client.get(f"/api/widget/summary?wt={t1['token']}").status_code == 401
    assert client.get(f"/api/widget/ios-script?wt={t1['token']}").status_code == 401
    assert client.get(f"/api/widget/summary?wt={t_new}").status_code == 200

    # Invalid / missing wt -> 401
    assert client.get("/api/widget/summary").status_code == 401
    assert client.get("/api/widget/summary?wt=invalid_widget_token_123456").status_code == 401


def test_widget_cross_user_isolation(raw_client: TestClient) -> None:
    adm = raw_client.post(
        "/api/auth/setup-admin",
        json={"username": "mustafa", "display_name": "Mustafa", "password": "AdminPass123!", "invite_code": "KALORI2026"},
    ).json()
    friend = raw_client.post(
        "/api/auth/register",
        json={"username": "elif", "display_name": "Elif", "password": "FriendPass123!", "invite_code": "KALORI2026"},
    ).json()
    hdr_a = _auth_headers(adm["token"])
    hdr_b = _auth_headers(friend["token"])

    tok_a = raw_client.get("/api/widget/token", headers=hdr_a).json()["token"]
    tok_b = raw_client.get("/api/widget/token", headers=hdr_b).json()["token"]
    assert tok_a != tok_b

    # Add secret supplement ONLY to User A
    raw_client.post(
        "/api/supplements/my",
        headers=hdr_a,
        json={"name": "Mustafa Özel Takviye", "dose": "5g", "timing_rule": "herhangi_ogun"},
    )

    sum_a = raw_client.get(f"/api/widget/summary?wt={tok_a}").json()
    sum_b = raw_client.get(f"/api/widget/summary?wt={tok_b}").json()
    assert sum_a["display_name"] == "Mustafa"
    assert "Mustafa Özel Takviye" in sum_a["supplements_pending"]
    assert sum_b["display_name"] == "Elif"
    assert sum_b["supplements_pending"] == []
