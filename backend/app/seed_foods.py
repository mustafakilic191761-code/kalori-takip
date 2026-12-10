"""Seed 505+ core Turkish foods + 3,000+ extended foods_catalog_tr.json (market, pastane, esnaf, chain)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.utils import normalize_tr, now_iso

logger = logging.getLogger(__name__)
_CATALOG_JSON_PATH = Path(__file__).resolve().parent / "data" / "foods_catalog_tr.json"
_MERGED_CACHE: tuple[float, list[tuple[Any, ...]]] | None = None

# Tuple schema:
# (name, brand, market_tag, category, cal, pro, carb, fat, fiber, sodium_mg, default_state, cooked_ratio, unit_name, unit_grams, is_favorite)
SEED_FOODS: list[tuple] = [
    # ==================== ET & TAVUK (Çiğ varsayılan!) ====================
    ("Tavuk Göğsü (Derisiz, Çiğ)", "Banvit / Erpiliç", "Migros", "Et & Tavuk", 114, 23.1, 0.0, 1.9, 0.0, 65, "raw", 0.75, "fileto", 200, 1),
    ("Tavuk Göğsü (BİM Poşet, Çiğ)", "Lezita / Beypiliç", "BİM", "Et & Tavuk", 114, 23.0, 0.0, 2.0, 0.0, 68, "raw", 0.75, "porsiyon", 200, 0),
    ("Tavuk Göğsü (A101, Çiğ)", "Şenpiliç / Erpiliç", "A101", "Et & Tavuk", 115, 23.0, 0.0, 2.0, 0.0, 68, "raw", 0.75, "porsiyon", 200, 0),
    ("Tavuk Bonfile (Çiğ)", "Gedik / Banvit", "CarrefourSA", "Et & Tavuk", 112, 23.5, 0.0, 1.5, 0.0, 62, "raw", 0.75, "porsiyon", 180, 0),
    ("Tavuk İncik (Derisiz, Çiğ)", "Erpiliç", "BİM", "Et & Tavuk", 145, 19.6, 0.0, 7.2, 0.0, 82, "raw", 0.74, "adet", 120, 0),
    ("Tavuk But (Derisiz, Çiğ)", "Banvit", "Migros", "Et & Tavuk", 155, 19.2, 0.0, 8.5, 0.0, 84, "raw", 0.74, "adet", 150, 0),
    ("Tavuk But (Derili, Çiğ)", "Erpiliç", "A101", "Et & Tavuk", 211, 17.3, 0.0, 15.5, 0.0, 80, "raw", 0.72, "adet", 170, 0),
    ("Tavuk Kanat (Çiğ)", "Banvit", "Migros", "Et & Tavuk", 203, 18.3, 0.0, 14.0, 0.0, 82, "raw", 0.72, "adet", 70, 0),
    ("Tavuk Kıyma (Yağsız, Çiğ)", "Banvit", "Migros", "Et & Tavuk", 132, 21.5, 0.0, 4.8, 0.0, 70, "raw", 0.76, "porsiyon", 150, 0),
    ("Tavuk Ciğeri (Çiğ)", "Erpiliç", "CarrefourSA", "Et & Tavuk", 119, 17.0, 0.7, 4.8, 0.0, 71, "raw", 0.75, "porsiyon", 150, 0),
    ("Hindi Göğsü (Çiğ)", "Bolca Hindi", "Migros", "Et & Tavuk", 111, 23.7, 0.1, 1.3, 0.0, 58, "raw", 0.75, "porsiyon", 200, 1),
    ("Hindi Kıyma (Yağsız, Çiğ)", "Bolca Hindi", "CarrefourSA", "Et & Tavuk", 135, 22.0, 0.0, 4.9, 0.0, 68, "raw", 0.76, "porsiyon", 150, 0),
    ("Hindi Füme", "Pınar / Polonez", "Migros", "Et & Tavuk", 104, 19.5, 1.5, 2.0, 0.0, 980, "cooked", 1.0, "dilim", 20, 0),
    ("Dana Kıyma (%5 Yağlı, Çiğ)", "Kasap / Uzman Kasap", "Migros", "Et & Tavuk", 137, 21.4, 0.0, 5.0, 0.0, 66, "raw", 0.75, "porsiyon", 150, 1),
    ("Dana Kıyma (%10 Yağlı, Çiğ)", "Kasap / Kombinet", "BİM", "Et & Tavuk", 176, 20.0, 0.0, 10.0, 0.0, 68, "raw", 0.74, "porsiyon", 150, 0),
    ("Dana Kıyma (%15 Yağlı, Çiğ)", "Kasap / A101", "A101", "Et & Tavuk", 215, 18.8, 0.0, 15.0, 0.0, 70, "raw", 0.72, "porsiyon", 150, 0),
    ("Dana Bonfile (Çiğ)", "Uzman Kasap", "Migros", "Et & Tavuk", 148, 22.0, 0.0, 6.2, 0.0, 58, "raw", 0.74, "porsiyon", 200, 1),
    ("Dana Antrikot (Çiğ)", "Uzman Kasap", "CarrefourSA", "Et & Tavuk", 215, 19.5, 0.0, 15.0, 0.0, 60, "raw", 0.73, "porsiyon", 200, 0),
    ("Dana Kuşbaşı (Yağsız, Çiğ)", "Kasap", "BİM", "Et & Tavuk", 143, 21.8, 0.0, 5.8, 0.0, 62, "raw", 0.74, "porsiyon", 150, 0),
    ("Dana Biftek (Yağsız, Çiğ)", "Kasap", "Migros", "Et & Tavuk", 145, 22.0, 0.0, 6.0, 0.0, 60, "raw", 0.74, "porsiyon", 180, 0),
    ("Dana Ciğeri (Çiğ)", "Kasap", "CarrefourSA", "Et & Tavuk", 135, 20.4, 3.9, 3.6, 0.0, 69, "raw", 0.76, "porsiyon", 150, 0),
    ("Kuzu Kuşbaşı (Çiğ)", "Kasap", "Migros", "Et & Tavuk", 228, 17.5, 0.0, 17.2, 0.0, 65, "raw", 0.73, "porsiyon", 150, 0),
    ("Kuzu Pirzola (Çiğ)", "Kasap", "CarrefourSA", "Et & Tavuk", 256, 17.0, 0.0, 20.5, 0.0, 64, "raw", 0.72, "adet", 70, 0),
    ("Dana Sucuk (Fermente)", "Emin / Cumhuriyet", "BİM", "Et & Tavuk", 355, 18.0, 2.0, 30.5, 0.0, 1450, "raw", 0.85, "dilim", 15, 0),
    ("Pastırma (Çemensiz)", "Namet / Şahin", "Migros", "Et & Tavuk", 218, 34.0, 1.5, 8.2, 0.0, 2100, "cooked", 1.0, "dilim", 15, 0),
    ("Kavurma (Dana, Paket)", "Emin / Namet", "BİM", "Et & Tavuk", 342, 23.0, 0.5, 27.5, 0.0, 880, "cooked", 1.0, "porsiyon", 100, 0),

    # ==================== BALIK & DENİZ ÜRÜNLERİ ====================
    ("Ton Balığı (Suda / Light, Süzülmüş)", "Dardanel / Derya", "BİM", "Balık & Deniz Ürünleri", 108, 25.0, 0.0, 0.8, 0.0, 360, "cooked", 1.0, "kutu", 112, 1),
    ("Ton Balığı (Ayçiçek Yağlı, Süzülmüş)", "Dardanel / Wawa", "A101", "Balık & Deniz Ürünleri", 198, 24.0, 0.0, 11.0, 0.0, 410, "cooked", 1.0, "kutu", 112, 0),
    ("Ton Balığı (Zeytinyağlı, Süzülmüş)", "Dardanel", "Migros", "Balık & Deniz Ürünleri", 205, 24.5, 0.0, 11.8, 0.0, 390, "cooked", 1.0, "kutu", 112, 0),
    ("Somon Fileto (Norveç, Çiğ)", "Migros / Carrefour", "Migros", "Balık & Deniz Ürünleri", 208, 20.4, 0.0, 13.4, 0.0, 59, "raw", 0.80, "fileto", 180, 1),
    ("Hamsi (Temizlenmiş, Çiğ)", "Balıkçı / Karadeniz", "Genel", "Balık & Deniz Ürünleri", 131, 20.3, 0.0, 4.8, 0.0, 104, "raw", 0.78, "porsiyon", 200, 0),
    ("Levrek Fileto (Çiğ)", "Migros", "Migros", "Balık & Deniz Ürünleri", 105, 19.2, 0.0, 2.5, 0.0, 72, "raw", 0.78, "fileto", 180, 0),
    ("Çipura Fileto (Çiğ)", "CarrefourSA", "CarrefourSA", "Balık & Deniz Ürünleri", 115, 19.8, 0.0, 3.5, 0.0, 70, "raw", 0.78, "fileto", 180, 0),
    ("Uskumru Fileto (Çiğ)", "Balıkçı", "Genel", "Balık & Deniz Ürünleri", 205, 18.6, 0.0, 13.9, 0.0, 90, "raw", 0.78, "fileto", 160, 0),
    ("Palamut (Çiğ)", "Balıkçı", "Genel", "Balık & Deniz Ürünleri", 168, 21.0, 0.0, 9.0, 0.0, 82, "raw", 0.78, "dilim", 180, 0),
    ("Alabalık (Çiğ)", "Migros", "Migros", "Balık & Deniz Ürünleri", 141, 20.5, 0.0, 6.2, 0.0, 56, "raw", 0.78, "adet", 220, 0),
    ("Karides (Ayıklanmış, Çiğ)", "Dardanel / Superfresh", "Migros", "Balık & Deniz Ürünleri", 85, 20.1, 0.2, 0.5, 0.0, 119, "raw", 0.76, "porsiyon", 150, 0),
    ("Sardalya Konserve (Süzülmüş)", "Dardanel", "CarrefourSA", "Balık & Deniz Ürünleri", 208, 24.6, 0.0, 11.5, 0.0, 440, "cooked", 1.0, "kutu", 90, 0),

    # ==================== YUMURTA & SÜT ÜRÜNLERİ ====================
    ("Yumurta (Tam, Orta/Büyük Boy)", "BiliBili / Gezen Tavuk", "BİM", "Yumurta & Süt Ürünleri", 147, 12.6, 0.7, 10.0, 0.0, 140, "raw", 1.0, "adet", 60, 1),
    ("Yumurta Beyazı (Sadece Akı)", "Genel", "Genel", "Yumurta & Süt Ürünleri", 52, 10.9, 0.7, 0.2, 0.0, 166, "raw", 1.0, "adet akı", 33, 1),
    ("Pastörize Sıvı Yumurta Akı", "Likit / İpek", "Migros", "Yumurta & Süt Ürünleri", 48, 10.5, 0.8, 0.1, 0.0, 165, "raw", 1.0, "100 ml", 100, 0),
    ("Lor Peyniri (Börek/Tuzsuz, Yarım Yağlı)", "Aknaz / Yörsan", "BİM", "Yumurta & Süt Ürünleri", 118, 16.5, 2.5, 4.5, 0.0, 160, "raw", 1.0, "porsiyon", 100, 1),
    ("Lor Peyniri (Yağsız Sporcu Tipi)", "Peynes / Ahir", "A101", "Yumurta & Süt Ürünleri", 92, 17.5, 2.8, 1.2, 0.0, 140, "raw", 1.0, "porsiyon", 100, 0),
    ("Lor Peyniri (Sütaş / Muratbey)", "Sütaş", "Migros", "Yumurta & Süt Ürünleri", 145, 15.8, 2.2, 8.0, 0.0, 320, "raw", 1.0, "porsiyon", 100, 0),
    ("Süzme Yoğurt (Tam Yağlı)", "Dost / Kerem", "BİM", "Yumurta & Süt Ürünleri", 112, 6.2, 4.5, 7.5, 0.0, 55, "raw", 1.0, "yemek kaşığı", 30, 0),
    ("Süzme Yoğurt (Yarım Yağlı / Light)", "Sütaş / İçim", "Migros", "Yumurta & Süt Ürünleri", 78, 7.2, 5.0, 3.0, 0.0, 52, "raw", 1.0, "kase", 150, 1),
    ("Klasik Yoğurt (Yarım Yağlı)", "Dost / Birşah", "BİM", "Yumurta & Süt Ürünleri", 56, 3.8, 4.7, 2.0, 0.0, 50, "raw", 1.0, "kase", 200, 1),
    ("Klasik Yoğurt (Tam Yağlı)", "Sütaş / Birşah", "A101", "Yumurta & Süt Ürünleri", 66, 3.6, 4.6, 3.5, 0.0, 48, "raw", 1.0, "kase", 200, 0),
    ("Quark Sade (Yüksek Protein)", "Sek Quark", "Migros", "Yumurta & Süt Ürünleri", 78, 10.2, 4.2, 2.0, 0.0, 45, "raw", 1.0, "kutu", 165, 1),
    ("Yüksek Protein Yoğurt / Skyr", "İçim Fit / Pınar Protein", "Migros", "Yumurta & Süt Ürünleri", 65, 10.0, 4.5, 0.5, 0.0, 45, "raw", 1.0, "kutu", 150, 0),
    ("Ayran (Klasik)", "Dost / Sütaş", "BİM", "Yumurta & Süt Ürünleri", 37, 2.0, 2.5, 2.0, 0.0, 260, "raw", 1.0, "bardak", 200, 1),
    ("Ayran (Yağsız / Light)", "Eker / Sütaş", "Migros", "Yumurta & Süt Ürünleri", 26, 2.1, 2.6, 0.6, 0.0, 250, "raw", 1.0, "bardak", 200, 0),
    ("Süt (Yarım Yağlı %1.5)", "Dost / Birşah", "BİM", "Yumurta & Süt Ürünleri", 46, 3.2, 4.8, 1.5, 0.0, 44, "raw", 1.0, "su bardağı", 200, 1),
    ("Süt (Tam Yağlı %3)", "Sütaş / Pınar", "Migros", "Yumurta & Süt Ürünleri", 61, 3.1, 4.7, 3.2, 0.0, 43, "raw", 1.0, "su bardağı", 200, 0),
    ("Süt (Yağsız / Light %0.1)", "Pınar / İçim", "Migros", "Yumurta & Süt Ürünleri", 34, 3.3, 4.9, 0.1, 0.0, 45, "raw", 1.0, "su bardağı", 200, 0),
    ("Laktozsuz Süt (Yarım Yağlı)", "Dost / İçim", "BİM", "Yumurta & Süt Ürünleri", 45, 3.1, 4.8, 1.5, 0.0, 45, "raw", 1.0, "su bardağı", 200, 0),
    ("Badem Sütü (Şekersiz)", "Alpro / Nilky", "Migros", "Yumurta & Süt Ürünleri", 15, 0.5, 0.2, 1.2, 0.3, 55, "raw", 1.0, "su bardağı", 200, 0),
    ("Kefir (Sade)", "Dost / Altınkılıç", "BİM", "Yumurta & Süt Ürünleri", 52, 3.0, 4.2, 2.5, 0.0, 46, "raw", 1.0, "su bardağı", 200, 0),
    ("Kaşar Peyniri (Taze)", "Aknaz / Ahir", "BİM", "Yumurta & Süt Ürünleri", 342, 25.0, 1.8, 26.0, 0.0, 720, "raw", 1.0, "dilim", 30, 0),
    ("Kaşar Peyniri (Light / Az Yağlı)", "Pınar / Sütaş", "Migros", "Yumurta & Süt Ürünleri", 252, 29.0, 2.2, 14.0, 0.0, 680, "raw", 1.0, "dilim", 30, 0),
    ("Beyaz Peynir (Tam Yağlı)", "Aknaz / Sütaş", "BİM", "Yumurta & Süt Ürünleri", 275, 17.5, 1.5, 22.0, 0.0, 950, "raw", 1.0, "dilim", 30, 0),
    ("Beyaz Peynir (Az Yağlı / Light)", "Pınar / Ekici", "Migros", "Yumurta & Süt Ürünleri", 178, 19.5, 2.0, 10.0, 0.0, 780, "raw", 1.0, "dilim", 30, 1),
    ("Süzme Peynir (Beyaz)", "Ekici / İçim", "A101", "Yumurta & Süt Ürünleri", 242, 13.5, 2.8, 19.5, 0.0, 750, "raw", 1.0, "dilim", 30, 0),
    ("Labne Peyniri", "Kerem / Pınar", "BİM", "Yumurta & Süt Ürünleri", 205, 5.8, 3.5, 18.5, 0.0, 280, "raw", 1.0, "yemek kaşığı", 20, 0),
    ("Cottage Cheese / Çökelek", "Yörsan / Pınar", "Migros", "Yumurta & Süt Ürünleri", 98, 13.0, 3.4, 3.5, 0.0, 340, "raw", 1.0, "porsiyon", 100, 0),
    ("Tulum Peyniri (İzmir / Erzincan)", "Bozbeyi / Carrefour", "CarrefourSA", "Yumurta & Süt Ürünleri", 328, 22.0, 1.5, 26.0, 0.0, 1150, "raw", 1.0, "dilim", 30, 0),
    ("Hellim Peyniri", "Muratbey / Pınar", "Migros", "Yumurta & Süt Ürünleri", 315, 23.0, 2.0, 24.0, 0.0, 1100, "raw", 1.0, "dilim", 35, 0),

    # ==================== TAHIL & BAKLİYAT (Çiğ varsayılan!) ====================
    ("Baldo Pirinç (Çiğ)", "Efsane / Yayla", "BİM", "Tahıl & Bakliyat", 356, 6.8, 79.5, 0.6, 1.3, 4, "raw", 2.8, "su bardağı (çiğ)", 170, 1),
    ("Basmati Pirinç (Çiğ)", "Yayla / Duru", "Migros", "Tahıl & Bakliyat", 352, 8.2, 77.5, 0.7, 1.6, 5, "raw", 2.8, "su bardağı (çiğ)", 170, 1),
    ("Osmancık Pirinç (Çiğ)", "Ovadan / Efsane", "A101", "Tahıl & Bakliyat", 355, 6.9, 79.0, 0.7, 1.3, 4, "raw", 2.8, "su bardağı (çiğ)", 170, 0),
    ("Yasemin (Jasmine) Pirinç (Çiğ)", "Yayla", "Migros", "Tahıl & Bakliyat", 356, 7.0, 79.2, 0.6, 1.2, 4, "raw", 2.8, "porsiyon", 100, 0),
    ("Esmer / Kepekli Pirinç (Çiğ)", "Yayla / Reis", "CarrefourSA", "Tahıl & Bakliyat", 362, 7.5, 76.0, 2.7, 3.5, 7, "raw", 2.6, "porsiyon", 100, 0),
    ("Pilavlık Bulgur (Çiğ)", "Efsane / Duru", "BİM", "Tahıl & Bakliyat", 342, 12.3, 71.0, 1.3, 12.5, 17, "raw", 2.6, "porsiyon", 100, 1),
    ("İnce / Köftelik Bulgur (Çiğ)", "Duru / Ovadan", "A101", "Tahıl & Bakliyat", 342, 12.2, 71.2, 1.3, 12.0, 17, "raw", 2.5, "porsiyon", 100, 0),
    ("Yulaf Ezmesi (İnce / Klasik)", "Eti Lifalif / Kelly's", "Migros", "Tahıl & Bakliyat", 374, 13.0, 61.5, 6.8, 10.2, 5, "raw", 3.0, "yemek kaşığı", 10, 1),
    ("Yulaf Ezmesi (BİM / A101)", "Hasata / Kelly's", "BİM", "Tahıl & Bakliyat", 370, 12.6, 61.0, 6.9, 10.0, 6, "raw", 3.0, "porsiyon", 60, 0),
    ("Pirinç Unu (Cream of Rice, Çiğ)", "Dr. Oetker / Bağdat", "Migros", "Tahıl & Bakliyat", 362, 6.0, 80.1, 1.4, 2.4, 2, "raw", 4.0, "porsiyon", 50, 1),
    ("Makarna (Klasik Durum Buğdayı, Çiğ)", "Cardella / Barilla", "BİM", "Tahıl & Bakliyat", 358, 12.2, 72.5, 1.5, 3.0, 6, "raw", 2.4, "porsiyon", 100, 1),
    ("Tam Buğday Makarna (Çiğ)", "Barilla / Filiz", "Migros", "Tahıl & Bakliyat", 348, 13.5, 66.0, 2.4, 8.5, 8, "raw", 2.4, "porsiyon", 100, 0),
    ("Mercimek / Yüksek Protein Makarna (Çiğ)", "Barilla / Pastavilla", "CarrefourSA", "Tahıl & Bakliyat", 346, 24.0, 54.0, 2.0, 7.8, 10, "raw", 2.3, "porsiyon", 100, 0),
    ("Erişte (Ev Yapımı, Çiğ)", "Genel", "Ev Yemeği", "Tahıl & Bakliyat", 368, 13.5, 70.0, 3.2, 3.2, 45, "raw", 2.3, "porsiyon", 100, 0),
    ("Şehriye (Arpa / Tel, Çiğ)", "Cardella / Ankara", "A101", "Tahıl & Bakliyat", 358, 12.0, 73.0, 1.4, 2.8, 6, "raw", 2.5, "yemek kaşığı", 15, 0),
    ("Kuskus (Çiğ)", "Filiz / Ankara", "Migros", "Tahıl & Bakliyat", 360, 12.5, 73.5, 1.2, 3.5, 8, "raw", 2.5, "porsiyon", 80, 0),
    ("Kinoa (Çiğ)", "Yayla / Duru", "Migros", "Tahıl & Bakliyat", 368, 14.1, 64.2, 6.1, 7.0, 5, "raw", 2.8, "porsiyon", 80, 0),
    ("Karabuğday (Greçka, Çiğ)", "Yayla / Reis", "Migros", "Tahıl & Bakliyat", 343, 13.2, 71.5, 3.4, 10.0, 1, "raw", 2.7, "porsiyon", 80, 0),
    ("Kırmızı Mercimek (Çiğ)", "Saban / Yayla", "BİM", "Tahıl & Bakliyat", 346, 24.6, 56.5, 1.2, 10.8, 7, "raw", 2.7, "porsiyon", 80, 1),
    ("Yeşil Mercimek (Çiğ)", "Saban / Ovadan", "A101", "Tahıl & Bakliyat", 340, 24.0, 55.0, 1.1, 11.5, 6, "raw", 2.7, "porsiyon", 80, 0),
    ("Nohut (Kuru, Çiğ)", "Saban / Reis", "BİM", "Tahıl & Bakliyat", 364, 19.3, 60.6, 6.0, 17.4, 24, "raw", 2.4, "porsiyon", 80, 0),
    ("Haşlanmış Nohut (Konserve, Süzülmüş)", "Çokça / Tat", "A101", "Tahıl & Bakliyat", 152, 8.2, 24.0, 2.5, 7.0, 260, "cooked", 1.0, "porsiyon", 100, 0),
    ("Kuru Fasulye (Dermason, Çiğ)", "Saban / Yayla", "BİM", "Tahıl & Bakliyat", 335, 22.3, 56.0, 1.5, 15.2, 16, "raw", 2.5, "porsiyon", 80, 0),
    ("Haşlanmış Kuru Fasulye (Konserve)", "Tat / Yayla", "Migros", "Tahıl & Bakliyat", 128, 8.5, 21.0, 0.6, 6.4, 240, "cooked", 1.0, "porsiyon", 100, 0),
    ("Barbunya (Kuru, Çiğ)", "Reis / Yayla", "Migros", "Tahıl & Bakliyat", 338, 21.5, 57.0, 1.4, 15.0, 15, "raw", 2.5, "porsiyon", 80, 0),
    ("Börülce (Kuru, Çiğ)", "Yayla", "CarrefourSA", "Tahıl & Bakliyat", 336, 23.5, 58.0, 1.3, 10.6, 16, "raw", 2.5, "porsiyon", 80, 0),
    ("İrmik (Çiğ)", "Efsane / Pastavilla", "BİM", "Tahıl & Bakliyat", 360, 12.7, 72.8, 1.1, 3.9, 1, "raw", 3.2, "porsiyon", 50, 0),
    ("Mısır Gevreği (Şekersiz Sade)", "Kellogg's / Kelly's", "Migros", "Tahıl & Bakliyat", 372, 7.5, 83.0, 0.9, 3.0, 480, "raw", 1.0, "porsiyon", 40, 0),
    ("Pirinç Patlağı (Sade)", "Eti Gong / Wasa", "Migros", "Tahıl & Bakliyat", 386, 8.0, 81.5, 2.8, 2.5, 210, "raw", 1.0, "adet", 9, 1),
    ("Patates (Çiğ, Soyulmuş)", "Manav / Pazar", "Genel", "Tahıl & Bakliyat", 77, 2.0, 17.5, 0.1, 2.2, 6, "raw", 0.92, "orta boy", 180, 1),
    ("Tatlı Patates (Çiğ)", "Migros / Manav", "Migros", "Tahıl & Bakliyat", 86, 1.6, 20.1, 0.1, 3.0, 55, "raw", 0.90, "orta boy", 180, 1),
    ("Haşlanmış Mısır (Tane)", "Çokça / Superfresh", "A101", "Tahıl & Bakliyat", 96, 3.4, 21.0, 1.2, 2.4, 15, "cooked", 1.0, "porsiyon", 100, 0),

    # ==================== EKMEK & HAMUR İŞİ ====================
    ("Tam Buğday Ekmeği", "Uno / Nimet", "A101", "Ekmek & Hamur İşi", 242, 9.2, 43.5, 2.6, 6.8, 430, "cooked", 1.0, "dilim", 30, 1),
    ("Çok Tahıllı Ekmek", "Uno Premium", "Migros", "Ekmek & Hamur İşi", 254, 10.0, 42.0, 4.2, 7.2, 440, "cooked", 1.0, "dilim", 30, 0),
    ("Çavdar Ekmeği", "Uno / Fırın", "Migros", "Ekmek & Hamur İşi", 240, 8.5, 45.0, 2.2, 6.5, 460, "cooked", 1.0, "dilim", 32, 0),
    ("Beyaz Ekmek (Somun)", "Fırın", "Genel", "Ekmek & Hamur İşi", 265, 8.5, 52.0, 2.0, 2.4, 490, "cooked", 1.0, "dilim", 25, 0),
    ("Ekşi Mayalı Köy Ekmeği", "Fırın / Migros", "Migros", "Ekmek & Hamur İşi", 252, 9.0, 49.0, 1.6, 3.8, 450, "cooked", 1.0, "dilim", 40, 0),
    ("Lavaş (Tam Buğday)", "Nimet / Uno", "BİM", "Ekmek & Hamur İşi", 278, 9.2, 49.5, 4.2, 5.5, 520, "cooked", 1.0, "adet", 60, 1),
    ("Lavaş (Klasik Beyaz Tortilla)", "Nimet / Unlüx", "A101", "Ekmek & Hamur İşi", 295, 8.0, 53.0, 5.4, 2.6, 560, "cooked", 1.0, "adet", 60, 0),
    ("Wasa Gevrek Ekmek (Original)", "Wasa", "Migros", "Ekmek & Hamur İşi", 336, 9.5, 62.0, 1.5, 19.0, 380, "cooked", 1.0, "dilim", 10, 0),
    ("Simit (Sokak / Fırın)", "Fırın", "Dışarıda", "Ekmek & Hamur İşi", 315, 10.2, 56.0, 5.5, 3.2, 540, "cooked", 1.0, "adet", 100, 0),
    ("Poğaça (Peynirli)", "Fırın / Pastane", "Dışarıda", "Ekmek & Hamur İşi", 355, 8.8, 41.0, 17.5, 2.0, 620, "cooked", 1.0, "adet", 85, 0),
    ("Poğaça (Sade / Patatesli)", "Pastane", "Dışarıda", "Ekmek & Hamur İşi", 362, 7.2, 45.0, 17.0, 2.0, 560, "cooked", 1.0, "adet", 85, 0),
    ("Açma (Sade)", "Pastane", "Dışarıda", "Ekmek & Hamur İşi", 378, 7.6, 44.5, 19.0, 1.8, 520, "cooked", 1.0, "adet", 90, 0),
    ("Su Böreği (Peynirli)", "Pastane / Ev", "Dışarıda", "Ekmek & Hamur İşi", 285, 10.5, 31.0, 13.2, 1.4, 650, "cooked", 1.0, "dilim", 120, 0),
    ("Kol Böreği (Kıymalı / Peynirli)", "Börekçi", "Dışarıda", "Ekmek & Hamur İşi", 320, 9.8, 34.0, 16.0, 1.6, 680, "cooked", 1.0, "porsiyon", 150, 0),
    ("Sigara Böreği (Kızartma, Peynirli)", "Ev / Börekçi", "Ev Yemeği", "Ekmek & Hamur İşi", 338, 9.2, 30.0, 20.0, 1.3, 620, "cooked", 1.0, "adet", 30, 0),
    ("Gözleme (Peynirli)", "Dışarıda", "Dışarıda", "Ekmek & Hamur İşi", 268, 9.5, 34.0, 10.5, 2.0, 590, "cooked", 1.0, "adet", 180, 0),
    ("Ramazan Pidesi", "Fırın", "Genel", "Ekmek & Hamur İşi", 272, 8.8, 53.0, 2.4, 2.3, 510, "cooked", 1.0, "dilim", 50, 0),

    # ==================== YAĞ & KURUYEMİŞ ====================
    ("Zeytinyağı (Naturel Sızma)", "Komili / Sırım", "BİM", "Yağ & Kuruyemiş", 884, 0.0, 0.0, 100.0, 0.0, 0, "raw", 1.0, "yemek kaşığı", 10, 1),
    ("Tereyağı (Klasik)", "Pervin / Sütaş", "BİM", "Yağ & Kuruyemiş", 717, 0.9, 0.1, 81.1, 0.0, 12, "raw", 1.0, "tatlı kaşığı", 10, 0),
    ("Hindistan Cevizi Yağı", "The LifeCo / Migros", "Migros", "Yağ & Kuruyemiş", 892, 0.0, 0.0, 99.1, 0.0, 0, "raw", 1.0, "tatlı kaşığı", 10, 0),
    ("Ayçiçek Yağı", "Sole / Yudum", "BİM", "Yağ & Kuruyemiş", 884, 0.0, 0.0, 100.0, 0.0, 0, "raw", 1.0, "yemek kaşığı", 10, 0),
    ("Fıstık Ezmesi (Şekersiz %100 Yer Fıstığı)", "Fiskobirlik / Züber / Performans", "BİM", "Yağ & Kuruyemiş", 596, 26.0, 14.0, 49.0, 8.5, 12, "raw", 1.0, "yemek kaşığı", 20, 1),
    ("Fıstık Ezmesi (Ballı / Şeker İlaveli)", "Calve / Fiskobirlik", "Migros", "Yağ & Kuruyemiş", 605, 21.0, 24.0, 46.5, 6.0, 220, "raw", 1.0, "yemek kaşığı", 20, 0),
    ("Tahin (%100 Susam)", "Serel / Koska", "BİM", "Yağ & Kuruyemiş", 610, 18.0, 18.5, 53.0, 9.0, 15, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Çiğ Badem", "Simbat / Çerezya", "BİM", "Yağ & Kuruyemiş", 579, 21.2, 21.6, 49.9, 12.5, 1, "raw", 1.0, "avuç", 25, 1),
    ("Ceviz İçi", "Simbat / Tadım", "BİM", "Yağ & Kuruyemiş", 654, 15.2, 13.7, 65.2, 6.7, 2, "raw", 1.0, "tam adet", 5, 1),
    ("Çiğ Fındık", "Fiskobirlik / Simbat", "A101", "Yağ & Kuruyemiş", 628, 15.0, 16.7, 60.8, 9.7, 0, "raw", 1.0, "avuç", 25, 0),
    ("Antep Fıstığı (İç)", "Tadım / Simbat", "Migros", "Yağ & Kuruyemiş", 562, 20.2, 27.2, 45.3, 10.3, 280, "raw", 1.0, "avuç", 25, 0),
    ("Kaju (Çiğ / Kavrulmuş)", "Tadım / Çerezya", "A101", "Yağ & Kuruyemiş", 553, 18.2, 30.2, 43.8, 3.3, 12, "raw", 1.0, "avuç", 25, 0),
    ("Kabak Çekirdeği İçi", "Simbat", "BİM", "Yağ & Kuruyemiş", 559, 30.2, 10.7, 49.0, 6.0, 7, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Ay Çekirdeği (İç, Tuzlu)", "Tadım", "Migros", "Yağ & Kuruyemiş", 584, 20.8, 20.0, 51.5, 8.6, 380, "raw", 1.0, "avuç", 25, 0),
    ("Sarı Leblebi", "Çerezya / Tadım", "A101", "Yağ & Kuruyemiş", 358, 20.5, 58.0, 5.2, 12.0, 30, "raw", 1.0, "avuç", 30, 0),
    ("Chia Tohumu", "Yayla / Migros", "Migros", "Yağ & Kuruyemiş", 486, 16.5, 42.1, 30.7, 34.4, 16, "raw", 1.0, "yemek kaşığı", 12, 0),
    ("Keten Tohumu", "Bağdat / Migros", "CarrefourSA", "Yağ & Kuruyemiş", 534, 18.3, 28.9, 42.2, 27.3, 30, "raw", 1.0, "yemek kaşığı", 10, 0),
    ("Siyah Zeytin", "Marmarabirlik / İnci", "BİM", "Yağ & Kuruyemiş", 185, 1.6, 3.8, 18.5, 3.3, 1150, "raw", 1.0, "adet", 5, 0),
    ("Yeşil Zeytin", "Marmarabirlik", "Migros", "Yağ & Kuruyemiş", 145, 1.0, 3.8, 15.0, 3.3, 1250, "raw", 1.0, "adet", 5, 0),
    ("Avokado", "Migros / Manav", "Migros", "Yağ & Kuruyemiş", 160, 2.0, 8.5, 14.7, 6.7, 7, "raw", 1.0, "yarım adet", 75, 0),

    # ==================== SEBZE ====================
    ("Salatalık", "Manav", "Genel", "Sebze", 15, 0.7, 3.6, 0.1, 0.5, 2, "raw", 1.0, "adet", 120, 1),
    ("Domates", "Manav", "Genel", "Sebze", 18, 0.9, 3.9, 0.2, 1.2, 5, "raw", 1.0, "orta boy", 120, 1),
    ("Çeri Domates", "Migros", "Migros", "Sebze", 20, 0.9, 4.2, 0.2, 1.2, 5, "raw", 1.0, "avuç", 100, 0),
    ("Brokoli (Çiğ)", "Manav / Superfresh", "Migros", "Sebze", 34, 2.8, 6.6, 0.4, 2.6, 33, "raw", 1.0, "porsiyon", 150, 1),
    ("Ispanak (Çiğ)", "Manav", "Genel", "Sebze", 23, 2.9, 3.6, 0.4, 2.2, 79, "raw", 0.85, "porsiyon", 150, 1),
    ("Marul / Kıvırcık / Göbek", "Manav", "Genel", "Sebze", 15, 1.3, 2.9, 0.2, 1.3, 18, "raw", 1.0, "kase", 80, 0),
    ("Roka", "Manav", "Genel", "Sebze", 25, 2.6, 3.7, 0.7, 1.6, 27, "raw", 1.0, "demet", 50, 0),
    ("Maydanoz", "Manav", "Genel", "Sebze", 36, 3.0, 6.3, 0.8, 3.3, 56, "raw", 1.0, "tutam", 15, 0),
    ("Yeşil Sivri / Çarliston Biber", "Manav", "Genel", "Sebze", 22, 0.9, 4.8, 0.2, 1.7, 3, "raw", 1.0, "adet", 40, 0),
    ("Kırmızı Kapya Biber", "Manav", "Genel", "Sebze", 31, 1.0, 6.0, 0.3, 2.1, 4, "raw", 1.0, "adet", 80, 0),
    ("Havuç", "Manav", "Genel", "Sebze", 41, 0.9, 9.6, 0.2, 2.8, 69, "raw", 1.0, "adet", 80, 0),
    ("Kabak (Yeşil, Çiğ)", "Manav", "Genel", "Sebze", 17, 1.2, 3.1, 0.3, 1.0, 8, "raw", 0.90, "adet", 180, 0),
    ("Patlıcan (Çiğ)", "Manav", "Genel", "Sebze", 25, 1.0, 5.9, 0.2, 3.0, 2, "raw", 0.88, "adet", 200, 0),
    ("Karnabahar (Çiğ)", "Manav", "Genel", "Sebze", 25, 1.9, 5.0, 0.3, 2.0, 30, "raw", 0.95, "porsiyon", 150, 0),
    ("Kültür Mantarı (Çiğ)", "Migros / Manav", "Migros", "Sebze", 22, 3.1, 3.3, 0.3, 1.0, 5, "raw", 0.70, "porsiyon", 150, 0),
    ("Kuru Soğan", "Manav", "Genel", "Sebze", 40, 1.1, 9.3, 0.1, 1.7, 4, "raw", 0.90, "orta boy", 110, 0),
    ("Taze Fasulye (Çiğ)", "Manav", "Genel", "Sebze", 31, 1.8, 7.0, 0.2, 2.7, 6, "raw", 0.92, "porsiyon", 150, 0),
    ("Bezelye (Dondurulmuş / Çiğ)", "Superfresh / Feast", "BİM", "Sebze", 81, 5.4, 14.5, 0.4, 5.1, 5, "raw", 0.95, "porsiyon", 100, 0),
    ("Kırmızı Lahana", "Manav", "Genel", "Sebze", 31, 1.4, 7.4, 0.2, 2.1, 27, "raw", 1.0, "kase", 80, 0),
    ("Salatalık Turşusu", "Fıçı / Melis", "BİM", "Sebze", 14, 0.5, 2.8, 0.1, 1.2, 1100, "cooked", 1.0, "adet", 30, 0),

    # ==================== MEYVE ====================
    ("Muz (Soyulmuş)", "Manav / Chiquita", "Migros", "Meyve", 89, 1.1, 22.8, 0.3, 2.6, 1, "raw", 1.0, "orta boy", 120, 1),
    ("Elma (Kırmızı / Yeşil)", "Manav", "Genel", "Meyve", 52, 0.3, 13.8, 0.2, 2.4, 1, "raw", 1.0, "orta boy", 160, 1),
    ("Çilek", "Manav / Superfresh", "Migros", "Meyve", 32, 0.7, 7.7, 0.3, 2.0, 1, "raw", 1.0, "kase", 150, 1),
    ("Yaban Mersini (Blueberry)", "Migros / Dondurulmuş", "Migros", "Meyve", 57, 0.7, 14.5, 0.3, 2.4, 1, "raw", 1.0, "avuç", 75, 0),
    ("Portakal", "Manav", "Genel", "Meyve", 47, 0.9, 11.8, 0.1, 2.4, 0, "raw", 1.0, "orta boy", 150, 0),
    ("Mandalina", "Manav", "Genel", "Meyve", 53, 0.8, 13.3, 0.3, 1.8, 2, "raw", 1.0, "adet", 80, 0),
    ("Kivi", "Manav", "Genel", "Meyve", 61, 1.1, 14.7, 0.5, 3.0, 3, "raw", 1.0, "adet", 75, 0),
    ("Karpuz", "Manav", "Genel", "Meyve", 30, 0.6, 7.6, 0.2, 0.4, 1, "raw", 1.0, "dilim", 250, 0),
    ("Kavun", "Manav", "Genel", "Meyve", 34, 0.8, 8.2, 0.2, 0.9, 16, "raw", 1.0, "dilim", 200, 0),
    ("Üzüm (Çekirdeksiz)", "Manav", "Genel", "Meyve", 69, 0.7, 18.1, 0.2, 0.9, 2, "raw", 1.0, "salkım", 150, 0),
    ("Şeftali", "Manav", "Genel", "Meyve", 39, 0.9, 9.5, 0.3, 1.5, 0, "raw", 1.0, "adet", 150, 0),
    ("Armut", "Manav", "Genel", "Meyve", 57, 0.4, 15.2, 0.1, 3.1, 1, "raw", 1.0, "adet", 160, 0),
    ("Nar (Tane)", "Manav", "Genel", "Meyve", 83, 1.7, 18.7, 1.2, 4.0, 3, "raw", 1.0, "kase", 120, 0),
    ("Ananas (Taze)", "Migros", "Migros", "Meyve", 50, 0.5, 13.1, 0.1, 1.4, 1, "raw", 1.0, "dilim", 100, 0),
    ("Hurma (Medine / Kudüs)", "Simbat / Migros", "BİM", "Meyve", 282, 2.5, 75.0, 0.4, 8.0, 2, "raw", 1.0, "adet", 15, 0),
    ("Kuru Kayısı (Gün Kurusu)", "Simbat", "BİM", "Meyve", 241, 3.4, 62.6, 0.5, 7.3, 10, "raw", 1.0, "adet", 12, 0),
    ("Kuru Üzüm", "Simbat / Çerezya", "A101", "Meyve", 299, 3.1, 79.2, 0.5, 3.7, 11, "raw", 1.0, "yemek kaşığı", 15, 0),

    # ==================== SUPPLEMENT & SPORCU ÜRÜNLERİ ====================
    ("Whey Protein Tozu (Konsantre)", "Hardline / BigJoy / HIQ / Proteinocean", "Genel", "Supplement", 385, 76.0, 7.5, 5.5, 1.0, 240, "raw", 1.0, "ölçek", 30, 1),
    ("Whey Protein İzole (ISO)", "Hardline / Optimum / HIQ", "Genel", "Supplement", 365, 86.0, 2.5, 1.2, 0.5, 220, "raw", 1.0, "ölçek", 30, 0),
    ("Kazein (Micellar Casein) Protein", "Optimum / BigJoy", "Genel", "Supplement", 362, 78.0, 8.0, 2.0, 1.5, 260, "raw", 1.0, "ölçek", 30, 0),
    ("Protein Bar (Şekersiz, 50g)", "Fellas / Züber / High Nutrition", "Migros", "Supplement", 345, 30.0, 32.0, 11.0, 9.5, 210, "cooked", 1.0, "adet", 50, 1),
    ("Protein Bar (BİM Performans, 50g)", "Performans", "BİM", "Supplement", 368, 26.0, 38.0, 12.5, 6.0, 200, "cooked", 1.0, "adet", 50, 0),
    ("Protein Süt (Kakaolu / Vanilyalı, 500ml)", "Pınar Protein / İçim Fit", "Migros", "Supplement", 58, 5.2, 6.2, 1.2, 0.5, 65, "raw", 1.0, "kutu (500ml)", 500, 1),
    ("Protein Puding (Kakaolu)", "Pınar / İçim / Dost", "BİM", "Supplement", 82, 10.0, 6.5, 1.6, 0.8, 70, "raw", 1.0, "kase", 200, 0),
    ("Züber Meyve Bar (Şekersiz)", "Züber", "Migros", "Supplement", 315, 6.5, 58.0, 6.2, 11.0, 35, "cooked", 1.0, "adet", 40, 0),
    ("Kreatin Monohidrat (5g)", "Genel", "Genel", "Supplement", 0, 0.0, 0.0, 0.0, 0.0, 0, "raw", 1.0, "ölçek", 5, 0),
    ("BCAA / EAA (Şekersiz, 10g)", "Genel", "Genel", "Supplement", 20, 5.0, 0.0, 0.0, 0.0, 20, "raw", 1.0, "ölçek", 10, 0),
    ("Maltodekstrin / Karbonhidrat Tozu", "Hardline / HIQ", "Genel", "Supplement", 380, 0.0, 95.0, 0.0, 0.0, 15, "raw", 1.0, "ölçek", 50, 0),
    ("Pirinç Patlağı (Kakaolu / Proteinli)", "HIQ / Wasa", "Genel", "Supplement", 390, 10.0, 76.0, 4.5, 3.0, 180, "cooked", 1.0, "adet", 12, 0),

    # ==================== İÇECEKLER ====================
    ("Yeşil Çay (Şekersiz, Demlenmiş)", "Doğadan / Lipton", "Migros", "İçecek", 1, 0.0, 0.2, 0.0, 0.0, 1, "cooked", 1.0, "fincan", 200, 1),
    ("Siyah Çay (Şekersiz, Demlenmiş)", "Çaykur / Lipton", "BİM", "İçecek", 1, 0.0, 0.2, 0.0, 0.0, 2, "cooked", 1.0, "ince belli", 120, 1),
    ("Türk Kahvesi (Sade, Şekersiz)", "Kurukahveci Mehmet Efendi", "BİM", "İçecek", 3, 0.2, 0.4, 0.1, 0.0, 2, "cooked", 1.0, "fincan", 70, 1),
    ("Türk Kahvesi (Orta Şekerli)", "Genel", "Dışarıda", "İçecek", 32, 0.2, 7.5, 0.1, 0.0, 2, "cooked", 1.0, "fincan", 70, 0),
    ("Filtre Kahve / Americano (Sade)", "Jacobs / Tchibo / Starbucks", "Migros", "İçecek", 2, 0.1, 0.2, 0.0, 0.0, 2, "cooked", 1.0, "kupa", 250, 1),
    ("Latte / Cappuccino (Yarım Yağlı Sütlü, Şekersiz)", "Kahve Dünyası / Starbucks", "Dışarıda", "İçecek", 38, 2.6, 3.9, 1.3, 0.0, 36, "cooked", 1.0, "tall bardak", 350, 0),
    ("Buzlu Latte (Şuruplu / Şekerli)", "Starbucks / Dışarıda", "Dışarıda", "İçecek", 62, 2.2, 10.5, 1.3, 0.0, 38, "cooked", 1.0, "grande bardak", 400, 0),
    ("Maden Suyu (Sade, Doğal Mineralli)", "Beypazarı / Kızılay / Sırma", "BİM", "İçecek", 0, 0.0, 0.0, 0.0, 0.0, 18, "raw", 1.0, "şişe", 200, 1),
    ("Soda (Sade / Limonlu Şekersiz)", "Beypazarı / Uludağ", "A101", "İçecek", 0, 0.0, 0.0, 0.0, 0.0, 12, "raw", 1.0, "şişe", 200, 0),
    ("Meyveli Soda (Limon/Elma Şekerli)", "Beypazarı / Akmina", "BİM", "İçecek", 38, 0.0, 9.5, 0.0, 0.0, 15, "raw", 1.0, "şişe", 200, 0),
    ("Kola (Zero / Şekersiz)", "Coca-Cola Zero / Pepsi Max / Le Cola Zero", "BİM", "İçecek", 0, 0.0, 0.0, 0.0, 0.0, 10, "raw", 1.0, "kutu", 330, 1),
    ("Kola (Klasik Şekerli)", "Coca-Cola / Pepsi", "Migros", "İçecek", 42, 0.0, 10.6, 0.0, 0.0, 6, "raw", 1.0, "kutu", 330, 0),
    ("Enerji İçeceği (Şekersiz / Zero)", "Red Bull Sugarfree / Monster Ultra", "Migros", "İçecek", 3, 0.0, 0.7, 0.0, 0.0, 40, "raw", 1.0, "kutu", 250, 0),
    ("Şalgam Suyu (Acılı / Acısız)", "Doğanay / Kilikya", "A101", "İçecek", 5, 0.2, 1.0, 0.0, 0.0, 520, "raw", 1.0, "bardak", 250, 0),
    ("Taze Sıkılmış Portakal Suyu", "Ev / Kafe", "Genel", "İçecek", 45, 0.7, 10.4, 0.2, 0.2, 1, "raw", 1.0, "bardak", 250, 0),
    ("Soğuk Çay (Şeftali / Limon, Şekerli)", "Lipton Ice Tea / Didi", "BİM", "İçecek", 30, 0.0, 7.3, 0.0, 0.0, 12, "raw", 1.0, "kutu", 330, 0),
    ("Kombucha / Kefir Meyveli", "Migros", "Migros", "İçecek", 32, 0.2, 7.5, 0.0, 0.0, 10, "raw", 1.0, "şişe", 250, 0),

    # ==================== EV YEMEĞİ (Pişmiş varsayılan) ====================
    ("Mercimek Çorbası (Süzme, Ev)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 68, 3.8, 9.8, 1.6, 2.2, 320, "cooked", 1.0, "kase", 250, 1),
    ("Ezogelin Çorbası", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 72, 3.4, 10.8, 1.8, 2.0, 340, "cooked", 1.0, "kase", 250, 0),
    ("Tarhana Çorbası", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 66, 2.6, 10.5, 1.6, 1.4, 380, "cooked", 1.0, "kase", 250, 0),
    ("Yayla Çorbası (Yoğurtlu)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 58, 2.4, 7.8, 1.9, 0.4, 310, "cooked", 1.0, "kase", 250, 0),
    ("Tavuk Suyu Şehriye Çorbası", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 54, 4.2, 6.0, 1.4, 0.3, 350, "cooked", 1.0, "kase", 250, 0),
    ("Kuru Fasulye Yemeği (Etli / Sade, Sulu)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 122, 6.8, 16.5, 3.2, 5.4, 340, "cooked", 1.0, "tabak", 250, 0),
    ("Nohut Yemeği (Etli / Sade)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 132, 6.5, 17.5, 4.0, 5.2, 330, "cooked", 1.0, "tabak", 250, 0),
    ("Yeşil Mercimek Yemeği", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 112, 7.2, 15.2, 2.6, 5.0, 310, "cooked", 1.0, "tabak", 250, 0),
    ("Tereyağlı Pirinç Pilavı (Pişmiş)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 168, 2.8, 29.5, 4.2, 0.5, 290, "cooked", 1.0, "porsiyon", 200, 0),
    ("Bulgur Pilavı (Domatesli, Pişmiş)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 135, 4.2, 24.0, 2.6, 4.0, 280, "cooked", 1.0, "porsiyon", 200, 0),
    ("Tavuk Sote (Sebzeli, Az Yağlı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 132, 17.5, 4.2, 5.0, 1.0, 320, "cooked", 1.0, "porsiyon", 200, 1),
    ("Et Sote (Dana, Sebzeli)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 165, 16.5, 4.5, 9.0, 1.0, 340, "cooked", 1.0, "porsiyon", 200, 0),
    ("Izgara Dana Köfte (Ev Yapımı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 235, 19.5, 7.5, 14.0, 0.6, 480, "cooked", 1.0, "adet", 35, 1),
    ("Menemen (2 Yumurtalı, Az Yağlı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 108, 6.5, 4.5, 7.2, 1.0, 260, "cooked", 1.0, "porsiyon", 250, 1),
    ("Sade Omlet (Az Yağlı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 168, 11.8, 1.0, 13.0, 0.0, 240, "cooked", 1.0, "porsiyon", 150, 0),
    ("Karnıyarık", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 142, 7.5, 7.0, 9.5, 2.5, 360, "cooked", 1.0, "adet", 220, 0),
    ("Zeytinyağlı Taze Fasulye", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 68, 1.8, 7.5, 3.6, 2.8, 250, "cooked", 1.0, "tabak", 220, 0),
    ("Zeytinyağlı Barbunya Pilaki", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 128, 6.0, 16.5, 4.2, 5.5, 290, "cooked", 1.0, "tabak", 200, 0),
    ("Ispanak Yemeği (Pirinçli)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 62, 3.2, 6.8, 2.5, 2.5, 260, "cooked", 1.0, "tabak", 250, 0),
    ("Kıymalı Patates Yemeği", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 118, 6.5, 13.5, 4.2, 1.8, 320, "cooked", 1.0, "tabak", 250, 0),
    ("Etli / Zeytinyağlı Yaprak Sarma", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 148, 3.8, 21.0, 5.5, 2.6, 460, "cooked", 1.0, "adet", 25, 0),
    ("Biber Dolması (Zeytinyağlı / Kıymalı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 115, 4.5, 16.0, 3.8, 2.2, 340, "cooked", 1.0, "adet", 130, 0),
    ("Mantı (Yoğurtlu, Az Soslu)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 185, 8.2, 24.5, 6.0, 1.2, 410, "cooked", 1.0, "tabak", 250, 0),
    ("Kısır", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 162, 4.5, 25.0, 5.0, 4.2, 380, "cooked", 1.0, "porsiyon", 180, 0),
    ("Cacık", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 42, 2.5, 3.6, 1.9, 0.4, 180, "cooked", 1.0, "kase", 200, 0),
    ("Çoban Salata (Yağsız / Limonlu)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 24, 0.9, 4.8, 0.2, 1.2, 45, "raw", 1.0, "kase", 200, 0),
    ("Humus", "Ev / Meze", "Migros", "Ev Yemeği", 177, 7.9, 15.0, 9.6, 6.0, 380, "cooked", 1.0, "yemek kaşığı", 25, 0),
    ("Mücver (Fırın / Az Yağlı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 138, 6.2, 12.5, 7.2, 1.8, 310, "cooked", 1.0, "adet", 55, 0),
    ("Patlıcan Musakka (Kıymalı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 128, 7.8, 6.8, 8.0, 2.2, 350, "cooked", 1.0, "tabak", 240, 0),
    ("Kabak Yemeği (Zeytinyağlı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 55, 1.8, 6.5, 2.5, 1.6, 230, "cooked", 1.0, "tabak", 220, 0),
    ("Pırasa Yemeği (Zeytinyağlı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 72, 1.6, 10.5, 2.8, 2.2, 240, "cooked", 1.0, "tabak", 220, 0),
    ("Bezelye Yemeği (Havuçlu / Patatesli)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 94, 4.2, 13.0, 2.8, 3.8, 280, "cooked", 1.0, "tabak", 240, 0),
    ("Yulaf Lapası (Sütlü, Pişmiş)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 96, 4.5, 14.5, 2.2, 2.2, 30, "cooked", 1.0, "kase", 280, 0),

    # ==================== FAST FOOD & DIŞARIDA (What-If şampiyonları!) ====================
    ("Lahmacun (1 Adet Standart)", "Kebapçı / Fırın", "Dışarıda", "Fast Food & Dışarıda", 231, 10.0, 30.0, 7.7, 2.2, 540, "cooked", 1.0, "adet", 130, 1),
    ("Tavuk Döner Dürüm (Soslu / Lavaşlı)", "Dönerci", "Dışarıda", "Fast Food & Dışarıda", 218, 13.5, 22.0, 8.4, 1.6, 620, "cooked", 1.0, "dürüm", 260, 1),
    ("Tavuk Döner (Sadece Et, Porsiyon)", "Dönerci", "Dışarıda", "Fast Food & Dışarıda", 195, 24.0, 1.5, 10.5, 0.0, 680, "cooked", 1.0, "porsiyon", 150, 0),
    ("Et Döner Dürüm (Lavaşlı)", "Dönerci", "Dışarıda", "Fast Food & Dışarıda", 245, 14.2, 21.5, 11.4, 1.5, 650, "cooked", 1.0, "dürüm", 250, 0),
    ("Et Döner (Sadece Et, Porsiyon)", "Dönerci", "Dışarıda", "Fast Food & Dışarıda", 255, 24.5, 1.5, 16.8, 0.0, 710, "cooked", 1.0, "porsiyon", 150, 0),
    ("İskender Kebap (Tereyağlı & Yoğurtlu)", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 232, 12.0, 18.5, 12.2, 1.2, 680, "cooked", 1.0, "porsiyon", 400, 0),
    ("Adana Kebap (Sadece Şiş)", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 275, 18.5, 2.0, 21.5, 0.5, 760, "cooked", 1.0, "porsiyon (1 şiş)", 160, 0),
    ("Adana Kebap Dürüm", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 248, 13.0, 22.0, 12.0, 1.6, 680, "cooked", 1.0, "dürüm", 250, 0),
    ("Urfa Kebap (Sadece Şiş)", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 265, 19.0, 1.8, 20.2, 0.4, 720, "cooked", 1.0, "porsiyon", 160, 0),
    ("Tavuk Şiş (Sadece Et, Izgara)", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 152, 26.0, 1.5, 4.5, 0.2, 460, "cooked", 1.0, "porsiyon", 180, 1),
    ("Kıymalı Pide", "Pideci", "Dışarıda", "Fast Food & Dışarıda", 258, 11.2, 31.0, 9.8, 2.0, 580, "cooked", 1.0, "porsiyon", 300, 0),
    ("Kaşarlı Pide", "Pideci", "Dışarıda", "Fast Food & Dışarıda", 285, 12.0, 32.5, 11.8, 1.8, 610, "cooked", 1.0, "porsiyon", 280, 0),
    ("Kuşbaşılı Kaşarlı Pide", "Pideci", "Dışarıda", "Fast Food & Dışarıda", 272, 13.5, 29.0, 11.2, 1.8, 620, "cooked", 1.0, "porsiyon", 320, 0),
    ("Çiğ Köfte Dürüm (Lavaşlı, Nar Ekşili)", "Komagene / Oses", "Dışarıda", "Fast Food & Dışarıda", 188, 5.2, 31.0, 4.8, 3.8, 590, "cooked", 1.0, "dürüm", 220, 0),
    ("Çiğ Köfte (Sadece Porsiyon)", "Komagene / BİM", "BİM", "Fast Food & Dışarıda", 192, 5.5, 29.0, 6.0, 4.2, 650, "cooked", 1.0, "porsiyon", 150, 0),
    ("Tavuk Tantuni Dürüm", "Tantunici", "Dışarıda", "Fast Food & Dışarıda", 228, 13.5, 23.0, 9.0, 1.6, 610, "cooked", 1.0, "dürüm", 220, 0),
    ("Et Tantuni Dürüm", "Tantunici", "Dışarıda", "Fast Food & Dışarıda", 252, 14.0, 22.0, 12.0, 1.5, 640, "cooked", 1.0, "dürüm", 220, 0),
    ("Kokoreç (Yarım Ekmek)", "Sokak Lezzeti", "Dışarıda", "Fast Food & Dışarıda", 268, 13.5, 27.0, 11.8, 1.4, 720, "cooked", 1.0, "yarım ekmek", 220, 0),
    ("Karışık Tost (Kaşar + Sucuk)", "Büfe / Ev", "Dışarıda", "Fast Food & Dışarıda", 308, 13.0, 31.0, 14.5, 2.0, 760, "cooked", 1.0, "adet", 150, 0),
    ("Kaşarlı Tost (Tam Buğday)", "Ev / Büfe", "Dışarıda", "Fast Food & Dışarıda", 274, 13.5, 30.0, 10.8, 3.8, 540, "cooked", 1.0, "adet", 130, 0),
    ("Pizza (Karışık / Pepperoni)", "Domino's / Little Caesars", "Dışarıda", "Fast Food & Dışarıda", 268, 11.5, 31.5, 10.8, 2.0, 660, "cooked", 1.0, "dilim (orta)", 105, 0),
    ("Pizza (Margarita)", "Restoran / Domino's", "Dışarıda", "Fast Food & Dışarıda", 248, 10.4, 32.0, 8.8, 2.0, 580, "cooked", 1.0, "dilim (orta)", 100, 0),
    ("Hamburger / Cheeseburger (Tek Köfte)", "Burger King / McDonald's", "Dışarıda", "Fast Food & Dışarıda", 265, 13.5, 26.5, 11.8, 1.5, 590, "cooked", 1.0, "adet", 180, 0),
    ("Double Burger (Büyük Boy / Whopper)", "Burger King / Gurme", "Dışarıda", "Fast Food & Dışarıda", 278, 15.0, 22.0, 14.5, 1.5, 620, "cooked", 1.0, "adet", 270, 0),
    ("Tavuk Burger (Çıtır)", "McDonald's / Popeyes", "Dışarıda", "Fast Food & Dışarıda", 272, 13.0, 28.0, 12.0, 1.5, 640, "cooked", 1.0, "adet", 190, 0),
    ("Patates Kızartması (Fast Food)", "Fast Food", "Dışarıda", "Fast Food & Dışarıda", 312, 3.4, 41.4, 14.7, 3.8, 320, "cooked", 1.0, "orta boy", 115, 0),
    ("Kumpir (Karışık)", "Ortaköy / Kumpirci", "Dışarıda", "Fast Food & Dışarıda", 165, 4.8, 19.5, 7.5, 2.2, 420, "cooked", 1.0, "adet", 450, 0),
    ("Midye Dolma", "Sokak Lezzeti", "Dışarıda", "Fast Food & Dışarıda", 155, 7.0, 22.0, 4.2, 0.8, 490, "cooked", 1.0, "adet", 25, 0),
    ("Tavuklu Pilav (Sokak / Pilavcı)", "Pilavcı", "Dışarıda", "Fast Food & Dışarıda", 162, 9.5, 22.0, 3.8, 0.6, 360, "cooked", 1.0, "porsiyon", 300, 0),

    # ==================== TATLI & ATIŞTIRMALIK ====================
    ("Baklava (Fıstıklı)", "Güllüoğlu / Pastane", "Dışarıda", "Tatlı & Atıştırmalık", 428, 6.2, 52.0, 22.0, 2.0, 180, "cooked", 1.0, "dilim", 40, 0),
    ("Baklava (Cevizli)", "Pastane", "Dışarıda", "Tatlı & Atıştırmalık", 418, 5.5, 53.0, 20.5, 1.8, 175, "cooked", 1.0, "dilim", 40, 0),
    ("Soğuk Baklava (Sütlü)", "Pastane", "Dışarıda", "Tatlı & Atıştırmalık", 345, 5.8, 44.0, 16.5, 1.4, 150, "cooked", 1.0, "dilim", 55, 0),
    ("Künefe (Şerbetli, Peynirli)", "Kebapçı / Hatay", "Dışarıda", "Tatlı & Atıştırmalık", 358, 7.0, 46.0, 16.2, 1.2, 220, "cooked", 1.0, "porsiyon", 180, 0),
    ("Fırın Sütlaç", "Pastane / Ev", "Ev Yemeği", "Tatlı & Atıştırmalık", 142, 3.6, 23.5, 3.6, 0.2, 55, "cooked", 1.0, "kase", 200, 0),
    ("Kazandibi", "Pastane", "Dışarıda", "Tatlı & Atıştırmalık", 168, 3.8, 28.0, 4.5, 0.1, 65, "cooked", 1.0, "porsiyon", 160, 0),
    ("Trileçe (Karamelli)", "Pastane", "Dışarıda", "Tatlı & Atıştırmalık", 235, 5.2, 34.0, 8.6, 0.4, 140, "cooked", 1.0, "dilim", 150, 0),
    ("Profiterol", "Pastane", "Dışarıda", "Tatlı & Atıştırmalık", 282, 5.0, 31.0, 15.2, 1.2, 140, "cooked", 1.0, "kase", 160, 0),
    ("Waffle (Meyveli & Çikolatalı)", "Kafe", "Dışarıda", "Tatlı & Atıştırmalık", 295, 5.5, 39.0, 13.0, 2.0, 210, "cooked", 1.0, "adet", 250, 0),
    ("Sütlü Çikolata", "Ülker / Eti / Buono", "BİM", "Tatlı & Atıştırmalık", 538, 7.2, 56.5, 31.0, 2.5, 85, "cooked", 1.0, "kare/parça", 10, 0),
    ("Bitter Çikolata (%70 Kakao)", "Eti Karam / Buono / Ülker", "BİM", "Tatlı & Atıştırmalık", 548, 8.0, 36.0, 39.5, 9.5, 35, "cooked", 1.0, "kare", 10, 0),
    ("Çikolatalı Gofret", "Ülker Çikolatalı Gofret / Centro", "A101", "Tatlı & Atıştırmalık", 535, 6.2, 57.0, 31.0, 2.2, 140, "cooked", 1.0, "adet", 36, 0),
    ("Patates Cipsi (Klasik / Baharatlı)", "Lay's / Patito / Ruffles", "BİM", "Tatlı & Atıştırmalık", 536, 6.2, 51.0, 34.0, 4.0, 580, "cooked", 1.0, "küçük paket", 50, 0),
    ("Mısır Cipsi (Doritos / Patos)", "Doritos / Parti", "A101", "Tatlı & Atıştırmalık", 498, 7.0, 61.0, 25.0, 4.5, 540, "cooked", 1.0, "porsiyon", 50, 0),
    ("Dondurma (Maraş / Vanilyalı)", "Algida / Akdo / Mado", "Migros", "Tatlı & Atıştırmalık", 208, 3.8, 25.5, 10.2, 0.4, 65, "cooked", 1.0, "top", 50, 0),
    ("Dondurma (Magnum / Çikolata Kaplı)", "Algida Magnum", "Migros", "Tatlı & Atıştırmalık", 315, 4.0, 30.0, 19.8, 1.0, 60, "cooked", 1.0, "adet", 85, 0),
    ("Patlamış Mısır (Yağsız / Hava Patlatma)", "Ev Yapımı", "Ev Yemeği", "Tatlı & Atıştırmalık", 387, 12.9, 77.8, 4.5, 14.5, 8, "cooked", 1.0, "büyük kase", 30, 1),
    ("Eti Form Kepekli Bisküvi", "Eti Form", "Migros", "Tatlı & Atıştırmalık", 412, 10.2, 65.0, 10.5, 11.0, 450, "cooked", 1.0, "paket", 45, 0),
    ("Burçak Bisküvi", "Eti Burçak", "A101", "Tatlı & Atıştırmalık", 455, 7.8, 66.0, 16.5, 6.0, 380, "cooked", 1.0, "adet", 12, 0),
    ("Bal (Çiçek / Çam)", "Balparmak / Binvezir", "BİM", "Tatlı & Atıştırmalık", 304, 0.3, 82.4, 0.0, 0.2, 4, "raw", 1.0, "tatlı kaşığı", 10, 0),
    ("Üzüm / Keçiboynuzu Pekmezi", "Koska / Serel", "BİM", "Tatlı & Atıştırmalık", 292, 1.0, 72.0, 0.2, 0.5, 25, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Çilek / Vişne Reçeli", "Tukaş / Lokman", "A101", "Tatlı & Atıştırmalık", 268, 0.4, 66.5, 0.1, 1.0, 20, "raw", 1.0, "tatlı kaşığı", 12, 0),
    ("Fındık Kreması (Kakaolu)", "Nutella / Torku Banada / Peripella", "BİM", "Tatlı & Atıştırmalık", 539, 6.3, 57.5, 30.9, 3.4, 42, "raw", 1.0, "tatlı kaşığı", 15, 0),

    # ==================== EKSTRA MARKET & SOS / HAZIR ÜRÜNLER ====================
    ("Domates Salçası", "Öncü / Tat / Yurdum", "BİM", "Sebze", 82, 4.3, 18.9, 0.5, 4.1, 860, "raw", 1.0, "yemek kaşığı", 20, 0),
    ("Ketçap (Klasik)", "Tat / Calve / Heinz", "Migros", "Tatlı & Atıştırmalık", 112, 1.3, 25.8, 0.2, 0.5, 950, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Ketçap (Şekersiz / Sıfır Şeker)", "Heinz / Tat", "Migros", "Tatlı & Atıştırmalık", 48, 1.5, 9.5, 0.2, 0.8, 820, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Mayonez (Klasik)", "Calve / Bolbol", "BİM", "Yağ & Kuruyemiş", 660, 1.0, 3.5, 72.0, 0.0, 620, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Mayonez (Light)", "Calve / Hellmann's", "Migros", "Yağ & Kuruyemiş", 265, 0.8, 9.5, 25.0, 0.0, 680, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Hardal (Sarı / Dijon)", "Kühne / Calve", "Migros", "Sebze", 66, 4.4, 5.3, 3.3, 3.3, 1100, "raw", 1.0, "tatlı kaşığı", 10, 0),
    ("Soya Sosu", "Kikkoman / Kemal Kükrer", "Migros", "Sebze", 53, 8.1, 4.9, 0.6, 0.8, 5493, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Nar Ekşisi (%100 Doğal)", "Kemal Kükrer", "Migros", "Tatlı & Atıştırmalık", 265, 0.5, 65.0, 0.2, 0.5, 30, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Balsamik Sirke", "Kühne", "CarrefourSA", "Sebze", 88, 0.5, 17.0, 0.0, 0.0, 23, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Barbekü Sos (BBQ)", "Calve / Heinz", "Migros", "Tatlı & Atıştırmalık", 148, 0.8, 35.0, 0.4, 0.8, 890, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Sriracha Acı Sos", "Huy Fong / Migros", "Migros", "Sebze", 93, 2.0, 19.0, 0.9, 1.5, 2200, "raw", 1.0, "tatlı kaşığı", 8, 0),
    ("Köri / Baharat Karışımı", "Bağdat / Destan", "BİM", "Sebze", 325, 12.7, 58.0, 13.8, 33.2, 52, "raw", 1.0, "çay kaşığı", 3, 0),
    ("Kakao (Şekersiz Ham)", "Dr. Oetker / Daphne", "BİM", "Tatlı & Atıştırmalık", 295, 19.6, 14.0, 13.7, 33.2, 21, "raw", 1.0, "tatlı kaşığı", 6, 0),
    ("Hazır Çorba (Tavuk / Mercimek, Kuru)", "Knorr / Bizim Mutfak", "A101", "Ev Yemeği", 355, 11.0, 62.0, 6.5, 4.0, 4200, "raw", 12.0, "kase (hazır)", 250, 0),
    ("Noodle (Hazır Köri / Tavuklu, Paket)", "Indomie / Dudomi", "BİM", "Fast Food & Dışarıda", 458, 9.5, 62.0, 19.0, 2.5, 1650, "raw", 2.5, "paket", 75, 0),
    ("Hazır Tavuk Göğsü (Pişmiş Dilimli)", "Banvit / Gedik Pratik", "Migros", "Et & Tavuk", 145, 28.0, 1.5, 3.0, 0.0, 620, "cooked", 1.0, "paket", 150, 1),
    ("BİM Hazır Pilavlı Tavuk / Fit Bowl", "Mezzet / Yayla", "BİM", "Ev Yemeği", 142, 10.5, 18.0, 3.0, 1.5, 420, "cooked", 1.0, "paket", 250, 0),
    ("Yayla Haşlanmış Bakliyat (Kinoa/Bulgur)", "Yayla", "Migros", "Tahıl & Bakliyat", 138, 5.0, 25.0, 2.0, 4.5, 220, "cooked", 1.0, "paket", 150, 0),
    ("Tofu (Sade, Soya Peyniri)", "Migros / Carrefour", "CarrefourSA", "Yumurta & Süt Ürünleri", 120, 12.5, 2.0, 6.8, 1.0, 14, "raw", 1.0, "porsiyon", 120, 0),
    ("Çörek Otu / Susam", "Bağdat", "A101", "Yağ & Kuruyemiş", 573, 17.7, 23.4, 49.7, 11.8, 11, "raw", 1.0, "çay kaşığı", 4, 0),
    ("Mısır Patlağı / Eti Gong (Sade)", "Eti Gong", "BİM", "Tatlı & Atıştırmalık", 418, 7.6, 75.0, 9.2, 4.5, 590, "cooked", 1.0, "paket", 64, 0),
    ("Galeta (Kepekli)", "Uno / Nimet", "A101", "Ekmek & Hamur İşi", 392, 11.5, 67.0, 7.5, 7.2, 540, "cooked", 1.0, "adet", 12, 0),
    ("Grissini (Tam Buğday)", "Uno / Eti", "Migros", "Ekmek & Hamur İşi", 408, 11.2, 68.5, 8.8, 6.5, 620, "cooked", 1.0, "adet", 8, 0),
    ("Jöle (Şekersiz / Zero)", "Dr. Oetker / Ev", "Migros", "Tatlı & Atıştırmalık", 10, 1.8, 0.5, 0.0, 0.0, 35, "cooked", 1.0, "kase", 150, 0),
    ("Kırmızı Pancar (Haşlanmış)", "Manav / Migros", "Migros", "Sebze", 44, 1.7, 10.0, 0.2, 2.0, 77, "cooked", 1.0, "adet", 100, 0),
    ("Enginar (Temizlenmiş, Çiğ)", "Manav", "Migros", "Sebze", 47, 3.3, 10.5, 0.2, 5.4, 94, "raw", 0.90, "adet", 120, 0),
    ("Kuşkonmaz (Çiğ)", "Migros / Carrefour", "CarrefourSA", "Sebze", 20, 2.2, 3.9, 0.1, 2.1, 2, "raw", 0.92, "porsiyon", 120, 0),
    ("Brüksel Lahanası (Çiğ)", "Migros", "Migros", "Sebze", 43, 3.4, 9.0, 0.3, 3.8, 25, "raw", 0.92, "porsiyon", 120, 0),
    ("Sarımsak", "Manav", "Genel", "Sebze", 149, 6.4, 33.1, 0.5, 2.1, 17, "raw", 1.0, "diş", 5, 0),
    ("Limon (Suyu)", "Manav", "Genel", "Meyve", 22, 0.4, 6.9, 0.2, 0.3, 1, "raw", 1.0, "yarım limon", 25, 0),
    ("Greyfurt", "Manav", "Genel", "Meyve", 42, 0.8, 10.7, 0.1, 1.6, 0, "raw", 1.0, "yarım adet", 150, 0),
    ("Kiraz / Vişne", "Manav", "Genel", "Meyve", 63, 1.1, 16.0, 0.2, 2.1, 0, "raw", 1.0, "kase", 150, 0),
    ("İncir (Taze)", "Manav", "Genel", "Meyve", 74, 0.8, 19.2, 0.3, 2.9, 1, "raw", 1.0, "adet", 60, 0),
    ("Erik (Yeşil / Kırmızı)", "Manav", "Genel", "Meyve", 46, 0.7, 11.4, 0.3, 1.4, 0, "raw", 1.0, "adet", 40, 0),
    ("Kayısı (Taze)", "Manav", "Genel", "Meyve", 48, 1.4, 11.1, 0.4, 2.0, 1, "raw", 1.0, "adet", 40, 0),
    ("Böğürtlen / Ahududu (Frambuaz)", "Migros / Superfresh", "Migros", "Meyve", 48, 1.3, 10.8, 0.6, 5.8, 1, "raw", 1.0, "avuç", 80, 0),
    ("Siyah Fasulye (Çiğ)", "Yayla", "CarrefourSA", "Tahıl & Bakliyat", 341, 21.6, 62.4, 1.4, 15.5, 5, "raw", 2.5, "porsiyon", 80, 0),
    ("Meksika Fasulyesi (Konserve, Süzülmüş)", "Tat / Yayla", "Migros", "Tahıl & Bakliyat", 127, 8.7, 22.8, 0.5, 6.4, 260, "cooked", 1.0, "porsiyon", 100, 0),
    ("Siyez Bulguru (Çiğ)", "Duru / Yayla", "Migros", "Tahıl & Bakliyat", 348, 13.5, 69.0, 2.0, 10.5, 12, "raw", 2.5, "porsiyon", 80, 0),
    ("Yulaf Unu", "Eti Lifalif / Naturelka", "Migros", "Tahıl & Bakliyat", 384, 13.8, 63.0, 7.2, 8.5, 6, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Tam Buğday Unu", "Söke / Sinangil", "BİM", "Tahıl & Bakliyat", 340, 13.2, 68.0, 2.5, 10.7, 3, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Nohut Unu", "Naturelka", "CarrefourSA", "Tahıl & Bakliyat", 387, 22.4, 57.8, 6.7, 10.8, 64, "raw", 1.0, "yemek kaşığı", 15, 0),
    ("Keçi Peyniri", "Muratbey / Carrefour", "CarrefourSA", "Yumurta & Süt Ürünleri", 268, 18.5, 1.2, 21.0, 0.0, 620, "raw", 1.0, "dilim", 30, 0),
    ("Mozzarella (Taze Top)", "Bahçıvan / Migros", "Migros", "Yumurta & Süt Ürünleri", 252, 18.5, 1.5, 19.2, 0.0, 410, "raw", 1.0, "top", 125, 0),
    ("Parmesan Peyniri (Rende)", "Carrefour / İthal", "CarrefourSA", "Yumurta & Süt Ürünleri", 402, 35.5, 1.0, 28.0, 0.0, 1350, "raw", 1.0, "yemek kaşığı", 10, 0),
    ("Dil Peyniri", "Sütaş / Bahçıvan", "Migros", "Yumurta & Süt Ürünleri", 295, 22.5, 2.0, 22.0, 0.0, 460, "raw", 1.0, "dilim", 30, 0),
    ("Örgü Peyniri", "Ahir / Aknaz", "A101", "Yumurta & Süt Ürünleri", 290, 23.0, 1.8, 21.2, 0.0, 880, "raw", 1.0, "porsiyon", 40, 0),
    ("Dana Salam / Hindi Salam", "Pınar / Polonez", "A101", "Et & Tavuk", 198, 14.5, 3.5, 14.0, 0.0, 1180, "cooked", 1.0, "dilim", 20, 0),
    ("Dana Sosis", "Pınar / Emin", "BİM", "Et & Tavuk", 275, 13.0, 4.0, 23.0, 0.0, 1120, "cooked", 1.0, "adet", 35, 0),
    ("Tavuk Şinitzel (Hazır, Fırın)", "Banvit / Gedik", "BİM", "Et & Tavuk", 222, 14.8, 18.0, 10.0, 1.2, 580, "cooked", 1.0, "adet", 100, 0),
    ("Tavuk Nugget (Hazır)", "Banvit / Erpiliç", "A101", "Et & Tavuk", 248, 13.5, 19.5, 13.0, 1.0, 620, "cooked", 1.0, "adet", 22, 0),
    ("Köfte (Hazır İnegöl, Çiğ)", "Emin / Banvit", "BİM", "Et & Tavuk", 242, 16.5, 8.0, 16.0, 0.8, 690, "raw", 0.82, "adet", 35, 0),
    ("Tavuk Baget (Derisiz, Çiğ)", "Banvit / Erpiliç", "BİM", "Et & Tavuk", 148, 19.5, 0.0, 7.5, 0.0, 85, "raw", 0.74, "adet", 110, 0),
    ("Bıldırcın Yumurtası", "Migros", "Migros", "Yumurta & Süt Ürünleri", 158, 13.1, 0.4, 11.1, 0.0, 141, "raw", 1.0, "adet", 10, 0),
    ("Somon Füme", "Dardanel / Leroy", "CarrefourSA", "Balık & Deniz Ürünleri", 185, 22.0, 0.5, 10.5, 0.0, 1320, "cooked", 1.0, "dilim", 25, 0),
    ("Mezgit Fileto (Çiğ)", "Balıkçı / Superfresh", "Migros", "Balık & Deniz Ürünleri", 88, 18.5, 0.0, 1.2, 0.0, 75, "raw", 0.78, "fileto", 160, 0),
    ("İstavrit (Temizlenmiş, Çiğ)", "Balıkçı", "Genel", "Balık & Deniz Ürünleri", 136, 19.8, 0.0, 5.8, 0.0, 95, "raw", 0.78, "porsiyon", 200, 0),
    ("Sütlü Filtre Kahve (Az Sütlü)", "Ev / Kafe", "Genel", "İçecek", 14, 0.9, 1.3, 0.5, 0.0, 12, "cooked", 1.0, "kupa", 250, 0),
    ("Ihlamur / Papatya / Adaçayı (Şekersiz)", "Doğadan", "BİM", "İçecek", 1, 0.0, 0.2, 0.0, 0.0, 1, "cooked", 1.0, "kupa", 220, 0),
    ("BİM Dost Meyveli Yoğurt", "Dost", "BİM", "Yumurta & Süt Ürünleri", 92, 3.2, 14.5, 2.2, 0.2, 48, "raw", 1.0, "kase", 125, 0),
    ("A101 Birşah Sütlaç (Hazır)", "Birşah", "A101", "Tatlı & Atıştırmalık", 146, 3.4, 24.0, 3.8, 0.2, 58, "cooked", 1.0, "kase", 200, 0),
    ("Eti Cicibebe Bisküvi", "Eti", "BİM", "Tatlı & Atıştırmalık", 448, 6.0, 73.5, 14.0, 2.0, 260, "cooked", 1.0, "adet", 8, 0),
    ("Beyti Sarma Kebap", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 252, 12.2, 20.5, 13.5, 1.4, 670, "cooked", 1.0, "porsiyon", 380, 0),
    ("Ali Nazik Kebap", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 168, 12.5, 6.2, 10.5, 1.8, 490, "cooked", 1.0, "porsiyon", 320, 0),
    ("Kelle Paça / İşkembe Çorbası", "Çorbacı", "Dışarıda", "Fast Food & Dışarıda", 108, 10.5, 3.2, 5.8, 0.0, 480, "cooked", 1.0, "kase", 300, 0),
    ("Tavuklu Sezar Salata (Soslu)", "Restoran", "Dışarıda", "Fast Food & Dışarıda", 148, 11.5, 6.5, 8.5, 1.6, 440, "cooked", 1.0, "porsiyon", 300, 0),
    ("Ton Balıklı Salata (Yağsız)", "Ev / Restoran", "Ev Yemeği", "Ev Yemeği", 78, 11.8, 4.5, 1.2, 1.5, 220, "cooked", 1.0, "porsiyon", 280, 1),
    ("Fırında Tavuk & Patates", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 136, 13.5, 11.0, 4.2, 1.2, 290, "cooked", 1.0, "porsiyon", 300, 0),
    ("Yulaflı Muzlu Pankek (Fit, Ev)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 165, 9.8, 23.0, 3.6, 3.2, 120, "cooked", 1.0, "adet", 70, 1),
    ("Muzlu Yulaflı Protein Shake", "Ev Yemeği", "Ev Yemeği", "Supplement", 118, 11.5, 13.5, 1.8, 1.6, 75, "raw", 1.0, "porsiyon", 350, 0),
    ("CarrefourSA Haşlanmış Tavuk Göğsü", "CarrefourSA", "CarrefourSA", "Et & Tavuk", 148, 29.0, 0.5, 3.0, 0.0, 420, "cooked", 1.0, "paket", 150, 0),
    ("Migros Yağsız Dana Kıyma (%5, Çiğ)", "Migros Kasap", "Migros", "Et & Tavuk", 135, 21.6, 0.0, 4.8, 0.0, 64, "raw", 0.75, "porsiyon", 150, 0),
    ("BİM Aknaz Yarım Yağlı Tost Peyniri", "Aknaz", "BİM", "Yumurta & Süt Ürünleri", 295, 24.0, 2.5, 21.0, 0.0, 740, "raw", 1.0, "dilim", 25, 0),
    ("A101 Ahir Tam Yağlı Taze Beyaz Peynir", "Ahir", "A101", "Yumurta & Süt Ürünleri", 268, 16.5, 2.0, 21.5, 0.0, 880, "raw", 1.0, "dilim", 30, 0),
    ("A101 Ovadan Baldo Pirinç (Çiğ)", "Ovadan", "A101", "Tahıl & Bakliyat", 356, 6.8, 79.4, 0.6, 1.3, 4, "raw", 2.8, "porsiyon", 100, 0),
    ("CarrefourSA Basmati Pirinç (Çiğ)", "CarrefourSA", "CarrefourSA", "Tahıl & Bakliyat", 351, 8.1, 77.6, 0.7, 1.5, 5, "raw", 2.8, "porsiyon", 100, 0),
    ("BİM Dost %100 Yer Fıstığı Ezmesi (Şekersiz)", "Performans / BİM", "BİM", "Yağ & Kuruyemiş", 594, 26.5, 13.5, 48.8, 8.8, 15, "raw", 1.0, "yemek kaşığı", 20, 0),
    ("A101 Wawa Light Ton Balığı (Suda)", "Wawa", "A101", "Balık & Deniz Ürünleri", 104, 24.5, 0.0, 0.7, 0.0, 350, "cooked", 1.0, "kutu", 112, 0),
    ("Migros M-Life Organik Yulaf Ezmesi", "M-Life", "Migros", "Tahıl & Bakliyat", 372, 13.2, 60.5, 7.0, 10.5, 5, "raw", 3.0, "porsiyon", 60, 0),
    ("CarrefourSA Bio Tam Buğday Makarna (Çiğ)", "Carrefour Bio", "CarrefourSA", "Tahıl & Bakliyat", 346, 13.8, 65.5, 2.5, 8.8, 7, "raw", 2.4, "porsiyon", 100, 0),
    ("Eti Lifalif İnce Öğütülmüş Yulaf", "Eti Lifalif", "A101", "Tahıl & Bakliyat", 374, 13.0, 61.5, 6.8, 10.2, 5, "raw", 3.0, "yemek kaşığı", 10, 0),
    ("Sütaş Süzme Yoğurt (Büyük Kova)", "Sütaş", "Migros", "Yumurta & Süt Ürünleri", 108, 6.5, 4.4, 7.0, 0.0, 52, "raw", 1.0, "yemek kaşığı", 30, 0),
    ("İçim Rahat Laktozsuz Yoğurt", "İçim", "Migros", "Yumurta & Süt Ürünleri", 59, 3.8, 4.8, 2.5, 0.0, 48, "raw", 1.0, "kase", 200, 0),
    ("Torku Banada Miniki (Kakaolu Fındık Kreması)", "Torku", "A101", "Tatlı & Atıştırmalık", 539, 6.2, 57.5, 31.0, 3.2, 42, "cooked", 1.0, "paket", 20, 0),
    ("Tost Ekmeği (Tam Buğday)", "Uno / Nimet", "A101", "Ekmek & Hamur İşi", 248, 9.5, 43.0, 3.4, 6.5, 450, "cooked", 1.0, "dilim", 32, 0),
    ("Granola / Müsli (Şekersiz, Yulaflı)", "Eti Lifalif / Kellogg's", "Migros", "Tahıl & Bakliyat", 418, 11.2, 59.5, 13.8, 9.2, 45, "raw", 1.0, "porsiyon", 45, 0),
    ("Biber Salçası (Tatlı / Acı)", "Öncü / Tat", "BİM", "Sebze", 95, 4.2, 18.5, 0.8, 4.5, 1250, "raw", 1.0, "yemek kaşığı", 20, 0),
    ("Ezine Peyniri (Tam Yağlı, Olgunlaştırılmış)", "Peynes / Tahsildaroğlu", "Migros", "Yumurta & Süt Ürünleri", 308, 18.8, 1.5, 25.0, 0.0, 1050, "raw", 1.0, "dilim", 30, 0),
    ("Krem Peynir (Üçgen / Sürülebilir)", "Pınar Beyaz / Aknaz", "BİM", "Yumurta & Süt Ürünleri", 252, 7.2, 3.8, 23.0, 0.0, 520, "raw", 1.0, "adet / yemek kaşığı", 20, 0),
    ("Cheddar Peyniri (Dilimli)", "Pınar / Kerem", "Migros", "Yumurta & Süt Ürünleri", 385, 23.0, 2.0, 31.5, 0.0, 740, "raw", 1.0, "dilim", 20, 0),
    ("Patates Püresi (Az Sütlü, Ev Yapımı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 108, 2.2, 17.5, 3.2, 1.6, 260, "cooked", 1.0, "porsiyon", 200, 0),
    ("Soğuk Kahve (Iced Americano, Sade)", "Starbucks / Kahve Dünyası", "Dışarıda", "İçecek", 2, 0.1, 0.2, 0.0, 0.0, 4, "cooked", 1.0, "grande bardak", 350, 1),
    ("Cheesecake (San Sebastian / Limonlu)", "Pastane / Kafe", "Dışarıda", "Tatlı & Atıştırmalık", 335, 6.2, 28.0, 22.0, 0.4, 240, "cooked", 1.0, "dilim", 130, 0),
    ("Brownie (Çikolatalı)", "Pastane / Eti", "Dışarıda", "Tatlı & Atıştırmalık", 418, 5.5, 48.0, 22.5, 2.8, 195, "cooked", 1.0, "dilim", 70, 0),
    ("Pre-Workout (Şekersiz, 1 Ölçek)", "HIQ / Hardline / BigJoy", "Genel", "Supplement", 15, 0.0, 3.5, 0.0, 0.0, 180, "raw", 1.0, "ölçek", 12, 0),
    ("Omega-3 Balık Yağı (1 Kapsül)", "Ocean / Solgar", "Genel", "Supplement", 900, 0.0, 0.0, 100.0, 0.0, 0, "raw", 1.0, "kapsül", 1.2, 0),

    # ==================== BAHARAT & TUZ (Tutam / Çay Kaşığı Hassasiyeti!) ====================
    ("Sofra Tuzu (İyotlu)", "Billur / Rafine", "BİM", "Baharat & Tuz", 0, 0.0, 0.0, 0.0, 0.0, 38758, "raw", 1.0, "tutam", 0.5, 1),
    ("Deniz Tuzu", "Billur / Migros", "Migros", "Baharat & Tuz", 0, 0.0, 0.0, 0.0, 0.0, 38100, "raw", 1.0, "tutam", 0.5, 0),
    ("Himalaya Tuzu (Pembe)", "Bağdat / Migros", "Migros", "Baharat & Tuz", 0, 0.0, 0.0, 0.0, 0.0, 36800, "raw", 1.0, "tutam", 0.5, 0),
    ("Karabiber (Çekilmiş)", "Bağdat / Destan", "BİM", "Baharat & Tuz", 251, 10.4, 64.0, 3.3, 25.3, 20, "raw", 1.0, "çay kaşığı", 2.5, 0),
    ("Pul Biber (Kırmızı)", "Bağdat / Destan", "A101", "Baharat & Tuz", 318, 12.0, 56.6, 17.3, 27.2, 30, "raw", 1.0, "çay kaşığı", 3.0, 0),
    ("Tarçın (Toz)", "Bağdat / Dr. Oetker", "Migros", "Baharat & Tuz", 247, 4.0, 80.6, 1.2, 53.1, 10, "raw", 1.0, "çay kaşığı", 2.5, 0),
    ("Kimyon (Toz)", "Bağdat / Destan", "BİM", "Baharat & Tuz", 375, 17.8, 44.2, 22.3, 10.5, 168, "raw", 1.0, "çay kaşığı", 2.5, 0),
    ("Kekik (Kuru)", "Bağdat / Destan", "A101", "Baharat & Tuz", 276, 9.1, 63.9, 7.4, 37.0, 55, "raw", 1.0, "çay kaşığı", 1.5, 0),
    ("Sade Tahin Helvası", "Koska / Serel", "BİM", "Tatlı & Atıştırmalık", 528, 12.0, 46.5, 32.0, 4.5, 70, "cooked", 1.0, "dilim", 40, 0),
    ("Fırında Somon (Pişmiş)", "Ev / Restoran", "Ev Yemeği", "Balık & Deniz Ürünleri", 232, 24.5, 0.0, 14.5, 0.0, 85, "cooked", 1.0, "fileto", 150, 0),
    ("Izgara Tavuk Göğsü (Pişmiş)", "Ev / Restoran", "Ev Yemeği", "Et & Tavuk", 152, 30.8, 0.0, 2.6, 0.0, 95, "cooked", 1.0, "porsiyon", 150, 1),
    ("Haşlanmış Yumurta (Pişmiş)", "Ev Yemeği", "Ev Yemeği", "Yumurta & Süt Ürünleri", 155, 12.6, 1.1, 10.6, 0.0, 124, "cooked", 1.0, "adet", 55, 1),
    ("Haşlanmış Patates (Tuzsuz, Pişmiş)", "Ev Yemeği", "Ev Yemeği", "Tahıl & Bakliyat", 86, 1.9, 20.0, 0.1, 1.8, 5, "cooked", 1.0, "orta boy", 170, 1),
    ("Haşlanmış Baldo Pirinç (Yağsız, Pişmiş)", "Ev Yemeği", "Ev Yemeği", "Tahıl & Bakliyat", 128, 2.5, 28.4, 0.2, 0.5, 2, "cooked", 1.0, "porsiyon", 200, 1),
    ("Haşlanmış Makarna (Yağsız, Pişmiş)", "Ev Yemeği", "Ev Yemeği", "Tahıl & Bakliyat", 149, 5.1, 30.2, 0.6, 1.3, 3, "cooked", 1.0, "porsiyon", 200, 0),

    # ==================== TÜRK SUPPLEMENT & SPORCU MARKALARI (Online) ====================
    ("Grizzone Cream of Rice (Pirinç Kreması)", "Grizzone", "Online", "Tahıl & Bakliyat", 352, 9.4, 76.8, 0.8, 1.5, 10, "raw", 1.0, "ölçek", 50.0, 0),
    ("Proteinocean Whey Protein (Konsantre)", "Proteinocean", "Online", "Supplement", 346, 77.0, 6.0, 1.2, 0.5, 160, "raw", 1.0, "ölçek", 25.0, 0),
    ("Proteinocean Whey Isolate", "Proteinocean", "Online", "Supplement", 364, 85.0, 2.5, 1.0, 0.0, 150, "raw", 1.0, "ölçek", 25.0, 0),
    ("Proteinocean Cream of Rice (Pirinç Unu / Kreması)", "Proteinocean", "Online", "Tahıl & Bakliyat", 354, 8.0, 78.5, 0.8, 1.4, 10, "raw", 1.0, "ölçek", 50.0, 0),
    ("Grizzone Whey Protein", "Grizzone", "Online", "Supplement", 375, 73.0, 10.0, 4.5, 1.0, 180, "raw", 1.0, "ölçek", 33.0, 0),
    ("HIQ Cream of Rice (Pirinç Kreması)", "HIQ", "Online", "Tahıl & Bakliyat", 355, 7.8, 79.0, 0.7, 1.2, 10, "raw", 1.0, "ölçek", 50.0, 0),
    ("HIQ High Pro+ Whey Protein", "HIQ", "Online", "Supplement", 380, 78.0, 6.5, 4.5, 0.5, 170, "raw", 1.0, "ölçek", 30.0, 0),
    ("BigJoy BigWhey Classic", "BigJoy", "Online", "Supplement", 382, 72.7, 8.5, 6.0, 1.0, 190, "raw", 1.0, "ölçek", 33.0, 0),
    ("Hardline Whey 3Matrix", "Hardline", "Online", "Supplement", 385, 80.0, 5.5, 4.5, 0.5, 180, "raw", 1.0, "ölçek", 30.0, 0),
    ("Proteinocean Fıstık Ezmesi (Şekersiz)", "Proteinocean", "Online", "Supplement", 595, 28.0, 12.0, 49.0, 8.0, 10, "raw", 1.0, "yemek kaşığı", 16.0, 0),
    ("Proteinocean Pirinç Patlağı", "Proteinocean", "Online", "Tahıl & Bakliyat", 382, 8.0, 81.0, 2.5, 3.0, 120, "raw", 1.0, "adet", 8.0, 0),

    # ==================== FAZ 5: SOKAK LEZZETLERİ & FAST FOOD ====================
    ("Islak Hamburger (Taksim Usulü)", "Sokak Lezzeti", "Dışarıda", "Fast Food & Dışarıda", 256, 11.5, 28.5, 10.5, 1.4, 620, "cooked", 1.0, "adet", 110, 0),
    ("İzmir Kumru (Sandviç)", "Sokak Lezzeti", "Dışarıda", "Fast Food & Dışarıda", 285, 12.5, 30.0, 12.8, 1.8, 780, "cooked", 1.0, "adet", 240, 0),
    ("Balık Ekmek (Uskumru, Yarım Ekmek)", "Sokak Lezzeti", "Dışarıda", "Fast Food & Dışarıda", 216, 13.2, 25.0, 7.0, 1.6, 480, "cooked", 1.0, "yarım ekmek", 250, 0),
    ("Patso (Patatesli Sosisli Sandviç)", "Büfe", "Dışarıda", "Fast Food & Dışarıda", 278, 7.5, 35.0, 12.0, 2.2, 640, "cooked", 1.0, "adet", 230, 0),
    ("Tavuk Şiş Dürüm (Lavaşlı)", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 208, 15.5, 22.5, 6.2, 1.6, 540, "cooked", 1.0, "dürüm", 240, 0),
    ("Hatay Usulü Zurna Tavuk Döner Dürüm", "Dönerci", "Dışarıda", "Fast Food & Dışarıda", 235, 12.5, 24.5, 9.6, 1.5, 680, "cooked", 1.0, "dürüm", 340, 0),
    ("Ekmek Arası Köfte (Yarım Ekmek)", "Köfteci", "Dışarıda", "Fast Food & Dışarıda", 248, 12.8, 27.5, 9.6, 1.6, 610, "cooked", 1.0, "yarım ekmek", 240, 0),
    ("Soğan Halkası (Kızartma, Fast Food)", "Burger King / Popeyes", "Dışarıda", "Fast Food & Dışarıda", 324, 4.5, 39.0, 16.5, 2.5, 540, "cooked", 1.0, "porsiyon (8 adet)", 100, 0),
    ("Çıtır Tavuk Kanat (Kızartma / KFC)", "KFC / Popeyes", "Dışarıda", "Fast Food & Dışarıda", 292, 18.5, 12.0, 19.0, 0.8, 690, "cooked", 1.0, "adet", 65, 0),
    ("Çıtır Tavuk Tenders / Şerit (KFC / Popeyes)", "KFC / Popeyes", "Dışarıda", "Fast Food & Dışarıda", 255, 18.0, 17.0, 12.8, 0.9, 650, "cooked", 1.0, "adet", 45, 0),
    ("Sosisli Sandviç (Hot Dog)", "Büfe", "Dışarıda", "Fast Food & Dışarıda", 268, 10.0, 27.0, 13.2, 1.4, 780, "cooked", 1.0, "adet", 160, 0),
    ("Ayvalık Tostu (Karışık)", "Büfe", "Dışarıda", "Fast Food & Dışarıda", 296, 11.5, 30.0, 14.4, 1.8, 740, "cooked", 1.0, "adet", 220, 0),
    ("Midye Tava (Tarator Soslu)", "Sokak Lezzeti", "Dışarıda", "Fast Food & Dışarıda", 242, 12.0, 18.0, 13.5, 0.8, 560, "cooked", 1.0, "porsiyon", 150, 0),
    ("İçli Köfte (Kızartma)", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 262, 9.5, 27.5, 12.5, 2.8, 510, "cooked", 1.0, "adet", 90, 0),
    ("İçli Köfte (Haşlama)", "Ev / Restoran", "Dışarıda", "Fast Food & Dışarıda", 196, 9.2, 26.0, 6.0, 2.8, 440, "cooked", 1.0, "adet", 90, 0),
    ("Kuzu Şiş (Sadece Et, Izgara)", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 238, 23.0, 1.0, 15.8, 0.0, 490, "cooked", 1.0, "porsiyon", 180, 0),
    ("Çöp Şiş Dürüm", "Kebapçı", "Dışarıda", "Fast Food & Dışarıda", 242, 13.8, 22.5, 10.8, 1.5, 590, "cooked", 1.0, "dürüm", 230, 0),
    ("Kuşbaşılı Pide (Kaşarsız)", "Pideci", "Dışarıda", "Fast Food & Dışarıda", 252, 13.0, 30.5, 8.6, 1.8, 570, "cooked", 1.0, "porsiyon", 300, 0),
    ("Tantuni (Somun Ekmek Arası, Tavuk)", "Tantunici", "Dışarıda", "Fast Food & Dışarıda", 224, 12.5, 26.5, 7.6, 1.6, 580, "cooked", 1.0, "yarım ekmek", 230, 0),
    ("Tavuklu Wrap (Izgara, Kafe)", "Kafe / Restoran", "Dışarıda", "Fast Food & Dışarıda", 198, 13.5, 21.5, 6.4, 2.2, 490, "cooked", 1.0, "adet", 250, 0),
    ("Falafel Dürüm (Humuslu)", "Sokak Lezzeti", "Dışarıda", "Fast Food & Dışarıda", 225, 7.5, 30.5, 8.0, 4.8, 520, "cooked", 1.0, "dürüm", 240, 0),
    ("Kızarmış Patates (Fırın / Airfryer, Az Yağlı)", "Ev / Dışarıda", "Dışarıda", "Fast Food & Dışarıda", 154, 2.8, 27.5, 3.6, 2.6, 210, "cooked", 1.0, "porsiyon", 150, 0),
    ("Nohutlu Pilav (Sokak / Pilavcı)", "Pilavcı", "Dışarıda", "Fast Food & Dışarıda", 166, 4.6, 28.5, 3.8, 2.2, 340, "cooked", 1.0, "porsiyon", 280, 0),
    ("Boyoz (İzmir, Sade)", "Fırın / Sokak Lezzeti", "Dışarıda", "Ekmek & Hamur İşi", 388, 7.5, 45.0, 19.8, 1.6, 480, "cooked", 1.0, "adet", 75, 0),
    ("Kıymalı Börek (Kol / Tepsi)", "Börekçi", "Dışarıda", "Ekmek & Hamur İşi", 315, 10.2, 32.0, 16.2, 1.5, 640, "cooked", 1.0, "porsiyon", 150, 0),
    ("Kürt Böreği (Sade, Pudra Şekersiz)", "Börekçi", "Dışarıda", "Ekmek & Hamur İşi", 368, 7.2, 44.0, 18.2, 1.4, 510, "cooked", 1.0, "porsiyon", 140, 0),

    # ==================== FAZ 5: BİM / A101 / ŞOK / MİGROS FİT & MARKET ====================
    ("Protein Puding (Vanilyalı / Muzlu)", "Pınar / İçim Fit", "Migros", "Supplement", 80, 10.0, 6.5, 1.5, 0.4, 68, "raw", 1.0, "kase", 200, 0),
    ("Protein Süt (Kahveli / Latte, 500ml)", "Pınar Protein / İçim Fit", "Migros", "Supplement", 56, 5.2, 6.0, 1.2, 0.2, 62, "raw", 1.0, "kutu (500ml)", 500, 0),
    ("Protein Süt (Çilekli / Muzlu, 500ml)", "Dost / BİM", "BİM", "Supplement", 60, 5.0, 7.2, 1.2, 0.2, 65, "raw", 1.0, "kutu (500ml)", 500, 0),
    ("Yüksek Protein Bar (Kakaolu, ŞOK)", "Fit / ŞOK", "ŞOK", "Supplement", 358, 28.0, 34.0, 12.0, 7.0, 210, "cooked", 1.0, "adet", 50, 0),
    ("BİM Dost Probiyotik Kefir (Light / Az Yağlı)", "Dost", "BİM", "Yumurta & Süt Ürünleri", 42, 3.2, 4.4, 1.2, 0.0, 45, "raw", 1.0, "su bardağı", 200, 0),
    ("ŞOK Mis Yarım Yağlı Yoğurt", "Mis", "ŞOK", "Yumurta & Süt Ürünleri", 56, 3.8, 4.6, 2.1, 0.0, 50, "raw", 1.0, "kase", 200, 0),
    ("ŞOK Mis Az Yağlı Lor Peyniri", "Mis", "ŞOK", "Yumurta & Süt Ürünleri", 102, 17.0, 2.6, 2.5, 0.0, 150, "raw", 1.0, "porsiyon", 100, 0),
    ("ŞOK Anadolu Mutfağı Pilavlık Bulgur (Çiğ)", "Anadolu Mutfağı", "ŞOK", "Tahıl & Bakliyat", 342, 12.2, 71.0, 1.4, 12.0, 16, "raw", 2.6, "porsiyon", 100, 0),
    ("ŞOK Anadolu Mutfağı Kırmızı Mercimek (Çiğ)", "Anadolu Mutfağı", "ŞOK", "Tahıl & Bakliyat", 346, 24.5, 56.8, 1.2, 10.8, 7, "raw", 2.7, "porsiyon", 80, 0),
    ("ŞOK Piyale Tam Buğday Makarna (Çiğ)", "Piyale", "ŞOK", "Tahıl & Bakliyat", 348, 13.2, 66.5, 2.4, 8.2, 8, "raw", 2.4, "porsiyon", 100, 0),
    ("A101 Birşah Light Yoğurt (%0.5 Yağlı)", "Birşah", "A101", "Yumurta & Süt Ürünleri", 44, 4.2, 5.2, 0.6, 0.0, 52, "raw", 1.0, "kase", 200, 0),
    ("A101 Peynes Light Beyaz Peynir", "Peynes", "A101", "Yumurta & Süt Ürünleri", 172, 19.0, 2.2, 9.5, 0.0, 760, "raw", 1.0, "dilim", 30, 0),
    ("Migros M-Life Şekersiz Çilek Reçeli", "M-Life", "Migros", "Tatlı & Atıştırmalık", 124, 0.5, 29.5, 0.2, 2.0, 18, "raw", 1.0, "tatlı kaşığı", 12, 0),
    ("Migros M-Life Hindistan Cevizi Sütü (Şekersiz)", "M-Life / Alpro", "Migros", "Yumurta & Süt Ürünleri", 22, 0.2, 1.5, 1.7, 0.0, 35, "raw", 1.0, "su bardağı", 200, 0),
    ("Yulaf Sütü (Şekersiz, Barista / Sade)", "Alpro / Nilky", "Migros", "Yumurta & Süt Ürünleri", 44, 1.0, 6.8, 1.5, 0.8, 45, "raw", 1.0, "su bardağı", 200, 0),
    ("Ton Balıklı Hazır Salata (Mısırlı / Fasulyeli)", "Dardanel / Migros", "Migros", "Balık & Deniz Ürünleri", 122, 11.5, 9.5, 4.2, 2.4, 380, "cooked", 1.0, "kutu", 160, 0),
    ("BİM Derya Light Ton Balığı (Suda, Süzülmüş)", "Derya", "BİM", "Balık & Deniz Ürünleri", 106, 24.8, 0.0, 0.8, 0.0, 350, "cooked", 1.0, "kutu", 112, 0),
    ("BİM Kelly's Fitness Club Granola (Şekersiz)", "Kelly's", "BİM", "Tahıl & Bakliyat", 412, 11.0, 60.0, 13.2, 8.8, 40, "raw", 1.0, "porsiyon", 45, 0),
    ("Uno Denge Yüksek Proteinli Ekmek", "Uno", "Migros", "Ekmek & Hamur İşi", 252, 18.5, 26.0, 7.5, 8.0, 420, "cooked", 1.0, "dilim", 35, 0),
    ("Uno Tam Buğday Tortilla Lavaş (Büyük)", "Uno", "Migros", "Ekmek & Hamur İşi", 282, 9.0, 50.5, 4.6, 5.2, 510, "cooked", 1.0, "adet", 65, 0),
    ("Eti Form Kızarmış Kepekli Ekmek", "Eti Form", "A101", "Ekmek & Hamur İşi", 376, 12.5, 64.0, 6.8, 12.0, 480, "cooked", 1.0, "dilim", 12, 0),
    ("Eti Form Limonlu / Kepekli Kraker", "Eti Form", "BİM", "Tatlı & Atıştırmalık", 415, 10.0, 66.0, 11.2, 9.0, 560, "cooked", 1.0, "paket", 50, 0),
    ("Züber Kakaolu Fındık Kreması (Şekersiz)", "Züber", "Migros", "Tatlı & Atıştırmalık", 468, 11.0, 34.0, 31.5, 8.5, 25, "raw", 1.0, "tatlı kaşığı", 15, 0),
    ("Fellas Granola Bar (Şekersiz, Kuruyemişli)", "Fellas", "Migros", "Supplement", 425, 14.0, 45.0, 20.5, 8.0, 95, "cooked", 1.0, "adet", 40, 0),
    ("BİM Performans Şekersiz Fındık Ezmesi", "Performans", "BİM", "Yağ & Kuruyemiş", 624, 15.5, 16.0, 56.0, 9.5, 10, "raw", 1.0, "yemek kaşığı", 20, 0),
    ("ŞOK Lio Sızma Zeytinyağı", "Lio", "ŞOK", "Yağ & Kuruyemiş", 884, 0.0, 0.0, 100.0, 0.0, 0, "raw", 1.0, "yemek kaşığı", 10, 0),

    # ==================== FAZ 5: TÜRK EV YEMEKLERİ ====================
    ("İmam Bayıldı (Zeytinyağlı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 118, 1.8, 9.5, 8.2, 3.2, 270, "cooked", 1.0, "adet", 220, 0),
    ("Hünkar Beğendi (Etli, Patlıcan Beğendili)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 178, 11.5, 9.0, 10.6, 1.8, 380, "cooked", 1.0, "porsiyon", 280, 0),
    ("Tas Kebabı (Dana Etli, Patatesli)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 156, 12.8, 9.5, 7.4, 1.4, 340, "cooked", 1.0, "tabak", 250, 0),
    ("Mercimek Köftesi (Ev Yapımı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 148, 6.5, 22.5, 3.4, 4.5, 320, "cooked", 1.0, "adet", 35, 0),
    ("Şakşuka (Domates Soslu Patlıcan)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 114, 1.6, 9.2, 7.8, 2.6, 260, "cooked", 1.0, "porsiyon", 160, 0),
    ("Domates Çorbası (Kaşarsız, Ev)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 52, 1.5, 7.8, 1.6, 1.0, 310, "cooked", 1.0, "kase", 250, 0),
    ("Şehriyeli Tavuk Haşlama (Sebzeli)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 98, 11.5, 6.2, 3.0, 1.0, 290, "cooked", 1.0, "tabak", 280, 0),
    ("İzmir Köfte (Fırın, Patatesli)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 168, 11.2, 12.0, 8.4, 1.4, 390, "cooked", 1.0, "porsiyon", 260, 0),
    ("Sulu Köfte (Ekşili / Sebzeli)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 116, 8.5, 9.8, 4.8, 1.2, 330, "cooked", 1.0, "tabak", 260, 0),
    ("Etli Bamya Yemeği", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 88, 6.8, 6.5, 3.8, 2.6, 280, "cooked", 1.0, "tabak", 240, 0),
    ("Zeytinyağlı Enginar (Garnitürlü)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 82, 2.6, 9.8, 3.6, 3.8, 240, "cooked", 1.0, "adet", 180, 0),
    ("Zeytinyağlı Kereviz Yemeği", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 66, 1.5, 8.5, 2.8, 2.2, 250, "cooked", 1.0, "tabak", 220, 0),
    ("Zeytinyağlı Lahana Sarması", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 118, 2.6, 17.5, 4.2, 2.2, 350, "cooked", 1.0, "porsiyon (4 adet)", 180, 0),
    ("Etli Türlü (Sebze Güveç)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 106, 7.5, 8.2, 4.8, 2.4, 310, "cooked", 1.0, "tabak", 250, 0),
    ("Kıymalı Makarna (Ev Yapımı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 172, 9.2, 22.0, 5.2, 1.5, 340, "cooked", 1.0, "tabak", 250, 0),
    ("Fırında Makarna (Beşamel Soslu, Kaşarlı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 208, 8.8, 22.5, 9.2, 1.2, 420, "cooked", 1.0, "dilim", 220, 0),
    ("Sucuklu Yumurta (2 Yumurtalı, Ev)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 228, 14.2, 1.4, 18.4, 0.0, 610, "cooked", 1.0, "porsiyon", 160, 0),
    ("Kaşarlı Omlet (2 Yumurtalı)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 212, 15.2, 1.2, 16.2, 0.0, 360, "cooked", 1.0, "porsiyon", 160, 0),
    ("Peynirli Menemen", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 134, 8.5, 4.2, 9.2, 0.9, 360, "cooked", 1.0, "porsiyon", 250, 0),
    ("Gavurdağı Salatası (Cevizli, Nar Ekşili)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 88, 2.2, 8.0, 5.4, 2.0, 120, "raw", 1.0, "kase", 200, 0),
    ("Piyaz (Kuru Fasulyeli, Tahinsiz)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 118, 6.2, 15.5, 3.4, 4.8, 240, "cooked", 1.0, "porsiyon", 200, 0),
    ("Haydari (Süzme Yoğurtlu Meze)", "Ev / Meze", "Ev Yemeği", "Ev Yemeği", 138, 6.2, 4.8, 10.5, 0.3, 280, "raw", 1.0, "yemek kaşığı", 30, 0),
    ("Köz Patlıcan Salatası (Yoğurtlu)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 64, 2.5, 6.8, 3.0, 2.2, 180, "cooked", 1.0, "porsiyon", 180, 0),
    ("Kadınbudu Köfte (Kızartma)", "Ev Yemeği", "Ev Yemeği", "Ev Yemeği", 224, 12.5, 16.5, 12.0, 0.8, 440, "cooked", 1.0, "adet", 75, 0),

    # ==================== FAZ 5: KAHVE & İÇECEKLER ====================
    ("Espresso (Tek Shot, Sade)", "Kafe / Starbucks", "Dışarıda", "İçecek", 9, 0.1, 1.7, 0.2, 0.0, 14, "cooked", 1.0, "shot", 30, 0),
    ("Double Espresso (Sade)", "Kafe / Starbucks", "Dışarıda", "İçecek", 9, 0.1, 1.7, 0.2, 0.0, 14, "cooked", 1.0, "double shot", 60, 0),
    ("Flat White (Yarım Yağlı Sütlü, Şekersiz)", "Starbucks / Kahve Dünyası", "Dışarıda", "İçecek", 42, 2.9, 4.3, 1.4, 0.0, 40, "cooked", 1.0, "fincan", 240, 0),
    ("Cortado (Az Sütlü, Şekersiz)", "Kafe", "Dışarıda", "İçecek", 28, 1.8, 2.8, 1.0, 0.0, 24, "cooked", 1.0, "bardak", 120, 0),
    ("Caffe Mocha (Çikolatalı, Kremasız)", "Starbucks / Kahve Dünyası", "Dışarıda", "İçecek", 74, 2.8, 10.5, 2.3, 0.5, 48, "cooked", 1.0, "tall bardak", 350, 0),
    ("Caramel Macchiato (Şuruplu)", "Starbucks", "Dışarıda", "İçecek", 68, 2.4, 10.0, 2.0, 0.0, 45, "cooked", 1.0, "tall bardak", 350, 0),
    ("Iced Latte (Şekersiz, Yarım Yağlı Sütlü)", "Starbucks / Kahve Dünyası", "Dışarıda", "İçecek", 32, 2.2, 3.3, 1.1, 0.0, 32, "cooked", 1.0, "grande bardak", 380, 0),
    ("Cold Brew (Sade, Şekersiz)", "Starbucks / Kafe", "Dışarıda", "İçecek", 2, 0.1, 0.3, 0.0, 0.0, 6, "raw", 1.0, "grande bardak", 350, 0),
    ("Matcha Latte (Sütlü, Az Şekerli)", "Starbucks / Kafe", "Dışarıda", "İçecek", 54, 2.5, 7.8, 1.4, 0.4, 38, "cooked", 1.0, "tall bardak", 350, 0),
    ("Chai Tea Latte (Sütlü)", "Starbucks / Kafe", "Dışarıda", "İçecek", 64, 2.1, 11.0, 1.3, 0.0, 34, "cooked", 1.0, "tall bardak", 350, 0),
    ("Türk Kahvesi (Şekerli)", "Genel", "Dışarıda", "İçecek", 54, 0.2, 13.0, 0.1, 0.0, 2, "cooked", 1.0, "fincan", 70, 0),
    ("Dibek / Menengiç Kahvesi (Sütlü, Az Şekerli)", "Kahve Dünyası", "Dışarıda", "İçecek", 78, 2.6, 9.5, 3.2, 0.4, 35, "cooked", 1.0, "fincan", 100, 0),
    ("Salep (Sütlü, Tarçınlı)", "Kafe / Pastane", "Dışarıda", "İçecek", 92, 3.0, 14.0, 2.6, 0.2, 42, "cooked", 1.0, "fincan", 200, 0),
    ("Boza (Klasik, Tarçınlı)", "Vefa / Market", "Migros", "İçecek", 122, 1.5, 27.5, 0.5, 0.8, 12, "raw", 1.0, "bardak", 200, 0),
    ("Ev Yapımı Limonata (Az Şekerli)", "Ev / Kafe", "Genel", "İçecek", 36, 0.1, 8.8, 0.0, 0.1, 4, "raw", 1.0, "bardak", 250, 0),
    ("Soğuk Çay (Şekersiz / Zero)", "Lipton Ice Tea Zero / Fuse Tea Zero", "Migros", "İçecek", 1, 0.0, 0.2, 0.0, 0.0, 10, "raw", 1.0, "kutu", 330, 0),
    ("Gazoz (Sade, Şekerli)", "Uludağ / Niğde Gazozu", "BİM", "İçecek", 42, 0.0, 10.5, 0.0, 0.0, 8, "raw", 1.0, "şişe", 250, 0),
    ("Gazoz (Şekersiz / Zero)", "Uludağ Efsane Şekersiz", "Migros", "İçecek", 0, 0.0, 0.0, 0.0, 0.0, 10, "raw", 1.0, "kutu", 330, 0),
    ("Nescafe 3'ü 1 Arada (Hazır Paket)", "Nescafe", "BİM", "İçecek", 428, 2.5, 72.0, 14.5, 1.5, 240, "raw", 1.0, "paket", 17.5, 0),
    ("Nar Suyu (Taze Sıkılmış, %100)", "Sokak / Ev", "Genel", "İçecek", 54, 0.2, 13.1, 0.3, 0.1, 9, "raw", 1.0, "bardak", 250, 0),
]


_CATEGORY_LABELS: dict[str, str] = {
    "pastane_firin": "Pastane & Fırın",
    "sokak_esnaf": "Sokak & Esnaf",
    "zincir_restoran": "Zincir Restoran",
    "ev_yemegi": "Ev Yemeği",
    "market": "Market",
    "tatli_atistirmalik": "Tatlı & Atıştırmalık",
    "icecek": "İçecek",
    "supplement": "Supplement",
    "sut_urunleri": "Yumurta & Süt Ürünleri",
    "et_tavuk": "Et & Tavuk",
    "tahil_bakliyat": "Tahıl & Bakliyat",
    "sebze_meyve": "Sebze & Meyve",
    "kuruyemis_yag": "Yağ & Kuruyemiş",
}


def get_merged_seed_catalog() -> list[tuple[Any, ...]]:
    """Return deduplicated list of core SEED_FOODS + backend/app/data/foods_catalog_tr.json."""
    global _MERGED_CACHE
    mtime = _CATALOG_JSON_PATH.stat().st_mtime if _CATALOG_JSON_PATH.is_file() else -1.0
    if _MERGED_CACHE is not None and _MERGED_CACHE[0] == mtime:
        return _MERGED_CACHE[1]

    merged: list[tuple[Any, ...]] = []
    seen_norm: set[str] = set()

    for item in SEED_FOODS:
        (
            name,
            brand,
            market_tag,
            category,
            cal,
            pro,
            carb,
            fat,
            fiber,
            sodium,
            default_state,
            cooked_ratio,
            unit_name,
            unit_grams,
            is_fav,
        ) = item
        norm_name = normalize_tr(name)
        if not norm_name or norm_name in seen_norm:
            continue
        seen_norm.add(norm_name)
        ug = float(unit_grams or 100.0)
        un = (unit_name or "porsiyon").strip() or "porsiyon"
        s_label = f"1 {un} ({int(round(ug))}g)" if ug != 100.0 else "100g"
        merged.append(
            (
                name,
                brand or "",
                market_tag or "Genel",
                category or "Genel",
                int(is_fav),
                float(cal),
                float(pro),
                float(carb),
                float(fat),
                float(fiber),
                float(sodium),
                default_state or "raw",
                float(cooked_ratio or 1.0),
                un,
                ug,
                "",  # barcode
                s_label,
                ug,  # serving_grams
                "seed",
                0,  # is_estimated
            )
        )

    if _CATALOG_JSON_PATH.is_file():
        try:
            raw_items = json.loads(_CATALOG_JSON_PATH.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Failed to parse %s: %s", _CATALOG_JSON_PATH, exc)
            raw_items = []

        if isinstance(raw_items, list):
            for rec in raw_items:
                if not isinstance(rec, dict):
                    continue
                name = str(rec.get("name") or "").strip()
                norm_name = normalize_tr(name)
                if not norm_name or norm_name in seen_norm:
                    continue
                seen_norm.add(norm_name)

                raw_cat = str(rec.get("category") or "Genel").strip()
                category = _CATEGORY_LABELS.get(raw_cat.lower(), raw_cat or "Genel")
                brand = str(rec.get("brand") or "").strip()[:80]
                barcode = str(rec.get("barcode") or "").strip()[:32]
                is_est = 1 if rec.get("is_estimated") else 0
                source = str(rec.get("source") or ("estimated_tr" if is_est else "openfoodfacts")).strip()[:40]
                market_tag = str(rec.get("market_tag") or ("Dışarıda" if is_est else "Market")).strip()[:40]
                serving_grams = float(rec.get("serving_grams") or 100.0)
                if serving_grams <= 0 or serving_grams > 5000:
                    serving_grams = 100.0
                serving_label = str(rec.get("serving_label") or "").strip()[:80]
                if not serving_label:
                    serving_label = f"1 porsiyon ({int(round(serving_grams))}g)" if serving_grams != 100.0 else "100g"
                unit_name = serving_label.split("(")[0].strip() or "porsiyon"
                if unit_name.startswith("1 "):
                    unit_name = unit_name[2:].strip() or "porsiyon"
                unit_name = unit_name[:40]

                cal = float(rec.get("kcal", rec.get("calories_per_100g", 0.0)) or 0.0)
                pro = float(rec.get("protein", rec.get("protein_per_100g", 0.0)) or 0.0)
                carb = float(rec.get("carbs", rec.get("carbs_per_100g", 0.0)) or 0.0)
                fat = float(rec.get("fat", rec.get("fat_per_100g", 0.0)) or 0.0)
                fiber = float(rec.get("fiber", rec.get("fiber_per_100g", 0.0)) or 0.0)
                sodium = float(rec.get("sodium_mg", rec.get("sodium_mg_per_100g", 0.0)) or 0.0)
                default_state = str(rec.get("default_state") or ("cooked" if is_est else "raw")).strip()
                if default_state not in ("raw", "cooked"):
                    default_state = "cooked" if is_est else "raw"

                merged.append(
                    (
                        name[:200],
                        brand,
                        market_tag,
                        category,
                        0,  # is_favorite
                        cal,
                        pro,
                        carb,
                        fat,
                        fiber,
                        sodium,
                        default_state,
                        1.0,  # cooked_weight_ratio
                        unit_name,
                        serving_grams,
                        barcode,
                        serving_label,
                        serving_grams,
                        source,
                        is_est,
                    )
                )

    _MERGED_CACHE = (mtime, merged)
    return merged


def seed_foods(conn: Any) -> int:
    """Fast idempotent bulk seeder for 505 core foods + 3,000+ foods_catalog_tr.json (250-row batches)."""
    all_items = get_merged_seed_catalog()

    # Fast startup check: if DB already has all seeded items, return immediately (<5ms)
    existing_count = int(conn.execute("SELECT COUNT(*) FROM foods WHERE is_custom = 0").fetchone()[0])
    if existing_count >= len(all_items):
        return existing_count

    # Fix legacy misnamed item if present from v1 DB
    conn.execute(
        """
        UPDATE foods
        SET name = 'Torku Banada Miniki (Kakaolu Fındık Kreması)',
            calories_per_100g = 539, protein_per_100g = 6.2, carbs_per_100g = 57.5,
            fat_per_100g = 31.0, fiber_per_100g = 3.2, sodium_mg_per_100g = 42,
            unit_name = 'paket', unit_grams = 20,
            search_norm = ?
        WHERE name = 'Torku Banada Miniki / Sade Helva' AND is_custom = 0
        """,
        (normalize_tr("Torku Banada Miniki (Kakaolu Fındık Kreması) Torku A101 Tatlı & Atıştırmalık"),),
    )

    existing_norm = {
        normalize_tr(row["name"])
        for row in conn.execute("SELECT name FROM foods WHERE is_custom = 0").fetchall()
    }
    now = now_iso()
    batch: list[tuple[Any, ...]] = []
    for item in all_items:
        (
            name,
            brand,
            market_tag,
            category,
            is_fav,
            cal,
            pro,
            carb,
            fat,
            fiber,
            sodium,
            default_state,
            cooked_ratio,
            unit_name,
            unit_grams,
            barcode,
            serving_label,
            serving_grams,
            source,
            is_estimated,
        ) = item
        norm_name = normalize_tr(name)
        if norm_name in existing_norm:
            continue
        existing_norm.add(norm_name)
        search_norm = normalize_tr(f"{name} {brand} {market_tag} {category} {barcode}")
        batch.append(
            (
                name,
                brand,
                market_tag,
                category,
                is_fav,
                cal,
                pro,
                carb,
                fat,
                fiber,
                sodium,
                default_state,
                cooked_ratio,
                unit_name,
                unit_grams,
                barcode,
                serving_label,
                serving_grams,
                source,
                is_estimated,
                search_norm,
                now,
            )
        )

    insert_sql = """
        INSERT INTO foods (
            name, brand, market_tag, category, is_custom, is_favorite,
            calories_per_100g, protein_per_100g, carbs_per_100g, fat_per_100g,
            fiber_per_100g, sodium_mg_per_100g,
            default_state, cooked_weight_ratio, unit_name, unit_grams,
            barcode, serving_label, serving_grams, source, is_estimated,
            search_norm, created_at
        ) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    chunk_size = 250
    for i in range(0, len(batch), chunk_size):
        conn.executemany(insert_sql, batch[i : i + chunk_size])

    return existing_count + len(batch)
