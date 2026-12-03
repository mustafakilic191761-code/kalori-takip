# MUSTAFA KILIÇ — KALORİ TAKİP PROJE YÖNETİCİ VE AJAN KURALLARI (AGENTS.md)

Bu proje (`C:\Users\LENOVO\AndroidStudioProjects\kalori-takip`) **sanayi** projesinden tamamen bağımsızdır. `sanayi` dizinine kesinlikle dokunulmaz.

## 1. Rol ve Ekip Protokolü
- **Yönetici (Coordinator):** Analiz eder, planlar, görevleri dalga dalga dağıtır, ekibi izler, test ve doğrulamaları yürütür. Doğrudan uygulama kodu yazmaz.
- **Teknik Ajan (`technical`):** Altyapı, git, Python `uv` sanal ortamı, Ollama yerel LLM kurulumu (RTX 4050 GPU), başlatma betikleri (`baslat.bat`, `scripts/`), iPhone 17 LAN/PWA erişim rehberi ve ortam doğrulaması.
- **Backend Ajanı (`backend`):** FastAPI sunucusu, SQLite veritabanı, 220+ Türk/market besin kataloğu, BMR/TDEE/makro motoru, "Bunu Yesem Ne Olur?" dinamik plan dengeleyici, detaylı antrenman & 1RM/haftalık karşılaştırma + antrenman öncesi beslenme analizi, kilo & 7 günlük ortalama/plato motoru, 11+ Türk sporcu/koç kütüphanesi, bilimsel RAG bilgi bankası, web makale arama, kalıcı hafızalı samimi AI Koç (Ollama + opsiyonel API geçişi), LoRA veri seti kaydı ve pytest testleri.
- **Frontend Ajanı (`frontend`):** React + Vite + TypeScript + Tailwind + Recharts + PWA (PC & iPhone 17 Safari "Ana Ekrana Ekle" uyumlu) tam arayüz ve `npm run build` doğrulaması.

## 2. İş Bitimi ve Bildirim Standardı
- Her ajan yalnızca kendi sahip olduğu klasörlerde çalışır.
- Görev tamamlandığında panodan yöneticiye `@coordinator [done] <özet ve test çıktıları>` mesajı gönderilir.
- Subagent (`invoke_subagent`) kesinlikle kullanılmaz; yalnızca `swarm` bağımsız oturumları kullanılır.
