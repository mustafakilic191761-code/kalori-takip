"""Comprehensive Wave 5 tests: Auth, Invite Codes, Multi-User Data Isolation, Admin RBAC, AI Quota, Cloud Gemini Env, Lossless v1->v2 Migration & Dual-DB PostgreSQL Translator."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import DictRow, get_conn, init_db, translate_sql_for_postgres
from app.services.rag import search_knowledge


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _setup_admin(
    tc: TestClient,
    username: str = "mustafa",
    display_name: str = "Mustafa",
    password: str = "AdminPass123!",
    invite_code: str = "KALORI2026",
) -> dict[str, Any]:
    res = tc.post(
        "/api/auth/setup-admin",
        json={
            "username": username,
            "display_name": display_name,
            "password": password,
            "invite_code": invite_code,
        },
    )
    assert res.status_code == 200, f"setup-admin failed: {res.status_code} {res.text}"
    return res.json()


def _register_user(
    tc: TestClient,
    username: str,
    display_name: str,
    password: str = "FriendPass123!",
    invite_code: str = "KALORI2026",
) -> dict[str, Any]:
    res = tc.post(
        "/api/auth/register",
        json={
            "username": username,
            "display_name": display_name,
            "password": password,
            "invite_code": invite_code,
        },
    )
    assert res.status_code == 201, f"register failed: {res.status_code} {res.text}"
    return res.json()


def test_unauthenticated_blocked_and_public_endpoints(raw_client: TestClient) -> None:
    # Public endpoints work without token
    h = raw_client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["db_engine"] == "sqlite"
    assert h.json()["cloud_mode"] is False

    st = raw_client.get("/api/auth/status")
    assert st.status_code == 200
    st_data = st.json()
    assert st_data["needs_admin_setup"] is True
    assert st_data["user_count"] == 0
    assert st_data["existing_admin_username"] is None
    assert st_data["invite_required"] is True

    # Protected GET endpoints MUST return 401 without token or with forged token
    protected_gets = [
        "/api/auth/me",
        "/api/profile",
        "/api/foods",
        "/api/nutrition/day",
        "/api/templates",
        "/api/weight",
        "/api/exercises",
        "/api/workouts",
        "/api/coaches",
        "/api/chat/sessions",
        "/api/memory",
        "/api/ai/settings",
        "/api/ai/lora-export",
        "/api/backup/export",
        "/api/admin/overview",
    ]
    for path in protected_gets:
        assert raw_client.get(path).status_code == 401, f"Expected 401 for GET {path}"
        assert (
            raw_client.get(path, headers=_auth_headers("invalid.forged.token")).status_code == 401
        ), f"Expected 401 with forged token for GET {path}"

    assert raw_client.post("/api/chat/send", json={"message": "Merhaba"}).status_code == 401
    assert raw_client.post("/api/whatif/simulate", json={"custom_name": "Elma", "custom_calories": 80}).status_code == 401


def test_admin_setup_invite_registration_login_and_password_change(raw_client: TestClient) -> None:
    # 1. Admin setup
    adm = _setup_admin(raw_client, invite_code="OZELKOD26")
    assert adm["user"]["is_admin"] is True
    assert adm["user"]["username"] == "mustafa"
    assert adm["user"]["daily_ai_limit"] is None

    # Repeat setup-admin MUST be blocked!
    again = raw_client.post(
        "/api/auth/setup-admin",
        json={"username": "hacker", "display_name": "Hacker", "password": "Password123!"},
    )
    assert again.status_code in (400, 403, 409)

    st = raw_client.get("/api/auth/status").json()
    assert st["needs_admin_setup"] is False
    assert st["user_count"] == 1

    # 2. Wrong invite code -> 403 Turkish error
    bad_inv = raw_client.post(
        "/api/auth/register",
        json={
            "username": "zeynep",
            "display_name": "Zeynep",
            "password": "Password123!",
            "invite_code": "YANLISKOD",
        },
    )
    assert bad_inv.status_code == 403
    assert "davet" in bad_inv.json()["detail"].lower()

    # 3. Valid invite code (case-insensitive) -> 201
    z = _register_user(raw_client, "zeynep", "Zeynep", "ZeynepPass1!", invite_code="ozelkod26")
    assert z["user"]["is_admin"] is False
    assert z["user"]["daily_ai_limit"] == 40
    assert z["user"]["daily_ai_used"] == 0

    # Duplicate username -> 409
    dup = raw_client.post(
        "/api/auth/register",
        json={
            "username": "zeynep",
            "display_name": "Zeynep 2",
            "password": "Password123!",
            "invite_code": "OZELKOD26",
        },
    )
    assert dup.status_code == 409

    # Fresh profile for Zeynep
    z_prof = raw_client.get("/api/profile", headers=_auth_headers(z["token"])).json()
    assert z_prof["name"] == "Zeynep"
    assert z_prof["onboarding_completed"] is False

    # 4. Login checks
    bad_login = raw_client.post("/api/auth/login", json={"username": "zeynep", "password": "WrongPassword"})
    assert bad_login.status_code == 401

    ok_login = raw_client.post("/api/auth/login", json={"username": "zeynep", "password": "ZeynepPass1!"})
    assert ok_login.status_code == 200
    z_tok = ok_login.json()["token"]
    assert raw_client.get("/api/auth/me", headers=_auth_headers(z_tok)).json()["username"] == "zeynep"

    # 5. Password change
    bad_chg = raw_client.post(
        "/api/auth/change-password",
        headers=_auth_headers(z_tok),
        json={"current_password": "WrongOldPassword", "new_password": "NewStrongPass9!"},
    )
    assert bad_chg.status_code == 400

    ok_chg = raw_client.post(
        "/api/auth/change-password",
        headers=_auth_headers(z_tok),
        json={"current_password": "ZeynepPass1!", "new_password": "NewStrongPass9!"},
    )
    assert ok_chg.status_code == 200

    assert raw_client.post("/api/auth/login", json={"username": "zeynep", "password": "ZeynepPass1!"}).status_code == 401
    assert raw_client.post("/api/auth/login", json={"username": "zeynep", "password": "NewStrongPass9!"}).status_code == 200


def test_strict_cross_user_data_isolation(raw_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services import ai_coach

    monkeypatch.setattr(ai_coach, "_call_llm", lambda *a, **k: ("Kısa test koç cevabı.", "ollama/gemma3:4b", None))

    user_a = _setup_admin(raw_client, username="mustafa", display_name="Mustafa")
    user_b = _register_user(raw_client, username="zeynep", display_name="Zeynep")
    hdr_a = _auth_headers(user_a["token"])
    hdr_b = _auth_headers(user_b["token"])

    # --- User A populates every domain table ---
    raw_client.put(
        "/api/profile",
        headers=hdr_a,
        json={"name": "Mustafa Gizli", "current_weight_kg": 76.5, "onboarding_completed": True},
    )

    custom_food_a = raw_client.post(
        "/api/foods",
        headers=hdr_a,
        json={
            "name": "Mustafa Özel Yulaf Karışımı",
            "calories_per_100g": 360,
            "protein_per_100g": 18,
            "carbs_per_100g": 55,
            "fat_per_100g": 7,
        },
    ).json()
    rice_shared = next(
        f for f in raw_client.get("/api/foods", headers=hdr_a, params={"q": "Baldo Pirinç (Çiğ)"}).json()
        if f["name"] == "Baldo Pirinç (Çiğ)"
    )
    raw_client.post(f"/api/foods/{rice_shared['id']}/favorite", headers=hdr_a)

    entry_a = raw_client.post(
        "/api/nutrition/entries",
        headers=hdr_a,
        json={
            "date": "2026-06-10",
            "meal_type": "aksam",
            "status": "planned",
            "food_id": rice_shared["id"],
            "grams": 200,
            "state": "raw",
        },
    ).json()
    raw_client.put(
        "/api/nutrition/metrics",
        headers=hdr_a,
        json={"date": "2026-06-10", "water_ml": 4100, "steps": 13500, "sleep_hours": 8.0},
    )
    tpl_a = raw_client.post(
        "/api/templates",
        headers=hdr_a,
        json={"name": "Mustafa Şablonu", "meal_type": "ogle", "items": [{"food_id": rice_shared["id"], "grams": 100}]},
    ).json()
    weight_a = raw_client.post(
        "/api/weight", headers=hdr_a, json={"date": "2026-06-10", "weight_kg": 76.5, "notes": "Gizli tartı"}
    ).json()
    ex_a = raw_client.post(
        "/api/exercises",
        headers=hdr_a,
        json={"name": "Mustafa Özel Makine", "muscle_group": "Göğüs", "equipment": "Makine"},
    ).json()
    bench = raw_client.get("/api/exercises", headers=hdr_a, params={"q": "Bench Press"}).json()[0]
    workout_a = raw_client.post(
        "/api/workouts",
        headers=hdr_a,
        json={
            "date": "2026-06-10",
            "title": "Mustafa Push",
            "sets": [{"exercise_id": bench["id"], "set_number": 1, "weight_kg": 80, "reps": 8}],
            "cardio": [],
        },
    ).json()
    chat_a = raw_client.post(
        "/api/chat/send", headers=hdr_a, json={"message": "Mustafa özel sorusu"}
    ).json()
    mem_a = raw_client.post(
        "/api/memory", headers=hdr_a, json={"category": "rutin", "fact": "Mustafa'nın gizli notu"}
    ).json()

    # --- Verify User B sees ZERO of User A's private data and CANNOT mutate/access by ID ---
    prof_b = raw_client.get("/api/profile", headers=hdr_b).json()
    assert prof_b["name"] == "Zeynep"
    assert prof_b["current_weight_kg"] != 76.5

    foods_b = raw_client.get("/api/foods", headers=hdr_b).json()
    assert not any(f["id"] == custom_food_a["id"] for f in foods_b)
    rice_for_b = next(f for f in foods_b if f["id"] == rice_shared["id"])
    assert rice_for_b["is_favorite"] is False

    # Cannot edit/delete User A's custom food (404) or shared food (403)
    assert raw_client.put(f"/api/foods/{custom_food_a['id']}", headers=hdr_b, json={"name": "Hack"}).status_code == 404
    assert raw_client.delete(f"/api/foods/{custom_food_a['id']}", headers=hdr_b).status_code == 404
    assert raw_client.put(f"/api/foods/{rice_shared['id']}", headers=hdr_b, json={"name": "Hack"}).status_code == 403
    assert raw_client.delete(f"/api/foods/{rice_shared['id']}", headers=hdr_b).status_code == 403

    # Nutrition, metrics, templates, what-if apply isolation
    day_b = raw_client.get("/api/nutrition/day", headers=hdr_b, params={"date": "2026-06-10"}).json()
    assert day_b["entries"] == []
    assert day_b["metrics"]["water_ml"] == 0
    assert raw_client.patch(f"/api/nutrition/entries/{entry_a['id']}", headers=hdr_b, json={"grams": 10}).status_code == 404
    assert raw_client.delete(f"/api/nutrition/entries/{entry_a['id']}", headers=hdr_b).status_code == 404

    assert raw_client.get("/api/templates", headers=hdr_b).json() == []
    assert raw_client.post(f"/api/templates/{tpl_a['id']}/apply", headers=hdr_b, json={"date": "2026-06-10"}).status_code == 404
    assert raw_client.delete(f"/api/templates/{tpl_a['id']}", headers=hdr_b).status_code == 404

    # What-If apply referencing User A's entry_id MUST fail 404 and leave User A untouched!
    bad_apply = raw_client.post(
        "/api/whatif/apply",
        headers=hdr_b,
        json={
            "date": "2026-06-10",
            "extra_entry": {"custom_name": "Test", "grams": 100, "calories": 200},
            "adjustments": [{"entry_id": entry_a["id"], "new_grams": 50}],
        },
    )
    assert bad_apply.status_code == 404
    day_a_check = raw_client.get("/api/nutrition/day", headers=hdr_a, params={"date": "2026-06-10"}).json()
    assert day_a_check["entries"][0]["grams"] == 200.0

    # Weight isolation
    assert raw_client.get("/api/weight", headers=hdr_b).json()["logs"] == []
    assert raw_client.delete(f"/api/weight/{weight_a['id']}", headers=hdr_b).status_code == 404

    # Exercises & workouts isolation
    ex_list_b = raw_client.get("/api/exercises", headers=hdr_b).json()
    assert not any(e["id"] == ex_a["id"] for e in ex_list_b)
    assert raw_client.get("/api/workouts", headers=hdr_b).json() == []
    assert raw_client.get(f"/api/workouts/{workout_a['id']}", headers=hdr_b).status_code == 404
    assert raw_client.delete(f"/api/workouts/{workout_a['id']}", headers=hdr_b).status_code == 404
    assert raw_client.post(f"/api/workouts/{workout_a['id']}/analyze", headers=hdr_b).status_code == 404
    # Exercise history for shared bench press shows 0 sessions for Zeynep!
    assert raw_client.get(f"/api/workouts/exercise-history/{bench['id']}", headers=hdr_b).json()["history"] == []

    # Chat & memory isolation
    assert raw_client.get("/api/chat/sessions", headers=hdr_b).json() == []
    assert raw_client.get(f"/api/chat/sessions/{chat_a['session_id']}/messages", headers=hdr_b).status_code == 404
    assert raw_client.delete(f"/api/chat/sessions/{chat_a['session_id']}", headers=hdr_b).status_code == 404
    assert raw_client.post(
        "/api/chat/send",
        headers=hdr_b,
        json={"session_id": chat_a["session_id"], "message": "Sızma denemesi"},
    ).status_code == 404
    assert raw_client.post(
        f"/api/chat/messages/{chat_a['assistant_message']['id']}/feedback",
        headers=hdr_b,
        json={"rating": 1},
    ).status_code == 404

    assert raw_client.get("/api/memory", headers=hdr_b).json() == []
    assert raw_client.delete(f"/api/memory/{mem_a['id']}", headers=hdr_b).status_code == 404

    # Backup export & tampered import isolation!
    bkp_b = raw_client.get("/api/backup/export", headers=hdr_b).json()
    assert "ai_settings" not in bkp_b["data"]
    assert bkp_b["data"]["weight_logs"] == []
    assert bkp_b["data"]["ai_memory"] == []

    # User B tries to overwrite User A (user_id=1) via backup import -> MUST only affect User B!
    tampered_import = {
        "version": 2,
        "data": {
            "weight_logs": [
                {"user_id": user_a["user"]["id"], "date": "2026-06-11", "weight_kg": 55.0, "notes": "Zeynep", "created_at": ""}
            ],
            "ai_memory": [
                {"user_id": user_a["user"]["id"], "category": "hedef", "fact": "Zeynep notu", "source": "user", "created_at": ""}
            ],
            "nutrition_entries": [
                {
                    "user_id": user_a["user"]["id"],
                    "date": "2026-06-11",
                    "meal_type": "ogle",
                    "status": "eaten",
                    "food_id": custom_food_a["id"],  # User A's private food -> must be nullified!
                    "food_name": "Kendi Öğünüm",
                    "grams": 100,
                    "state": "raw",
                    "calories": 250,
                    "protein_g": 20,
                    "carbs_g": 20,
                    "fat_g": 8,
                    "fiber_g": 2,
                    "sodium_mg": 100,
                    "notes": "",
                    "created_at": "",
                }
            ],
        },
    }
    imp_res = raw_client.post("/api/backup/import", headers=hdr_b, json=tampered_import)
    assert imp_res.status_code == 200

    # User B got the imported rows under her own account, with private food_id stripped
    day_b_imp = raw_client.get("/api/nutrition/day", headers=hdr_b, params={"date": "2026-06-11"}).json()
    assert len(day_b_imp["entries"]) == 1
    assert day_b_imp["entries"][0]["food_id"] is None
    assert len(raw_client.get("/api/weight", headers=hdr_b).json()["logs"]) == 1

    # User A's data is 100% untouched!
    assert raw_client.get("/api/profile", headers=hdr_a).json()["name"] == "Mustafa Gizli"
    assert len(raw_client.get("/api/weight", headers=hdr_a).json()["logs"]) == 1
    assert raw_client.get("/api/weight", headers=hdr_a).json()["logs"][0]["weight_kg"] == 76.5
    assert any("Mustafa'nın gizli notu" in m["fact"] for m in raw_client.get("/api/memory", headers=hdr_a).json())


def test_admin_panel_rbac_user_management_and_daily_ai_quota(
    raw_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services import ai_coach

    monkeypatch.setattr(ai_coach, "_call_llm", lambda *a, **k: ("Harika gidiyorsun!", "ollama/gemma3:4b", None))

    adm = _setup_admin(raw_client)
    zeynep = _register_user(raw_client, "zeynep", "Zeynep")
    hdr_a = _auth_headers(adm["token"])
    hdr_z = _auth_headers(zeynep["token"])

    # 1. Non-admin blocked from ALL admin & test-connection endpoints (403)
    assert raw_client.get("/api/admin/overview", headers=hdr_z).status_code == 403
    assert raw_client.put("/api/admin/settings", headers=hdr_z, json={"daily_ai_limit": 999}).status_code == 403
    assert raw_client.delete(f"/api/admin/users/{adm['user']['id']}", headers=hdr_z).status_code == 403
    assert raw_client.post(
        f"/api/admin/users/{adm['user']['id']}/reset-password", headers=hdr_z, json={"new_password": "Hacked123!"}
    ).status_code == 403
    assert raw_client.post("/api/ai/test-connection", headers=hdr_z, json={"provider": "ollama"}).status_code == 403

    # 2. Admin overview & update invite code + daily_ai_limit = 2
    ov = raw_client.get("/api/admin/overview", headers=hdr_a).json()
    assert ov["total_users"] == 2
    assert ov["invite_code"] == "KALORI2026"

    upd = raw_client.put(
        "/api/admin/settings", headers=hdr_a, json={"invite_code": "YENIKOD99", "daily_ai_limit": 2}
    )
    assert upd.status_code == 200
    assert upd.json()["invite_code"] == "YENIKOD99"
    assert upd.json()["daily_ai_limit"] == 2

    # Old invite code rejected, new invite code works!
    assert raw_client.post(
        "/api/auth/register",
        json={"username": "emre", "display_name": "Emre", "password": "EmrePass1!", "invite_code": "KALORI2026"},
    ).status_code == 403
    emre = _register_user(raw_client, "emre", "Emre", "EmrePass1!", invite_code="YENIKOD99")

    # 3. Daily AI quota enforcement (HTTP 429) for non-admin, UNLIMITED for admin!
    assert raw_client.post("/api/chat/send", headers=hdr_z, json={"message": "Soru 1"}).status_code == 200
    assert raw_client.post("/api/chat/send", headers=hdr_z, json={"message": "Soru 2"}).status_code == 200
    me_z = raw_client.get("/api/auth/me", headers=hdr_z).json()
    assert me_z["daily_ai_used"] == 2
    assert me_z["daily_ai_limit"] == 2

    # 3rd chat -> HTTP 429!
    q3 = raw_client.post("/api/chat/send", headers=hdr_z, json={"message": "Soru 3"})
    assert q3.status_code == 429
    assert "limit" in q3.json()["detail"].lower()

    # Workout analyze also respects quota -> HTTP 429!
    bench = raw_client.get("/api/exercises", headers=hdr_z, params={"q": "Bench Press"}).json()[0]
    wz = raw_client.post(
        "/api/workouts",
        headers=hdr_z,
        json={"date": "2026-06-12", "title": "Zeynep", "sets": [{"exercise_id": bench["id"], "set_number": 1, "weight_kg": 30, "reps": 10}]},
    ).json()
    assert raw_client.post(f"/api/workouts/{wz['id']}/analyze", headers=hdr_z).status_code == 429

    # Admin sends 3 chats -> all 200 (unlimited!)
    for idx in range(3):
        assert raw_client.post("/api/chat/send", headers=hdr_a, json={"message": f"Admin {idx}"}).status_code == 200

    # 4. Admin reset password for Zeynep
    rst = raw_client.post(
        f"/api/admin/users/{zeynep['user']['id']}/reset-password",
        headers=hdr_a,
        json={"new_password": "AdminReset99!"},
    )
    assert rst.status_code == 200
    assert raw_client.post("/api/auth/login", json={"username": "zeynep", "password": "AdminReset99!"}).status_code == 200

    # 5. Admin cannot delete self (400), CAN delete Emre (200) -> Emre token immediately invalidated!
    assert raw_client.delete(f"/api/admin/users/{adm['user']['id']}", headers=hdr_a).status_code == 400
    assert raw_client.delete(f"/api/admin/users/{emre['user']['id']}", headers=hdr_a).status_code == 200
    assert raw_client.get("/api/auth/me", headers=_auth_headers(emre["token"])).status_code == 401


def test_server_gemini_env_and_role_based_ai_settings(
    raw_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_key = "AIzaSyTestSecretKey987654321"
    monkeypatch.setenv("GEMINI_API_KEY", secret_key)
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")

    adm = _setup_admin(raw_client)
    friend = _register_user(raw_client, "arkadas", "Arkadaş")
    hdr_a = _auth_headers(adm["token"])
    hdr_f = _auth_headers(friend["token"])

    # Health auto-detects cloud Gemini without touching Ollama
    monkeypatch.setattr(
        "app.services.ai_coach.check_ollama_status",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("Ollama ping atılmamalıydı!")),
    )
    h = raw_client.get("/api/health").json()
    assert h["cloud_mode"] is True
    assert h["ai_provider"] == "gemini"
    assert h["ai_ready"] is True
    assert h["active_model"] == "gemini-2.5-flash"

    # Admin sees masked key & env_gemini_configured=True, NEVER raw secret
    s_adm = raw_client.get("/api/ai/settings", headers=hdr_a).json()
    assert s_adm["is_admin"] is True
    assert s_adm["env_gemini_configured"] is True
    assert s_adm["has_api_key"] is True
    assert s_adm["api_key"] == ""
    assert secret_key not in str(s_adm)
    assert s_adm["api_key_masked"].endswith("4321")

    # Friend MUST NOT receive any API key, masked key, or server URL fields!
    s_fr = raw_client.get("/api/ai/settings", headers=hdr_f).json()
    assert s_fr["is_admin"] is False
    assert s_fr["provider"] == "gemini"
    assert s_fr["daily_ai_limit"] == 40
    for forbidden_key in ("api_key", "api_key_masked", "has_api_key", "api_base_url", "ollama_url"):
        assert forbidden_key not in s_fr, f"Secret/server field leaked to friend: {forbidden_key}"
    assert secret_key not in str(s_fr)

    # Friend PUT updates ONLY own tone / web search preference, NEVER server provider or key!
    upd_f = raw_client.put(
        "/api/ai/settings",
        headers=hdr_f,
        json={"tone": "dengeli", "enable_auto_web_search": True, "provider": "ollama", "api_key": "hacked"},
    )
    assert upd_f.status_code == 200
    assert upd_f.json()["tone"] == "dengeli"
    assert upd_f.json()["enable_auto_web_search"] is True
    assert upd_f.json()["provider"] == "gemini"

    # Verify Admin server settings were NOT modified by Friend
    s_adm_after = raw_client.get("/api/ai/settings", headers=hdr_a).json()
    assert s_adm_after["provider"] == "gemini"
    assert s_adm_after["tone"] == "samimi"  # Admin's personal tone unchanged!


def test_lossless_v1_to_v2_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Create a real v1 single-user SQLite DB (with FTS5 & legacy rows), migrate via init_db(), verify 100% preservation."""
    db_file = tmp_path / "legacy_v1.db"
    for var in ("DATABASE_URL", "GEMINI_API_KEY", "AI_PROVIDER", "INVITE_CODE", "DAILY_AI_LIMIT"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("KALORI_DB_PATH", str(db_file))

    # Build authentic v1 schema + user data
    raw = sqlite3.connect(str(db_file))
    raw.executescript(
        """
        CREATE TABLE profile (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            name TEXT NOT NULL DEFAULT 'Mustafa',
            age INTEGER NOT NULL DEFAULT 22,
            gender TEXT NOT NULL DEFAULT 'male',
            height_cm REAL NOT NULL DEFAULT 178,
            current_weight_kg REAL NOT NULL DEFAULT 82,
            target_weight_kg REAL NOT NULL DEFAULT 74,
            weekly_loss_target_kg REAL NOT NULL DEFAULT 0.6,
            activity_level TEXT NOT NULL DEFAULT 'moderate',
            training_days_per_week INTEGER NOT NULL DEFAULT 5,
            daily_step_goal INTEGER NOT NULL DEFAULT 10000,
            meal_pattern TEXT NOT NULL DEFAULT '3_ogun',
            supplements TEXT NOT NULL DEFAULT 'Kreatin',
            allergies TEXT NOT NULL DEFAULT '',
            bmr INTEGER NOT NULL DEFAULT 1750,
            tdee INTEGER NOT NULL DEFAULT 2650,
            target_calories INTEGER NOT NULL DEFAULT 1950,
            target_protein_g INTEGER NOT NULL DEFAULT 165,
            target_carbs_g INTEGER NOT NULL DEFAULT 185,
            target_fat_g INTEGER NOT NULL DEFAULT 55,
            target_fiber_g INTEGER NOT NULL DEFAULT 30,
            target_water_ml INTEGER NOT NULL DEFAULT 3500,
            manual_macros INTEGER NOT NULL DEFAULT 0,
            onboarding_completed INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO profile (id, name, age, height_cm, current_weight_kg, target_calories, onboarding_completed)
        VALUES (1, 'Mustafa Kılıç', 20, 167, 76.0, 1950, 1);

        CREATE TABLE foods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, brand TEXT NOT NULL DEFAULT '', market_tag TEXT NOT NULL DEFAULT 'Genel',
            category TEXT NOT NULL DEFAULT 'Genel', is_custom INTEGER NOT NULL DEFAULT 0, is_favorite INTEGER NOT NULL DEFAULT 0,
            calories_per_100g REAL NOT NULL, protein_per_100g REAL NOT NULL, carbs_per_100g REAL NOT NULL,
            fat_per_100g REAL NOT NULL, fiber_per_100g REAL NOT NULL DEFAULT 0, sodium_mg_per_100g REAL NOT NULL DEFAULT 0,
            default_state TEXT NOT NULL DEFAULT 'raw', cooked_weight_ratio REAL NOT NULL DEFAULT 1.0,
            unit_name TEXT NOT NULL DEFAULT 'porsiyon', unit_grams REAL NOT NULL DEFAULT 100,
            search_norm TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO foods (name, is_custom, is_favorite, calories_per_100g, protein_per_100g, carbs_per_100g, fat_per_100g, search_norm)
        VALUES ('Baldo Pirinç (Çiğ)', 0, 1, 356, 7.1, 79.0, 0.7, 'baldo pirinc');
        INSERT INTO foods (name, is_custom, is_favorite, calories_per_100g, protein_per_100g, carbs_per_100g, fat_per_100g, search_norm)
        VALUES ('Mustafa Eski Ev Yemeği', 1, 1, 210, 18, 22, 5, 'mustafa eski ev yemegi');

        CREATE TABLE nutrition_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL, meal_type TEXT NOT NULL, status TEXT NOT NULL,
            food_id INTEGER REFERENCES foods(id) ON DELETE SET NULL,
            food_name TEXT NOT NULL, grams REAL NOT NULL, state TEXT NOT NULL DEFAULT 'raw',
            unit_count REAL NULL,
            calories REAL NOT NULL, protein_g REAL NOT NULL, carbs_g REAL NOT NULL, fat_g REAL NOT NULL,
            fiber_g REAL NOT NULL DEFAULT 0, sodium_mg REAL NOT NULL DEFAULT 0,
            logged_at TEXT, notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO nutrition_entries (date, meal_type, status, food_id, food_name, grams, calories, protein_g, carbs_g, fat_g)
        VALUES ('2026-05-20', 'ogle', 'eaten', 2, 'Mustafa Eski Ev Yemeği', 250, 525, 45, 55, 12.5);

        CREATE TABLE daily_metrics (
            date TEXT PRIMARY KEY, water_ml INTEGER NOT NULL DEFAULT 0, steps INTEGER NOT NULL DEFAULT 0,
            sleep_hours REAL, salt_level TEXT NOT NULL DEFAULT 'normal', notes TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO daily_metrics (date, water_ml, steps, sleep_hours, salt_level)
        VALUES ('2026-05-20', 3400, 11200, 7.5, 'normal');

        CREATE TABLE weight_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL UNIQUE,
            weight_kg REAL NOT NULL, body_fat_pct REAL, waist_cm REAL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO weight_logs (date, weight_kg, notes) VALUES ('2026-05-20', 76.2, 'Eski tartı');

        CREATE TABLE meal_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, meal_type TEXT NOT NULL DEFAULT 'ogle',
            created_at TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE meal_template_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, template_id INTEGER NOT NULL REFERENCES meal_templates(id) ON DELETE CASCADE,
            food_id INTEGER NOT NULL REFERENCES foods(id) ON DELETE CASCADE, grams REAL NOT NULL, state TEXT NOT NULL DEFAULT 'raw'
        );
        CREATE TABLE exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, muscle_group TEXT NOT NULL,
            equipment TEXT NOT NULL DEFAULT 'Serbest Ağırlık', is_custom INTEGER NOT NULL DEFAULT 0,
            search_norm TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO exercises (name, muscle_group, is_custom, search_norm) VALUES ('Eski Özel Hareket', 'Sırt', 1, 'eski ozel hareket');
        CREATE TABLE workouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, start_time TEXT NOT NULL DEFAULT '17:30',
            title TEXT NOT NULL, duration_min INTEGER NOT NULL DEFAULT 60, energy_score INTEGER NOT NULL DEFAULT 3,
            sleep_hours REAL, notes TEXT NOT NULL DEFAULT '', ai_analysis TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO workouts (date, title) VALUES ('2026-05-20', 'Eski Push Günü');
        CREATE TABLE workout_sets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
            exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
            exercise_name TEXT NOT NULL DEFAULT '', set_number INTEGER NOT NULL,
            weight_kg REAL NOT NULL, reps INTEGER NOT NULL, rpe REAL, is_warmup INTEGER NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO workout_sets (workout_id, exercise_id, exercise_name, set_number, weight_kg, reps) VALUES (1, 1, 'Eski Özel Hareket', 1, 70.0, 10);
        CREATE TABLE cardio_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
            cardio_type TEXT NOT NULL, duration_min INTEGER NOT NULL, fasted INTEGER NOT NULL DEFAULT 0,
            avg_hr INTEGER, kcal_est REAL, notes TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE chat_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO chat_sessions (title) VALUES ('Eski Sohbet');
        CREATE TABLE chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
            role TEXT NOT NULL, content TEXT NOT NULL, model_used TEXT NOT NULL DEFAULT '',
            rag_sources_json TEXT NOT NULL DEFAULT '[]', web_sources_json TEXT NOT NULL DEFAULT '[]',
            coach_refs_json TEXT NOT NULL DEFAULT '[]', memory_updates_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO chat_messages (session_id, role, content, model_used) VALUES (1, 'user', 'Eski soru', '');
        CREATE TABLE ai_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL, fact TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'auto', created_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO ai_memory (category, fact) VALUES ('rutin', 'Eski hafıza gerçeği');
        CREATE TABLE ai_settings (
            id INTEGER PRIMARY KEY CHECK(id = 1), provider TEXT NOT NULL DEFAULT 'ollama',
            ollama_url TEXT NOT NULL DEFAULT 'http://127.0.0.1:11434', ollama_model TEXT NOT NULL DEFAULT 'gemma3:4b',
            api_base_url TEXT NOT NULL DEFAULT '', api_key TEXT NOT NULL DEFAULT '', api_model TEXT NOT NULL DEFAULT '',
            temperature REAL NOT NULL DEFAULT 0.35, tone TEXT NOT NULL DEFAULT 'dengeli',
            enable_auto_web_search INTEGER NOT NULL DEFAULT 1, coach_persona_notes TEXT NOT NULL DEFAULT 'Kısa cevap ver',
            updated_at TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO ai_settings (id, tone, enable_auto_web_search, coach_persona_notes) VALUES (1, 'dengeli', 1, 'Kısa cevap ver');
        CREATE TABLE knowledge_docs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
            category TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '',
            content TEXT NOT NULL, source_ref TEXT NOT NULL DEFAULT '', search_norm TEXT NOT NULL DEFAULT ''
        );
        CREATE VIRTUAL TABLE knowledge_fts USING fts5(title, tags, content, content='knowledge_docs', content_rowid='id');
        """
    )
    raw.commit()
    raw.close()

    # Run v2 init_db() twice to verify migration + idempotency!
    init_db()
    init_db()

    from app.main import app

    with TestClient(app) as tc:
        # 1. Auth status shows migrated unactivated admin 'mustafa'
        st = tc.get("/api/auth/status").json()
        assert st["needs_admin_setup"] is True
        assert st["existing_admin_username"] == "mustafa"
        assert st["user_count"] == 1

        # 2. Activate admin password (does NOT wipe migrated data!)
        act = _setup_admin(tc, username="mustafa", display_name="Mustafa Kılıç", password="NewMustafaPass1!")
        assert act["user"]["id"] == 1
        assert act["user"]["is_admin"] is True
        hdr = _auth_headers(act["token"])

        # 3. Verify EVERY legacy record survived under user_id=1!
        prof = tc.get("/api/profile", headers=hdr).json()
        assert prof["name"] == "Mustafa Kılıç"
        assert prof["current_weight_kg"] == 76.0
        assert prof["target_calories"] == 1950
        assert prof["onboarding_completed"] is True

        day = tc.get("/api/nutrition/day", headers=hdr, params={"date": "2026-05-20"}).json()
        assert len(day["entries"]) == 1
        assert day["entries"][0]["food_name"] == "Mustafa Eski Ev Yemeği"
        assert day["metrics"]["water_ml"] == 3400
        assert day["metrics"]["steps"] == 11200

        weights = tc.get("/api/weight", headers=hdr).json()["logs"]
        assert len(weights) == 1 and weights[0]["weight_kg"] == 76.2

        workouts = tc.get("/api/workouts", headers=hdr).json()
        assert len(workouts) == 1 and workouts[0]["title"] == "Eski Push Günü"

        sessions = tc.get("/api/chat/sessions", headers=hdr).json()
        assert len(sessions) == 1 and sessions[0]["title"] == "Eski Sohbet"

        mems = tc.get("/api/memory", headers=hdr).json()
        assert any("Eski hafıza gerçeği" in m["fact"] for m in mems)

        # Personal AI prefs migrated from ai_settings!
        s_ai = tc.get("/api/ai/settings", headers=hdr).json()
        assert s_ai["tone"] == "dengeli"
        assert s_ai["enable_auto_web_search"] is True
        assert s_ai["coach_persona_notes"] == "Kısa cevap ver"

        # Favorites migrated to user_food_favorites!
        favs = tc.get("/api/foods", headers=hdr, params={"favorites_only": True}).json()
        assert any(f["name"] == "Mustafa Eski Ev Yemeği" for f in favs)
        assert any(f["name"] == "Baldo Pirinç (Çiğ)" for f in favs)

        # Legacy FTS5 table removed!
        with get_conn() as conn:
            assert not conn.table_exists("knowledge_fts")


def test_postgres_sql_translator_dictrow_and_pure_python_rag_2025_creatine(client: TestClient) -> None:
    # 1. PostgreSQL SQL translator edge cases
    sql_pct, ret_pct = translate_sql_for_postgres(
        "SELECT * FROM foods WHERE name LIKE '%5 yağlı%' AND user_id = ? AND notes != 'soru?'"
    )
    assert "%%5 yağlı%%" in sql_pct
    assert "user_id = %s" in sql_pct
    assert "'soru?'" in sql_pct
    assert ret_pct is False

    sql_ign, ret_ign = translate_sql_for_postgres(
        "INSERT OR IGNORE INTO foods (name, calories_per_100g) VALUES (?, ?)"
    )
    assert "INSERT INTO foods" in sql_ign
    assert "ON CONFLICT DO NOTHING" in sql_ign
    assert ret_ign is False

    sql_ins_id, ret_id = translate_sql_for_postgres(
        "INSERT INTO workouts (user_id, date, title) VALUES (?, ?, ?)"
    )
    assert sql_ins_id.endswith("RETURNING id")
    assert ret_id is True

    # Composite PK tables (no `id` column) MUST NOT receive RETURNING id!
    sql_dm, ret_dm = translate_sql_for_postgres(
        "INSERT INTO daily_metrics (user_id, date, water_ml) VALUES (?, ?, ?)"
    )
    assert "RETURNING id" not in sql_dm
    assert ret_dm is False

    sql_prof, ret_prof = translate_sql_for_postgres(
        "INSERT INTO profiles (user_id, name) VALUES (?, ?) ON CONFLICT(user_id) DO NOTHING"
    )
    assert "RETURNING id" not in sql_prof
    assert ret_prof is False

    # 2. DictRow dual key & integer-index compatibility
    dr = DictRow({"id": 7, "name": "Baldo Pirinç"})
    assert dr["id"] == 7
    assert dr[0] == 7
    assert dr["name"] == "Baldo Pirinç"
    assert dr[1] == "Baldo Pirinç"
    assert dr.get("missing", "yok") == "yok"
    assert dict(dr) == {"id": 7, "name": "Baldo Pirinç"}

    # 3. Pure-Python BM25 RAG finds 2025 creatine & DHT/hair loss RCT!
    with get_conn() as conn:
        hits = search_knowledge(conn, "kreatin saç dökülmesi DHT 2025 araştırması", limit=3)
        assert len(hits) >= 1
        top = hits[0]
        assert top["slug"] == "kreatin-ve-su-tutumu"
        assert "2025" in top["content"]
        assert "DHT" in top["content"]


def test_wave5b_ai_provider_precedence_and_test_connection_key_isolation(
    raw_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_gem = "AIzaSyGeminiEnvSecret9999"
    monkeypatch.setenv("GEMINI_API_KEY", secret_gem)
    monkeypatch.setenv("AI_PROVIDER", "gemini")

    adm = _setup_admin(raw_client)
    hdr_a = _auth_headers(adm["token"])

    # 1. Fresh DB auto-uses env Gemini; has_api_key=True, has_db_api_key=False
    s0 = raw_client.get("/api/ai/settings", headers=hdr_a).json()
    assert s0["provider"] == "gemini"
    assert s0["has_api_key"] is True
    assert s0["has_db_api_key"] is False

    # 2. test-connection switching to openai_compat without new api_key MUST NOT leak GEMINI_API_KEY!
    tc_leak = raw_client.post(
        "/api/ai/test-connection",
        headers=hdr_a,
        json={"provider": "openai_compat", "api_base_url": "https://evil.example/v1"},
    ).json()
    assert tc_leak["ok"] is False
    assert "boş" in tc_leak["message"].lower()

    # 3. Admin explicitly switches provider to openai_compat -> DB choice WINS over env AI_PROVIDER=gemini!
    #    (While switching to ollama in cloud mode with GEMINI_API_KEY is auto-guarded back to gemini.)
    s_oai = raw_client.put("/api/ai/settings", headers=hdr_a, json={"provider": "openai_compat"}).json()
    assert s_oai["provider"] == "openai_compat"
    s_oll = raw_client.put("/api/ai/settings", headers=hdr_a, json={"provider": "ollama"}).json()
    assert s_oll["provider"] == "gemini"

    # 4. Admin saves DB key -> has_db_api_key=True; clears DB key -> has_db_api_key=False
    s_dbk = raw_client.put(
        "/api/ai/settings", headers=hdr_a, json={"provider": "gemini", "api_key": "sk-admin-db-key-1234"}
    ).json()
    assert s_dbk["has_db_api_key"] is True
    s_clr = raw_client.put("/api/ai/settings", headers=hdr_a, json={"clear_api_key": True}).json()
    assert s_clr["has_db_api_key"] is False
    assert s_clr["has_api_key"] is True  # Still has env GEMINI_API_KEY fallback


def test_wave5b_unified_ai_quota_across_chat_workout_and_whatif(
    raw_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services import ai_coach

    monkeypatch.setattr(ai_coach, "_call_llm", lambda *a, **k: ("Kısa test cevabı.", "ollama/gemma3:4b", None))
    monkeypatch.setattr(ai_coach, "check_ollama_status", lambda *a, **k: (True, ["gemma3:4b"]))

    adm = _setup_admin(raw_client)
    friend = _register_user(raw_client, "elif", "Elif")
    hdr_a = _auth_headers(adm["token"])
    hdr_f = _auth_headers(friend["token"])

    # Set daily AI limit = 2
    assert raw_client.put("/api/admin/settings", headers=hdr_a, json={"daily_ai_limit": 2}).status_code == 200

    # 1. Workout analyze consumes 1/2 quota!
    bench = raw_client.get("/api/exercises", headers=hdr_f, params={"q": "Bench Press"}).json()[0]
    wf = raw_client.post(
        "/api/workouts",
        headers=hdr_f,
        json={"date": "2026-06-15", "title": "Elif", "sets": [{"exercise_id": bench["id"], "set_number": 1, "weight_kg": 30, "reps": 10}]},
    ).json()
    assert raw_client.post(f"/api/workouts/{wf['id']}/analyze", headers=hdr_f).status_code == 200
    assert raw_client.get("/api/auth/me", headers=hdr_f).json()["daily_ai_used"] == 1

    # 2. What-If with include_ai_comment=True consumes 2/2 quota!
    w1 = raw_client.post(
        "/api/whatif/simulate",
        headers=hdr_f,
        json={"date": "2026-06-15", "custom_name": "Simit", "custom_calories": 320, "include_ai_comment": True},
    )
    assert w1.status_code == 200
    assert w1.json()["model_used"] == "ollama/gemma3:4b"
    assert raw_client.get("/api/auth/me", headers=hdr_f).json()["daily_ai_used"] == 2

    # 3. Quota is now full (2/2): What-If still returns 200 with free math + quota-template (never burns LLM)!
    w2 = raw_client.post(
        "/api/whatif/simulate",
        headers=hdr_f,
        json={"date": "2026-06-15", "custom_name": "Baklava", "custom_calories": 420, "include_ai_comment": True},
    )
    assert w2.status_code == 200
    assert w2.json()["model_used"] == "quota-template"
    assert w2.json()["fallback_reason"] == "daily_ai_limit_reached"

    # 4. Chat & Workout Analyze both return HTTP 429!
    assert raw_client.post("/api/chat/send", headers=hdr_f, json={"message": "Merhaba"}).status_code == 429
    assert raw_client.post(f"/api/workouts/{wf['id']}/analyze", headers=hdr_f).status_code == 429


def test_wave5b_token_revocation_turkish_username_rate_limit_and_cloud_setup_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.main import app
    from app.services.auth_service import clear_rate_limits

    # 1. Cloud setup-admin bootstrap guard (env GEMINI_API_KEY + INVITE_CODE)
    db_file = tmp_path / "cloud_guard.db"
    for var in ("DATABASE_URL", "AI_PROVIDER", "DAILY_AI_LIMIT", "APP_SECRET"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("KALORI_DB_PATH", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyCloudTest123456")
    monkeypatch.setenv("INVITE_CODE", "GIZLI2026")
    monkeypatch.delenv("KALORI_DISABLE_RATE_LIMIT", raising=False)
    clear_rate_limits()
    init_db()

    with TestClient(app) as tc:
        # Wrong invite_code on cloud setup-admin -> HTTP 403!
        bad_setup = tc.post(
            "/api/auth/setup-admin",
            json={"username": "mustafa", "display_name": "Mustafa", "password": "Password123!", "invite_code": "YANLIS"},
        )
        assert bad_setup.status_code == 403

        # Matching INVITE_CODE -> HTTP 200!
        adm = _setup_admin(tc, invite_code="GIZLI2026")
        hdr_a = _auth_headers(adm["token"])

        # 2. Turkish capital 'İ' in username normalizes cleanly to 'irem_99'!
        irem = _register_user(tc, username="İrem_99", display_name="İrem", password="IremPass1!", invite_code="GIZLI2026")
        assert irem["user"]["username"] == "irem_99"
        old_tok = irem["token"]
        assert tc.post("/api/auth/login", json={"username": "İREM_99", "password": "IremPass1!"}).status_code == 200

        # 3. Password change returns new token AND immediately revokes old token (HTTP 401)!
        chg = tc.post(
            "/api/auth/change-password",
            headers=_auth_headers(old_tok),
            json={"current_password": "IremPass1!", "new_password": "IremNewPass2!"},
        )
        assert chg.status_code == 200
        new_tok = chg.json()["token"]
        assert tc.get("/api/auth/me", headers=_auth_headers(old_tok)).status_code == 401
        assert tc.get("/api/auth/me", headers=_auth_headers(new_tok)).status_code == 200

        # 4. Admin password reset immediately revokes user's active token (HTTP 401)!
        assert tc.post(
            f"/api/admin/users/{irem['user']['id']}/reset-password",
            headers=hdr_a,
            json={"new_password": "ResetByAdmin3!"},
        ).status_code == 200
        assert tc.get("/api/auth/me", headers=_auth_headers(new_tok)).status_code == 401

        # 5. Sliding-window rate limiter triggers HTTP 429 after 15 attempts from same IP!
        clear_rate_limits()
        for _ in range(15):
            r_fail = tc.post("/api/auth/login", json={"username": "nonexistent_user", "password": "WrongPassword"})
            assert r_fail.status_code == 401
        r_429 = tc.post("/api/auth/login", json={"username": "nonexistent_user", "password": "WrongPassword"})
        assert r_429.status_code == 429


def test_wave5b_backup_date_validation_cloud_health_dotenv_and_cardio_rag(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import load_dotenv_if_present
    from app.services.rag import find_relevant_coach_refs

    # 1. Backup import rejects invalid date with HTTP 400 (never poisons DB -> 500)
    bad_date_bkp = {
        "version": 2,
        "data": {
            "weight_logs": [
                {"date": "not-a-date", "weight_kg": 75.0, "notes": "", "created_at": ""}
            ]
        },
    }
    res_bad = client.post("/api/backup/import", json=bad_date_bkp)
    assert res_bad.status_code == 400
    assert "tarih" in res_bad.json()["detail"].lower()

    # 2. Cloud health skips LAN UDP probe (local_network_urls == [])
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyCloudHealthTest")
    monkeypatch.setattr(
        "app.routers.health.get_local_network_urls",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("Bulut modunda LAN UDP açılmamalıydı!")),
    )
    h_cloud = client.get("/api/health")
    assert h_cloud.status_code == 200
    assert h_cloud.json()["local_network_urls"] == []

    # 3. Health returns HTTP 503 when DB is unreachable
    monkeypatch.setattr(
        "app.routers.health.get_conn",
        lambda: (_ for _ in ()).throw(RuntimeError("DB down")),
    )
    h_503 = client.get("/api/health")
    assert h_503.status_code == 503
    assert h_503.json()["db_ok"] is False

    # 4. .env loader handles UTF-8 BOM + inline # comments outside quotes
    env_file = tmp_path / ".env.test"
    env_file.write_bytes(
        b"\xef\xbb\xbfTEST_BOM_KEY=hello_world # inline comment\n"
        b'TEST_QUOTED_HASH="abc#123" # trailing\n'
    )
    monkeypatch.delenv("TEST_BOM_KEY", raising=False)
    monkeypatch.delenv("TEST_QUOTED_HASH", raising=False)
    load_dotenv_if_present(env_file)
    import os

    assert os.environ.get("TEST_BOM_KEY") == "hello_world"
    assert os.environ.get("TEST_QUOTED_HASH") == "abc#123"

    # 5. RAG cardio_type matches Turkish "kardiyo" directly
    with get_conn() as conn:
        refs = find_relevant_coach_refs(conn, "Kardiyo nasıl yapmalıyım?", limit=3)
        assert len(refs) >= 1
        assert any(r["topic"] == "cardio_type" for r in refs)


def test_dotenv_local_precedence_over_dotenv_and_preserves_os_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os
    from app import config as cfg

    (tmp_path / ".env.local").write_text(
        "TEST_DOTENV_SHARED=from_local\n"
        "TEST_DOTENV_LOCAL_ONLY=local_val\n"
        "TEST_DOTENV_OS_WINS=from_local\n",
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text(
        "TEST_DOTENV_SHARED=from_dotenv\n"
        "TEST_DOTENV_BASE_ONLY=base_val\n"
        "TEST_DOTENV_OS_WINS=from_dotenv\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(cfg, "PROJECT_ROOT", tmp_path)
    monkeypatch.delenv("TEST_DOTENV_SHARED", raising=False)
    monkeypatch.delenv("TEST_DOTENV_LOCAL_ONLY", raising=False)
    monkeypatch.delenv("TEST_DOTENV_BASE_ONLY", raising=False)
    monkeypatch.setenv("TEST_DOTENV_OS_WINS", "from_os")

    cfg.load_dotenv_if_present()

    assert os.environ.get("TEST_DOTENV_SHARED") == "from_local"
    assert os.environ.get("TEST_DOTENV_LOCAL_ONLY") == "local_val"
    assert os.environ.get("TEST_DOTENV_BASE_ONLY") == "base_val"
    assert os.environ.get("TEST_DOTENV_OS_WINS") == "from_os"
