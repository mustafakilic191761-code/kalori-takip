# Kalori Takip — Kurulum ve iPhone 17 Kullanım Rehberi

Bu rehber, **Kalori Takip** uygulamasını bilgisayarda tek tıkla başlatmayı, **iPhone 17** üzerinden ana ekrana uygulama gibi eklemeyi (PWA) ve yerel yapay zeka (Ollama + RTX 4050) ayarlarını en sade haliyle anlatır.

---

## 1. Bilgisayarda Başlatma ve Kapatma

### Başlatma (Tek Tık)
1. `C:\Users\LENOVO\AndroidStudioProjects\kalori-takip` klasörünü açın.
2. **`baslat.bat`** dosyasına çift tıklayın.
3. Açılan siyah pencere otomatik olarak şunları yapar:
   - Yerel yapay zeka sunucusunu (**Ollama**, modeller `D:\kalori-takip-models` içinde) kontrol eder ve kapalıysa başlatır.
   - Uygulama sunucusunu `8080` portunda açar.
   - Ekranda hem bilgisayar adresini (`http://localhost:8080`) hem de **iPhone 17 için yerel Wi-Fi adresini** (`http://192.168.x.x:8080`) gösterir.
   - Bilgisayardaki tarayıcıyı otomatik olarak açar.

> **Önemli:** Uygulamayı (ve iPhone erişimini) kullanırken açılan terminal penceresini açık bırakın.

### Kapatma
- Açık olan **`Kalori Takip`** penceresini kapatabilir (veya pencere içinde `Ctrl + C` yapabilirsiniz),
- Ya da PowerShell üzerinden `scripts\stop_app.ps1` betiğini çalıştırarak `8080` portundaki sunucuyu temiz biçimde durdurabilirsiniz:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\stop_app.ps1
```

---

## 2. iPhone 17'den Bağlanma ve "Ana Ekrana Ekle" (PWA)

Uygulama tamamen evdeki yerel ağınız üzerinden çalışır; hiçbir veriniz dışarıya çıkmaz.

1. Bilgisayarınız ve **iPhone 17** aynı **Wi-Fi** ağına bağlı olsun.
2. Bilgisayarda `baslat.bat` çalışırken terminal ekranında yeşil renkle yazan LAN adresine bakın (örneğin: `http://192.168.1.42:8080`).
3. iPhone 17'de **Safari** tarayıcısını açın (Chrome değil, **Safari** kullanın — iOS'ta Ana Ekrana Ekle tam ekran deneyimi yalnızca Safari'den yapılır).
4. Adres çubuğuna ekranda gördüğünüz `http://192.168.x.x:8080` adresini yazıp açın.
5. Sayfa açıldıktan sonra ekranın alt ortasındaki **Paylaş** (kare içinden yukarı çıkan ok) simgesine dokunun.
6. Aşağı kaydırıp **"Ana Ekrana Ekle" (Add to Home Screen)** seçeneğine dokunun.
7. İsim olarak **`Kalori Takip`** bırakıp sağ üstten **"Ekle"** deyin.

Artık iPhone 17 ana ekranınızda normal bir iOS uygulaması gibi **Kalori Takip** ikonu oluştu. İkona dokunduğunuzda adres çubuğu olmadan, tam ekran ve Dynamic Island uyumlu şekilde açılır.

---

## 3. Windows Güvenlik Duvarı — 8080 Portu İzni

Bilgisayarda `http://localhost:8080` açılıyor ama iPhone 17'de sayfa yüklenmiyorsa Windows Güvenlik Duvarı `8080` portunu engelliyor demektir.

### Yöntem 1: Tek Çift Tıklama (Önerilen)
1. `C:\Users\LENOVO\AndroidStudioProjects\kalori-takip\scripts` klasörünü açın.
2. **`iphone_izin_ver.bat`** dosyasına çift tıklayın.
3. Windows Yönetici İzni (UAC) penceresi açıldığında **"Evet"** deyin. Kural otomatik eklenir ve doğrulama mesajı görünür.

### Yöntem 2: Tek Satır PowerShell Komutu
1. Başlat menüsüne **PowerShell** yazın, sağ tıklayıp **"Yönetici olarak çalıştır" (Run as Administrator)** seçin.
2. Aşağıdaki **tek satırlık** komutu yapıştırıp `Enter`'a basın:

```powershell
New-NetFirewallRule -DisplayName "Kalori Takip (Port 8080)" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -Profile Private
```

> **Ek Kontrol:** Windows Ayarlar → **Ağ ve İnternet** → **Wi-Fi** → bağlı olduğunuz ağ özelliklerinden ağ profilinin **"Özel ağ" (Private network)** seçili olduğundan emin olun. (Eğer ağınız "Ortak / Public" olarak kaldıysa yukarıdaki komutta `-Profile Private` yerine `-Profile Private,Public` yazabilirsiniz.)

Kuralı ileride kaldırmak isterseniz (Yönetici PowerShell):

```powershell
Remove-NetFirewallRule -DisplayName "Kalori Takip (Port 8080)"
```

---

## 4. Yerel AI (Ollama + RTX 4050) ve Disk Yapısı

- **Varsayılan Model:** `gemma3:4b` (Türkçe akıcılığı yüksek, RTX 4050 6 GB VRAM'e **%100 GPU** olarak sığar, CPU taşması yapmadan çok hızlı yanıt verir).
- **Yedek Model:** `qwen2.5:7b` de kurulu olarak `D:\kalori-takip-models` içinde hazırdır; isterseniz uygulama içi **Ayarlar** ekranından tek tıkla modeller arasında geçiş yapabilirsiniz.
- **Model Depolama Yeri:** `D:\kalori-takip-models` (`OLLAMA_MODELS` kullanıcı ortam değişkeniyle sabitlenmiştir; böylece `C:` diskiniz dolmaz).
- **Veritabanı:** Tüm öğünler, antrenmanlar, tartılar ve AI hafızası yalnızca `C:\Users\LENOVO\AndroidStudioProjects\kalori-takip\data\kalori_takip.db` dosyasında saklanır.
- **Harici AI Seçeneği:** İsterseniz uygulama içi **Ayarlar** sayfasından tek tıkla Gemini, OpenAI, Groq veya başka bir OpenAI uyumlu API'ye geçebilirsiniz.

---

## 5. Sistem Sağlık Kontrolü ve Sorun Giderme

Her şeyin (Python, SQLite FTS5, Ollama, RTX 4050 GPU ve disk alanı) sağlıklı olup olmadığını tek komutla görebilirsiniz:

```powershell
.\backend\.venv\Scripts\python.exe .\scripts\check_env.py
```

### Sık Karşılaşılan Durumlar
- **iPhone'dan bir süre sonra bağlanamıyorum:** Modem yeniden başladıysa bilgisayarın yerel IP adresi değişmiş olabilir (örn. `.42` yerine `.45`). `baslat.bat` penceresindeki güncel adresi kontrol edin.
- **8080 portu zaten kullanımda hatası:** `.\scripts\stop_app.ps1` çalıştırıp ardından tekrar `baslat.bat` açın (veya `.\scripts\start_app.ps1 -Restart` kullanın). `stop_app.ps1` güvenlik için yalnızca Kalori Takip (Python/uvicorn) sürecini kapatır; port başka bir uygulamaya aitse uyarır (`-Force` ile zorlanabilir).
- **AI Koç yanıt vermiyor / yavaş:** `ollama ps` veya `check_env.py` ile Ollama'nın açık ve `gemma3:4b` modelinin %100 GPU'da yüklü olduğunu doğrulayın.
- **Verilerimi nasıl yedeklerim?** Uygulama içinde **Ayarlar → Yedekle** butonundan tüm verilerinizi tek JSON dosyası olarak indirebilirsiniz.
