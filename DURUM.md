# Proje Durumu (Kalori Takip)

## Faz 1 — Stabilite ve Sağlık Kontrolü (Tamamlandı: `b9ac957`, `6594716`)
- `/api/ping` healthcheck, `psycopg_pool` retry, global 500 handler, rate-limit GC ve stabilite testleri (`db.py`, `main.py`, `health.py`, `auth_service.py`, `Dockerfile`, `render.yaml`).
## Faz 2 — Çoklu AI Fallback Router ve Altyapı (Tamamlandı)
- Groq → Gemini → OpenRouter fallback router, yerel GPU koruması (`keep_alive: "2m"`), env tanımları ve birim testleri (`config.py`, `ai_coach.py`, `render.yaml`).
## Faz 3 — Bulut AI Kalite, Dynamic Few-Shot ve RAG Önbellekleme (Tamamlandı)
- Bulut AI kalite ayarları (`temperature=0.60`, `max_tokens >= 1400`, 7 günlük özet), `lora_feedback` Dynamic Few-Shot ve `rag.py` RAM önbellekleme (`invalidate_rag_cache`).
## Faz 4 — Frontend İyileştirmeleri (Tamamlandı)
- `NutritionPage` tek `/api/foods` isteği + 40'arlı sayfalama, `OnboardingModal`/`SettingsPage` 3'lü Kilo Ver/Koru/Al mod seçici (`-1.5..+2.0`), `DashboardPage` adım/uyku clamp, `WhatIfPage` boş gramaj `onBlur` koruması.
## Faz 5 — Besin Kataloğu Genişletme (Tamamlandı)
- `seed_foods.py` içine 80-100+ yeni Türk ev yemeği, sokak lezzeti, market fit ürünü ve kahve/içecek eklenmesi + idempotent seed doğrulaması.
## Paket 1 — Hızlı Arkadaş Ekleme, Tek Tıkla Magic Link, QR & Mobil Bağlantı Dayanıklılığı (Tamamlandı)
- `user_magic_links` tablosu (SQLite + PostgreSQL), `POST /api/admin/users/quick-create`, `POST /api/admin/users/{id}/magic-link`, `POST /api/auth/magic-login` (365 günlük oturum, `max_uses=5`, rate-limit korumalı), Türkçe kullanıcı adı otomatik üretimi, yerel QR kod (`qrcode`), Admin tek tık arkadaş ekleme & WhatsApp paylaşımı, `index.html` 30s boot watchdog ve `App.tsx` 10×3.5s (~40s) mobil bootstrap dayanıklılığı (`76 passed, 0 failed`, `frontend/dist` 0 hata).

**Sıradaki Adım:** Paket 1 canlı dağıtım doğrulaması ve sıradaki paket planlaması.
