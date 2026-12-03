"""Seed 12 Turkish fitness athletes/coaches and 9 comparative topics with scientific verdicts."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.utils import normalize_tr

TOPIC_META: dict[str, dict[str, str]] = {
    "fasted_cardio": {
        "topic_title": "Sabah Aç Karnına Kardiyo (Fasted Cardio)",
        "scientific_verdict": (
            "Meta-analizler (Schoenfeld vd., 2014; Hackett & Hagstrom, 2017) toplam günlük kalori ve protein "
            "eşitlendiğinde aç karnına yapılan kardiyonun tok yapılan kardiyoya kıyasla uzun vadede daha fazla "
            "vücut yağı yakmadığını gösterir. Açken egzersiz sırasında yağ asidi oksidasyonu geçici olarak artsa da "
            "günün kalan saatlerinde vücut karbonhidrat kullanımını artırarak 24 saatlik net yağ dengesini eşitler. "
            "Tercih tamamen kişisel konfor, sindirim rahatlığı, kan şekeri toleransı ve sürekliliğe bağlıdır."
        ),
    },
    "carb_strategy": {
        "topic_title": "Karbonhidrat Stratejisi & Zamanlaması",
        "scientific_verdict": (
            "Yağ kaybında belirleyici olan toplam kalori açığıdır; ancak ağırlık çalışan bireylerde karbonhidratı "
            "tamamen sıfırlamak kas glikojenini boşaltıp antrenman performansını ve hacmini düşürür. Bilimsel konsensüs, "
            "definasyonda protein ve temel yağ ihtiyacını sabitledikten sonra kalan kaloriyi karbonhidrata ayırmayı "
            "ve mümkünse karbonhidratın önemli kısmını antrenman öncesi/sonrası çevresine yerleştirmeyi önerir."
        ),
    },
    "protein_target": {
        "topic_title": "Definasyonda Protein Hedefi",
        "scientific_verdict": (
            "Kalori açığındayken direnç antrenmanı yapan doğal sporcularda kas kütlesini korumak için 1.8–2.4 g/kg "
            "(yağsız kütleye göre 2.3–3.1 g/kg) protein önerilir (Helms vd., 2014; Morton vd., 2018). Günlük 2.0–2.2 g/kg "
            "bandı hem kas korumasını hem de tokluk ve termik etkiyi (TEF) optimize eden güvenli, bilimsel altındır."
        ),
    },
    "deficit_size": {
        "topic_title": "Kalori Açığı Boyutu & Kilo Verme Hızı",
        "scientific_verdict": (
            "Doğal sporcularda kas kaybını ve metabolik adaptasyonu minimize eden ideal hız haftada vücut ağırlığının "
            "%0.5–%1.0'ıdır (yaklaşık 400–700 kcal/gün açık). Daha agresif açıklar kısa süreli (mini-cut) olarak yüksek "
            "yağ oranında uygulanabilse de uzun vadede performans, uyku, toparlanma ve sürdürülebilirliği bozar."
        ),
    },
    "refeed": {
        "topic_title": "Refeed Günleri & Diet Break (Diyet Arası)",
        "scientific_verdict": (
            "1 günlük klasik refeed leptin hormonunda yalnızca kısa süreli geçici artış sağlar; ancak psikolojik rahatlama "
            "ve antrenman glikojenini tazeleme açısından değerlidir. 2–3 günlük yüksek karbonhidratlı refeed (Campbell vd., "
            "2020) veya 1–2 haftalık bakım kalorisinde diet break (MATADOR çalışması), uzun süreli katı definasyonlarda "
            "uyumu ve kas korumasını destekleyebilir — elbette haftalık kalori ortalamasını bozmayacak şekilde planlanmalıdır."
        ),
    },
    "cardio_type": {
        "topic_title": "Kardiyo Türü (LISS / Eğimli Yürüyüş vs HIIT)",
        "scientific_verdict": (
            "Ağırlık antrenmanı yapan bir sporcu için düşük yoğunluklu sabit tempolu kardiyo (LISS — eğimli yürüyüş, "
            "tempolu yürüyüş, Zone 2 bisiklet) eklem ve merkezi sinir sistemi yorgunluğu yaratmadan enerji harcamasını "
            "artırır (düşük interferans etkisi). HIIT zamandan tasarruf sağlasa da yüksek toparlanma maliyeti nedeniyle "
            "haftada 1–2 seansla sınırlanmalı ve bacak antrenmanlarıyla çakıştırılmamalıdır."
        ),
    },
    "training_in_cut": {
        "topic_title": "Definasyonda Antrenman (Ağırlık, Hacim & Şiddet)",
        "scientific_verdict": (
            "'Yağ yakmak için hafif ağırlık çok tekrar' bir efsanedir. Kas kütlesini korumanın temel sinyali mekanik "
            "gerilimdir. Definasyonda temel bileşik hareketlerdeki ağırlıkları (şiddeti) mümkün olduğunca korumalı, "
            "toparlanma kapasitesi düştüğünde set sayısını (hacmi) hafifçe azaltıp RPE/RIR kontrolüyle aşırı yorgunluktan "
            "kaçınmalısınız."
        ),
    },
    "water_sodium": {
        "topic_title": "Su Tüketimi, Sodyum & Ödem Yönetimi",
        "scientific_verdict": (
            "Sağlıklı ve aktif sporcularda tuzu tamamen kesmek aldosteron hormonunu yükselterek tersine ödemi ve "
            "antrenman sırasında kramp/pompa kaybını tetikler. En doğru yaklaşım günlük su (35–45 ml/kg + ter kaybı) "
            "ve sodyum alımını (günlük ~3–5 g tuz civarı, terlemeye göre) istikrarlı tutmaktır; tartıdaki ani sıçramalar "
            "genellikle ani tuz/karbonhidrat dalgalanmasının geçici su etkisidir."
        ),
    },
    "supplements": {
        "topic_title": "Supplement (Takviye) Yaklaşımı",
        "scientific_verdict": (
            "Bilimsel kanıt düzeyi A sınıfında olan temel takviyeler Kreatin Monohidrat (günlük 3–5 g), Kafein "
            "(antrenman öncesi 3–6 mg/kg) ve pratik protein tamamlayıcısı olarak Whey Protein'dir. Eksiklik varsa "
            "D3, Omega-3 ve Magnezyum destekleyicidir. Yağ yakıcı hapların (termogenikler) kalori açığı olmadan "
            "anlamlı bir yağ kaybı etkisi yoktur."
        ),
    },
}

COACHES_DATA: list[dict[str, Any]] = [
    {
        "slug": "agirsaglam",
        "name": "Ağırsağlam (Furkan Kaya)",
        "aliases": "Furkan Kaya, Agirsaglam, Ağırsağlam",
        "school": "Kanıta Dayalı & Güç-Hipertrofi",
        "specialty": "Güç antrenmanı, doğal vücut geliştirme, kanıta dayalı beslenme",
        "bio": (
            "Türkiye'de bilimsel ve kanıta dayalı fitness kültürünün öncülerinden biri. "
            "Kalori dengesi, progresif yüklenme, bileşik egzersiz tekniği ve sürdürülebilir beslenme "
            "alışkanlıklarını sistematik biçimde ele alır."
        ),
        "training_style": "Bileşik hareket temelli (Squat, Bench, Deadlift, OHP) güç + hipertrofi hibriti, ölçülebilir progresyon.",
        "nutrition_style": "Esnek ama ölçülü kalori/makro takibi; yasakçı listeler yerine enerji dengesi ve sürdürülebilirlik.",
        "known_for": "Bilimsel referanslı rehberler, doğal sporcu yaklaşımı, gerçekçi beklentiler.",
        "stances": {
            "fasted_cardio": ("Nötr / Tercihe Bağlı", "Aç veya tok kardiyo yağ yakımında mucize fark yaratmaz.", "Toplam kalori açığı eşitse aç kardiyonun ekstra yağ yakım üstünlüğü olmadığını vurgular; sabah aç yürüyüşü ancak kişinin gününe uyuyorsa ve iştahını tetiklemiyorsa pratik bir araç olarak önerir."),
            "carb_strategy": ("Performans Odaklı Dengeli", "Karbonhidrat düşman değil, antrenman yakıtıdır.", "Sıfır karbonhidrat yerine kalori bütçesi elverdiğince pirinç, patates, yulaf gibi kaynakların antrenman performansını korumak için tutulmasını savunur."),
            "protein_target": ("1.8–2.2 g/kg", "Kas koruması için 2 g/kg bandı fazlasıyla yeterli.", "Doğal sporcularda 3–4 g/kg gibi abartılı proteinlerin gereksiz maliyet oluşturduğunu, 1.8–2.2 g/kg aralığının kanıta dayalı ideal nokta olduğunu belirtir."),
            "deficit_size": ("Ilımlı (%15–20 Açık)", "Haftada %0.5–0.8 kayıp kas ve güç korur.", "Aşırı şok diyetlerin hem kas hem de güç kaybına yol açtığını, sürdürülebilir 400–600 kcal açığın en verimli yol olduğunu vurgular."),
            "refeed": ("Planlı Diet Break / Refeed", "Uzun kesimlerde psikolojik ve performans molası yararlı.", "Haftalık kalori ortalamasını bozmadan özellikle uzun kesimlerde 1–2 gün bakım kalorisine çıkmanın veya diet break yapmanın uyumu artırdığını ifade eder."),
            "cardio_type": ("Adım & LISS Öncelikli", "Günlük adım sayısı ve eğimli yürüyüş en az yoran araç.", "Ağırlık antrenmanının toparlanmasını baltalamamak için yüksek adım sayısı (8.000–12.000) ve LISS kardiyoyu, HIIT'e göre daha sürdürülebilir bulur."),
            "training_in_cut": ("Ağırlığı Koru, Hacmi Yönet", "Kas kütlesini koruyan şey ağır kaldırmaya devam etmektir.", "Definasyonda yüksek tekrar hafif kilo mitini reddeder; temel hareketlerde gücü korumaya çalışıp gerekirse toplam set hacmini biraz düşürmeyi önerir."),
            "water_sodium": ("İstikrarlı Tuz & Su", "Tuzu sıfırlamak hata; düzenli su ve elektrolit şart.", "Tartı dalgalanmalarının su ve glikojenden kaynaklandığını hatırlatır, tuzu kesmek yerine sabit tutmayı ve 7 günlük ortalama takip etmeyi önerir."),
            "supplements": ("Minimal & Kanıtlı", "Kreatin, kafein ve gerekirse whey yeterlidir.", "Pazarlama odaklı yağ yakıcılar yerine kanıtı güçlü kreatin monohidrat, kafein ve beslenmeyle eksik kalırsa whey/D3/omega-3 yaklaşımını benimser."),
        },
    },
    {
        "slug": "ege-fitness",
        "name": "Ege Fitness",
        "aliases": "Ege Cinel, Ege Fitness",
        "school": "Pratik Atletik & Yüksek Enerji",
        "specialty": "Motivasyon, pratik definasyon, ev/salon hibrit antrenman",
        "bio": (
            "Yüksek enerjili anlatımıyla geniş kitlelere sporu sevdiren, disiplin, hareketlilik ve "
            "karmaşık teoriler yerine doğrudan uygulanabilir aksiyona odaklanan popüler içerik üreticisi."
        ),
        "training_style": "Yüksek tempolu hipertrofi, süpersetler, vücut ağırlığı + salon kombinasyonu ve aktif kondisyon.",
        "nutrition_style": "Basit, temiz ve tekrarlanabilir sporcu öğünleri; abur cuburu kesip disiplinli kalori kontrolü.",
        "known_for": "Antrenman motivasyonu, pratik yağ yakım rutinleri, hareketli yaşam vurgusu.",
        "stances": {
            "fasted_cardio": ("Destekleyici (Pratik)", "Sabah uyanınca aç karnına kardiyo disiplin ve kalori açığı kazandırır.", "Güne hareketle başlamanın zihinsel disiplini artırdığını ve aç karnına yapılan yürüyüş/koşunun yağ yakım sürecini hızlandırmaya pratik katkı sunduğunu sıkça vurgular."),
            "carb_strategy": ("Temiz & Kontrollü", "Basit şekeri kes, kompleks karbonhidratı antrenman etrafında tut.", "Şekerli ve paketli ürünleri tamamen hayatından çıkarıp yulaf, pirinç, patates gibi temiz kaynakları porsiyon kontrolüyle kullanmayı önerir."),
            "protein_target": ("Yüksek (~2.0–2.2 g/kg)", "Her öğünde kaliteli protein tabağı kur.", "Tavuk, yumurta, ton balığı, yoğurt ve whey ile her öğünde yüksek protein alarak hem tokluk hem de atletik görünüm korunmasını savunur."),
            "deficit_size": ("Net & Disiplinli", "Bahane üretmeden temiz açık oluştur ve hareketi artır.", "Sadece aç kalmak yerine günlük aktiviteyi ve kardiyoyu yüksek tutarak güçlü ama dinamik bir kalori açığı oluşturulmasını teşvik eder."),
            "refeed": ("Kontrollü Ödül", "Hak edildiğinde tek öğünle moral tazele, ipin ucunu kaçırma.", "Tüm haftayı bozacak plansız kaçamaklar yerine form iyiyse kontrollü yüksek karbonhidratlı tek bir öğünün zihinsel yakıt sağladığını belirtir."),
            "cardio_type": ("Aktif LISS + HIIT Hibrit", "Eğimli yürüyüş, ip atlama ve tempolu kondisyon bir arada.", "Yalnızca yürüyüşle sınırlı kalmayıp kondisyon ve atletizm için ip atlama, tempolu koşu ve eğimli yürüyüşü kombinlemeyi sever."),
            "training_in_cut": ("Yüksek Tempo & Yoğunluk", "Definasyonda temponu düşürme, salonda hakkını ver.", "Kas kaybını önlemek için ağırlıkları zorlamaya devam ederken set aralarını gereksiz uzatmadan yüksek eforla çalışmayı önerir."),
            "water_sodium": ("Bol Su & Temiz Tuz", "Bol su iç, paketli tuz bombalarından uzak dur.", "İşlenmiş gıdalardaki gizli sodyumdan kaçınıp bol su içmenin hem ödemi attığını hem de performansı diri tuttuğunu savunur."),
            "supplements": ("Temel + Performans", "Whey, kreatin ve antrenman öncesi kahve/pre-workout.", "Temel beslenme oturmadan takviyeye bel bağlamamayı, ama kreatin, whey ve kafeinin tempoyu yukarı çekmede faydalı olduğunu ifade eder."),
        },
    },
    {
        "slug": "guray-aydin",
        "name": "Dr. Güray Aydın",
        "aliases": "Güray Aydın, Guray Aydin, Dr Guray",
        "school": "Tıbbi & Bilimsel Hipertrofi",
        "specialty": "Tıp doktoru bakış açısı, hipertrofi programlama (Güray's Hypertrophy), fizyoloji",
        "bio": (
            "Tıp doktoru kimliğiyle antrenman bilimi, biyomekanik, hipertrofi fizyolojisi ve "
            "sporcu sağlığını akademik literatürle birleştirerek aktaran önde gelen isimlerden."
        ),
        "training_style": "Yüksek şiddetli, tükenişe yakın (RIR 0–2), kontrollü hacim ve yüksek kaliteli set odaklı hipertrofi.",
        "nutrition_style": "Tıbbi ve biyokimyasal temelli dengeli makro planlaması, hormon ve kan değerleri gözetimi.",
        "known_for": "Güray's Hypertrophy şablonu, fizyoloji temelli açıklamalar, sağlık odaklı yaklaşım.",
        "stances": {
            "fasted_cardio": ("Bilimsel / Opsiyonel", "Aç veya tok farkı minimal; önemli olan toplam enerji dengesi.", "Fizyolojik olarak sabah aç kardiyoda serbest yağ asidi mobilizasyonu artsa da gün sonu net yağ yakımının kalori açığına bağlı olduğunu, sabah aç kardiyoda kas yıkımını önlemek için şiddetin düşük (LISS) tutulması gerektiğini belirtir."),
            "carb_strategy": ("Glikojen & Hormon Dostu", "Aşırı düşük karbonhidrat tiroid ve antrenman kalitesini bozar.", "Yeterli karbonhidratın yüksek kaliteli hipertrofi setleri için kritik olduğunu, definasyonda kaloriyi kısarken karbonhidratı sıfırlamak yerine antrenman çevresinde stratejik kullanmayı savunur."),
            "protein_target": ("2.0–2.4 g/kg", "Definasyonda kas koruması için yeterli lösin ve yüksek protein.", "Direnç antrenmanı yapan ve açıkta olan bireylerde kas protein sentezini desteklemek için 2.0 g/kg ve hafif üzerini güvenli ve etkili görür."),
            "deficit_size": ("Kontrollü & Hormon Koruyucu", "Sağlıklı 400–600 kcal açık; aşırı açık hormonları baskılar.", "Çok sert kalori kısıtlamalarının tiroid, testosteron, uyku ve toparlanma üzerinde olumsuz etkiler yarattığını vurgulayarak sabırlı ve ölçülü ilerlemeyi önerir."),
            "refeed": ("Fizyoloji Odaklı", "Gerçekten yağ oranı düştüğünde 2+ gün bakım/refeed anlamlı.", "Yüksek yağ oranında her hafta cheat meal gerekmediğini; ancak uzun definasyonlarda 2–3 günlük karbonhidrat ağırlıklı refeed veya diet break'in performans ve psikolojiyi koruduğunu belirtir."),
            "cardio_type": ("Düşük İnterferanslı LISS", "Kas hipertrofisini baltalamayan yürüyüş/bisiklet en doğrusu.", "Yoğun ağırlık antrenmanının yanında aşırı HIIT eklemenin bacak toparlanmasını ve hipertrofiyi bozduğunu, eğimli yürüyüş ve günlük adımların ideal olduğunu savunur."),
            "training_in_cut": ("Şiddet Yüksek, Hacim Optimize", "Gereksiz çöp hacmi at; her çalışma setini kaliteli ve ağır yap.", "Definasyonda toparlanma bütçesi daraldığı için fazla set sayısından ziyade düşük-orta hacimde yüksek mekanik gerilimli (tükenişe yakın) setlerle kas kütlesini korumayı önerir."),
            "water_sodium": ("Fizyolojik Denge", "Sodyum-potasyum dengesi ve hidrasyon performansın temelidir.", "Tuzu tamamen kesmenin böbrek-aldosteron mekanizmasını bozduğunu, antrenman öncesi yeterli su ve bir miktar sodyumun pompa ve nöromüsküler iletim için önemli olduğunu açıklar."),
            "supplements": ("Kanıt & Kan Tahlili", "Kreatin, D3, Omega-3, Magnezyum ve ihtiyaç varsa Whey.", "Önce kan değerlerine bakılarak eksikliklerin giderilmesini, performans tarafında ise bilimsel kanıtı en sağlam kreatin monohidrat ve kafeini ön plana çıkarır."),
        },
    },
    {
        "slug": "berkay-turkkan",
        "name": "Berkay Türkkan",
        "aliases": "Berkay Turkkan, Berkay Türkkan",
        "school": "Sürdürülebilir Yaşam & Koçluk",
        "specialty": "Uzaktan eğitim, makro planlama, estetik vücut geliştirme, disiplinli yaşam tarzı",
        "bio": (
            "Spor akademisi ve profesyonel koçluk geçmişiyle uzun yıllardır hem yeni başlayanlara hem "
            "ileri seviye sporculara sistematik beslenme ve antrenman rehberliği sunan tanınmış eğitmen."
        ),
        "training_style": "Planlı hipertrofi programları, form-odaklı tekrar kontrolü, dönemleme (periodization).",
        "nutrition_style": "Kişiye özel kalori/makro hesabı, sürdürülebilir Türk mutfağı uyarlamaları ve haftalık takip.",
        "known_for": "Sistematik antrenman programları, makro eğitim içerikleri, ulaşılabilir sporcu mutfağı.",
        "stances": {
            "fasted_cardio": ("Duruma Göre Kullanışlı", "Sabah rutini olarak harika, ama şart değil.", "Sabah aç yürüyüşün gün içinde kardiyoyu erteleme riskini ortadan kaldırdığını ve kalori yakımına pratik destek verdiğini, fakat açken tansiyonu düşenlerin hafif bir öğün sonrası yapabileceğini belirtir."),
            "carb_strategy": ("Döngüsel / Antrenman Odaklı", "Antrenman günlerinde daha aktif karbonhidrat yönetimi.", "Yulaf, pirinç, bulgur ve patates gibi kompleks kaynakları antrenman yoğunluğuna göre dağıtarak hem enerji hem yağ yakımı dengesi kurmayı önerir."),
            "protein_target": ("2.0–2.2 g/kg", "Öğünlere dengeli yayılmış kaliteli protein.", "Günlük toplam protein kadar her ana öğünde 30–50 g kaliteli protein almanın kas koruması ve tokluk için avantajlı olduğunu vurgular."),
            "deficit_size": ("Kademeli Açık", "Başlangıçta hafif açıkla başla, plato geldikçe kademeli revize et.", "İlk günden kaloriyi dibe çekmenin ileride manevra alanı bırakmadığını; 300–500 kcal açıkla başlayıp tartı ve ölçüme göre ince ayar yapılmasını savunur."),
            "refeed": ("Planlı & Ölçülü", "Veriler plato veya yorgunluk gösterirse kontrollü refeed.", "Haftalık tartı ortalaması iyi giderken gereksiz kaçamak yerine, form ve antrenman performansı düştüğünde kontrollü karbonhidrat yüklemesini önerir."),
            "cardio_type": ("Eğimli Yürüyüş & Adım", "Sürdürülebilir LISS kardiyo herkes için en uygulanabilir yöntem.", "Eğimli koşu bandı yürüyüşü (örn. 10–12 eğim, 4.5–5.5 km/s) ve günlük 10.000+ adım hedefini eklem dostu ve verimli bulur."),
            "training_in_cut": ("Form & Progresif Yüklenme", "İyi formda ağır çalışmaya devam et, kardiyoyla kas eritme.", "Definasyonda ağırlık antrenmanının birincil öncelik olduğunu, hareket formunu bozmadan mevcut ağırlıkları korumaya çalışmayı vurgular."),
            "water_sodium": ("Yüksek Hidrasyon", "Günde 3–4 litre su, dengeli tuz, yüksek potasyum.", "Sebzelerden gelen potasyum ile düzenli su tüketiminin ödemi minimize ettiğini ve sabah tartısında daha net veri verdiğini belirtir."),
            "supplements": ("İhtiyaç Bazlı Temel", "Whey, kreatin, multivitamin/omega-3 destek amaçlı.", "Takviyelerin toplam sonucun küçük bir yüzdesi olduğunu, ancak pratiklik için whey ve güç koruması için kreatinin definasyonda değer kattığını söyler."),
        },
    },
    {
        "slug": "savas-cebeci",
        "name": "Savaş Cebeci",
        "aliases": "Savas Cebeci, Savaş Cebeci",
        "school": "Klasik Bodybuilding & Ağır Temel",
        "specialty": "Vücut geliştirme, bulking/cutting dönemleri, ağır bileşik antrenman",
        "bio": (
            "Türkiye'de uzun yıllardır vücut geliştirme kültürüne yön veren, net üslubu, "
            "temel büyük kas gruplarına odaklı ağır antrenman programları ve klasik sporcu beslenmesiyle tanınan eğitmen."
        ),
        "training_style": "Yüksek hacimli/ağır temel bileşik egzersizler, kas gruplarını ciddi zorlama.",
        "nutrition_style": "Klasik sporcu mutfağı (pirinç, tavuk, et, yumurta, yulaf), karbonhidrat ve insülin kontrolü vurgusu.",
        "known_for": "Bulking & definasyon programları, net konuşma tarzı, klasik bodybuilding ilkeleri.",
        "stances": {
            "fasted_cardio": ("Olumlu (Düşük Tempo)", "Sabah aç karnına düşük tempolu yürüyüş etkili bir araçtır.", "Sabah düşük insülin ortamında yapılan tempolu yürüyüşün (koşu değil, kas yakmayacak tempo) yağ yakım dönemlerinde pratik ve faydalı olduğunu savunur."),
            "carb_strategy": ("Kontrollü / Düşük Glisemik", "Definasyonda karbonhidratı dikkatli kıs, basit şekeri sıfırla.", "Bulk döneminde yüksek karbonhidratı savunsa da definasyonda insülin dalgalanmasını azaltmak için kompleks karbonhidratlara geçip miktarı kademeli düşürmeyi önerir."),
            "protein_target": ("Yüksek (2.0–2.5 g/kg)", "Et, tavuk, yumurta gibi tam hayvansal proteinler öncelikli.", "Definasyonda kas kaybını engellemek için yüksek biyoyararlanımlı hayvansal proteinlerin ihmal edilmemesi gerektiğini vurgular."),
            "deficit_size": ("Sabırlı & Net", "Kalori hesabını bil, hafta hafta ayna ve tartıyla ilerle.", "Yağ oranını düşürürken aceleci davranıp kas yakmamayı, düzenli beslenme ve kardiyo kombinasyonuyla istikrarlı düşüşü savunur."),
            "refeed": ("Düşük Yağ Oranında", "Gerçekten kuruyunca karbonhidrat yüklemesi gerekir.", "Henüz yüksek yağ oranındayken sürekli cheat meal yapılmasını eleştirir; disiplinli birkaç haftanın ardından kontrollü karbonhidrat yüklemesini onaylar."),
            "cardio_type": ("Düşük Tempolu Yürüyüş", "Nabız kontrollü yürüyüş kas korur, aşırı koşu kas yorar.", "Ağır bacak ve sırt antrenmanlarının yanında aşırı koşu/HIIT yerine sabit tempolu yürüyüşü tercih eder."),
            "training_in_cut": ("Ağır Kaldırmaya Devam", "Kas nasıl yapıldıysa öyle korunur.", "Definasyonda ağırlıkları hafifletip 20 tekrar pompalamak yerine ağır temel setleri sürdürmeyi savunur."),
            "water_sodium": ("Bol Su, Abartısız Tuz", "Su içmekten korkma; su içmeden ödem atılmaz.", "Günlük yüksek su alımının böbrekler ve yağ metabolizması için kritik olduğunu, ancak son yarışma haftası dışında tuzu tamamen sıfırlamanın yanlış olduğunu belirtir."),
            "supplements": ("Klasik Temel Set", "Whey, kreatin, omega-3 ve ihtiyaca göre amino/vitamin.", "Ana öğünlerin yerini tutmayacağını vurgulamakla birlikte kreatin ve whey proteinin antrenman performansında pratik destek sağladığını belirtir."),
        },
    },
    {
        "slug": "gokalaf",
        "name": "Gökalaf",
        "aliases": "Göktuğ Alaf, Gokalaf, Gökalaf",
        "school": "Modern Estetik & Disiplin",
        "specialty": "Estetik fizik, yüksek disiplinli definasyon, sosyal medya fitness kültürü",
        "bio": (
            "Genç sporcu kitlesinde estetik fizik, disiplinli öğün hazırlığı, yüksek antrenman yoğunluğu "
            "ve keskin definasyon süreçleriyle öne çıkan modern Türk fitness figürü."
        ),
        "training_style": "Estetik oran odaklı (omuz, sırt genişliği, kol, göğüs) yüksek yoğunluklu hipertrofi ve makine + serbest ağırlık kombinasyonu.",
        "nutrition_style": "Hassas gramajlı, temiz ve tekrarlanabilir pirinç-tavuk-yumurta-yulaf rutinleri; yüksek su ve adım disiplini.",
        "known_for": "Estetik definasyon formları, yüksek disiplin, modern spor salonu kültürü.",
        "stances": {
            "fasted_cardio": ("Çok Sık Kullanır", "Sabah aç eğimli yürüyüş definasyonun demirbaşıdır.", "Definasyon dönemlerinde sabah uyanır uyanmaz kahve/su eşliğinde 30–45 dk eğimli yürüyüş yapmanın hem iştah kontrolü hem günlük harcama açısından çok verimli olduğunu paylaşır."),
            "carb_strategy": ("Hassas Gramaj & Zamanlama", "Pirinç ve pirinç ununu antrenman öncesi/sonrasına odakla.", "Sindirim kolaylığı için basmati/baldo pirinç ve pirinç ununu tercih eder; karbonhidratı özellikle antrenman etrafında yoğunlaştırır."),
            "protein_target": ("Yüksek (~2.2 g/kg+)", "Temiz yağsız protein kaynaklarından şaşma.", "Tavuk göğsü, yumurta beyazı, yağsız dana kıyma ve whey ile protein hedefini her gün eksiksiz tutturmayı önceler."),
            "deficit_size": ("Hedef Odaklı & Planlı", "Form durumuna göre net açık ve adım/kardiyo artışı.", "Haftalık form kontrolüyle kaloriyi aşamalı düşürüp günlük adım ve kardiyo ile keskin definasyona ulaşmayı benimser."),
            "refeed": ("Form Kontrolüne Göre", "Düzleşen kasları doldurmak için temiz yüksek karb günü.", "Abur cubur cheat yerine pirinç/patates ağırlıklı temiz karbonhidrat yüklemesinin kas dolgunluğunu ve antrenman pompasını geri getirdiğini savunur."),
            "cardio_type": ("Eğimli Yürüyüş (Incline Walk)", "Koşu bandında yüksek eğim orta hız yürüyüş favorisidir.", "Eklem dostu ve yüksek kalori yakan eğimli yürüyüş + yüksek günlük adım sayısını definasyonun merkezine koyar."),
            "training_in_cut": ("Yoğunluk & Kas-Zihin Bağlantısı", "Ağırlığı kontrol et, kası gerçekten hisset ve zorla.", "Definasyonda da antrenman kalitesinden ödün vermeden yoğun çalışmaya devam edip sakatlıktan korunmak için kontrollü form vurgular."),
            "water_sodium": ("Yüksek Su & Kontrollü Sodyum", "4+ litre su ve antrenman öncesi tuz ile pompa koruması.", "Su tüketimini yüksek tutmanın ve antrenman öncesi makul tuz alımının kesimde bile dolgun görünüm ve iyi pompa sağladığını vurgular."),
            "supplements": ("Modern Sporcu Stack", "Whey izole, kreatin, pre-workout/kafein, elektrolit.", "Özellikle definasyonda enerji düşüşünü dengelemek için kafein, elektrolit ve pratik whey izole kullanımını öne çıkarır."),
        },
    },
    {
        "slug": "serdar-aktolga",
        "name": "Serdar Aktolga",
        "aliases": "Serdar Aktolga, Aktolga",
        "school": "Efsanevi Pro Bodybuilding (Old-School & Bilinçli)",
        "specialty": "Uluslararası şampiyon vücut geliştirme, yarışma hazırlığı, antrenman mekaniği",
        "bio": (
            "Türkiye vücut geliştirme tarihinin en önemli uluslararası başarılarına sahip sporcu ve "
            "antrenörlerinden biri. Yılların saha tecrübesiyle disiplin, anatomi ve bilinçli beslenmeyi aktarır."
        ),
        "training_style": "Bölgesel odaklı klasik bodybuilding, yüksek konsantrasyon, kas izolasyonu + temel hareket dengesi.",
        "nutrition_style": "Düzenli öğün saatleri, yüksek kaliteli temiz kaynaklar, sıfır mazeretli uzun vadeli istikrar.",
        "known_for": "Şampiyonluk kariyeri, saha tecrübesi, vücut geliştirme kültürü ve mentörlük.",
        "stances": {
            "fasted_cardio": ("Destekleyici (Klasik Yöntem)", "Yarışma ve definasyonda sabah aç düşük nabızlı kardiyo klasiktir.", "Özellikle definasyonun ilerleyen haftalarında sabah düşük nabızlı (yağ yakım zonunda) yürüyüş/bisikletin uzun yıllardır saha sonuçları verdiğini belirtir."),
            "carb_strategy": ("Dönemsel & Temiz", "Karbonhidratı vücudun tepkisine göre kademeli yönet.", "Pirincin, yulafın ve patatesin sporcu için vazgeçilmez olduğunu; definasyonda vücudun yağ yakım hızına göre karbonhidratı basamak basamak ayarlamayı önerir."),
            "protein_target": ("Yüksek (2.0–2.5 g/kg)", "Her 3–4 saatte bir kaliteli protein kas dokusunu besler.", "Vücut geliştirme geleneğinde düzenli öğünlerle gün boyu amino asit akışı sağlamanın kas korumasında önemli olduğunu vurgular."),
            "deficit_size": ("Uzun Vadeli & Disiplinli", "Acele eden kas kaybeder; haftalara yayılan sabırlı kesim şart.", "Kısa sürede şok diyetlerle form tutmaya çalışmak yerine 12–16 haftalık planlı bir definasyonla kaliteli kas görünümünü korumayı savunur."),
            "refeed": ("Karbonhidrat Yükleme Günü", "Vücut tükendiğinde temiz karb yüklemesi metabolizmayı canlandırır.", "Diyet sırasında kaslar iyice düzleştiğinde ve enerji düştüğünde temiz kaynaklarla kontrollü karbonhidrat yüklemesini faydalı görür."),
            "cardio_type": ("Sabit Nabızlı LISS", "120–135 nabız aralığında yürüyüş veya bisiklet.", "Aşırı nabızlara çıkıp kas ve eklem yormak yerine kontrollü nabızda 30–45 dk LISS kardiyoyu önerir."),
            "training_in_cut": ("Kas Hissiyatı + Ağırlık Koruması", "Ego kaldırma değil, kası maksimum uyaran ağırlık.", "Definasyonda eklemler daha hassas olduğu için sakatlıktan kaçınarak kontrollü, derin kasılmalı ve yine de zorlayıcı setleri önerir."),
            "water_sodium": ("Düzenli Su & Temiz Beslenme", "Yıl boyu bol su; tuz manipülasyonu sadece podyuma özeldir.", "Günlük yaşamda tuzu tamamen kesmenin amatör sporcular için gereksiz olduğunu, bol su ve temiz beslenmenin ödemi doğal çözdüğünü vurgular."),
            "supplements": ("Tamamlayıcı Destek", "Önce mutfak ve uyku, sonra whey/kreatin/vitamin.", "30+ yıllık tecrübesiyle beslenme ve uyku olmadan hiçbir takviyenin mucize yaratmayacağını, ancak yoğun antrenmanda temel desteklerin faydalı olduğunu söyler."),
        },
    },
    {
        "slug": "tuna-tavus",
        "name": "Tuna Tavus",
        "aliases": "Tuna Tavus",
        "school": "Güç Sporları / Powerlifting & Dev Kalori Farkındalığı",
        "specialty": "Güç sporları, devasa yemek içerikleriyle kalori farkındalığı, performans beslenmesi",
        "bio": (
            "Güç sporları geçmişi ve devasa yemek challenge içerikleriyle geniş kitlelere ulaşan, "
            "bunun yanında yüksek kalori harcaması, güç antrenmanı ve gerektiğinde ciddi kilo verme/definasyon "
            "dönemlerini şeffafça paylaşan sporcu."
        ),
        "training_style": "Ağır temel bileşik güç hareketleri, yüksek kuvvet kapasitesi ve büyük kas kütlesi çalışması.",
        "nutrition_style": "Hedefe göre esnek enerji dengesi — yüksek kalori kapasitesinin farkındalığıyla cutting'de sıkı porsiyon kontrolü.",
        "known_for": "Olağanüstü yeme kapasitesi, güç sporları performansı, kalori matematiğinin gerçek hayattaki karşılığı.",
        "stances": {
            "fasted_cardio": ("Pratik / Esnek", "Kilo verirken yürüyüş ve kardiyo kalori bütçesi açar.", "Büyük yemek iştahını dengelemek için günlük yüksek aktivite ve yürüyüşün ciddi enerji açığı yarattığını, aç/tok tercihinin kişinin enerjisine göre seçilebileceğini gösterir."),
            "carb_strategy": ("Güç İçin Yakıt, Kesimde Kontrol", "Ağır kaldırırken karb şart; keserken porsiyonu net ölç.", "Yüksek yoğunluklu güç antrenmanları öncesi karbonhidratın kuvveti doğrudan etkilediğini, kilo verme döneminde ise dışarı yemeklerindeki gizli yağ/karblara dikkat çektiğini gösterir."),
            "protein_target": ("Yüksek (2.0+ g/kg)", "Et, tavuk ve süt ürünleriyle güçlü protein tabanı.", "Büyük kas kütlesini korumak ve iştahı baskılamak için protein ağırlıklı ana öğünlerin vazgeçilmez olduğunu vurgular."),
            "deficit_size": ("Gerçekçi Matematik", "Haftalık ortalama kalori kazanır — tek öğünle her şey bitmez.", "Zaman zaman yüksek kalorili öğünler olsa bile uzun vadeli haftalık enerji açığının ve yüksek hareketin vücut kompozisyonunu belirlediğini somut şekilde gösterir."),
            "refeed": ("Yüksek Kalori Günlerinin Dengelenmesi", "Büyük bir yemek yedikten sonra panik yok, takip eden günlerde dengele.", "Yüksek kalorili bir öğünün ardından gelen tartı artışının büyük oranda yemek ağırlığı ve su tutumu olduğunu, ertesi günlerde normal plana ve yürüyüşe dönülmesi gerektiğini gösterir."),
            "cardio_type": ("Yüksek Adım & Yürüyüş", "Ağır vücut ağırlığında eklem koruyan yürüyüş en iyisi.", "Yüksek kütleli sporcularda koşunun eklemleri zorladığını, düzenli yürüyüş ve düşük etkili kardiyonun çok daha sürdürülebilir olduğunu gösterir."),
            "training_in_cut": ("Kuvveti Koru", "Kilo düşerken bile temel güç hareketlerini bırakma.", "Kilo kaybında kaldıraç değişse de temel hareketlerde disiplinli ağırlık takibinin kas kaybını engellediğini savunur."),
            "water_sodium": ("Tuz & Tartı Dalgalanması Bilinci", "Tuzlu büyük öğün sonrası +2–3 kg tartı su tutumudur.", "Tuzlu ve karbonhidratlı öğünler sonrası tartıda görülen ani sıçramaların yağ olmadığını, bol su ve normal beslenmeyle birkaç günde indiğini deneyimleriyle gösterir."),
            "supplements": ("Temel Güç Desteği", "Kreatin, protein tozu ve kafein temel yardımcılar.", "Performans odaklı kreatin ve pratik protein desteğini öne çıkarır."),
        },
    },
    {
        "slug": "cenk-kocak",
        "name": "Cenk Koçak",
        "aliases": "Cenk Kocak, Cenk Koçak",
        "school": "Elit Powerlifting & Bilimsel Kuvvet",
        "specialty": "Şampiyon powerlifting, squat/bench/deadlift biyomekaniği, RPE/RIR programlama",
        "bio": (
            "Türkiye'nin uluslararası düzeyde en başarılı powerlifter'larından biri. "
            "Kuvvet bilimi, kaldıraç mekaniği, yorgunluk yönetimi, sıklet kontrolü ve RPE tabanlı "
            "antrenman planlaması konularında derin teknik bilgi paylaşır."
        ),
        "training_style": "Powerlifting odaklı (Squat, Bench Press, Deadlift), RPE/RIR kontrollü, teknik ve sinir sistemi odaklı programlama.",
        "nutrition_style": "Performans ve sıklet yönetimi odaklı bilimsel makro dağılımı; antrenman öncesi karbonhidrat ve sodyum vurgusu.",
        "known_for": "Elit güç rekorları, kaldıraç/vücut ağırlığı analizi, bilimsel yorgunluk yönetimi.",
        "stances": {
            "fasted_cardio": ("Düşük Öncelikli / LISS", "Ağır antrenman öncesi açlık kuvveti düşürür; kardiyo ayrı zamanda hafif olmalı.", "Güç sporcusunda performansın kral olduğunu, kardiyo yapılacaksa ağırlık seansından ayrı saatlerde düşük yoğunluklu yürüyüş olarak eklenmesini savunur."),
            "carb_strategy": ("Antrenman Öncesi Kritik", "Ağır squat/bench/deadlift öncesi glikojen ve karb performansı belirler.", "Özellikle definasyonda güç kaybını minimumda tutmak için karbonhidratın önemli bölümünü antrenmandan 1.5–3 saat önceye koymayı önerir."),
            "protein_target": ("1.8–2.2 g/kg", "Kas ve bağ dokusu toparlanması için tutarlı 2 g/kg bandı.", "Protein ihtiyacının fazlasının ekstra güç getirmediğini; 2 g/kg civarında tutup kalan kaloriyi performansı besleyen karbonhidrata vermenin daha akıllıca olduğunu belirtir."),
            "deficit_size": ("Yavaş & Güç Koruyucu", "Sıklet düşerken yavaş açık (haftada %0.5) kuvveti korur.", "Hızlı kilo kaybının özellikle bench press ve squat'ta kaldıraç ve sinir sistemi performansını düşürdüğünü, yavaş açığın güç korumada çok üstün olduğunu vurgular."),
            "refeed": ("Ağır Seans Öncesi Stratejik", "Refeed yapılacaksa en ağır antrenman gününün öncesine koy.", "Karbonhidrat yüklemesinin en verimli kullanımının ağır bacak/sırt veya üst gövde günü öncesi glikojen tazelemek olduğunu açıklar."),
            "cardio_type": ("Yürüyüş & Düşük Etki", "Bacak toparlanmasını bozmayan yürüyüş tek mantıklı seçenek.", "HIIT ve koşunun alt vücut yorgunluğunu artırdığını, günlük adım hedefi ve hafif yürüyüşün kuvvet sporcusuna en uygun kardiyo olduğunu savunur."),
            "training_in_cut": ("RPE Kontrolü & Sinir Sistemi", "Kuvvet düşüşünün sebebi çoğu zaman yorgunluk ve kaldıraçtır.", "Definasyonda her seti körü körüne maksimuma zorlamak yerine RPE 7–9 aralığında kaliteli ağırlıkları koruyup hacmi akıllıca yönetmeyi önerir; kilo verdikçe gövde çapı küçüldüğü için bench press'te kaldıraç değişebileceğini bilimsel olarak hatırlatır."),
            "water_sodium": ("Sodyum = Performans", "Antrenman öncesi yeterli tuz ve su kuvveti doğrudan destekler.", "Sodyumun kas kasılması, sinir iletimi ve eklem/hücre dolgunluğu için kritik olduğunu; su ve tuzu dengeli almanın ağır kaldırışlarda belirgin fark yarattığını vurgular."),
            "supplements": ("Performans Kanıtlı", "Kreatin, kafein ve elektrolit — gerisi detay.", "Bilimsel verisi net kreatin monohidrat ve stratejik kafein kullanımını temel performans destekleri olarak öne çıkarır."),
        },
    },
    {
        "slug": "baris-okan-belovacikli",
        "name": "Barış Okan Belovacıklı",
        "aliases": "Baris Okan Belovacikli, Barış Okan, Belovacıklı",
        "school": "Atletik Kondisyon & Fonksiyonel Fitness",
        "specialty": "Atletik performans, yağ yakımı, kondisyon, sürdürülebilir spor alışkanlığı",
        "bio": (
            "Atletik fizik, kondisyon, hareket kalitesi ve düzenli beslenme alışkanlıkları üzerine "
            "içerikler üreten, uzun yıllardır aktif koçluk ve spor yayıncılığı yapan eğitmen."
        ),
        "training_style": "Ağırlık antrenmanı + atletik kondisyon, fonksiyonel güç ve core stabilitesi dengesi.",
        "nutrition_style": "Doğal, temiz, kan şekerini dengeleyen ve yaşam tarzına entegre edilebilir beslenme.",
        "known_for": "Atletik yağ yakım rutinleri, hareket odaklı yaşam tarzı, sürdürülebilir form.",
        "stances": {
            "fasted_cardio": ("Olumlu (Aktif Başlangıç)", "Sabah aç hafif-orta kardiyo metabolik uyanış ve disiplin sağlar.", "Sabah erken saatte yapılan aç yürüyüş veya hafif tempolu kardiyonun günü enerjik başlattığını ve yağ yakım rutinini oturttuğunu belirtir."),
            "carb_strategy": ("Temiz & Doğal Kaynaklar", "İşlenmiş un/şeker yerine yulaf, bulgur, patates, meyve.", "Kan şekerini hızlı zıplatan paketli gıdalar yerine lifli ve doğal karbonhidratların gün içi enerjiyi dengede tuttuğunu savunur."),
            "protein_target": ("1.8–2.2 g/kg", "Yumurta, balık, tavuk, yoğurt/lor ile doğal protein dengesi.", "Her ana öğünde yeterli protein alımının hem kas kütlesini koruduğunu hem de tatlı krizlerini ciddi ölçüde azalttığını vurgular."),
            "deficit_size": ("Sürdürülebilir Yaşam Tarzı", "Aç kalarak değil, hareketli yaşayıp temiz beslenerek açık ver.", "Kısa süreli şok diyetlerin geri kilo alımıyla bittiğini, ılımlı kalori açığı ve düzenli sporun kalıcı form getirdiğini savunur."),
            "refeed": ("Sosyal Denge Odaklı", "Hayatla uyumlu kontrollü esneklik sürdürülebilirliği korur.", "Katı yasakların kırılma yarattığını, haftanın %85–90'ında plana sadık kalındığında ölçülü esnek öğünlerin uzun vadede başarıyı artırdığını belirtir."),
            "cardio_type": ("LISS + Fonksiyonel Kondisyon", "Yürüyüş tabanı üzerine haftada 1–2 atletik kondisyon.", "Hem kalp-damar sağlığı hem atletik kapasite için yürüyüşün yanına kontrollü interval/kondisyon eklenmesini faydalı görür."),
            "training_in_cut": ("Atletik Güç & Core", "Ağırlık + mobilite + core bütünlüğünü koru.", "Definasyonda sadece aynaya değil atletik performansa ve sakatlıksız harekete odaklanarak düzenli direnç antrenmanını sürdürmeyi önerir."),
            "water_sodium": ("Yüksek Su & Doğal Mineral", "Su, maden suyu ve sebzelerle elektrolit dengesi.", "Terlemeyle kaybedilen mineraller için doğal maden suyu, bol su ve yeterli sebze tüketimini teşvik eder."),
            "supplements": ("Doğal Destek Odaklı", "Temel beslenme üstüne Omega-3, D vitamini, Magnezyum, Kreatin.", "Öncelikle genel sağlık ve toparlanmayı destekleyen mikro besinler ile kreatin/whey gibi temel takviyeleri önerir."),
        },
    },
    {
        "slug": "sahan-yagci",
        "name": "Şahan Yağcı",
        "aliases": "Şahan Aydın, Sahan Aydin, Sahan Yagci, Şahan Yağcı",
        "school": "Modern Hipertrofi & Bilim-Pratik Sentezi",
        "specialty": "Hipertrofi antrenman bilimi, biyomekanik, definasyon stratejisi, modern içerik",
        "bio": (
            "Güncel antrenman bilimi, egzersiz biyomekaniği, kas gelişimi ve definasyon stratejilerini "
            "sade ve uygulanabilir bir dille aktaran modern dönem Türk fitness içerik üreticisi ve koçu "
            "(toplulukta zaman zaman Şahan Aydın adıyla da aranan profil)."
        ),
        "training_style": "Biyomekanik odaklı hipertrofi, yüksek mekanik gerilim, kontrollü eksantrik ve düşük-orta optimal hacim.",
        "nutrition_style": "Veri odaklı kalori/makro takibi, sürdürülebilir yüksek hacimli düşük kalorili seçimler.",
        "known_for": "Egzersiz tekniği analizleri, modern hipertrofi ilkeleri, pratik definasyon tüyoları.",
        "stances": {
            "fasted_cardio": ("Tercihe Bağlı (Bilimsel)", "Kalori dengesi eşitse aç/tok farkı yok; konforuna bak.", "Aç karnına kardiyonun yağ yakımında sihirli bir avantaj sunmadığını, ancak sabah rutinini kolaylaştırıyorsa düşük yoğunlukta yapılabileceğini belirtir."),
            "carb_strategy": ("Antrenman Etrafı Odaklı", "Karbonhidratı özellikle antrenman öncesi ve sonrasına ayır.", "Definasyonda azalan karbonhidrat bütçesinin en verimli şekilde antrenman enerjisi ve toparlanma için zamanlanmasını önerir."),
            "protein_target": ("2.0–2.2 g/kg", "Kas koruması + yüksek tokluk için 2 g/kg standardı.", "Yağsız protein kaynaklarının (tavuk, lor, yumurta beyazı, quark, whey) düşük kaloride yüksek tokluk sağladığını vurgular."),
            "deficit_size": ("Veri Odaklı 400–600 kcal", "Haftalık ortalama tartı düşüşüne göre dinamik ayar.", "Günlük tartı dalgalanmalarına takılmadan 7 günlük ortalamaya bakarak haftada %0.5–0.8 kaybı hedeflemeyi önerir."),
            "refeed": ("Performans Düşerse Kontrollü", "Gerektiğinde 1–2 günlük temiz karb refeed.", "Uzun süreli kesimde uyku, enerji ve salon performansı belirgin düştüğünde yağları düşük tutup karbonhidratı bakım kalorisine çıkarmayı önerir."),
            "cardio_type": ("Günlük Adım & LISS", "Toparlanmayı bozmayan yürüyüş en akıllı kardiyo.", "Hipertrofi seanslarının verimini korumak için HIIT yerine yüksek adım sayısı (10.000+) ve eğimli yürüyüşü öne çıkarır."),
            "training_in_cut": ("Mekanik Gerilim & Optimal Hacim", "Gereksiz yorgunluk üretme; ağır, temiz ve tükenişe yakın setler yap.", "Definasyonda toparlanma azaldığı için çöp setleri çıkarıp hareket başına 2–3 yüksek kaliteli çalışma setiyle kas kütlesini korumayı savunur."),
            "water_sodium": ("Sabit Tuz + Yüksek Hacimli Su", "Tuzu kesme; tutarlı sodyum ve bol su en temiz görünümü verir.", "Tartı sıçramalarının çoğunlukla yüksek tuzlu dışarı öğünü ve glikojen suyundan geldiğini, panik yapıp kaloriyi gereksiz kısmamak gerektiğini vurgular."),
            "supplements": ("Kanıta Dayalı Seçici", "Kreatin, kafein, pratiklik için whey — yağ yakıcılara para harcama.", "Etkisi kanıtlanmış birkaç temel takviyeye odaklanıp mucize vaat eden ürünlerden uzak durulmasını önerir."),
        },
    },
    {
        "slug": "tunahan-guler",
        "name": "Tunahan Güler",
        "aliases": "Tunahan Guler, Tunahan Güler",
        "school": "Disiplinli Yarışma & Hipertrofi",
        "specialty": "Vücut geliştirme, sıkı definasyon protokolleri, yüksek antrenman yoğunluğu",
        "bio": (
            "Vücut geliştirme disiplini, sert ve kontrollü antrenman yaklaşımı, temiz mutfak düzeni ve "
            "gerçekçi definasyon süreçleriyle bilinen Türk sporcu ve antrenör."
        ),
        "training_style": "Yüksek yoğunluklu hipertrofi, tam hareket açıklığı, kas odaklı zorlayıcı çalışma setleri.",
        "nutrition_style": "Planlı, tartılı ve tutarlı sporcu beslenmesi; çiğ gramaj takibi ve sade öğün yapısı.",
        "known_for": "Sıkı mutfak disiplini, definasyon kondisyonu, istikrarlı ağırlık çalışması.",
        "stances": {
            "fasted_cardio": ("Destekleyici (Rutin)", "Sabah aç kardiyo yağ yakım temposunu ve gün içi disiplini oturtur.", "Definasyon süreçlerinde sabah aç karnına yapılan 30–45 dk sabit tempolu kardiyonun kalori harcamasını garantilediğini ve zihinsel disiplin kazandırdığını paylaşır."),
            "carb_strategy": ("Çiğ Gramajlı & Kademeli", "Pirinç/yulaf/patatesi çiğ tart ve formuna göre kademeli yönet.", "Pişmiş ağırlığın su miktarına göre şaşabildiğini, en net takip için karbonhidrat kaynaklarının çiğ tartılıp antrenman yoğunluğuna göre ayarlanması gerektiğini vurgular."),
            "protein_target": ("Yüksek (2.0–2.4 g/kg)", "Çiğ tartılmış yağsız et/tavuk/yumurta ile net protein.", "Definasyonda kas dolgunluğunu ve dokusunu korumak için yüksek kaliteli protein alımının hiç aksatılmaması gerektiğini savunur."),
            "deficit_size": ("İstikrarlı & Ölçülü", "Hafta hafta form fotoğrafı ve tartıyla sabırlı kesim.", "Bir gün çok az yiyip ertesi gün bozmak yerine her gün tutarlı kalori ve makro disipliniyle ilerlemenin en keskin sonucu verdiğini belirtir."),
            "refeed": ("Temiz Yüksek Karb", "Düşük yağlı temiz karbonhidrat yüklemesiyle formu doldur.", "Düzleşen kasları ve düşen antrenman enerjisini toparlamak için yağlı kaçamaklar yerine pirinç/patates ağırlıklı kontrollü refeed önerir."),
            "cardio_type": ("Eğimli Yürüyüş / Merdiven (LISS)", "Düşük etkili, terleten ama bacağı tüketmeyen LISS.", "Sabit nabızlı eğimli yürüyüş veya merdiven makinesinin ağırlık performansını korurken yağ yakımını hızlandırdığını belirtir."),
            "training_in_cut": ("Şiddeti Bırakma", "Definasyonda da ağır ve odaklanmış antrenman kasını tutar.", "Kalori düştüğünde zihnen pes etmeden temel hareketlerdeki ağırlıkları olabildiğince koruyup kaliteli tekrarlara odaklanmayı vurgular."),
            "water_sodium": ("Yüksek Su & Ölçülü Tuz", "Gün boyu yüksek su, öğünlerde sabit tuz.", "Tuz ve su miktarını her gün benzer tutmanın vücudun ödem tepkisini stabilize ettiğini ve form takibini kolaylaştırdığını ifade eder."),
            "supplements": ("Temel + Toparlanma", "Whey, kreatin, elektrolit, omega-3 ve magnezyum.", "Sıkı definasyonda uyku ve kas toparlanmasını desteklemek için magnezyum, elektrolit, kreatin ve whey kullanımını pratik bulur."),
        },
    },
]


def seed_coaches(conn: sqlite3.Connection) -> int:
    """Idempotently seed all 12 Turkish athletes/coaches and their 9 topic stances."""
    existing_coaches = conn.execute("SELECT COUNT(*) FROM coaches").fetchone()[0]
    existing_stances = conn.execute("SELECT COUNT(*) FROM coach_stances").fetchone()[0]
    expected_stances = len(COACHES_DATA) * len(TOPIC_META)
    if existing_coaches >= len(COACHES_DATA) and existing_stances >= expected_stances:
        return existing_coaches

    for c in COACHES_DATA:
        search_norm = normalize_tr(
            f"{c['name']} {c['aliases']} {c['school']} {c['specialty']} {c['bio']} {c['known_for']}"
        )
        row = conn.execute("SELECT id FROM coaches WHERE slug = ?", (c["slug"],)).fetchone()
        if row is None:
            cur = conn.execute(
                """
                INSERT INTO coaches (
                    slug, name, aliases, school, specialty, bio,
                    training_style, nutrition_style, known_for, search_norm
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    c["slug"],
                    c["name"],
                    c["aliases"],
                    c["school"],
                    c["specialty"],
                    c["bio"],
                    c["training_style"],
                    c["nutrition_style"],
                    c["known_for"],
                    search_norm,
                ),
            )
            coach_id = cur.lastrowid
        else:
            coach_id = row["id"]

        stance_batch = [
            (coach_id, topic, stance, summary, detail)
            for topic, (stance, summary, detail) in c["stances"].items()
        ]
        if stance_batch:
            conn.executemany(
                """
                INSERT INTO coach_stances (coach_id, topic, stance, summary, detail)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(coach_id, topic) DO NOTHING
                """,
                stance_batch,
            )

    return conn.execute("SELECT COUNT(*) FROM coaches").fetchone()[0]
