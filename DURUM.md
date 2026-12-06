# Proje Durumu (Kalori Takip)

## Faz 1 — Stabilite ve Sağlık Kontrolü (Tamamlandı: `b9ac957`, `6594716`)
- **Yapılanlar:** `/api/ping` healthcheck (trailing slash desteği), `psycopg_pool` retry, global 500 handler, rate-limit GC ve stabilite testleri.
- **Dosyalar:** `Dockerfile`, `render.yaml`, `backend/requirements.txt`, `backend/app/db.py`, `backend/app/main.py`, `backend/app/services/auth_service.py`, `backend/app/routers/health.py`, `backend/tests/test_phase1_stability.py`

## Faz 2 — Çoklu AI Fallback Router ve Altyapı (Tamamlandı)
- **Yapılanlar:** Çoklu sağlayıcı AI fallback router (Groq → Gemini → OpenRouter), yerel GPU koruması (`keep_alive: "2m"`), varsayılan model ve opsiyonel API anahtarı env tanımları (`render.yaml`, `config.py`), fallback birim testleri.
- **Dosyalar:** `backend/app/config.py`, `backend/app/services/ai_coach.py`, `render.yaml`, `DURUM.md`, `backend/tests/test_phase2_fallback_router.py`

## Faz 3 — Bulut AI Kalite Ayarları, Dynamic Few-Shot ve RAG Önbellekleme (Tamamlandı)
- **Yapılanlar:** Bulut AI kalite ayarları (`temperature=0.60`, esnek yanıt uzunluğu, `max_tokens >= 1400`, genişletilmiş RAG/koç/sohbet kesmeleri, son 7 gün kalori/protein özeti), `lora_feedback` tabanlı Dynamic Few-Shot ve `rag.py` RAM önbellekleme (`invalidate_rag_cache`).
- **Dosyalar:** `backend/app/services/ai_coach.py`, `backend/app/services/rag.py`, `backend/tests/test_phase3_quality_and_rag_cache.py`, `DURUM.md`

**Sıradaki Adım:** Faz 3 testlerini doğrulayıp Render dağıtımında canlı AI kalite ve RAG önbellek performansını gözlemlemek.
