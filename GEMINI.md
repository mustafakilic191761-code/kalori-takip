# Kalori Takip — Proje Rehberi ve Ortak API Sözleşmesi (GEMINI.md)

## 1. Proje Özeti
- **Uygulama Adı:** Kalori Takip
- **Kök Dizin:** `C:\Users\LENOVO\AndroidStudioProjects\kalori-takip`
- **Kullanıcı & Hedef:** Mustafa Kılıç'ın kişisel kilo kesme (cutting), makro/kalori planlama, detaylı ağırlık/antrenman takibi ve yerel/hibrit yapay zeka fitness koçu uygulaması.
- **Platform:** PC Masaüstü Tarayıcı + iPhone 17 (Safari PWA — "Ana Ekrana Ekle", aynı Wi-Fi üzerinden `http://<PC-IP>:8080`).
- **Veri Yolu:** `C:\Users\LENOVO\AndroidStudioProjects\kalori-takip\data\kalori_takip.db` (SQLite WAL + FTS5).
- **Yerel LLM:** Ollama + `qwen2.5:7b` (RTX 4050 6 GB VRAM, model dizini `D:\kalori-takip-models`), ayrıca Ayarlar'dan tek tıkla Gemini / OpenAI / Groq / özel OpenAI-uyumlu API'ye geçiş desteği.

## 2. Dizin Sahipliği
- `scripts/`, `docs/`, `baslat.bat`, `.gitignore`, `backend/.venv` → **`technical`**
- `backend/app/**`, `backend/tests/**`, `backend/requirements.txt` → **`backend`**
- `frontend/**` → **`frontend`**
- `data/` → Çalışma zamanı veritabanı ve LoRA JSONL çıktıları

## 3. Ortak API Sözleşmesi (Base URL: `/api`, Backend Port: `8080`)

FastAPI hem `/api/*` uç noktalarını sunar hem de `frontend/dist` mevcutsa `/` üzerinden SPA (React Router fallback ile) olarak sunar. Vite geliştirme sunucusu (`5173`) `/api` isteklerini `http://127.0.0.1:8080` adresine proxy eder.

### 3.1 Sağlık & Sistem
- `GET /api/health`
  `{ "status": "ok", "db_ok": true, "ai_provider": "ollama", "ollama_connected": true, "ollama_model": "qwen2.5:7b", "available_models": [], "local_network_urls": ["http://192.168.x.x:8080"] }`

### 3.2 Profil & Kurulum Sihirbazı (Onboarding)
- `GET /api/profile`
  `{ "id": 1, "name": "Mustafa", "age": 22, "gender": "male", "height_cm": 178, "current_weight_kg": 82.0, "target_weight_kg": 74.0, "weekly_loss_target_kg": 0.6, "activity_level": "moderate", "training_days_per_week": 5, "daily_step_goal": 10000, "meal_pattern": "3_ogun", "supplements": "Kreatin, Whey", "allergies": "", "bmr": 1820, "tdee": 2700, "target_calories": 2100, "target_protein_g": 175, "target_carbs_g": 215, "target_fat_g": 60, "target_fiber_g": 30, "target_water_ml": 3500, "manual_macros": false, "onboarding_completed": false }`
- `PUT /api/profile` — Profili kaydeder; `manual_macros=false` ise BMR/TDEE/makroları Mifflin-St Jeor + kas koruyucu protein (2.0–2.2 g/kg) kuralıyla otomatik hesaplar.
- `POST /api/profile/calculate` — Kaydetmeden önizleme döner.

### 3.3 Besin Kataloğu (220+ Türk/Market Besini + Özel Ürünler)
- `GET /api/foods?q=&category=&market=&favorites_only=`
  Dönen her öğe:
  `{ "id", "name", "brand", "market_tag", "category", "is_custom", "is_favorite", "calories_per_100g", "protein_per_100g", "carbs_per_100g", "fat_per_100g", "fiber_per_100g", "sodium_mg_per_100g", "default_state": "raw"|"cooked", "cooked_weight_ratio": 2.5, "unit_name": "adet", "unit_grams": 60.0 }`
- `POST /api/foods`, `PUT /api/foods/{id}`, `DELETE /api/foods/{id}`, `POST /api/foods/{id}/favorite`

### 3.4 Günlük Beslenme Planı, Kayıt, Şablonlar ve Günlük Metrikler
- `GET /api/nutrition/day?date=YYYY-MM-DD`
  `{ "date", "targets": { "calories", "protein_g", "carbs_g", "fat_g", "fiber_g", "water_ml", "steps" }, "totals_eaten": { "calories", "protein_g", "carbs_g", "fat_g", "fiber_g", "sodium_mg" }, "totals_planned": { ... }, "totals_all": { ... }, "remaining": { "calories", "protein_g", "carbs_g", "fat_g" }, "entries": [ { "id", "date", "meal_type", "status": "planned"|"eaten", "food_id", "food_name", "grams", "state": "raw"|"cooked", "unit_count", "calories", "protein_g", "carbs_g", "fat_g", "fiber_g", "sodium_mg", "logged_at", "notes" } ], "metrics": { "date", "water_ml", "steps", "sleep_hours", "sleep_quality", "salt_level": "low"|"normal"|"high", "stress_level", "notes" } }`
- `POST /api/nutrition/entries`
  Body: `{ "date", "meal_type": "kahvalti"|"ogle"|"aksam"|"ara_ogun"|"antrenman_oncesi"|"antrenman_sonrasi", "status": "planned"|"eaten", "food_id", "grams", "state": "raw"|"cooked", "unit_count"?, "logged_at"?, "notes"? }`
- `PATCH /api/nutrition/entries/{id}` — `status`, `grams`, `state`, `meal_type`, `logged_at`, `notes` güncelleme.
- `DELETE /api/nutrition/entries/{id}`
- `POST /api/nutrition/copy-yesterday`
  Body: `{ "target_date": "YYYY-MM-DD", "as_status": "planned"|"eaten" }`
- `PUT /api/nutrition/metrics`
  Body: `{ "date", "water_ml"?, "steps"?, "sleep_hours"?, "sleep_quality"?, "salt_level"?, "stress_level"?, "notes"? }`
- `GET /api/templates`, `POST /api/templates`, `DELETE /api/templates/{id}`, `POST /api/templates/{id}/apply`
  - Template item format: `{ "id", "name", "meal_type", "items": [{ "food_id", "food_name", "grams", "state" }], "total_calories", "total_protein_g", "total_carbs_g", "total_fat_g" }`
  - Apply body: `{ "date", "status": "planned"|"eaten", "meal_type"? }`

### 3.5 "Bunu Yesem Ne Olur?" (What-If) & Dinamik Plan Dengeleyici & Acil Kriz Modu
- `POST /api/whatif/simulate`
  Body: `{ "date": "YYYY-MM-DD", "food_id"?, "custom_name"?, "grams"?, "unit_count"?, "custom_calories"?, "custom_protein_g"?, "custom_carbs_g"?, "custom_fat_g"?, "custom_sodium_mg"?, "include_ai_comment": true }`
  Dönen:
  `{ "food_label", "extra_macros": { "calories", "protein_g", "carbs_g", "fat_g", "sodium_mg" }, "before_remaining": { ... }, "after_remaining": { ... }, "theoretical_fat_g": 65.0, "predicted_water_retention_kg": 0.65, "scale_warning": "...", "rebalance_suggestions": [ { "entry_id", "food_name", "meal_type", "current_grams", "suggested_grams", "delta_grams", "saved_calories", "saved_protein_g", "saved_carbs_g", "saved_fat_g", "reason" } ], "post_rebalance_remaining": { ... }, "next_day_banking_option": { "carry_over_kcal", "walk_minutes_equivalent", "explanation" }, "ai_commentary": "..." }`
- `POST /api/whatif/apply`
  Body: `{ "date", "extra_entry": { "food_id"?, "custom_name"?, "grams", "meal_type", "calories", "protein_g", "carbs_g", "fat_g", "sodium_mg" }, "adjustments": [{ "entry_id", "new_grams" }] }`
- `GET /api/whatif/craving-rescue?date=YYYY-MM-DD`
  Dönen: `{ "remaining_calories", "remaining_protein_g", "snack_options": [{ "name", "portion", "calories", "protein_g", "carbs_g", "fat_g", "why_good" }], "banking_analysis": { "can_bank", "verdict", "explanation" } }`

### 3.6 Tartı, 7 Günlük Hareketli Ortalama, Su Tutumu & Plato Dedektörü
- `GET /api/weight?days=60`
  Dönen: `{ "logs": [{ "id", "date", "weight_kg", "rolling_7d_avg", "water_flag", "notes" }], "latest_weight", "rolling_7d_avg", "change_7d_kg", "change_14d_kg", "weekly_rate_kg", "plateau_detected", "plateau_days", "plateau_reason", "plateau_suggestions": [], "water_retention_analysis": "..." }`
- `POST /api/weight` — Body: `{ "date", "weight_kg", "notes"? }`
- `DELETE /api/weight/{id}`

### 3.7 Detaylı Antrenman, Ağırlık/Tekrar, 1–2 Haftalık Karşılaştırma & Fizyoloji Analizi
- `GET /api/exercises?q=&muscle_group=`, `POST /api/exercises` (`{ "name", "muscle_group", "equipment" }`)
- `GET /api/workouts?days=60` — Liste özeti
- `GET /api/workouts/{id}` — Tam detay + `sets[]` + `cardio[]` + `pre_workout_nutrition` (o gün antrenman saatine kadar yenilenler) + `comparisons[]` (her hareketin geçen hafta ve 2 hafta önceki değerleriyle farkı)
- `POST /api/workouts`
  Body: `{ "date", "start_time": "17:30", "title": "Push A", "duration_min": 65, "energy_score": 3, "sleep_hours"?, "notes"?, "sets": [{ "exercise_id", "exercise_name"?, "set_number", "weight_kg", "reps", "rpe"?, "is_warmup": false, "notes"? }], "cardio": [{ "cardio_type", "duration_min", "fasted": false, "distance_km"?, "kcal_est"?, "notes"? }] }`
- `PUT /api/workouts/{id}`, `DELETE /api/workouts/{id}`
- `GET /api/workouts/exercise-history/{exercise_id}?days=90`
  Dönen: `{ "exercise", "pr_weight_kg", "pr_est_1rm", "history": [{ "date", "workout_id", "top_weight_kg", "best_est_1rm", "total_volume", "total_reps", "sets_text" }], "vs_1w_ago": { ... }, "vs_2w_ago": { ... } }`
- `POST /api/workouts/{id}/analyze` — Antrenman öncesi beslenme + uyku + kalori açığı + 2 haftalık ağırlık trendini birleştirip AI fizyolojik yorumu döner.

### 3.8 Türk Sporcular & Koçlar Karşılaştırma Kütüphanesi
- `GET /api/coaches?q=&school=&topic=`
  12 profil: **Ağırsağlam (Furkan Kaya)**, **Ege Fitness**, **Dr. Güray Aydın**, **Berkay Türkkan**, **Savaş Cebeci**, **Gökalaf**, **Serdar Aktolga**, **Tuna Tavus**, **Cenk Koçak**, **Barış Okan Belovacıklı**, **Şahan Yağcı**, **Tunahan Güler**.
- `GET /api/coaches/compare?topic=fasted_cardio`
  Konu anahtarları: `fasted_cardio`, `carb_strategy`, `protein_target`, `deficit_size`, `refeed`, `cardio_type`, `training_in_cut`, `water_sodium`, `supplements`.
  Dönen: `{ "topic", "topic_title", "scientific_verdict", "entries": [{ "coach_id", "coach_name", "school", "stance", "summary", "detail" }] }`

### 3.9 AI Koç Sohbeti, RAG, Web Makale Arama, Kalıcı Hafıza, Ayarlar & LoRA Dışa Aktarım
- `GET /api/chat/sessions`, `POST /api/chat/sessions`, `GET /api/chat/sessions/{id}/messages`, `DELETE /api/chat/sessions/{id}`
- `POST /api/chat/send`
  Body: `{ "session_id"?, "message", "use_web_search": false, "context_mode": "general"|"whatif"|"workout"|"craving", "workout_id"?: null }`
  Dönen: `{ "session_id", "user_message", "assistant_message": { "id", "role", "content", "created_at", "model_used", "rag_sources": [], "coach_refs": [], "web_sources": [], "memory_updates": [] } }`
- `GET /api/memory`, `POST /api/memory`, `DELETE /api/memory/{id}`
- `POST /api/chat/messages/{id}/feedback` — Body: `{ "rating": 1|-1, "ideal_response"? }`
- `GET /api/ai/settings`, `PUT /api/ai/settings`, `POST /api/ai/test-connection`, `GET /api/ai/lora-export`

### 3.10 Yedekleme & Geri Yükleme
- `GET /api/backup/export`, `POST /api/backup/import`
