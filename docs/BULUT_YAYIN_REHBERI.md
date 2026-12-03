# Kalori Takip — 7/24 Bulut Yayın ve Arkadaşlara Davet Rehberi

Bu rehber, **Kalori Takip** uygulamasını hiçbir yazılım bilgisi gerektirmeden **tamamen ücretsiz** şekilde internete açıp **7/24** (bilgisayarın kapalıyken bile!) çalıştırman ve kız arkadaşınla / 10–20 arkadaşınla paylaşman için **5 sade adımda** hazırlandı.

> **Ne kazanacaksın?**
> - Bilgisayarın kapalı olsa bile telefonundan her yerden açılan kendi özel internet adresin (`https://kalori-takip-xxxx.onrender.com`).
> - Kız arkadaşın ve her arkadaşın için **%100 ayrı ve gizli hesap** (kimse kimsenin kilosunu, yemeğini, antrenmanını veya AI sohbetini göremez).
> - Senin tek bir ücretsiz **Google Gemini** anahtarınla tüm davetli arkadaşların **AI Koç** ile sohbet edebilir (ham anahtarını kimse göremez; kişi başı günlük mesaj kotasını Admin panelinden sen belirlersin).

---

## Adım 1: Ücretsiz Veritabanı Aç (Neon.tech PostgreSQL)

Uygulamanın verileri (üyeler, öğünler, antrenmanlar, tartılar, AI hafızası) bulutta güvenli bir veritabanında saklanacak.

1. Tarayıcıdan **[https://neon.tech](https://neon.tech)** adresine gir ve **Sign Up** (Google hesabınla 10 saniyede) kayıt ol.
2. **"Create a project"** butonuna tıkla:
   - Proje adı: `kalori-takip`
   - Bölge (Region): **Europe (Frankfurt)** seç (Türkiye'ye en hızlısı).
   - **Create project** de.
3. Açılan ekranda **"Connect"** butonuna bas ve **Connection string** kutusundaki adresi kopyala.
   - Şuna benzer görünür: `postgresql://neondb_owner:xxxx@ep-xxxx.eu-central-1.aws.neon.tech/neondb?sslmode=require`
   - Bu adresi not defterine geçici olarak yapıştır (Adım 4'te lazım olacak).

---

## Adım 2: Ücretsiz Yapay Zeka Anahtarı Al (Google Gemini)

Bilgisayarın kapalıyken AI Koç'un 7/24 akıcı ve ücretsiz çalışması için Google'ın ücretsiz Gemini anahtarını alacağız.

1. **[https://aistudio.google.com/apikey](https://aistudio.google.com/apikey)** adresine gir ve Google hesabınla oturum aç.
2. **"Create API key"** (API anahtarı oluştur) butonuna tıkla.
3. Çıkan `AIza...` ile başlayan anahtarı kopyala ve not defterine yapıştır.

> **Güvenlik:** Bu anahtarı asla WhatsApp'tan veya GitHub'dan paylaşma — yalnızca Adım 4'te Render'ın gizli kutusuna yapıştıracaksın.

---

## Adım 3: Kodu Özel GitHub Deposuna At ve Render'a Bağla (Tek Tık)

1. **[https://github.com/new](https://github.com/new)** adresine gir:
   - Repository name: `kalori-takip`
   - Görünürlük: Mutlaka **Private (Özel)** seç!
   - **Create repository** de.
2. Proje klasöründe PowerShell açıp önce **`git status`** ile gizli dosyaların hariç olduğunu kontrol et, ardından şu komutlarla gönder (GitHub'da çıkan kendi repo adresini yapıştır):
   ```powershell
   cd C:\Users\LENOVO\AndroidStudioProjects\kalori-takip
   git status
   git remote add origin https://github.com/<KULLANICI-ADIN>/kalori-takip.git
   git push -u origin master
   ```
   > **Güvenlik Kontrolü:** `git status` çıktısında `.env` veya `data/kalori_takip.db` dosyalarının **görünmediğinden** emin ol (`.gitignore` sayesinde otomatik hariç tutulurlar).
3. Şimdi **[https://render.com](https://render.com)** adresine gir ve GitHub hesabınla ücretsiz giriş yap.
4. Sağ üstten **New +** → **Blueprint** seç.
5. Az önce oluşturduğun **`kalori-takip`** özel reposunu seç ve **Connect** de.
   - Projedeki **`render.yaml`** dosyası sayesinde sunucu, Docker derlemesi, `gemini-3.5-flash-lite` ayarı ve rastgele güvenlik anahtarı (`APP_SECRET`) **otomatik tanınır**!

---

## Adım 4: 3 Gizli Değeri Yapıştır ve Yayınla

Render ekranında senden boş bırakılan **3 gizli alan** istenecek (hiçbiri GitHub reposunda açıkça tutulmaz):

1. **`DATABASE_URL`** → Adım 1'de Neon'dan kopyaladığın `postgresql://...` adresini yapıştır.
2. **`GEMINI_API_KEY`** → Adım 2'de Google AI Studio'dan kopyaladığın `AIza...` anahtarını yapıştır.
3. **`INVITE_CODE`** → Yalnızca senin ve davet ettiğin arkadaşlarının bileceği özel bir davet kodu yaz (örneğin `MUSTAFA2026` gibi; sonradan uygulama içindeki Admin panelinden de tek tıkla değiştirebilirsin).
4. En alttaki **Apply** (veya **Create Blueprint**) butonuna bas.

İlk kurulum yaklaşık **3–5 dakika** sürer. Üstte yeşil **"Live"** yazısını görünce hemen üstündeki **`https://kalori-takip-xxxx.onrender.com`** linkine tıkla!

---

## Adım 5: Kurucu Hesabını Aç, WhatsApp'tan Davet Et ve iPhone'a Ekle!

### 1. Kurucu (Admin) Hesabını Oluştur
- Açılan `https://...onrender.com` adresinde seni **"Kurucu Hesabını Aktifleştir (Admin)"** ekranı karşılar.
- Kullanıcı adını (`mustafa`), adını ve şifreni belirle → **Aktifleştir**. Artık uygulamanın yöneticisisin!

### 2. Kız Arkadaşına ve Arkadaşlarına WhatsApp Davet Linki Gönder
- Uygulamada **Ayarlar → Arkadaş & Davet Yönetimi** bölümüne gir.
- **"WhatsApp Davet Linkini Kopyala"** butonuna dokun — senin için otomatik şuna benzer bir link kopyalar:
  ```text
  https://kalori-takip-xxxx.onrender.com/?davet=<DAVET-KODUN>
  ```
- Bu linki WhatsApp'tan kız arkadaşına ve 10–20 arkadaşına gönder!
- Linke tıklayan herkes doğrudan **"Kayıt Ol"** ekranında davet kodu **otomatik dolu** şekilde açılır; 10 saniyede kendi kullanıcı adı ve şifresiyle kaydolup tamamen kendine özel hesabına girer.

### 3. iPhone (ve Android) Ana Ekrana Uygulama Gibi Ekle (PWA)
Hem sen hem arkadaşların şu 3 adımı yapınca gerçek iOS/Android uygulaması gibi tam ekran açılır:
- **iPhone (Safari):** Linki **Safari**'de aç → alttaki **Paylaş (kare + yukarı ok)** → **"Ana Ekrana Ekle"** → **Ekle**.
- **Android (Chrome):** Linki **Chrome**'da aç → sağ üst **⋮ Menü** → **"Ana ekrana ekle / Uygulamayı yükle"**.

---

## Sık Sorulanlar & İpuçları

### Ücretsiz Render'da "ilk açılışta 30 saniye bekleme" olursa?
Render'ın ücretsiz planı 15 dakika kimse girmezse sunucuyu uyutur; ilk kişi girdiğinde ~20–30 saniyede kendiliğinden uyanır (hiçbir veri kaybolmaz, veritabanı Neon'da hep canlıdır).
- **Hiç uyumasın (0 saniye bekleme) istersen:**
  - Projedeki hazır **`railway.json`** (Railway.app — ayda ~$5 krediyle hiç uyumaz) veya **`fly.toml`** (Fly.io — `auto_stop_machines = "off"`, Frankfurt bölgesi) dosyaları doğrudan kullanıma hazırdır.

### Kendi Bilgisayarımda `.env` ile Gemini / Çoklu Kullanıcı Testi
Bilgisayarında `baslat.bat` ile çalışırken de `.env` kullanabilirsin:
1. Proje kökündeki `.env.example` dosyasını `.env` adıyla kopyala.
2. İçine istersen `AI_PROVIDER=gemini` ve `GEMINI_API_KEY=...` yaz.
3. `baslat.bat` açıldığında `.env` dosyasını otomatik ve gizlice yükler (değerleri ekrana asla basmaz, `.gitignore` sayesinde Git'e asla girmez).

### Arkadaş Kotası ve Yönetim
- **Ayarlar → Arkadaş & Davet Yönetimi** ekranından:
  - Davet kodunu istediğin zaman değiştirebilirsin (eski linkle yeni kayıt kapanır).
  - Arkadaşların günlük AI Koç mesaj limitini (varsayılan `40 mesaj/gün`) artırıp azaltabilirsin (Admin için sınırsızdır).
  - Şifresini unutan arkadaşının şifresini sıfırlayabilir veya hesap silebilirsin.
