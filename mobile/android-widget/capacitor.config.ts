import type { CapacitorConfig } from '@capacitor/cli';

/**
 * Kalori Takip — Capacitor Android APK Yapılandırması
 *
 * Varsayılan olarak canlı bulut sunucusuna (Render) bağlanır.
 * Çevrimdışı gömülü bundle (frontend/dist) kullanmak isterseniz
 * `server.url` satırını kaldırıp `npm run build && npx cap sync android` çalıştırın.
 */
const config: CapacitorConfig = {
  appId: 'com.kaloritakip.app',
  appName: 'Kalori Takip',
  webDir: '../../frontend/dist',
  server: {
    url: process.env.CAP_SERVER_URL || 'https://kalori-takip-qrcp.onrender.com',
    cleartext: false,
    androidScheme: 'https',
  },
  android: {
    allowMixedContent: false,
    backgroundColor: '#09090b',
  },
};

export default config;
