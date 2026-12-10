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
## Paket 1 — Hızlı Arkadaş Ekleme, Tek Tıkla Magic Link, QR & Mobil Bağlantı Dayanıklılığı (Tamamlandı: `81864a5`)
- `user_magic_links` tablosu (SQLite + PostgreSQL), `POST /api/admin/users/quick-create`, `POST /api/admin/users/{id}/magic-link`, `POST /api/auth/magic-login` (365 günlük oturum, `max_uses=5`, rate-limit korumalı), Türkçe kullanıcı adı otomatik üretimi, yerel QR kod (`qrcode`), Admin tek tık arkadaş ekleme & WhatsApp paylaşımı, `index.html` 30s boot watchdog ve `App.tsx` 10×3.5s (~40s) mobil bootstrap dayanıklılığı (`76 passed, 0 failed`, `frontend/dist` 0 hata).
## Paket 2 — 3.891 Ürün Kataloğu (2.384 Barkodlu Market + 818 Esnaf/Pastane/Sokak Taslak Porsiyon), Open Food Facts Canlı Arama & Kamera Barkod Okuyucu (Tamamlandı: `f16e890`)
- `scripts/build_foods_catalog.py` + `backend/app/data/foods_catalog_tr.json` (3.472 ürün, mevcut 505 `seed_foods.py` ile toplam **3.891 benzersiz ürün**; 2.384 gerçek barkodlu Türkiye market ürünü + 818 `is_estimated=1` esnaf/pastane/sokak/zincir taslak porsiyon), idempotent `foods` v2 migrasyonu + hızlı toplu bulk seed, `GET /api/foods/barcode/{barcode}`, `GET /api/foods/external-search`, `POST /api/foods/import-external`, kamera/manuel `BarcodeScannerModal` ve tek tık porsiyon seçici (`78 passed, 0 failed`, `frontend/dist` 0 hata).
## Paket 3 — 460 Ürünlü Türkiye Supplement & Vitamin Kataloğu (29 Marka, 20 Kategori), Öğün Tetiklemeli Akıllı Hatırlatma Motoru & Bilimsel AI Yorumlama (Tamamlandı: `b5dc582`)
- `scripts/build_supplements_catalog.py` + `backend/app/data/supplements_catalog_tr.json` (**460 benzersiz gerçek ürün**, 29 marka, 20 kategori), `supplement_catalog`/`user_supplements`/`supplement_logs` tabloları (SQLite + PostgreSQL), `/api/supplements/*` uçları, öğün tetiklemeli emilim/etkileşim hatırlatma motoru (`meal-trigger`), AI Koç bağlam enjeksiyonu + kota korumalı `ai-review`, `SupplementsPage.tsx` ve `NutritionPage.tsx` öğün sonrası hatırlatma kartı (`81 passed, 0 failed`, `frontend/dist` 0 hata).
## Paket 4 — PWA Service Worker (`sw.js`), Ana Ekrana Ekle Sihirbazı, VAPID Web Push, Saatli & Öğün Sonrası Zamanlı Arka Plan Bildirimleri (Tamamlandı)
- `pywebpush>=2.0.0`, otomatik ECDSA P-256 VAPID anahtar yönetimi, `push_subscriptions` & `user_reminders` tabloları (SQLite + PostgreSQL), `/api/notifications/*` uçları, UTC+3 zamanlayıcı (`dispatch_due_reminders` + dinamik `summary_lockscreen` + 404/410 ölü abonelik temizliği), önbelleksiz `frontend/public/sw.js`, `NotificationsPwaPanel.tsx` (PWA kurulum sihirbazı + 4 hazır şablon + saatli hatırlatma CRUD) ve `NutritionPage.tsx` öğün sonrası zamanlı bildirim butonları (`84 passed, 0 failed`, `frontend/dist` 0 hata).

**Sıradaki Adım:** Paket 4 canlı dağıtım doğrulaması ve son kullanıcı testleri.
