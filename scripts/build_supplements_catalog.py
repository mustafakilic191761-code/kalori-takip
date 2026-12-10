"""Build 340+ real Turkey Supplement & Vitamin catalog.

Outputs:
    backend/app/data/supplements_catalog_tr.json

Each entry schema:
    {
        "name": str,
        "brand": str,
        "category": str,
        "serving_size": str,
        "key_ingredients": str,
        "timing_rule": str,
        "default_time": str,
        "meal_trigger_tip": str,
        "interaction_warning": str,
        "evidence_grade": str,
    }
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = PROJECT_ROOT / "backend" / "app" / "data" / "supplements_catalog_tr.json"

VALID_CATEGORIES = {
    "kreatin",
    "whey_protein",
    "izole_kazein",
    "gainer",
    "pre_workout",
    "bcaa_eaa",
    "glutamin",
    "karnitin_termogenik",
    "vitamin_d3_k2",
    "omega3",
    "magnezyum",
    "cinko_zma",
    "multivitamin",
    "b_vitamini_b12",
    "c_vitamini",
    "demir",
    "kolajen",
    "elektrolit",
    "uyku_stres",
    "probiyotik",
}

VALID_TIMING_RULES = {
    "yagli_ogunle",
    "herhangi_ogun",
    "ac_karnina",
    "antrenman_oncesi",
    "antrenman_sonrasi",
    "gece_yatmadan",
}

GRADE_A = "A - Güçlü Kanıt (ISSN)"
GRADE_B = "B - Orta Kanıt"
GRADE_C = "C - Duruma Bağlı"

# Category defaults: (timing_rule, default_time, meal_trigger_tip, interaction_warning, evidence_grade)
CATEGORY_DEFAULTS: dict[str, tuple[str, str, str, str, str]] = {
    "kreatin": (
        "herhangi_ogun",
        "13:30",
        "Her gün düzenli 3-5g alım önemlidir; karbonhidratlı bir öğünle ve bol suyla alınması kas içi tutulumu destekler.",
        "Yetersiz su tüketiminde hafif mide hassasiyeti yapabilir; günlük su alımını en az +500 ml artır.",
        GRADE_A,
    ),
    "whey_protein": (
        "antrenman_sonrasi",
        "18:30",
        "Hızlı sindirilen protein kaynağıdır; antrenman sonrası veya gün içi protein açığını kapatmak için idealdir.",
        "Laktoz intoleransı varsa izole whey veya su ile tüketim tercih edilmelidir.",
        GRADE_A,
    ),
    "izole_kazein": (
        "antrenman_sonrasi",
        "18:30",
        "Düşük laktozlu izole formlar hızlı emilir; kazein formları ise gece uzun süreli amino asit salımı sağlar.",
        "",
        GRADE_A,
    ),
    "gainer": (
        "antrenman_sonrasi",
        "18:30",
        "Yüksek kalorili karbonhidrat + protein desteğidir; ana öğünlerin yerine değil, ek kalori hedefi için tüketilmelidir.",
        "Yüksek karbonhidrat içeriği nedeniyle kilo verme (cutting) döneminde dikkatli kullanılmalıdır.",
        GRADE_B,
    ),
    "pre_workout": (
        "antrenman_oncesi",
        "17:00",
        "Antrenmandan 20-30 dakika önce al; hafif karbonhidratlı bir ara öğün sonrası mideyi daha rahat tutar.",
        "Yüksek kafein içerir; uyku kalitesi için yatmadan en az 6 saat önce ve diğer kafeinli içeceklerle çakıştırmadan kullan.",
        GRADE_A,
    ),
    "bcaa_eaa": (
        "antrenman_oncesi",
        "17:15",
        "Günlük toplam protein yeterliyse zorunlu değildir; özellikle aç karnına yapılan antrenmanlarda kas yıkımını azaltmaya destek olur.",
        "",
        GRADE_B,
    ),
    "glutamin": (
        "antrenman_sonrasi",
        "18:30",
        "Yoğun antrenman dönemlerinde ve bağırsak bariyeri desteğinde antrenman sonrası veya öğünle alınabilir.",
        "",
        GRADE_C,
    ),
    "karnitin_termogenik": (
        "antrenman_oncesi",
        "17:00",
        "Antrenmandan 20-30 dakika önce alınır; tek başına yağ yakmaz, yalnızca kalori açığına destek olur.",
        "Termojenik formüller kafein/uyarıcı içerir; geç saatlerde kullanma ve tansiyon hassasiyetinde dikkat et.",
        GRADE_C,
    ),
    "vitamin_d3_k2": (
        "yagli_ogunle",
        "13:30",
        "Yağda çözünen vitaminlerdir (D3 ve K2); en az 5-10g sağlıklı yağ içeren ana öğünle alındığında emilimi belirgin artar.",
        "Kan sulandırıcı (varfarin vb.) kullanıyorsan K2 içeriği için mutlaka doktoruna danış.",
        GRADE_A,
    ),
    "omega3": (
        "yagli_ogunle",
        "13:30",
        "Yağ içeren bir ana öğünle birlikte alınması EPA/DHA emilimini artırır ve ağızda balık tadı/reflü oluşumunu azaltır.",
        "Yüksek dozlarda (>3g EPA+DHA) kan sulandırıcı ilaçlarla etkileşebilir.",
        GRADE_A,
    ),
    "magnezyum": (
        "gece_yatmadan",
        "22:30",
        "Bisglisinat/sitrat formları yüksek emilimlidir; akşam yemeği sonrası veya yatmadan 30-60 dk önce sinir sistemi gevşemesini destekler.",
        "Yüksek doz kalsiyum veya demir takviyesiyle aynı anda almak emilimi azaltabilir; 2 saat ara bırak.",
        GRADE_A,
    ),
    "cinko_zma": (
        "gece_yatmadan",
        "22:30",
        "Çinko ve ZMA genellikle yatmadan 30-60 dk önce alınır; mide hassasiyeti yaparsa hafif bir öğünle tüketilebilir.",
        "Kalsiyum (süt/yoğurt/peynir) ve demir çinko emilimini azaltır; süt ürünlerinden en az 2 saat ayrı al.",
        GRADE_B,
    ),
    "multivitamin": (
        "herhangi_ogun",
        "09:00",
        "İçeriğindeki yağda çözünen vitaminler nedeniyle kahvaltı veya öğle yemeğiyle birlikte alınması hem emilimi artırır hem mideyi korur.",
        "B vitaminleri nedeniyle geç saatlerde alınırsa hafif uyku açabilir; sabah/öğle tercih et.",
        GRADE_B,
    ),
    "b_vitamini_b12": (
        "herhangi_ogun",
        "09:00",
        "Suda çözünen B vitaminleri enerji metabolizmasını destekler; sabah veya öğle öğünüyle alınması önerilir.",
        "Akşam geç saatlerde alım bazı kişilerde uykuya geçişi zorlaştırabilir.",
        GRADE_A,
    ),
    "c_vitamini": (
        "herhangi_ogun",
        "09:00",
        "Herhangi bir öğünle alınabilir; demir takviyesiyle birlikte alındığında demir emilimini belirgin artırır.",
        "Yüksek doz (>1000 mg) tek seferde mide hassasiyeti yapabilir; bölünmüş doz daha konforludur.",
        GRADE_A,
    ),
    "demir": (
        "ac_karnina",
        "08:30",
        "En yüksek emilim aç karnına ve C vitaminiyle birlikte sağlanır; yemek sonrası en az 2 saat beklenmesi önerilir.",
        "Çay, kahve (tanen/kafein), süt ürünleri (kalsiyum) ve çinko/magnezyum demir emilimini ciddi azaltır; en az 2 saat ara bırak!",
        GRADE_A,
    ),
    "kolajen": (
        "herhangi_ogun",
        "13:30",
        "C vitamini içeren bir öğünle veya antrenmandan 45-60 dk önce alınması tendon/eklem kolajen sentezini destekler.",
        "",
        GRADE_B,
    ),
    "elektrolit": (
        "antrenman_oncesi",
        "17:15",
        "Yoğun terleme, sıcak hava veya düşük karbonhidratlı diyetlerde antrenman öncesi/sırası bol suyla tüketilir.",
        "Yüksek tansiyon veya böbrek hassasiyetinde sodyum/potasyum miktarına dikkat edilmelidir.",
        GRADE_A,
    ),
    "uyku_stres": (
        "gece_yatmadan",
        "22:30",
        "Yatmadan 30-60 dakika önce alınması gevşeme ve uyku kalitesini destekler.",
        "Araç kullanımı öncesi alma; düzenli antidepresan/tiroid ilacı kullanıyorsan (özellikle ashwagandha/melatonin) doktoruna danış.",
        GRADE_B,
    ),
    "probiyotik": (
        "herhangi_ogun",
        "09:00",
        "Kahvaltıdan hemen önce veya kahvaltıyla birlikte oda sıcaklığında suyla alınması canlı bakterilerin mide asidinden geçişini kolaylaştırır.",
        "Sıcak çay/kahve ile birlikte yutma; antibiyotik kullanıyorsan en az 2-3 saat ara bırak.",
        GRADE_B,
    ),
}


def build_catalog() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    def add(
        name: str,
        brand: str,
        category: str,
        serving_size: str,
        key_ingredients: str,
        timing_rule: str | None = None,
        default_time: str | None = None,
        meal_trigger_tip: str | None = None,
        interaction_warning: str | None = None,
        evidence_grade: str | None = None,
    ) -> None:
        assert category in VALID_CATEGORIES, f"Invalid category: {category}"
        d_tr, d_tm, d_tip, d_warn, d_grade = CATEGORY_DEFAULTS[category]
        tr = timing_rule or d_tr
        assert tr in VALID_TIMING_RULES, f"Invalid timing_rule: {tr}"
        items.append(
            {
                "name": name.strip(),
                "brand": brand.strip(),
                "category": category,
                "serving_size": serving_size.strip(),
                "key_ingredients": key_ingredients.strip(),
                "timing_rule": tr,
                "default_time": default_time or d_tm,
                "meal_trigger_tip": meal_trigger_tip if meal_trigger_tip is not None else d_tip,
                "interaction_warning": interaction_warning if interaction_warning is not None else d_warn,
                "evidence_grade": evidence_grade or d_grade,
            }
        )

    # =====================================================================
    # 1. HARDLINE NUTRITION
    # =====================================================================
    b = "Hardline Nutrition"
    add("Hardline Creapure %100 Mikronize Kreatin", b, "kreatin", "5g (1 ölçek)", "5000 mg Creapure Kreatin Monohidrat")
    add("Hardline Krea-Genic Kreatin", b, "kreatin", "4 kapsül", "3000 mg Çift Tamponlu Kreatin")
    add("Hardline Whey 3Matrix", b, "whey_protein", "30g (1 ölçek)", "24g Protein (WPC+WPI+WPH), 2g Kreatin, 5.5g BCAA")
    add("Hardline Whey 3Matrix Base", b, "whey_protein", "30g (1 ölçek)", "24g Whey Protein, 5.4g BCAA, Düşük Şeker")
    add("Hardline Vmax Protein (Bitkisel)", b, "izole_kazein", "30g (1 ölçek)", "24g Bezelye Proteini İzolatı, Laktozsuz")
    add("Hardline Progainer", b, "gainer", "200g (5 ölçek)", "786 kcal, 38g Protein, 150g Karbonhidrat, 2.5g Kreatin")
    add("Hardline Nox2 Pre-Workout", b, "pre_workout", "20g (1 ölçek)", "3000 mg Arjinin, 2000 mg Beta-Alanin, 210 mg Kafein, Kreatin")
    add("Hardline Kafein 200 mg", b, "pre_workout", "1 kapsül", "200 mg Saf Kafein Anhidroz", default_time="17:00")
    add("Hardline BCAA Fusion 4:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "7000 mg BCAA (4:1:1), 1000 mg Glutamin, B6 Vitamini")
    add("Hardline BCAA Matrix", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (2:1:1), Elektrolitler")
    add("Hardline Glutapure %100 L-Glutamin", b, "glutamin", "5g (1 ölçek)", "5000 mg Saf L-Glutamin")
    add("Hardline Karnitin Thermo Sıvı 2000 mg", b, "karnitin_termogenik", "30 ml (1 kapak)", "2000 mg L-Karnitin, 100 mg Kafein, Taurin, Yeşil Çay")
    add("Hardline Burner Termojenik", b, "karnitin_termogenik", "2 tablet", "Garcinia, Yeşil Çay, L-Karnitin, Taurin, Krom")
    add("Hardline CLA One", b, "karnitin_termogenik", "2 softjel", "2000 mg Konjuge Linoleik Asit (CLA)", timing_rule="yagli_ogunle", default_time="13:30")
    add("Hardline ZMA", b, "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6 Vitamini")
    add("Hardline Vitamin Mineral", b, "multivitamin", "2 tablet", "12 Vitamin + 9 Mineral + Kore Ginsengi")
    add("Hardline Tribulus Terrestris", b, "uyku_stres", "1 tablet", "1000 mg Tribulus Ekstresi (%45 Saponin)", evidence_grade=GRADE_C)
    add("Hardline Arginine 1250 mg", b, "pre_workout", "3 kapsül", "3750 mg L-Arjinin HCl", evidence_grade=GRADE_B)

    # =====================================================================
    # 2. BIGJOY SPORTS
    # =====================================================================
    b = "BigJoy Sports"
    add("BigJoy Creabig Mikronize Kreatin", b, "kreatin", "5g (1 ölçek)", "5000 mg %100 Mikronize Kreatin Monohidrat")
    add("BigJoy Creabig Creapure", b, "kreatin", "5g (1 ölçek)", "5000 mg Alman Creapure Kreatin Monohidrat")
    add("BigJoy BigWhey Classic", b, "whey_protein", "33g (1 ölçek)", "24g Whey Protein, 5.5g BCAA, 4.2g Glutamin")
    add("BigJoy BigWhey Go (Tek Kullanımlık)", b, "whey_protein", "33g (1 şase)", "24g Whey Protein, Pratik Tekli Paket")
    add("BigJoy BigWhey Whey Isolate", b, "izole_kazein", "30g (1 ölçek)", "26g İzole Whey Protein, <0.5g Yağ, <1g Karb")
    add("BigJoy BigMass GH Factors Gainer", b, "gainer", "100g (2 ölçek)", "388 kcal, 16g Protein, 78g Karbonhidrat, Arjinin")
    add("BigJoy Predator Pre-Workout", b, "pre_workout", "17g (1 ölçek)", "3200 mg Beta-Alanin, 4000 mg Sitrülin Malat, 210 mg Kafein")
    add("BigJoy Big2 (Citrulline + Arginine Pump)", b, "pre_workout", "10g (1 ölçek)", "4000 mg L-Sitrülin, 3000 mg L-Arjinin, Kafeinsiz", interaction_warning="", evidence_grade=GRADE_B)
    add("BigJoy BCAABig 4:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (4:1:1), 2000 mg Glutamin")
    add("BigJoy EAA+ Amino", b, "bcaa_eaa", "12g (1 ölçek)", "9 Esansiyel Amino Asit (EAA) + Elektrolitler")
    add("BigJoy Glutabig Glutamin", b, "glutamin", "5g (1 ölçek)", "5000 mg Mikronize L-Glutamin")
    add("BigJoy Thermonator L-Carnitine", b, "karnitin_termogenik", "30 ml (1 kapak)", "3000 mg L-Karnitin, 100 mg Kafein, Taurin, Yeşil Çay")
    add("BigJoy Ripped CLA + L-Carnitine", b, "karnitin_termogenik", "2 kapsül", "1000 mg CLA, 500 mg L-Karnitin", timing_rule="yagli_ogunle", default_time="13:30")
    add("BigJoy ZMA", b, "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6 Vitamini")
    add("BigJoy Multibig Multivitamin", b, "multivitamin", "1 tablet", "13 Vitamin + 10 Mineral Sporcu Kompleksi")
    add("BigJoy Magnezyum Sitrat + B6", b, "magnezyum", "2 kapsül", "250 mg Elementel Magnezyum (Sitrat), 5 mg B6")
    add("BigJoy Vitamin D3 + K2 Damla", b, "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3, 25 mcg Vitamin K2 (MK-7)")
    add("BigJoy Omega-3 1000 mg", b, "omega3", "2 softjel", "2000 mg Balık Yağı (360 mg EPA, 240 mg DHA)")
    add("BigJoy Collagen Beauty + C", b, "kolajen", "10g (1 ölçek)", "10000 mg Hidrolize Tip 1-3 Kolajen, 100 mg C Vitamini")
    add("BigJoy Electrolyte Hydration", b, "elektrolit", "6g (1 ölçek)", "500 mg Sodyum, 300 mg Potasyum, 100 mg Magnezyum")

    # =====================================================================
    # 3. PROTEINOCEAN
    # =====================================================================
    b = "Proteinocean"
    add("Proteinocean Kreatin Monohidrat", b, "kreatin", "3g (1 ölçek)", "3000 mg %100 Mikronize Kreatin Monohidrat")
    add("Proteinocean Creapure Kreatin", b, "kreatin", "3g (1 ölçek)", "3000 mg Creapure Patentli Kreatin Monohidrat")
    add("Proteinocean Whey Protein", b, "whey_protein", "25g (1 ölçek)", "19g Protein, 4.3g BCAA, Sindirim Enzimli")
    add("Proteinocean Whey Isolate", b, "izole_kazein", "25g (1 ölçek)", "21.3g İzole Whey Protein, %85 Protein Oranı")
    add("Proteinocean Micellar Casein", b, "izole_kazein", "30g (1 ölçek)", "23g Yavaş Salınımlı Misel Kazein", timing_rule="gece_yatmadan", default_time="22:30")
    add("Proteinocean Pea Protein (Bitkisel)", b, "izole_kazein", "25g (1 ölçek)", "20g Bezelye Proteini, Vegan & Laktozsuz")
    add("Proteinocean Mass Gainer", b, "gainer", "100g (2 ölçek)", "385 kcal, 18g Protein, 75g Karbonhidrat")
    add("Proteinocean Pre-Workout Supreme", b, "pre_workout", "10g (1 ölçek)", "2500 mg Beta-Alanin, 3000 mg Sitrülin Malat, 200 mg Kafein, Taurin")
    add("Proteinocean Pump (Kafeinsiz Pre-Workout)", b, "pre_workout", "10g (1 ölçek)", "4000 mg Sitrülin Malat, 2000 mg Arjinin, Betain, Kafeinsiz", interaction_warning="", evidence_grade=GRADE_B)
    add("Proteinocean BCAA+ 4:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (4:1:1), 1500 mg Glutamin")
    add("Proteinocean EAA+ Kompleks", b, "bcaa_eaa", "10g (1 ölçek)", "8000 mg 9 Esansiyel Amino Asit")
    add("Proteinocean L-Glutamin", b, "glutamin", "5g (1 ölçek)", "5000 mg Saf L-Glutamin")
    add("Proteinocean L-Carnitine Shot 3000 mg", b, "karnitin_termogenik", "1 ampul (60ml)", "3000 mg L-Karnitin, Yeşil Çay, B6 Vitamini")
    add("Proteinocean Thermo Burner", b, "karnitin_termogenik", "2 kapsül", "200 mg Kafein, Yeşil Çay EGCG, L-Tirozin, Biber Ekstresi")
    add("Proteinocean ZMA", b, "cinko_zma", "2 kapsül", "250 mg Magnezyum, 15 mg Çinko, 10 mg B6")
    add("Proteinocean Vitamin D3 + K2", b, "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3, 25 mcg K2 (Zeytinyağı Bazlı)")
    add("Proteinocean Omega-3 IFOS", b, "omega3", "2 kapsül", "2000 mg Balık Yağı (660 mg EPA, 440 mg DHA)")
    add("Proteinocean Magnezyum Bisglisinat", b, "magnezyum", "2 kapsül", "200 mg Elementel Magnezyum (Şelat Bisglisinat)")
    add("Proteinocean Multivitamin + Mineral", b, "multivitamin", "1 tablet", "12 Vitamin + 9 Mineral Günlük Destek")
    add("Proteinocean Kolajen + Hyaluronik Asit", b, "kolajen", "10g (1 ölçek)", "10000 mg Hidrolize Kolajen Peptit, 100 mg C Vitamini, 100 mg Hyaluronik Asit")
    add("Proteinocean Electrolyte Powder", b, "elektrolit", "6g (1 ölçek)", "600 mg Sodyum, 300 mg Potasyum, 100 mg Magnezyum")
    add("Proteinocean Ashwagandha KSM-66", b, "uyku_stres", "1 kapsül", "300 mg KSM-66 Ashwagandha Kök Ekstresi")
    add("Proteinocean Melatonin 3 mg", b, "uyku_stres", "1 tablet", "3 mg Melatonin", default_time="22:30", evidence_grade=GRADE_A)
    add("Proteinocean Vitamin C 1000 mg + Çinko", b, "c_vitamini", "1 tablet", "1000 mg C Vitamini, 10 mg Çinko")

    # =====================================================================
    # 4. HIQ NUTRITION
    # =====================================================================
    b = "HIQ Nutrition"
    add("HIQ Creatine 100% Pure (200 Mesh)", b, "kreatin", "5g (1 ölçek)", "5000 mg 200 Mesh Mikronize Kreatin Monohidrat")
    add("HIQ Creapure Kreatin", b, "kreatin", "5g (1 ölçek)", "5000 mg Alman Creapure Kreatin Monohidrat")
    add("HIQ High Pro+ Whey Protein", b, "whey_protein", "30g (1 ölçek)", "23.4g Protein, 5.2g BCAA, Alman Ham Madde")
    add("HIQ ISO Pro Whey Isolate", b, "izole_kazein", "30g (1 ölçek)", "26.5g İzole Whey Protein, Düşük Laktoz")
    add("HIQ Casein Pro", b, "izole_kazein", "30g (1 ölçek)", "24g Misel Kazein Protein", timing_rule="gece_yatmadan", default_time="22:30")
    add("HIQ Gain Deluxe Mass Gainer", b, "gainer", "100g (2 ölçek)", "392 kcal, 20g Protein, 74g Karbonhidrat")
    add("HIQ Smash Pro Pre-Workout", b, "pre_workout", "15g (1 ölçek)", "3200 mg Beta-Alanin, 5000 mg Sitrülin Malat, 210 mg Kafein, L-Tirozin")
    add("HIQ Pump Pro (Stim-Free)", b, "pre_workout", "12g (1 ölçek)", "6000 mg Sitrülin Malat, 2500 mg Betain, Gliserol, Kafeinsiz", interaction_warning="", evidence_grade=GRADE_B)
    add("HIQ BCAA Energy 2:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (2:1:1), 100 mg Kafein")
    add("HIQ EAA Pro", b, "bcaa_eaa", "12g (1 ölçek)", "9000 mg Esansiyel Amino Asit + B6")
    add("HIQ L-Glutamine 100% Pure", b, "glutamin", "5g (1 ölçek)", "5000 mg Fermente L-Glutamin")
    add("HIQ L-Carnitine Liquid 3000 mg", b, "karnitin_termogenik", "30 ml", "3000 mg L-Karnitin, Yeşil Çay, B6 Vitamini")
    add("HIQ Shredder Termojenik", b, "karnitin_termogenik", "2 kapsül", "200 mg Kafein, Yeşil Çay, Sinefrin, L-Tirozin")
    add("HIQ ZMA Pro", b, "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6")
    add("HIQ Vitamin D3 + K2", b, "vitamin_d3_k2", "1 kapsül", "1000 IU Vitamin D3, 50 mcg K2")
    add("HIQ Omega-3 Ultra", b, "omega3", "2 softjel", "2000 mg Balık Yağı (660 mg EPA, 440 mg DHA)")
    add("HIQ Magnesium Complex", b, "magnezyum", "2 kapsül", "250 mg Magnezyum (Bisglisinat + Malat + Sitrat)")
    add("HIQ Multivitamin Complete", b, "multivitamin", "2 kapsül", "13 Vitamin + 11 Mineral Sporcu Formülü")
    add("HIQ Hydrolyzed Collagen", b, "kolajen", "10g (1 ölçek)", "10000 mg Tip 1-3 Kolajen Peptit + C Vitamini")
    add("HIQ Electrolytes Intra-Workout", b, "elektrolit", "8g (1 ölçek)", "700 mg Sodyum, 350 mg Potasyum, 120 mg Magnezyum")

    # =====================================================================
    # 5. SUPPLEMENTLER.COM & MYSUPPLEMENT
    # =====================================================================
    b = "Supplementler.com"
    add("Supplementler.com Creatine Monohydrate", b, "kreatin", "5g (1 ölçek)", "5000 mg Mikronize Kreatin Monohidrat")
    add("Supplementler.com Creapure Kreatin", b, "kreatin", "5g (1 ölçek)", "5000 mg Alman Creapure Kreatin")
    add("Supplementler.com Whey Protein", b, "whey_protein", "30g (1 ölçek)", "23g Whey Protein, 5.4g BCAA")
    add("Supplementler.com Whey Isolate", b, "izole_kazein", "30g (1 ölçek)", "26g İzole Whey Protein, Düşük Şeker")
    add("Supplementler.com Gainer", b, "gainer", "100g (2 ölçek)", "388 kcal, 20g Protein, 73g Karbonhidrat")
    add("Supplementler.com BCAA 2:1:1", b, "bcaa_eaa", "7g (1 ölçek)", "5000 mg BCAA (2:1:1), B6 Vitamini")
    add("Supplementler.com Glutamine", b, "glutamin", "5g (1 ölçek)", "5000 mg Saf L-Glutamin")
    add("Supplementler.com L-Carnitine Sıvı 3000 mg", b, "karnitin_termogenik", "30 ml", "3000 mg L-Karnitin, Taurin, Kafein")
    add("Supplementler.com Pre-Workout", b, "pre_workout", "12g (1 ölçek)", "3000 mg Beta-Alanin, 3000 mg Sitrülin, 200 mg Kafein")
    add("Supplementler.com ZMA", b, "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6")
    add("Supplementler.com Collagen Peptides", b, "kolajen", "10g (1 ölçek)", "10000 mg Hidrolize Kolajen")

    b = "Mysupplement"
    add("Mysupplement Kreatin Monohidrat", b, "kreatin", "5g (1 ölçek)", "5000 mg Saf Kreatin Monohidrat")
    add("Mysupplement Whey Protein", b, "whey_protein", "33g (1 ölçek)", "24g Whey Protein, 5.5g BCAA")
    add("Mysupplement Mass Gainer", b, "gainer", "100g (2 ölçek)", "384 kcal, 16g Protein, 78g Karbonhidrat")
    add("Mysupplement BCAA 4:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (4:1:1), 1500 mg Glutamin")
    add("Mysupplement L-Glutamin", b, "glutamin", "5g (1 ölçek)", "5000 mg L-Glutamin")
    add("Mysupplement L-Karnitin 2000 mg", b, "karnitin_termogenik", "30 ml", "2000 mg L-Karnitin, B6 Vitamini")
    add("Mysupplement Arjinin Toz", b, "pre_workout", "5g (1 ölçek)", "5000 mg Saf L-Arjinin", interaction_warning="", evidence_grade=GRADE_B)
    add("Mysupplement ZMA", b, "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6")

    # =====================================================================
    # 6. GRIZZONE, KINGSIZE NUTRITION, TORQ NUTRITION
    # =====================================================================
    b = "Grizzone"
    add("Grizzone Creatine Monohydrate (200 Mesh)", b, "kreatin", "5g (1 ölçek)", "5000 mg 200 Mesh Kreatin Monohidrat")
    add("Grizzone Whey Protein", b, "whey_protein", "33g (1 ölçek)", "24g Whey Protein, 5.4g BCAA")
    add("Grizzone Mass Gainer", b, "gainer", "100g (2 ölçek)", "390 kcal, 18g Protein, 76g Karbonhidrat")
    add("Grizzone Pre-Workout Dark", b, "pre_workout", "12g (1 ölçek)", "3000 mg Beta-Alanin, 4000 mg Sitrülin Malat, 210 mg Kafein")
    add("Grizzone BCAA 4:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (4:1:1)")
    add("Grizzone EAA+ Electrolytes", b, "bcaa_eaa", "12g (1 ölçek)", "8000 mg EAA + Sodyum/Potasyum")
    add("Grizzone L-Glutamine", b, "glutamin", "5g (1 ölçek)", "5000 mg L-Glutamin")
    add("Grizzone L-Carnitine Liquid", b, "karnitin_termogenik", "30 ml", "3000 mg L-Karnitin, Yeşil Çay")
    add("Grizzone ZMA", b, "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6")
    add("Grizzone Multivitamin", b, "multivitamin", "1 tablet", "12 Vitamin + 9 Mineral")

    b = "Kingsize Nutrition"
    add("Kingsize Nutrition Creatine Powder", b, "kreatin", "5g (1 ölçek)", "5000 mg Mikronize Kreatin Monohidrat")
    add("Kingsize Nutrition Whey Protein", b, "whey_protein", "30g (1 ölçek)", "24g Whey Protein, 5.5g BCAA")
    add("Kingsize Nutrition Beast Mode Pre-Workout", b, "pre_workout", "20g (1 ölçek)", "3500 mg Beta-Alanin, 5000 mg Sitrülin Malat, 210 mg Kafein, Kreatin")
    add("Kingsize Nutrition BCAA+ Glutamine", b, "bcaa_eaa", "12g (1 ölçek)", "7000 mg BCAA, 3000 mg Glutamin")
    add("Kingsize Nutrition Monster Pak Multivitamin", b, "multivitamin", "1 paket", "Yüksek Doz Vitamin + Mineral + Amino Kompleksi")
    add("Kingsize Nutrition Glutamine Powder", b, "glutamin", "5g (1 ölçek)", "5000 mg Saf L-Glutamin")
    add("Kingsize Nutrition ZMA Pro", b, "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6")
    add("Kingsize Nutrition CLA 1000 mg", b, "karnitin_termogenik", "2 softjel", "2000 mg CLA", timing_rule="yagli_ogunle", default_time="13:30")

    b = "Torq Nutrition"
    add("Torq Nutrition Kreatin Monohidrat", b, "kreatin", "5g (1 ölçek)", "5000 mg Mikronize Kreatin")
    add("Torq Nutrition Gold Whey", b, "whey_protein", "30g (1 ölçek)", "24g Whey Protein, 5.2g BCAA")
    add("Torq Nutrition Isolate Whey", b, "izole_kazein", "30g (1 ölçek)", "26g İzole Whey Protein")
    add("Torq Nutrition Gain Mass", b, "gainer", "100g (2 ölçek)", "388 kcal, 18g Protein, 75g Karbonhidrat")
    add("Torq Nutrition Pre-Workout Force", b, "pre_workout", "12g (1 ölçek)", "3000 mg Beta-Alanin, 3500 mg Sitrülin, 200 mg Kafein")
    add("Torq Nutrition BCAA 4:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA")
    add("Torq Nutrition L-Glutamin", b, "glutamin", "5g (1 ölçek)", "5000 mg L-Glutamin")
    add("Torq Nutrition L-Karnitin Thermo", b, "karnitin_termogenik", "30 ml", "2500 mg L-Karnitin, Kafein, Yeşil Çay")

    # =====================================================================
    # 7. ULUSLARARASI SPORCU MARKALARI (ON, SCITEC, WEIDER, MULTIPOWER, OLIMP, MUSCLETECH, NUTREND)
    # =====================================================================
    b = "Optimum Nutrition (ON)"
    add("Optimum Nutrition Micronized Creatine Powder", b, "kreatin", "3.4g (1 ölçek)", "3000 mg Saf Mikronize Kreatin Monohidrat")
    add("Optimum Nutrition Gold Standard 100% Whey", b, "whey_protein", "30.4g (1 ölçek)", "24g Protein (WPI+WPC+WPH), 5.5g BCAA, 4g Glutamin")
    add("Optimum Nutrition Gold Standard 100% Isolate", b, "izole_kazein", "30g (1 ölçek)", "25g Hidrolize & İzole Whey Protein, <1g Yağ")
    add("Optimum Nutrition Gold Standard 100% Casein", b, "izole_kazein", "33g (1 ölçek)", "24g Misel Kazein Protein", timing_rule="gece_yatmadan", default_time="22:30")
    add("Optimum Nutrition Serious Mass Gainer", b, "gainer", "167g (1/2 porsiyon)", "625 kcal, 25g Protein, 126g Karbonhidrat, Vitamin/Mineral")
    add("Optimum Nutrition Gold Standard Pre-Workout", b, "pre_workout", "11g (1 ölçek)", "175 mg Kafein, 1500 mg Beta-Alanin, 3000 mg Kreatin, Sitrülin")
    add("Optimum Nutrition Essential Amino Energy", b, "bcaa_eaa", "9g (2 ölçek)", "5000 mg Amino Asit, 100 mg Doğal Kafein (Yeşil Çay/Kahve)")
    add("Optimum Nutrition Glutamine Powder", b, "glutamin", "5g (1 ölçek)", "5000 mg Saf L-Glutamin")
    add("Optimum Nutrition Opti-Men Multivitamin", b, "multivitamin", "3 tablet", "25+ Vitamin/Mineral, Amino & Bitki Kompleksi")
    add("Optimum Nutrition Opti-Women Multivitamin", b, "multivitamin", "2 kapsül", "23 Vitamin/Mineral, Demir, Folik Asit, Kalsiyum")
    add("Optimum Nutrition ZMA", b, "cinko_zma", "3 kapsül", "450 mg Magnezyum, 30 mg Çinko, 10.5 mg B6")

    b = "Scitec Nutrition"
    add("Scitec Nutrition 100% Creatine Monohydrate", b, "kreatin", "3.4g (1 ölçek)", "3000 mg Mikronize Kreatin Monohidrat")
    add("Scitec Nutrition 100% Whey Protein Professional", b, "whey_protein", "30g (1 ölçek)", "22g Whey Protein, Sindirim Enzimli (Bromelain/Papain)")
    add("Scitec Nutrition 100% Whey Isolate", b, "izole_kazein", "25g (1 ölçek)", "21g İzole Whey Protein, Şekersiz")
    add("Scitec Nutrition Jumbo! Mass Gainer", b, "gainer", "110g (1/2 porsiyon)", "402 kcal, 25g Protein, 72g Karbonhidrat, Kreatin")
    add("Scitec Nutrition Hot Blood Hardcore Pre-Workout", b, "pre_workout", "12.5g (1 ölçek)", "150 mg Kafein, Beta-Alanin, Kreatin, Sitrülin, Elektrolit")
    add("Scitec Nutrition BCAA Xpress", b, "bcaa_eaa", "7g (1 ölçek)", "5000 mg BCAA (2:1:1)")
    add("Scitec Nutrition L-Glutamine", b, "glutamin", "6g (1 ölçek)", "6000 mg L-Glutamin")
    add("Scitec Nutrition Mega Carni-X 1000 mg", b, "karnitin_termogenik", "1 kapsül", "1000 mg L-Karnitin L-Tartrat")
    add("Scitec Nutrition Multi Pro Plus", b, "multivitamin", "1 paket", "Multivitamin + Omega-3 + Lesitin + C Vitamini + Magnezyum")
    add("Scitec Nutrition Collagen Liquid", b, "kolajen", "25 ml", "10000 mg Hidrolize Kolajen, B6 Vitamini")

    b = "Weider"
    add("Weider Pure Creatine (Creapure)", b, "kreatin", "3.4g (1 ölçek)", "3000 mg Alman Creapure Kreatin")
    add("Weider Premium Whey Protein", b, "whey_protein", "30g (1 ölçek)", "23g Whey Protein (WPC+WPI), 2g L-Glutamin")
    add("Weider CFM Whey Isolate", b, "izole_kazein", "30g (1 ölçek)", "26g CFM İzole Whey Protein")
    add("Weider Day & Night Casein", b, "izole_kazein", "25g (1 ölçek)", "21g Kalsiyum Kazeinat", timing_rule="gece_yatmadan", default_time="22:30")
    add("Weider Mega Mass 4000", b, "gainer", "150g (2 ölçek)", "567 kcal, 30g Protein, 104g Karbonhidrat, 3g Kreatin")
    add("Weider Total Rush 2.0 Pre-Workout", b, "pre_workout", "25g (1 ölçek)", "6000 mg Sitrülin Malat, 3300 mg Beta-Alanin, 200 mg Kafein, Kreatin")
    add("Weider Premium BCAA Powder", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (2:1:1), 1500 mg L-Glutamin")
    add("Weider L-Glutamine", b, "glutamin", "5g (1 ölçek)", "5000 mg Saf L-Glutamin")
    add("Weider L-Carnitine Liquid 1800 mg", b, "karnitin_termogenik", "25 ml (1 ampul)", "1800 mg Carnipure L-Karnitin")
    add("Weider Magnesium Liquid", b, "magnezyum", "25 ml (1 ampul)", "250 mg Magnezyum Sitrat, 120 mg C Vitamini")
    add("Weider Collagen + Magnesium", b, "kolajen", "10g (1 ölçek)", "9500 mg Peptan Kolajen, Magnezyum, Hyaluronik Asit, C Vitamini")

    b = "Multipower"
    add("Multipower 100% Pure Creatine", b, "kreatin", "3.4g (1 ölçek)", "3000 mg Mikronize Kreatin Monohidrat")
    add("Multipower 100% Pure Whey Protein", b, "whey_protein", "30g (1 ölçek)", "24g Whey Protein, 5.7g BCAA, B6 Vitamini")
    add("Multipower Whey Isolate", b, "izole_kazein", "30g (1 ölçek)", "26g İzole Whey Protein, Düşük Laktoz")
    add("Multipower Mass Gainer", b, "gainer", "100g (2 ölçek)", "386 kcal, 20g Protein, 72g Karbonhidrat")
    add("Multipower BCAA Powder 2:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (2:1:1)")
    add("Multipower L-Carnitine Liquid Forte 1800 mg", b, "karnitin_termogenik", "25 ml (1 ampul)", "1800 mg Carnipure L-Karnitin")
    add("Multipower L-Glutamine", b, "glutamin", "5g (1 ölçek)", "5000 mg L-Glutamin")
    add("Multipower Magnesium Liquid 250 mg", b, "magnezyum", "25 ml (1 ampul)", "250 mg Sıvı Magnezyum Sitrat")

    b = "Olimp"
    add("Olimp Creatine Monohydrate Powder (Creapure)", b, "kreatin", "3.4g (1 ölçek)", "3000 mg Creapure Kreatin Monohidrat")
    add("Olimp Creatine Mega Caps 1250 mg", b, "kreatin", "3 kapsül", "3750 mg Mikronize Kreatin Monohidrat")
    add("Olimp Whey Protein Complex 100%", b, "whey_protein", "35g (1 ölçek)", "26g Whey Protein (CFM İzole + Konsantre)")
    add("Olimp Gain Bolic 6000", b, "gainer", "100g (2 ölçek)", "384 kcal, 15g Protein, 80g Karbonhidrat, Kreatin, Taurin")
    add("Olimp R-Weiler Pre-Workout", b, "pre_workout", "12g (2 ölçek)", "2200 mg Beta-Alanin, 200 mg Kafein, Arjinin, Kreatin")
    add("Olimp BCAA Xplode Powder", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (2:1:1), 1000 mg Glutamin, B6")
    add("Olimp Glutamine Xplode", b, "glutamin", "10g (1 ölçek)", "5500 mg L-Glutamin, Lösin, Selenyum, C Vitamini")
    add("Olimp L-Carnitine 3000 Extreme Shot", b, "karnitin_termogenik", "25 ml (1 ampul)", "3000 mg L-Karnitin, B6 Vitamini")
    add("Olimp Thermo Speed Extreme", b, "karnitin_termogenik", "2 kapsül", "200 mg Kafein, Yeşil Çay EGCG, L-Tirozin, Guarana")
    add("Olimp Vita-Min Multiple Sport", b, "multivitamin", "2 kapsül (1 Vit + 1 Min)", "Yüksek Doz Vitamin + Albion Şelatlı Mineral Kompleksi")
    add("Olimp Chela-Mag B6 Forte", b, "magnezyum", "1 kapsül", "250 mg Albion Magnezyum Bisglisinat, 2 mg B6")
    add("Olimp Gold Omega-3 Sport Edition", b, "omega3", "1 softjel", "1000 mg Balık Yağı (330 mg EPA, 220 mg DHA, E Vitamini)")
    add("Olimp ZMA", b, "cinko_zma", "2 kapsül", "300 mg Magnezyum, 20 mg Çinko, 7 mg B6")

    b = "MuscleTech"
    add("MuscleTech Platinum 100% Creatine", b, "kreatin", "5g (1 ölçek)", "5000 mg %100 Mikronize Kreatin Monohidrat")
    add("MuscleTech Nitro-Tech Whey Protein", b, "whey_protein", "44g (1 ölçek)", "30g Protein (Peptit+İzole), 3g Kreatin, 6.8g BCAA")
    add("MuscleTech Nitro-Tech Ripped", b, "whey_protein", "43g (1 ölçek)", "30g İzole Whey, 500 mg L-Karnitin, 250 mg CLA")
    add("MuscleTech Mass-Tech Extreme 2000", b, "gainer", "140g (yarım porsiyon)", "520 kcal, 20g Protein, 110g Karbonhidrat, Kreatin")
    add("MuscleTech Vapor X5 Pre-Workout", b, "pre_workout", "9g (1 ölçek)", "190 mg Kafein, 1600 mg Beta-Alanin, 1500 mg Kreatin, Sitrülin")
    add("MuscleTech Hydroxycut Hardcore Elite", b, "karnitin_termogenik", "2 kapsül", "270 mg Kafein, Yeşil Kahve, L-Teanin")
    add("MuscleTech Platinum 100% Glutamine", b, "glutamin", "5g (1 ölçek)", "5000 mg Saf L-Glutamin")
    add("MuscleTech Platinum Multivitamin", b, "multivitamin", "3 tablet", "18 Vitamin & Mineral + Amino & Enzim Matrisi")

    b = "Nutrend"
    add("Nutrend Creatine Monohydrate (Creapure)", b, "kreatin", "3.5g (1 ölçek)", "3500 mg Alman Creapure Kreatin")
    add("Nutrend 100% Whey Protein", b, "whey_protein", "30g (1 ölçek)", "22g Whey Protein (WPC+WPI), 5g BCAA")
    add("Nutrend Whey Core 100", b, "whey_protein", "30g (1 ölçek)", "23g Whey Protein, Sindirim Enzimli")
    add("Nutrend N1 Pre-Workout", b, "pre_workout", "17g (1 ölçek)", "3500 mg Beta-Alanin, 3500 mg Arjinin, 200 mg Kafein, Kreatin")
    add("Nutrend BCAA Mega Strong Powder 4:1:1", b, "bcaa_eaa", "10g (1 ölçek)", "6000 mg BCAA (4:1:1), 3177 mg L-Glutamin")
    add("Nutrend Carnitine 3000 Shot", b, "karnitin_termogenik", "60 ml (1 shot)", "3000 mg L-Karnitin, 1000 mg Taurin, 127 mg Kafein")
    add("Nutrend Magneslife Sıvı Magnezyum", b, "magnezyum", "25 ml (1 ampul)", "250 mg Sıvı Magnezyum Sitrat, 8 mg B6")
    add("Nutrend Isodrinx İzotonik Elektrolit", b, "elektrolit", "35g (1 ölçek)", "Sodyum, Potasyum, Magnezyum, Karbonhidrat, Vitaminler")
    add("Nutrend Flexit Gold Drink (Kolajen & Eklem)", b, "kolajen", "20g (1 ölçek)", "9000 mg Balık Kolajeni, Glukozamin, Kondroitin, MSM, C Vitamini")

    # =====================================================================
    # 8. TÜRKİYE ECZANE & VİTAMİN MARKALARI (13 MARKA)
    # =====================================================================
    # 8a. Ocean (Orzax)
    b = "Ocean (Orzax)"
    add("Ocean Plus 1200 mg Omega-3 (IFOS)", b, "omega3", "1 kapsül", "1200 mg Balık Yağı (384 mg EPA, 252 mg DHA, Trigliserid Form)")
    add("Ocean Pulse Omega-3 + Koenzim Q10", b, "omega3", "1 kapsül", "1000 mg Balık Yağı (300 mg EPA, 200 mg DHA), 100 mg CoQ10")
    add("Ocean Krill Oil 500 mg", b, "omega3", "1 kapsül", "500 mg Antarktika Krill Yağı, Fosfolipit Omega-3, Astaksantin")
    add("Ocean Vitamin D3 1000 IU Sprey", b, "vitamin_d3_k2", "1 puf", "1000 IU (25 mcg) Vitamin D3 (Zeytinyağlı)", interaction_warning="")
    add("Ocean Vitamin D3 + K2 Damla", b, "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3, 11.25 mcg Vitamin K2 (MK-7)")
    add("Ocean Extramag Üçlü Magnezyum", b, "magnezyum", "1 tablet", "200 mg Elementel Magnezyum (Sitrat + Malat + Bisglisinat)")
    add("Ocean Magnezyum Bisglisinat", b, "magnezyum", "2 tablet", "200 mg Elementel Magnezyum Bisglisinat")
    add("Ocean Methyl B12 1000 mcg Dilaltı Sprey", b, "b_vitamini_b12", "1 puf", "1000 mcg Metilkobalamin (Aktif B12)")
    add("Ocean Methyl Balance (Aktif B Kompleks)", b, "b_vitamini_b12", "1 kapsül", "Metilkobalamin B12, Metilfolat, P5P B6, B2, Betain")
    add("Ocean Vitamin C 1000 mg + Turunçgil", b, "c_vitamini", "1 tablet", "1000 mg C Vitamini, Bioflavonoidler")
    add("Ocean Microfer Demir (Lipozomal)", b, "demir", "1 kapsül", "17 mg Lipozomal Demir (Mide Dostu)")
    add("Ocean Picozinc 15 mg (Pikolinat)", b, "cinko_zma", "1 tablet", "15 mg Çinko Pikolinat")
    add("Ocean VM Multivitamin", b, "multivitamin", "1 tablet", "13 Vitamin + 10 Mineral")
    add("Ocean Beauty Collagen", b, "kolajen", "10g (1 şase)", "10000 mg Hidrolize Tip 1-3 Kolajen, C Vitamini, Biotin, Hyaluronik Asit")
    add("Ocean Melatonin 3 mg", b, "uyku_stres", "1 tablet", "3 mg Melatonin", evidence_grade=GRADE_A)
    add("Ocean Ashwagandha + Rhodiola", b, "uyku_stres", "1 kapsül", "300 mg Ashwagandha, 150 mg Rhodiola Rosea")
    add("Ocean Probiotic 10 Milyar", b, "probiyotik", "1 kapsül", "10 Milyar CFU (Lactobacillus + Bifidobacterium) + İnülin")

    # 8b. Solgar
    b = "Solgar"
    add("Solgar Vitamin D3 1000 IU Softgel", b, "vitamin_d3_k2", "1 softjel", "1000 IU (25 mcg) Kolekalsiferol (Vitamin D3)", interaction_warning="")
    add("Solgar Vitamin D3 + K2", b, "vitamin_d3_k2", "1 kapsül", "1000 IU Vitamin D3, 45 mcg Vitamin K2 (MK-7)")
    add("Solgar Omega-3 950 mg (Yüksek Konsantrasyon)", b, "omega3", "1 softjel", "950 mg Toplam Omega-3 (504 mg EPA, 378 mg DHA)")
    add("Solgar Omega-3 700 mg", b, "omega3", "1 softjel", "700 mg Omega-3 (360 mg EPA, 240 mg DHA)")
    add("Solgar Magnesium Citrate 200 mg", b, "magnezyum", "2 tablet", "400 mg Elementel Magnezyum (Sitrat)")
    add("Solgar Chelated Magnesium (Bisglisinat)", b, "magnezyum", "2 tablet", "200 mg Şelatlı Magnezyum Bisglisinat")
    add("Solgar Zinc Picolinate 22 mg", b, "cinko_zma", "1 tablet", "22 mg Çinko Pikolinat (Yüksek Emilim)")
    add("Solgar VM-2000 Multivitamin", b, "multivitamin", "1 tablet", "Yüksek Potens 30+ Vitamin, Mineral, Amino & Bitki Kompleksi")
    add("Solgar VM-75 Multivitamin", b, "multivitamin", "1 tablet", "Yüksek Doz B Vitaminleri + Şelatlı Mineraller")
    add("Solgar Male Multiple (Erkek Multivitamin)", b, "multivitamin", "1 tablet", "Erkekler için 26 Vitamin & Mineral + Likopen")
    add("Solgar Female Multiple (Kadın Multivitamin)", b, "multivitamin", "1 tablet", "Kadınlar için 27 Vitamin & Mineral + Demir & Folik Asit")
    add("Solgar Vitamin B12 1000 mcg (Dilaltı)", b, "b_vitamini_b12", "1 tablet", "1000 mcg Vitamin B12")
    add("Solgar Methylcobalamin 1000 mcg (Aktif B12)", b, "b_vitamini_b12", "1 dilaltı tablet", "1000 mcg Metilkobalamin")
    add("Solgar B-Complex 50", b, "b_vitamini_b12", "1 kapsül", "50 mg B1/B2/B3/B5/B6, 400 mcg Folik Asit, 50 mcg B12")
    add("Solgar Ester-C Plus 1000 mg", b, "c_vitamini", "1 tablet", "1000 mg Asitsiz Ester-C (Mide Dostu), Bioflavonoidler")
    add("Solgar Gentle Iron 25 mg (Demir Bisglisinat)", b, "demir", "1 kapsül", "25 mg Şelatlı Demir Bisglisinat (Kabızlık Yapmayan Form)")
    add("Solgar Collagen Hyaluronic Acid Complex", b, "kolajen", "1 tablet", "1200 mg BioCell Tip 2 Kolajen, 120 mg Hyaluronik Asit, 100 mg C Vitamini")
    add("Solgar L-Theanine 150 mg", b, "uyku_stres", "1 kapsül", "150 mg Suntheanine L-Teanin (Odaklanma & Sakinlik)")
    add("Solgar Ashwagandha Root Extract", b, "uyku_stres", "1 kapsül", "300 mg Standardize Ashwagandha Kök Ekstresi")
    add("Solgar Advanced Multi-Billion Dophilus", b, "probiyotik", "1 kapsül", "5 Milyar CFU 4 Farklı Probiyotik Suşu")

    # 8c. Venatura
    b = "Venatura"
    add("Venatura Vitamin D3 + K2 Damla", b, "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3, 20 mcg Vitamin K2 (MK-7)")
    add("Venatura Vitamin D3 1000 IU Sprey", b, "vitamin_d3_k2", "1 puf", "1000 IU Vitamin D3 (Zeytinyağlı)", interaction_warning="")
    add("Venatura Ultra Omega-3 (IFOS)", b, "omega3", "2 kapsül", "2000 mg Balık Yağı (660 mg EPA, 440 mg DHA)")
    add("Venatura Magnezyum Bisglisinat", b, "magnezyum", "2 kapsül", "200 mg Elementel Magnezyum Bisglisinat")
    add("Venatura Magnezyum Malat + P5P", b, "magnezyum", "2 tablet", "200 mg Magnezyum Malat, 10 mg Aktif B6 (P5P)")
    add("Venatura Magnezyum Sitrat + P5P", b, "magnezyum", "2 tablet", "200 mg Magnezyum Sitrat, 10 mg Aktif B6 (P5P)")
    add("Venatura Magnezyum L-Treonat (Magtein)", b, "magnezyum", "3 kapsül", "2000 mg Magnezyum L-Treonat (144 mg Elementel, Bilişsel Destek)")
    add("Venatura Çinko Pikolinat 15 mg", b, "cinko_zma", "1 kapsül", "15 mg Çinko Pikolinat")
    add("Venatura ZMA (Magnezyum + Çinko + P5P)", b, "cinko_zma", "2 kapsül", "200 mg Magnezyum, 15 mg Çinko, 10 mg P5P B6")
    add("Venatura Metilkobalamin (Aktif B12) 1000 mcg", b, "b_vitamini_b12", "1 dilaltı tablet", "1000 mcg Metilkobalamin")
    add("Venatura B12 + Folik Asit (Metilfolat)", b, "b_vitamini_b12", "1 tablet", "500 mcg Metilkobalamin, 400 mcg Quatrefolic Metilfolat")
    add("Venatura Vitamin C 1000 mg (Lipozomal)", b, "c_vitamini", "1 kapsül", "1000 mg Lipozomal C Vitamini")
    add("Venatura Demir Bisglisinat + C Vitamini", b, "demir", "1 kapsül", "17 mg Demir Bisglisinat, 80 mg C Vitamini")
    add("Venatura Multivitamin ve Mineral", b, "multivitamin", "1 kapsül", "Aktif Form B Vitaminleri + Şelatlı Mineraller")
    add("Venatura Tip 1-2-3 Kolajen + C", b, "kolajen", "10g (1 ölçek)", "10000 mg Hidrolize Kolajen, 100 mg C Vitamini, Hyaluronik Asit")
    add("Venatura L-Teanin 200 mg", b, "uyku_stres", "1 kapsül", "200 mg L-Teanin")
    add("Venatura Melatonin 3 mg", b, "uyku_stres", "1 tablet", "3 mg Melatonin", evidence_grade=GRADE_A)
    add("Venatura Saccharomyces Boulardii + Probiyotik", b, "probiyotik", "1 kapsül", "5 Milyar CFU S. Boulardii + Lactobacillus")

    # 8d. Nature's Supreme
    b = "Nature's Supreme"
    add("Nature's Supreme Omega-3 1000 mg (IFOS)", b, "omega3", "1 softjel", "1000 mg Balık Yağı (330 mg EPA, 220 mg DHA)")
    add("Nature's Supreme Vitamin D3 1000 IU", b, "vitamin_d3_k2", "1 softjel", "1000 IU Vitamin D3", interaction_warning="")
    add("Nature's Supreme Vitamin D3 + K2", b, "vitamin_d3_k2", "1 kapsül", "1000 IU Vitamin D3, 25 mcg K2 (MenaQ7)")
    add("Nature's Supreme Magnesium Citrate 200 mg", b, "magnezyum", "2 tablet", "400 mg Magnezyum Sitrat")
    add("Nature's Supreme Magnesium Bisglycinate", b, "magnezyum", "2 kapsül", "200 mg Magnezyum Bisglisinat")
    add("Nature's Supreme Zinc Picolinate 15 mg", b, "cinko_zma", "1 kapsül", "15 mg Çinko Pikolinat")
    add("Nature's Supreme Multivitamin for Men", b, "multivitamin", "1 kapsül", "25 Vitamin & Mineral + Kore Ginsengi + Likopen")
    add("Nature's Supreme Multivitamin for Women", b, "multivitamin", "1 kapsül", "26 Vitamin & Mineral + Biotin + Demir + Folik Asit")
    add("Nature's Supreme Vitamin B12 1000 mcg (Metil)", b, "b_vitamini_b12", "1 dilaltı tablet", "1000 mcg Metilkobalamin")
    add("Nature's Supreme Vitamin C 1000 mg", b, "c_vitamini", "1 kapsül", "1000 mg Quali-C C Vitamini")
    add("Nature's Supreme Iron 17 mg (Bisglisinat)", b, "demir", "1 kapsül", "17 mg Demir Bisglisinat")
    add("Nature's Supreme Collagen Peptides", b, "kolajen", "10g (1 ölçek)", "10000 mg Peptan Tip 1-3 Hidrolize Kolajen")
    add("Nature's Supreme Melatonin 3 mg", b, "uyku_stres", "1 kapsül", "3 mg Melatonin", evidence_grade=GRADE_A)
    add("Nature's Supreme Probiotic 10B", b, "probiyotik", "1 kapsül", "10 Milyar CFU 10 Suş Probiyotik (DRcaps)")
    add("Nature's Supreme Creatine Monohydrate", b, "kreatin", "5g (1 ölçek)", "5000 mg Mikronize Kreatin Monohidrat")

    # 8e. Nutraxin
    b = "Nutraxin"
    add("Nutraxin Omega-3 2000 mg (IFOS)", b, "omega3", "2 softjel", "2000 mg Balık Yağı (720 mg EPA, 480 mg DHA)")
    add("Nutraxin Vitamin D3 + K2", b, "vitamin_d3_k2", "1 tablet", "1000 IU Vitamin D3, 25 mcg K2")
    add("Nutraxin Magnezyum Kompleks + B6", b, "magnezyum", "1 tablet", "250 mg Magnezyum (Sitrat + Bisglisinat + Malat + Taurat), 10 mg B6")
    add("Nutraxin B12 Vitamin 1000 mcg Dilaltı", b, "b_vitamini_b12", "1 dilaltı tablet", "1000 mcg Metilkobalamin")
    add("Nutraxin B Complex", b, "b_vitamini_b12", "1 tablet", "B1, B2, B3, B5, B6, B12, Folik Asit, Biotin")
    add("Nutraxin Vitamin C 1000 mg (Zaman Salınımlı)", b, "c_vitamini", "1 tablet", "1000 mg C Vitamini, Kuşburnu Ekstresi")
    add("Nutraxin Zinc 15 mg (Çinko Sülfat)", b, "cinko_zma", "1 tablet", "15 mg Çinko")
    add("Nutraxin Iron Max 17 mg", b, "demir", "1 tablet", "17 mg Demir Bisglisinat, C Vitamini, B12, Folik Asit")
    add("Nutraxin Multivitamin & Mineral (Erkek/Kadın)", b, "multivitamin", "2 tablet", "14 Vitamin + 8 Mineral + Bitkisel Ekstreler")
    add("Nutraxin Beauty Gold Collagen", b, "kolajen", "1 şişe (50ml)", "10000 mg Hidrolize Balık Kolajeni, C Vitamini, Hyaluronik Asit, Biotin")
    add("Nutraxin Artroflex Kolajen + Glukozamin", b, "kolajen", "3 tablet", "Tip 2 Kolajen, 1500 mg Glukozamin, 1200 mg Kondroitin, MSM")
    add("Nutraxin Probiota Advanced", b, "probiyotik", "1 tablet", "5 Milyar CFU 6 Probiyotik Suşu + İnülin")
    add("Nutraxin Vitals Melatonin 3 mg", b, "uyku_stres", "1 tablet", "3 mg Melatonin, Papatya & Lavanta", evidence_grade=GRADE_A)

    # 8f. Dynavit (Eczacıbaşı)
    b = "Dynavit"
    add("Dynavit Diamond Collagen Pro", b, "kolajen", "1 şişe (50ml)", "10000 mg Hidrolize Balık Kolajeni, C Vitamini, Hyaluronik Asit, Selenyum")
    add("Dynavit Magnezyum + B6 (Sitrat & Malat)", b, "magnezyum", "1 tablet", "200 mg Elementel Magnezyum, 10 mg B6")
    add("Dynavit Vitamin D3 + K2", b, "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3, 25 mcg K2")
    add("Dynavit Omega-3 Balık Yağı", b, "omega3", "2 kapsül", "2000 mg Balık Yağı (600 mg EPA, 400 mg DHA)")
    add("Dynavit Multi Daily Multivitamin", b, "multivitamin", "1 tablet", "13 Vitamin + 9 Mineral + Koenzim Q10")
    add("Dynavit Vitamin C 1000 mg Efervesan", b, "c_vitamini", "1 efervesan tablet", "1000 mg C Vitamini, 10 mg Çinko")
    add("Dynavit Probiotic 10 Milyar", b, "probiyotik", "1 kapsül", "10 Milyar CFU Probiyotik + Prebiyotik")
    add("Dynavit Demir + C Vitamini", b, "demir", "1 kapsül", "17 mg Lipozomal Demir, 80 mg C Vitamini")
    add("Dynavit Vitamin B12 1000 mcg", b, "b_vitamini_b12", "1 dilaltı tablet", "1000 mcg Metilkobalamin")

    # 8g. Velavit
    b = "Velavit"
    add("Velavit V-Mag 3+ (Üçlü Magnezyum)", b, "magnezyum", "2 tablet", "250 mg Magnezyum (Bisglisinat + Malat + Sitrat), 10 mg P5P")
    add("Velavit V-Omega 3 1000 mg", b, "omega3", "1 softjel", "1000 mg Balık Yağı (330 mg EPA, 220 mg DHA)")
    add("Velavit V-D3K2 Damla", b, "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3, 25 mcg K2")
    add("Velavit V-Multi Men / Women", b, "multivitamin", "1 tablet", "24 Vitamin & Mineral Kompleksi")
    add("Velavit V-B12 Methylcobalamin", b, "b_vitamini_b12", "1 dilaltı tablet", "1000 mcg Metilkobalamin")
    add("Velavit V-C Plus 1000 mg", b, "c_vitamini", "1 tablet", "1000 mg C Vitamini, 10 mg Çinko, D3")
    add("Velavit V-Iron Demir Bisglisinat", b, "demir", "1 kapsül", "17 mg Demir Bisglisinat, C Vitamini, Folik Asit")
    add("Velavit V-Zinc Pikolinat 15 mg", b, "cinko_zma", "1 kapsül", "15 mg Çinko Pikolinat")
    add("Velavit V-Collagen Peptides", b, "kolajen", "10g (1 ölçek)", "10000 mg Tip 1-3 Kolajen, C Vitamini, Biotin")
    add("Velavit V-Probiotic 10B", b, "probiyotik", "1 kapsül", "10 Milyar CFU 12 Suş Probiyotik")
    add("Velavit V-Sleep (Melatonin + L-Teanin)", b, "uyku_stres", "1 kapsül", "3 mg Melatonin, 100 mg L-Teanin, Passiflora")

    # 8h. Swiss Bork
    b = "Swiss Bork"
    add("Swiss Bork Multi Magnesium 5 Form", b, "magnezyum", "2 tablet", "250 mg Magnezyum (Bisglisinat + Malat + Sitrat + Taurat + Oksit) + P5P")
    add("Swiss Bork Omega-3 1000 mg (IFOS)", b, "omega3", "1 softjel", "1000 mg Balık Yağı (384 mg EPA, 252 mg DHA)")
    add("Swiss Bork Vitamin D3 + K2", b, "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3, 20 mcg K2")
    add("Swiss Bork Multivitamin & Mineral", b, "multivitamin", "1 tablet", "13 Vitamin + 10 Mineral + Ginseng")
    add("Swiss Bork Methyl B12 1000 mcg", b, "b_vitamini_b12", "1 dilaltı tablet", "1000 mcg Metilkobalamin")
    add("Swiss Bork Lipozomal C Vitamini 1000 mg", b, "c_vitamini", "1 kapsül", "1000 mg Lipozomal C Vitamini")
    add("Swiss Bork Demir Bisglisinat", b, "demir", "1 kapsül", "17 mg Demir Bisglisinat, C Vitamini")
    add("Swiss Bork Çinko Pikolinat 15 mg", b, "cinko_zma", "1 kapsül", "15 mg Çinko Pikolinat")
    add("Swiss Bork Collagen Peptides + Hyaluronik", b, "kolajen", "10g (1 ölçek)", "10000 mg Hidrolize Kolajen, 100 mg C Vitamini")
    add("Swiss Bork Ashwagandha + Magnezyum", b, "uyku_stres", "1 kapsül", "300 mg Ashwagandha, 100 mg Magnezyum Bisglisinat")

    # 8i. Zade Vital
    b = "Zade Vital"
    add("Zade Vital Omega-3 Premium (IFOS)", b, "omega3", "2 kapsül", "2000 mg Balık Yağı (660 mg EPA, 440 mg DHA)")
    add("Zade Vital D3 Vitamini 1000 IU", b, "vitamin_d3_k2", "1 kapsül", "1000 IU Vitamin D3 (Soğuk Sıkım Zeytinyağlı)", interaction_warning="")
    add("Zade Vital D3 + K2 Damla", b, "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3, 25 mcg K2")
    add("Zade Vital Magnezyum + B6", b, "magnezyum", "2 tablet", "250 mg Magnezyum Sitrat/Bisglisinat, 10 mg B6")
    add("Zade Vital Çörek Otu Yağı 500 mg", b, "uyku_stres", "2 kapsül", "1000 mg Soğuk Sıkım Çörek Otu Yağı", timing_rule="yagli_ogunle", default_time="13:30", evidence_grade=GRADE_C)
    add("Zade Vital Multivitamin Minerin", b, "multivitamin", "1 kapsül", "12 Vitamin + 9 Mineral")
    add("Zade Vital Vitamin C 1000 mg", b, "c_vitamini", "1 tablet", "1000 mg C Vitamini, Çinko")
    add("Zade Vital Probiyotik 10 Milyar", b, "probiyotik", "1 kapsül", "10 Milyar CFU 5 Suş Probiyotik")
    add("Zade Vital Collagen Marine", b, "kolajen", "10g (1 şase)", "10000 mg Deniz Kolajeni, C Vitamini")

    # 8j. Möller's
    b = "Möller's"
    add("Möller's Omega-3 Balık Yağı Şurup (Limon)", b, "omega3", "5 ml (1 tatlı kaşığı)", "1200 mg Omega-3 (400 mg EPA, 600 mg DHA), 400 IU D3, A & E Vitamini")
    add("Möller's Omega-3 Balık Yağı Şurup (Doğal)", b, "omega3", "5 ml (1 tatlı kaşığı)", "1200 mg Omega-3 (400 mg EPA, 600 mg DHA), 400 IU D3, A & E Vitamini")
    add("Möller's Omega-3 Balık Yağı Şurup (Elma)", b, "omega3", "5 ml (1 tatlı kaşığı)", "1200 mg Omega-3 (400 mg EPA, 600 mg DHA), 400 IU D3")
    add("Möller's Omega-3 60 Kapsül", b, "omega3", "2 kapsül", "1000 mg Balık Yağı (300 mg EPA, 200 mg DHA), D3 & E Vitamini")
    add("Möller's Forte Omega-3", b, "omega3", "2 kapsül", "1200 mg Yüksek Konsantre Omega-3 (EPA+DHA), D3 Vitamini")

    # 8k. Pharmaton, Supradyn, Redoxon
    b = "Pharmaton"
    add("Pharmaton Vitality Kapsül (Ginseng G115)", b, "multivitamin", "1 kapsül", "40 mg Ginseng G115, 11 Vitamin + 7 Mineral")
    add("Pharmaton Essential Multivitamin", b, "multivitamin", "1 tablet", "12 Vitamin + 6 Mineral (Ginsengsiz Günlük Formül)")
    add("Pharmaton Vitality Efervesan", b, "multivitamin", "1 efervesan tablet", "40 mg Ginseng G115, 11 Vitamin + 6 Mineral")
    add("Pharmaton 50+ Plus (Omega-3 & Multivitamin)", b, "multivitamin", "1 kapsül", "Omega-3 + 10 Vitamin + 6 Mineral")

    b = "Supradyn"
    add("Supradyn Energy Focus (Koenzim Q10)", b, "multivitamin", "1 tablet", "13 Vitamin + 9 Mineral + 4.5 mg Koenzim Q10")
    add("Supradyn All Day", b, "multivitamin", "1 tablet", "13 Vitamin + 9 Mineral + 4.5 mg Koenzim Q10")
    add("Supradyn Energy Efervesan", b, "multivitamin", "1 efervesan tablet", "13 Vitamin + 9 Mineral + CoQ10 (Hızlı Çözünür)")
    add("Supradyn Energy Extra (B Kompleks & CoQ10)", b, "multivitamin", "1 tablet", "Yüksek Doz B Vitaminleri + 10 mg CoQ10 + Mineraller")
    add("Supradyn Magnezyum + B6 Efervesan", b, "magnezyum", "1 efervesan tablet", "250 mg Magnezyum, 2 mg B6 Vitamini")

    b = "Redoxon"
    add("Redoxon Üçlü Etki (C + D + Çinko) Efervesan", b, "c_vitamini", "1 efervesan tablet", "1000 mg C Vitamini, 400 IU D3 Vitamini, 10 mg Çinko")
    add("Redoxon C Vitamini 1000 mg Efervesan", b, "c_vitamini", "1 efervesan tablet", "1000 mg Saf C Vitamini")
    add("Redoxon Pro (C + D + Çinko + B6/B12)", b, "c_vitamini", "1 efervesan tablet", "1000 mg C Vitamini, 400 IU D3, 10 mg Çinko, B6, B12, Selenyum")
    add("Redoxon Çiğnenebilir C Vitamini 500 mg", b, "c_vitamini", "1 çiğneme tableti", "500 mg C Vitamini")

    # =====================================================================
    # 9. EK POPÜLER SPORCU & ECZANE ÜRÜNLERİ (340+ HEDEFİ İÇİN)
    # =====================================================================
    extra_products = [
        # Kreatin & Performans (Beta-Alanin, Sitrülin, Elektrolit)
        ("Proteinocean Beta-Alanin", "Proteinocean", "pre_workout", "3.2g (1 ölçek)", "3200 mg Saf Beta-Alanin (Kafeinsiz)", "antrenman_oncesi", "17:00", "Düzenli günlük kullanım kas içi karnozin depolarını doldurur; hafif karıncalanma (parestezi) normaldir.", "", GRADE_A),
        ("Proteinocean L-Sitrülin Malat 2:1", "Proteinocean", "pre_workout", "6g (1 ölçek)", "6000 mg L-Sitrülin Malat 2:1 (Kafeinsiz Pump)", "antrenman_oncesi", "17:00", "Antrenmandan 30-45 dk önce alınır; nitrik oksit ve kan akışını (pump) destekler.", "", GRADE_B),
        ("HIQ Beta-Alanine 100% Pure", "HIQ Nutrition", "pre_workout", "3.2g (1 ölçek)", "3200 mg Saf Beta-Alanin", "antrenman_oncesi", "17:00", "Yüksek tekrarlı setlerde asidoz tamponlamasına destek olur.", "", GRADE_A),
        ("HIQ Citrulline Malate 2:1", "HIQ Nutrition", "pre_workout", "6g (1 ölçek)", "6000 mg L-Sitrülin Malat 2:1", "antrenman_oncesi", "17:00", "Kafeinsiz pump ve dayanıklılık desteği.", "", GRADE_B),
        ("BigJoy Beta-Alanine Powder", "BigJoy Sports", "pre_workout", "3.2g (1 ölçek)", "3200 mg Saf Beta-Alanin", "antrenman_oncesi", "17:00", "Kafeinsiz dayanıklılık desteği; her gün düzenli alınabilir.", "", GRADE_A),
        ("BigJoy Citrulline Malate", "BigJoy Sports", "pre_workout", "5g (1 ölçek)", "5000 mg L-Sitrülin Malat", "antrenman_oncesi", "17:00", "Antrenmandan 30 dk önce alınır.", "", GRADE_B),
        ("Hardline Beta-Alanine", "Hardline Nutrition", "pre_workout", "3g (1 ölçek)", "3000 mg Beta-Alanin", "antrenman_oncesi", "17:00", "Antrenman öncesi dayanıklılık desteği.", "", GRADE_A),
        ("Hardline L-Citrulline Malate", "Hardline Nutrition", "pre_workout", "5g (1 ölçek)", "5000 mg L-Sitrülin Malat", "antrenman_oncesi", "17:00", "Antrenman öncesi pump ve damarlanma desteği.", "", GRADE_B),
        ("Grizzone Beta-Alanine", "Grizzone", "pre_workout", "3.2g (1 ölçek)", "3200 mg Saf Beta-Alanin", "antrenman_oncesi", "17:00", "Kafeinsiz dayanıklılık desteği.", "", GRADE_A),
        ("Grizzone Citrulline Malate", "Grizzone", "pre_workout", "6g (1 ölçek)", "6000 mg L-Sitrülin Malat 2:1", "antrenman_oncesi", "17:00", "Kafeinsiz pump desteği.", "", GRADE_B),
        ("Grizzone Elektrolit Hydration", "Grizzone", "elektrolit", "6g (1 ölçek)", "600 mg Sodyum, 300 mg Potasyum, 100 mg Magnezyum", None, None, None, None, None),
        ("Hardline Hydro Elektrolit", "Hardline Nutrition", "elektrolit", "8g (1 şase)", "500 mg Sodyum, 250 mg Potasyum, 100 mg Magnezyum, C Vitamini", None, None, None, None, None),
        ("Olimp Iso Plus İzotonik Elektrolit", "Olimp", "elektrolit", "17.5g (1 ölçek)", "Sodyum, Potasyum, Magnezyum, L-Karnitin, L-Glutamin, Vitaminler", None, None, None, None, None),
        ("Scitec Nutrition Isotec Endurance", "Scitec Nutrition", "elektrolit", "33g (1 ölçek)", "Sodyum, Potasyum, Magnezyum, Çoklu Karbonhidrat", None, None, None, None, None),
        ("Weider Rush Pump (Kafeinsiz)", "Weider", "pre_workout", "25g (1 ölçek)", "8000 mg Sitrülin Malat, 5000 mg Arjinin, 2000 mg Betain", "antrenman_oncesi", "17:00", "Akşam antrenmanlarında uykuyu bozmadan güçlü pump sağlar.", "", GRADE_B),
        ("Kingsize Nutrition Citrulline Malate", "Kingsize Nutrition", "pre_workout", "6g (1 ölçek)", "6000 mg Sitrülin Malat", "antrenman_oncesi", "17:00", "Antrenmandan 30 dk önce bol suyla al.", "", GRADE_B),
        ("Kingsize Nutrition Electrolyte Hydrate", "Kingsize Nutrition", "elektrolit", "7g (1 ölçek)", "700 mg Sodyum, 350 mg Potasyum, 100 mg Magnezyum", None, None, None, None, None),
        ("Torq Nutrition Beta-Alanin", "Torq Nutrition", "pre_workout", "3.2g (1 ölçek)", "3200 mg Beta-Alanin", "antrenman_oncesi", "17:00", "Kafeinsiz dayanıklılık desteği.", "", GRADE_A),
        ("Supplementler.com Citrulline Malate", "Supplementler.com", "pre_workout", "5g (1 ölçek)", "5000 mg L-Sitrülin Malat", "antrenman_oncesi", "17:00", "Kafeinsiz pump desteği.", "", GRADE_B),
        ("Supplementler.com Casein Protein", "Supplementler.com", "izole_kazein", "30g (1 ölçek)", "24g Misel Kazein Protein", "gece_yatmadan", "22:30", None, None, None),
        ("BigJoy Micellar Casein", "BigJoy Sports", "izole_kazein", "30g (1 ölçek)", "24g Misel Kazein Protein", "gece_yatmadan", "22:30", None, None, None),
        ("Hardline Casein Pro", "Hardline Nutrition", "izole_kazein", "30g (1 ölçek)", "24g Misel Kazein Protein", "gece_yatmadan", "22:30", None, None, None),
        ("Grizzone Whey Isolate", "Grizzone", "izole_kazein", "30g (1 ölçek)", "26g İzole Whey Protein, Düşük Laktoz", None, None, None, None, None),
        ("Kingsize Nutrition Whey Isolate", "Kingsize Nutrition", "izole_kazein", "30g (1 ölçek)", "26g İzole Whey Protein", None, None, None, None, None),
        ("MuscleTech Iso Whey Clear", "MuscleTech", "izole_kazein", "27g (1 ölçek)", "22g Berrak İzole Whey Protein (Meyve Suyu Kıvamı)", None, None, None, None, None),
        ("Proteinocean Clear Whey Isolate", "Proteinocean", "izole_kazein", "25g (1 ölçek)", "20g Berrak İzole Whey Protein (Şeftali/Limonata)", None, None, None, None, None),
        ("HIQ Clear Whey Isolate", "HIQ Nutrition", "izole_kazein", "25g (1 ölçek)", "20.5g Berrak İzole Whey Protein, Ferah İçim", None, None, None, None, None),
        # Ek Eczane / Vitamin / Mineral / Uyku / Probiyotik / Demir / B12 ürünleri
        ("Ocean Demir + B12 + Folik Asit", "Ocean (Orzax)", "demir", "1 kapsül", "17 mg Lipozomal Demir, 500 mcg B12, 400 mcg Folik Asit", None, None, None, None, None),
        ("Ocean Magnezyum Sitrat 200 mg", "Ocean (Orzax)", "magnezyum", "2 tablet", "200 mg Magnezyum Sitrat", None, None, None, None, None),
        ("Ocean Magnezyum Malat 200 mg", "Ocean (Orzax)", "magnezyum", "2 tablet", "200 mg Magnezyum Malat (Enerji & Kas Desteği)", "herhangi_ogun", "09:00", None, None, None),
        ("Ocean CoQ10 100 mg", "Ocean (Orzax)", "multivitamin", "1 kapsül", "100 mg Koenzim Q10 (Ubikinon)", "yagli_ogunle", "13:30", "Yağda çözünür; yağ içeren ana öğünle alınmalıdır.", "", GRADE_B),
        ("Ocean Vitamin D3 2000 IU", "Ocean (Orzax)", "vitamin_d3_k2", "1 kapsül", "2000 IU (50 mcg) Vitamin D3", None, None, None, "", None),
        ("Solgar Vitamin D3 400 IU", "Solgar", "vitamin_d3_k2", "1 softjel", "400 IU Vitamin D3 (Morina Karaciğeri Yağı)", None, None, None, "", None),
        ("Solgar Vitamin C 500 mg", "Solgar", "c_vitamini", "1 kapsül", "500 mg L-Askorbik Asit", None, None, None, None, None),
        ("Solgar Folate 400 mcg (Metafolin)", "Solgar", "b_vitamini_b12", "1 tablet", "400 mcg Aktif Metilfolat", None, None, None, None, None),
        ("Solgar Biotin 5000 mcg", "Solgar", "b_vitamini_b12", "1 kapsül", "5000 mcg D-Biotin (Saç & Tırnak Desteği)", None, None, None, None, GRADE_B),
        ("Solgar Calcium Magnesium Plus Zinc", "Solgar", "magnezyum", "3 tablet", "1000 mg Kalsiyum, 400 mg Magnezyum, 15 mg Çinko", "herhangi_ogun", "19:30", None, None, None),
        ("Solgar Glucosamine Chondroitin MSM", "Solgar", "kolajen", "2 tablet", "1500 mg Glukozamin, 1200 mg Kondroitin, 700 mg MSM (Eklem)", None, None, None, None, None),
        ("Venatura Vitamin B Kompleks (Aktif)", "Venatura", "b_vitamini_b12", "1 kapsül", "Aktif B1/B2/B3/B5/P5P/Metilfolat/Metilkobalamin", None, None, None, None, None),
        ("Venatura Ashwagandha (KSM-66)", "Venatura", "uyku_stres", "1 kapsül", "300 mg KSM-66 Ashwagandha Kök Ekstresi", None, None, None, None, None),
        ("Venatura Magnezyum Taurat", "Venatura", "magnezyum", "2 kapsül", "200 mg Magnezyum Taurat (Kalp & Sakinlik Desteği)", None, None, None, None, None),
        ("Venatura Selenyum 200 mcg", "Venatura", "multivitamin", "1 tablet", "200 mcg L-Selenometiyonin (Tiroid & Bağışıklık)", None, None, None, None, GRADE_B),
        ("Nature's Supreme Biotin 5000 mcg", "Nature's Supreme", "b_vitamini_b12", "1 kapsül", "5000 mcg D-Biotin", None, None, None, None, GRADE_B),
        ("Nature's Supreme ZMA", "Nature's Supreme", "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6", None, None, None, None, None),
        ("Nature's Supreme Ashwagandha 300 mg", "Nature's Supreme", "uyku_stres", "1 kapsül", "300 mg Standardize Ashwagandha", None, None, None, None, None),
        ("Nature's Supreme Glucosamine Chondroitin MSM", "Nature's Supreme", "kolajen", "2 tablet", "1500 mg Glukozamin, 1200 mg Kondroitin, 700 mg MSM", None, None, None, None, None),
        ("Nutraxin Biotin 5000 mcg", "Nutraxin", "b_vitamini_b12", "1 tablet", "5000 mcg Biotin", None, None, None, None, GRADE_B),
        ("Nutraxin Vitamin D3 1000 IU", "Nutraxin", "vitamin_d3_k2", "1 tablet", "1000 IU Vitamin D3", None, None, None, "", None),
        ("Nutraxin Ashwagandha", "Nutraxin", "uyku_stres", "1 kapsül", "300 mg Ashwagandha Kök Ekstresi", None, None, None, None, None),
        ("Dynavit Vitamin D3 1000 IU Sprey", "Dynavit", "vitamin_d3_k2", "1 puf", "1000 IU Vitamin D3 (Zeytinyağlı)", None, None, None, "", None),
        ("Dynavit Çinko 15 mg", "Dynavit", "cinko_zma", "1 tablet", "15 mg Çinko Pikolinat", None, None, None, None, None),
        ("Dynavit Melatonin 3 mg", "Dynavit", "uyku_stres", "1 tablet", "3 mg Melatonin", None, None, None, None, GRADE_A),
        ("Velavit V-D3 1000 IU", "Velavit", "vitamin_d3_k2", "1 kapsül", "1000 IU Vitamin D3", None, None, None, "", None),
        ("Velavit V-B Complex", "Velavit", "b_vitamini_b12", "1 tablet", "Tam B Vitaminleri + Folik Asit + Biotin", None, None, None, None, None),
        ("Swiss Bork Probiyotik 10 Milyar", "Swiss Bork", "probiyotik", "1 kapsül", "10 Milyar CFU 10 Suş Probiyotik", None, None, None, None, None),
        ("Swiss Bork Vitamin D3 1000 IU", "Swiss Bork", "vitamin_d3_k2", "1 damla", "1000 IU Vitamin D3 (Zeytinyağlı)", None, None, None, "", None),
        ("Zade Vital Demir Bisglisinat", "Zade Vital", "demir", "1 kapsül", "17 mg Demir Bisglisinat, C Vitamini", None, None, None, None, None),
        ("Zade Vital B12 Metilkobalamin", "Zade Vital", "b_vitamini_b12", "1 dilaltı tablet", "1000 mcg Metilkobalamin", None, None, None, None, None),
        ("Zade Vital Çinko 15 mg", "Zade Vital", "cinko_zma", "1 kapsül", "15 mg Çinko", None, None, None, None, None),
        ("Supradyn Vitamin C + Çinko Efervesan", "Supradyn", "c_vitamini", "1 efervesan tablet", "1000 mg C Vitamini, 10 mg Çinko", None, None, None, None, None),
        ("Supradyn Probiotic + Multivitamin", "Supradyn", "probiyotik", "1 kapsül", "Probiyotik Suşları + Vitamin/Mineral Desteği", None, None, None, None, None),
        ("Redoxon Kids Çiğnenebilir C + D + Çinko", "Redoxon", "c_vitamini", "1 tablet", "250 mg C Vitamini, 200 IU D3, 5 mg Çinko", None, None, None, None, None),
        ("Pharmaton Magnezyum + B6", "Pharmaton", "magnezyum", "1 tablet", "250 mg Magnezyum, B6 Vitamini", None, None, None, None, None),
        ("Proteinocean Kafein 200 mg", "Proteinocean", "pre_workout", "1 kapsül", "200 mg Saf Kafein Anhidroz", "antrenman_oncesi", "17:00", None, None, GRADE_A),
        ("Proteinocean L-Arjinin Toz", "Proteinocean", "pre_workout", "5g (1 ölçek)", "5000 mg L-Arjinin", "antrenman_oncesi", "17:00", None, "", GRADE_B),
        ("Proteinocean Vitamin B12 (Metil)", "Proteinocean", "b_vitamini_b12", "1 tablet", "1000 mcg Metilkobalamin", None, None, None, None, None),
        ("Proteinocean Çinko Pikolinat 15 mg", "Proteinocean", "cinko_zma", "1 kapsül", "15 mg Çinko Pikolinat", None, None, None, None, None),
        ("Proteinocean Demir + C", "Proteinocean", "demir", "1 kapsül", "17 mg Demir Bisglisinat, 80 mg C Vitamini", None, None, None, None, None),
        ("Proteinocean Probiyotik 10B", "Proteinocean", "probiyotik", "1 kapsül", "10 Milyar CFU Probiyotik + İnülin", None, None, None, None, None),
        ("HIQ Kafein 200 mg", "HIQ Nutrition", "pre_workout", "1 kapsül", "200 mg Saf Kafein", "antrenman_oncesi", "17:00", None, None, GRADE_A),
        ("HIQ Ashwagandha KSM-66", "HIQ Nutrition", "uyku_stres", "1 kapsül", "300 mg KSM-66 Ashwagandha", None, None, None, None, None),
        ("HIQ Melatonin 3 mg", "HIQ Nutrition", "uyku_stres", "1 tablet", "3 mg Melatonin", None, None, None, None, GRADE_A),
        ("HIQ Vitamin C 1000 mg", "HIQ Nutrition", "c_vitamini", "1 tablet", "1000 mg C Vitamini, 10 mg Çinko", None, None, None, None, None),
        ("HIQ Vitamin B12 Metil", "HIQ Nutrition", "b_vitamini_b12", "1 tablet", "1000 mcg Metilkobalamin", None, None, None, None, None),
        ("HIQ Probiotic Support", "HIQ Nutrition", "probiyotik", "1 kapsül", "10 Milyar CFU Probiyotik Kompleks", None, None, None, None, None),
        ("BigJoy Vitamin C 1000 mg", "BigJoy Sports", "c_vitamini", "1 tablet", "1000 mg C Vitamini, Kuşburnu", None, None, None, None, None),
        ("BigJoy Ashwagandha", "BigJoy Sports", "uyku_stres", "1 kapsül", "300 mg Ashwagandha Kök Ekstresi", None, None, None, None, None),
        ("BigJoy Melatonin 3 mg", "BigJoy Sports", "uyku_stres", "1 tablet", "3 mg Melatonin", None, None, None, None, GRADE_A),
        ("BigJoy B-Complex + B12", "BigJoy Sports", "b_vitamini_b12", "1 kapsül", "Tam B Vitaminleri + 500 mcg B12", None, None, None, None, None),
        ("Hardline Omega-3 1000 mg", "Hardline Nutrition", "omega3", "2 softjel", "2000 mg Balık Yağı (600 mg EPA, 400 mg DHA)", None, None, None, None, None),
        ("Hardline Magnezyum + B6", "Hardline Nutrition", "magnezyum", "2 kapsül", "250 mg Magnezyum Sitrat/Bisglisinat, 5 mg B6", None, None, None, None, None),
        ("Hardline Vitamin D3 + K2", "Hardline Nutrition", "vitamin_d3_k2", "1 kapsül", "1000 IU D3, 25 mcg K2", None, None, None, None, None),
        ("Hardline Collagen Peptides", "Hardline Nutrition", "kolajen", "10g (1 ölçek)", "10000 mg Tip 1-3 Kolajen + C Vitamini", None, None, None, None, None),
        ("Hardline Vitamin C 1000 mg", "Hardline Nutrition", "c_vitamini", "1 tablet", "1000 mg C Vitamini + Çinko", None, None, None, None, None),
        ("Supplementler.com Omega-3 1000 mg", "Supplementler.com", "omega3", "2 softjel", "2000 mg Balık Yağı (660 mg EPA, 440 mg DHA)", None, None, None, None, None),
        ("Supplementler.com Vitamin D3 + K2", "Supplementler.com", "vitamin_d3_k2", "1 kapsül", "1000 IU D3, 25 mcg K2", None, None, None, None, None),
        ("Supplementler.com Magnezyum Kompleks", "Supplementler.com", "magnezyum", "2 kapsül", "250 mg Magnezyum (Sitrat + Bisglisinat)", None, None, None, None, None),
        ("Supplementler.com Multivitamin", "Supplementler.com", "multivitamin", "1 tablet", "13 Vitamin + 9 Mineral", None, None, None, None, None),
        ("Supplementler.com EAA+", "Supplementler.com", "bcaa_eaa", "12g (1 ölçek)", "8500 mg 9 Esansiyel Amino Asit", None, None, None, None, None),
        ("Grizzone Omega-3 1000 mg", "Grizzone", "omega3", "2 softjel", "2000 mg Balık Yağı (600 mg EPA, 400 mg DHA)", None, None, None, None, None),
        ("Grizzone Vitamin D3 + K2", "Grizzone", "vitamin_d3_k2", "1 kapsül", "1000 IU D3, 25 mcg K2", None, None, None, None, None),
        ("Grizzone Magnezyum Bisglisinat", "Grizzone", "magnezyum", "2 kapsül", "200 mg Magnezyum Bisglisinat", None, None, None, None, None),
        ("Grizzone Collagen + C", "Grizzone", "kolajen", "10g (1 ölçek)", "10000 mg Hidrolize Kolajen, 100 mg C Vitamini", None, None, None, None, None),
        ("Kingsize Nutrition Omega-3", "Kingsize Nutrition", "omega3", "2 softjel", "2000 mg Balık Yağı (660 mg EPA, 440 mg DHA)", None, None, None, None, None),
        ("Kingsize Nutrition Magnesium + B6", "Kingsize Nutrition", "magnezyum", "2 kapsül", "250 mg Magnezyum Sitrat/Bisglisinat", None, None, None, None, None),
        ("Kingsize Nutrition EAA+ Hydration", "Kingsize Nutrition", "bcaa_eaa", "12g (1 ölçek)", "9000 mg EAA + Elektrolitler", None, None, None, None, None),
        ("Torq Nutrition Omega-3", "Torq Nutrition", "omega3", "2 softjel", "2000 mg Balık Yağı (600 mg EPA, 400 mg DHA)", None, None, None, None, None),
        ("Torq Nutrition ZMA", "Torq Nutrition", "cinko_zma", "2 kapsül", "300 mg Magnezyum, 15 mg Çinko, 10 mg B6", None, None, None, None, None),
        ("Torq Nutrition Multivitamin", "Torq Nutrition", "multivitamin", "1 tablet", "12 Vitamin + 9 Mineral", None, None, None, None, None),
        ("Mysupplement Omega-3", "Mysupplement", "omega3", "2 softjel", "2000 mg Balık Yağı (600 mg EPA, 400 mg DHA)", None, None, None, None, None),
        ("Mysupplement Multivitamin", "Mysupplement", "multivitamin", "1 tablet", "12 Vitamin + 9 Mineral", None, None, None, None, None),
        ("Mysupplement Pre-Workout", "Mysupplement", "pre_workout", "12g (1 ölçek)", "3000 mg Beta-Alanin, 3000 mg Arjinin, 200 mg Kafein", None, None, None, None, None),
        ("Optimum Nutrition Fish Oil Softgels", "Optimum Nutrition (ON)", "omega3", "2 softjel", "2000 mg Balık Yağı (Enterik Kaplı, 600 mg EPA+DHA)", None, None, None, None, None),
        ("Optimum Nutrition Micronized Creatine Capsules", "Optimum Nutrition (ON)", "kreatin", "2 kapsül", "2500 mg Kreatin Monohidrat", None, None, None, None, None),
        ("Scitec Nutrition Omega-3", "Scitec Nutrition", "omega3", "2 softjel", "2000 mg Balık Yağı (360 mg EPA, 240 mg DHA)", None, None, None, None, None),
        ("Scitec Nutrition Vitamin D3", "Scitec Nutrition", "vitamin_d3_k2", "1 kapsül", "1000 IU Vitamin D3", None, None, None, "", None),
        ("Scitec Nutrition Zinc 25 mg", "Scitec Nutrition", "cinko_zma", "1 tablet", "25 mg Çinko Glukonat", None, None, None, None, None),
        ("Scitec Nutrition Vitamin C 1000 + Bioflavonoids", "Scitec Nutrition", "c_vitamini", "1 kapsül", "1000 mg C Vitamini, Kuşburnu, Bioflavonoid", None, None, None, None, None),
        ("Weider Omega-3 Superior", "Weider", "omega3", "2 kapsül", "2000 mg Balık Yağı (700 mg EPA, 500 mg DHA)", None, None, None, None, None),
        ("Weider Vitamin D3 1000 IU", "Weider", "vitamin_d3_k2", "1 kapsül", "1000 IU Vitamin D3", None, None, None, "", None),
        ("Weider Multivitamin Complete", "Weider", "multivitamin", "2 kapsül", "13 Vitamin + 9 Mineral", None, None, None, None, None),
        ("Weider Melatonin Up (Gummies)", "Weider", "uyku_stres", "1 çiğneme tableti", "1 mg Melatonin, B6 Vitamini", None, None, None, None, GRADE_A),
        ("Multipower Omega-3", "Multipower", "omega3", "2 kapsül", "2000 mg Balık Yağı (600 mg EPA, 400 mg DHA)", None, None, None, None, None),
        ("Multipower Multivitamin", "Multipower", "multivitamin", "1 tablet", "12 Vitamin + 8 Mineral", None, None, None, None, None),
        ("Olimp Gold-Vit D3 + K2", "Olimp", "vitamin_d3_k2", "1 kapsül", "2000 IU Vitamin D3, 50 mcg K2 (Sıvı Kapsül)", None, None, None, None, None),
        ("Olimp Gold-Vit C 1000 Forte", "Olimp", "c_vitamini", "1 kapsül", "1000 mg PureWay-C C Vitamini, Bioflavonoidler", None, None, None, None, None),
        ("Olimp Chela-Ferr Forte (Demir)", "Olimp", "demir", "1 kapsül", "28 mg Albion Demir Bisglisinat, C Vitamini, B6, B12, Folik Asit", None, None, None, None, None),
        ("Olimp Chela-Zinc 15 mg", "Olimp", "cinko_zma", "1 kapsül", "15 mg Albion Çinko Bisglisinat", None, None, None, None, None),
        ("MuscleTech Platinum 100% Fish Oil", "MuscleTech", "omega3", "2 softjel", "2000 mg Enterik Kaplı Balık Yağı (600 mg EPA+DHA)", None, None, None, None, None),
        ("Nutrend Multicomplex Compressed Caps", "Nutrend", "multivitamin", "2 kapsül", "12 Vitamin + 6 Mineral + Bitkisel Ekstreler", None, None, None, None, None),
        ("Nutrend Omega 3 Plus", "Nutrend", "omega3", "2 softjel", "2000 mg Balık Yağı (600 mg EPA, 400 mg DHA), D3", None, None, None, None, None),
        ("Nutrend Vitamin D3", "Nutrend", "vitamin_d3_k2", "1 kapsül", "1000 IU Vitamin D3", None, None, None, "", None),
        ("Nutrend Glutamine Compressed Caps", "Nutrend", "glutamin", "4 kapsül", "5600 mg L-Glutamin", None, None, None, None, None),
    ]
    for row in extra_products:
        add(*row)

    # Deduplicate strictly by lowercase name
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for it in items:
        k = it["name"].lower()
        if k in seen:
            continue
        seen.add(k)
        deduped.append(it)

    return deduped


def main() -> int:
    catalog = build_catalog()
    req_keys = {
        "name", "brand", "category", "serving_size", "key_ingredients",
        "timing_rule", "default_time", "meal_trigger_tip",
        "interaction_warning", "evidence_grade",
    }

    brands = set()
    cats: dict[str, int] = {}
    for row in catalog:
        assert set(row.keys()) == req_keys, f"Schema mismatch: {row}"
        assert row["name"] and row["brand"]
        assert row["category"] in VALID_CATEGORIES
        assert row["timing_rule"] in VALID_TIMING_RULES
        assert row["evidence_grade"] in {GRADE_A, GRADE_B, GRADE_C}
        brands.add(row["brand"])
        cats[row["category"]] = cats.get(row["category"], 0) + 1

    missing_cats = VALID_CATEGORIES - set(cats.keys())
    assert not missing_cats, f"Missing categories: {missing_cats}"
    assert len(catalog) >= 300, f"Expected >= 300 items, got {len(catalog)}"

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== SUPPLEMENTS CATALOG SUMMARY ===")
    print(f"Output file : {OUTPUT_PATH}")
    print(f"Total items : {len(catalog)}")
    print(f"Brands      : {len(brands)} ({', '.join(sorted(brands))})")
    print(f"Categories  : {len(cats)} / {len(VALID_CATEGORIES)}")
    for c, n in sorted(cats.items(), key=lambda x: -x[1]):
        print(f"  {c:<22}: {n}")
    print("\n[PASS] >= 300 validated Turkish supplement & vitamin items generated!")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
