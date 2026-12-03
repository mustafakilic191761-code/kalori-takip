# Kalori Takip — Proje Rehberi ve Ortak API Sözleşmesi (GEMINI.md — v2 Multi-User & Cloud)

## 1. Proje Özeti
- **Uygulama Adı:** Kalori Takip
- **Kök Dizin:** `C:\Users\LENOVO\AndroidStudioProjects\kalori-takip` (`sanayi`'den tamamen bağımsız!)
- **Antigravity Workspace:** `C:\Users\LENOVO\AndroidStudioProjects\Kalori-Takip.code-workspace`
- **Kullanıcı & Ölçek:** Mustafa (Admin) + kız arkadaşı ve arkadaşları (10–20+ kişi), her biri %100 izole hesap/veri/AI hafızası ile PC, iPhone/Android PWA ve 7/24 bulut üzerinden erişebilir.
- **Veritabanı (Çift Motor):**
  - **Yerel PC:** SQLite (`data/kalori_takip.db`, WAL + FK).
  - **Bulut (7/24):** PostgreSQL (`DATABASE_URL` env — Neon / Supabase / Railway).
- **AI Motoru:**
  - **Bulut / Ortam Değişkeni:** `GEMINI_API_KEY` (+ `AI_PROVIDER=gemini`, `GEMINI_MODEL=gemini-2.5-flash`) — tek sunucu anahtarıyla tüm davetli arkadaşlar ücretsiz sohbet eder, ham anahtar asla açığa çıkmaz, arkadaşlara günlük mesaj kotası uygulanır.
  - **Yerel PC:** Ollama (`gemma3:4b`, RTX 4050 %100 GPU) veya Admin tarafından seçilen Gemini / OpenAI / Groq API.

## 2. Dizin Sahipliği
- `scripts/`, `docs/`, `baslat.bat`, `.gitignore`, `Dockerfile`, `.dockerignore`, `render.yaml`, `railway.json`, `fly.toml`, `.env.example`, `..\Kalori-Takip.code-workspace`, `backend/.venv` → **`technical`**
- `backend/app/**`, `backend/tests/**`, `backend/requirements.txt` → **`backend`**
- `frontend/**` → **`frontend`**

## 3. Ortak API Sözleşmesi (v2 — Çoklu Kullanıcı & Bulut, Base URL: `/api`)

### 3.1 Kimlik Doğrulama & Davet Kodu (Herkese Açık: `/api/auth/status`, `/login`, `/register`, `/setup-admin`, `/api/health`)
Diğer tüm `/api/*` uç noktaları `Authorization: Bearer <token>` ister (yetkisiz → `HTTP 401`).

- `GET /api/auth/status`
  `{ "multi_user": true, "user_count": 1, "needs_admin_setup": true, "existing_admin_username": "mustafa", "invite_required": true, "cloud_mode": false, "ai_provider": "ollama" }`
- `POST /api/auth/setup-admin`
  Body: `{ "username": "mustafa", "display_name": "Mustafa", "password": "...", "invite_code": "KALORI2026" }`
  Dönen: `{ "token": "...", "user": { "id": 1, "username": "mustafa", "display_name": "Mustafa", "is_admin": true, "daily_ai_used": 0, "daily_ai_limit": null } }`
- `POST /api/auth/register`
  Body: `{ "username": "...", "display_name": "...", "password": "...", "invite_code": "KALORI2026" }`
  Dönen: `{ "token": "...", "user": { "id", "username", "display_name", "is_admin": false, "daily_ai_used": 0, "daily_ai_limit": 40 } }`
- `POST /api/auth/login`
  Body: `{ "username": "...", "password": "..." }` → `{ "token", "user" }`
- `GET /api/auth/me` → `{ "id", "username", "display_name", "is_admin", "daily_ai_used", "daily_ai_limit" }`
- `POST /api/auth/change-password`
  Body: `{ "current_password", "new_password" }` → `{ "ok": true }`

### 3.2 Admin Yönetimi (Yalnızca `is_admin === true`, aksi halde `HTTP 403`)
- `GET /api/admin/overview`
  `{ "invite_code": "KALORI2026", "daily_ai_limit": 40, "total_users": 3, "users": [{ "id", "username", "display_name", "is_admin", "created_at", "last_login_at", "food_logs_count", "workouts_count", "weight_logs_count", "chat_messages_today" }] }`
- `PUT /api/admin/settings`
  Body: `{ "invite_code"?, "daily_ai_limit"? }` → `{ "invite_code", "daily_ai_limit" }`
- `DELETE /api/admin/users/{user_id}` → `{ "ok": true }` (kendini silemez)
- `POST /api/admin/users/{user_id}/reset-password`
  Body: `{ "new_password": "..." }` → `{ "ok": true }`

### 3.3 Sağlık & Sistem
- `GET /api/health`
  `{ "status": "ok", "db_ok": true, "db_engine": "sqlite"|"postgres", "ai_provider": "ollama"|"gemini"|"openai_compat", "ai_ready": true, "active_model": "gemma3:4b", "ollama_connected": true, "ollama_model": "gemma3:4b", "available_models": [], "local_network_urls": [], "cloud_mode": false }`

### 3.4 Kullanıcıya İzole Tüm Çekirdek Uç Noktalar (`user_id` bazlı tam izolasyon)
- **Profil:** `GET/PUT /api/profile`, `POST /api/profile/calculate` (her kullanıcının kendi `profiles` kaydı + `deficit_warning`).
- **Besinler:** `GET/POST/PUT/DELETE /api/foods`, `POST /api/foods/{id}/favorite` (398+ ortak besin + kullanıcının özel besinleri + kullanıcıya özel `user_food_favorites`).
- **Beslenme & Planlama & Şablonlar:** `GET /api/nutrition/day`, `POST/PATCH/DELETE /api/nutrition/entries`, `POST /api/nutrition/copy-yesterday`, `PUT /api/nutrition/metrics`, `GET/POST/DELETE /api/templates`, `POST /api/templates/{id}/apply` (`remaining` + `remaining_all`).
- **What-If & Kriz Modu:** `POST /api/whatif/simulate`, `POST /api/whatif/apply`, `GET /api/whatif/craving-rescue` (`model_used`, `fallback_reason`).
- **Tartı & Plato:** `GET/POST/DELETE /api/weight`.
- **Antrenman & Egzersizler:** `GET/POST /api/exercises` (67 ortak + kullanıcının özel hareketleri), `GET/POST/PUT/DELETE /api/workouts`, `GET /api/workouts/{id}`, `GET /api/workouts/exercise-history/{id}`, `POST /api/workouts/{id}/analyze`.
- **Türk Sporcular & Koçlar (Ortak):** `GET /api/coaches`, `GET /api/coaches/compare`.
- **AI Koç, Hafıza & Ayarlar:**
  - `GET/POST/DELETE /api/chat/sessions`, `GET /api/chat/sessions/{id}/messages`, `POST /api/chat/send` (arkadaşlarda `daily_ai_limit` aşılırsa net Türkçe `HTTP 429`!).
  - `GET/POST/DELETE /api/memory`, `POST /api/chat/messages/{id}/feedback`.
  - `GET/PUT /api/ai/settings`:
    - **Admin:** tüm sunucu ayarlarını (`provider`, `ollama_url`, `ollama_model`, `api_base_url`, `has_api_key`, `api_key_masked`, `api_model`, `temperature`, `env_gemini_configured`) + kendi `tone`, `enable_auto_web_search`, `coach_persona_notes` görür/günceller.
    - **Normal kullanıcı:** yalnızca kendi `tone`, `enable_auto_web_search`, `coach_persona_notes` alanlarını günceller; sunucu sağlayıcısı salt okunur özet (`provider`, `active_model`, `ai_ready`, `daily_ai_used`, `daily_ai_limit`, `is_admin: false`) olarak döner, API anahtarı asla dönmez!
  - `POST /api/ai/test-connection` & `GET /api/ai/lora-export`: Admin (veya kullanıcı kendi LoRA'sını indirebilir, test-connection Admin only).
- **Yedekleme (Kullanıcıya Özel):** `GET /api/backup/export`, `POST /api/backup/import` (yalnızca giriş yapan kullanıcının kendi verilerini kapsar!).
