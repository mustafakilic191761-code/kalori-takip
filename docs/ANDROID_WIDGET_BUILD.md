# Kalori Takip — Android Native Widget & APK Derleme Rehberi

Bu klasör (`mobile/android-widget/`), web/Render dağıtımını hiç etkilemeden **Kalori Takip** uygulamasını yerel bir Android `.apk` dosyasına dönüştürmek ve Android **Ana Ekran + Kilit Ekranı** üzerinde canlı kalan kalori/protein/takviye widget'ı göstermek için hazır şablonları içerir.

> **Kodsuz Hızlı Alternatif (KWGT):** APK derlemek istemiyorsanız, Google Play'den **KWGT** kurup uygulama içi **Ayarlar → Canlı Widget Merkezi**'nden kopyaladığınız `/api/widget/summary?wt=...` JSON URL'sini doğrudan `$wg("URL", json, .lockscreen_line)$` formülüyle ekleyebilirsiniz.

---

## 1. Gereksinimler
- **Node.js 20+**
- **Android Studio** (Android SDK 34+ ve JDK 17)
- Kalori Takip içinde **Ayarlar → Kilit Ekranı & Ana Ekran Canlı Widget'ı** bölümünden kopyalanan kişisel **Canlı JSON URL** (`https://kalori-takip-qrcp.onrender.com/api/widget/summary?wt=...`)

---

## 2. Capacitor Android Projesini Oluşturma

```powershell
cd C:\Users\LENOVO\AndroidStudioProjects\kalori-takip\mobile\android-widget
npm init -y
npm install @capacitor/core @capacitor/cli @capacitor/android
npx cap add android
```

> Eğer bulut yerine gömülü yerel bundle (`frontend/dist`) paketlemek isterseniz önce `frontend` içinde `npm run build` çalıştırın ve `capacitor.config.ts` içindeki `server.url` satırını kaldırıp `npx cap sync android` yapın.

---

## 3. Yerel Widget Dosyalarını Android Projesine Kopyalama

1. `KaloriWidgetProvider.kt` dosyasını şu dizine kopyalayın:
   `android/app/src/main/java/com/kaloritakip/app/widget/KaloriWidgetProvider.kt`
   - İçindeki `DEFAULT_SUMMARY_URL` sabitine kendi canlı JSON URL'nizi yapıştırabilirsiniz.
2. `widget_kalori.xml` dosyasını şuraya kopyalayın:
   `android/app/src/main/res/layout/widget_kalori.xml`
3. `widget_info.xml` dosyasını şuraya kopyalayın:
   `android/app/src/main/res/xml/widget_info.xml`
4. `android/app/src/main/AndroidManifest.xml` içinde `<application>` etiketinin içine şu `<receiver>` bloğunu ekleyin (ve üstte `INTERNET` izninin olduğundan emin olun):

```xml
<uses-permission android:name="android.permission.INTERNET" />

<receiver
    android:name=".widget.KaloriWidgetProvider"
    android:exported="true">
    <intent-filter>
        <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
        <action android:name="com.kaloritakip.app.widget.ACTION_REFRESH" />
    </intent-filter>
    <meta-data
        android:name="android.appwidget.provider"
        android:resource="@xml/widget_info" />
</receiver>
```

---

## 4. Android Studio ile `.apk` Üretme ve Telefona Kurma

1. Android projesini Android Studio'da açın:
   ```powershell
   npx cap open android
   ```
2. Üst menüden **Build → Build Bundle(s) / APK(s) → Build APK(s)** seçin.
3. Üretilen APK dosyası şurada oluşur:
   `android/app/build/outputs/apk/debug/app-debug.apk`
4. `.apk` dosyasını telefonunuza aktarıp kurun (veya USB kablo ile Android Studio'dan **Run ▶** deyin).
5. Kurulum sonrası telefon ana ekranına uzun basıp **Widget'lar → Kalori Takip** widget'ını ekrana yerleştirin. Saat ikonuna (`--:-- ↻`) dokunduğunuzda veriler anında yenilenir, karta dokunduğunuzda uygulama açılır.
