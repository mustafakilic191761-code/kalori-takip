"""Seed 42 comprehensive Turkish sports nutrition & human physiology RAG articles (FTS5 indexed)."""

from __future__ import annotations

from typing import Any

from app.utils import normalize_tr

# (slug, title, category, tags, summary, content, source_ref)
KNOWLEDGE_DOCS: list[tuple[str, str, str, str, str, str, str]] = [
    (
        "enerji-dengesi-ve-lipoliz",
        "Enerji Dengesi, Lipoliz ve Gerçek Yağ Yakımı",
        "Fizyoloji",
        "kalori acigi enerji dengesi lipoliz yag yakimi 7700 kcal termodinamik",
        "Vücut yağının azalması için 24 saatlik ve haftalık net enerji dengesinin negatif olması şarttır; 1 kg yağ dokusu yaklaşık 7700 kcal enerji depolar.",
        "İnsan fizyolojisinde yağ kaybı iki basamaklı bir süreçtir: önce yağ hücrelerindeki trigliseritler serbest yağ asitlerine parçalanır (lipoliz), ardından bu yağ asitleri mitokondrilerde yakılır (yağ oksidasyonu). Gün içinde yalnızca lipolizin geçici olarak artması (örneğin açlık veya kafeinle) otomatik olarak net yağ kaybı anlamına gelmez; çünkü yakılmayan yağ asitleri yeniden yağ dokusunda depolanır (re-esterifikasyon). Kalıcı yağ kaybı ancak toplam enerji harcaması (TDEE) alınan enerjiden büyük olduğunda gerçekleşir. 1 kg insan yağ dokusu yaklaşık %87 lipid içerdiği için ortalama ~7700 kcal karşılığına denk gelir; bu nedenle günlük 550 kcal gerçek açık haftada ~0.5 kg yağ kaybı üretir.",
        "Hall KD et al. Energy balance and its components, Am J Clin Nutr; Wishnofsky 7700 kcal rule",
    ),
    (
        "glikojen-ve-su-tutumu",
        "Glikojen Depoları ve Su Tutumu (1g Karbonhidrat = 3-4g Su)",
        "Su Tutumu",
        "glikojen su tutumu karbonhidrat tarti artisi odem lahmacun pilav",
        "Kas ve karaciğerde depolanan her 1 gram glikojen yaklaşık 3 ila 4 gram suyu beraberinde bağlar; yüksek karbonhidratlı bir öğün sonrası tartıdaki ani artış yağ değil glikojen suyudur.",
        "İnsan vücudu kaslarda yaklaşık 300–500 g, karaciğerde ise ~80–120 g glikojen depolar. Biyokimyasal olarak her 1 gram glikojen molekülü ozmotik özellikleri nedeniyle 2.7 ila 4 gram su tutar. Definasyonda (karbonhidrat görece düşükken) glikojen depoları kısmen boştur. Dışarıda 2 lahmacun, pizza veya yüksek karbonhidratlı bir öğün yediğinizde kaslara ve karaciğere 100–200 g ek glikojen dolabilir; bu tek başına 400–800 gram su bağlar. Buna sindirim sistemindeki besin kütlesi ve sodyum suyu eklendiğinde ertesi sabah tartı +0.7 ila +1.5 kg fazla çıkabilir. Oysa 500–600 kcal'lik bir aşım teorik olarak en fazla ~65–78 g yağ karşılığıdır. Bu nedenle tek bir yemek sonrası tartıdaki sıçrama kesinlikle yağlanma değildir ve 2–3 gün içinde normal plana dönüldüğünde kendiliğinden iner.",
        "Olsson & Saltin (1970); Fernández-Elías et al., Eur J Appl Physiol (2015)",
    ),
    (
        "sodyum-potasyum-ve-odem",
        "Sodyum, Potasyum, Aldosteron ve Ödem Mekanizması",
        "Su Tutumu",
        "sodyum tuz potasyum aldosteron odem su tutumu tarti sicramasi",
        "Ani yüksek sodyum alımı hücre dışı su tutumunu 0.5–1.5 kg artırabilir; ancak tuzu sıfırlamak aldosteronu artırarak tersine ödem ve performans kaybı yaratır.",
        "Sodyum, hücre dışı sıvı hacmini (ekstraselüler sıvı) düzenleyen başlıca elektrolittir. Normalde günde ~2500 mg sodyum alan bir sporcu, dışarıda döner, lahmacun, kebap veya soya soslu bir öğünle tek seferde +1500–2500 mg ekstra sodyum aldığında böbrekler ozmolariteyi korumak için geçici olarak su tutar. Bu geçici ödem 24–72 saat içinde bol su içilmesi ve potasyumdan zengin besinlerle (patates, muz, ıspanak, domates, yoğurt) dengelenerek atılır. Öte yandan 'ödem atayım' diye tuzu tamamen sıfırlamak renin-anjiyotensin-aldosteron sistemini (RAAS) tetikler; böbrekler sodyumu ve suyu daha da sıkı tutmaya başlar, antrenmanda pompa düşer ve baş dönmesi/kramp gelişebilir. Çözüm tuzu yasaklamak değil, her gün istikrarlı bir bantta tutmaktır.",
        "Guyton & Hall Textbook of Medical Physiology; ISSN Position Stand on Electrolytes",
    ),
    (
        "kortizol-stres-ve-whoosh",
        "Kortizol, Stres, Uyku Azlığı ve 'Whoosh' Fenomeni",
        "Su Tutumu",
        "kortizol stres uykusuzluk su tutumu odem whoosh tarti durmasi",
        "Kronik kalori açığı, ağır antrenman ve yetersiz uyku kortizolü yükselterek yağ yakımını haftalarca su tutumuyla maskeleyebilir.",
        "Kortizol, glukokortikoid etkisinin yanında yüksek seviyelerde mineralokortikoid (aldosteron benzeri) reseptörlere de bağlanarak böbreklerden su ve sodyum geri emilimini artırabilir. Uzun süre yüksek kalori açığında kalan, yoğun ağırlık çalışan ve 6 saatten az uyuyan bir sporcuda yağ dokusu gerçekte azalmaya devam etse bile tartı 7–14 gün sabit kalabilir. İyi bir uyku, stresin azalması veya kontrollü yüksek karbonhidratlı bir refeed gecesinin ardından kortizol düştüğünde idrar çıkışı artar ve tartıda bir gecede 0.8–1.5 kg düşüş görülebilir (literatürde Minnesota Açlık Deneyi'nden beri gözlemlenen su boşalması / 'whoosh' etkisi).",
        "Keys et al. Minnesota Starvation Experiment; Tomiyama et al., Psychosom Med (2010)",
    ),
    (
        "sabah-ac-karnina-kardiyo",
        "Sabah Aç Karnına Kardiyo (Fasted Cardio) vs Tok Kardiyo",
        "Kardiyo",
        "ac karnina kardiyo fasted cardio sabah yuruyusu yag yakimi kas kaybi",
        "Toplam kalori ve protein eşitlendiğinde aç karnına kardiyo tok kardiyodan daha fazla vücut yağı yakmaz; ancak düşük tempoda (LISS) pratik bir rutin aracı olarak tamamen güvenlidir.",
        "Sabah 8–12 saatlik gece açlığı sonrası insülin düşüktür ve egzersiz anında serbest yağ asidi mobilizasyonu tok duruma kıyasla daha yüksektir. Ancak Schoenfeld ve arkadaşlarının (2014) randomize kontrollü çalışması ve Hackett & Hagstrom (2017) meta-analizi, 24 saatlik toplam enerji ve protein dengesi eşitlendiğinde aç ve tok kardiyo grupları arasında yağ kaybı açısından anlamlı hiçbir fark olmadığını kanıtlamıştır. Çünkü açken egzersizde daha fazla yağ yakan vücut, günün geri kalanında daha fazla karbonhidrat yakarak dengeyi eşitler. Pratik öneri: Sabah aç karnına 30–45 dk düşük-orta tempolu yürüyüş (LISS) midenizi rahatsız etmiyorsa, gününüzü disipline ediyorsa ve sonrasında aşırı iştah patlaması yaratmıyorsa harika bir tercihtir. Ancak aç karnına yüksek şiddetli HIIT veya ağır ağırlık yapmak kortizolü ve protein yıkım riskini artırabilir; ağır antrenman öncesi karbonhidrat + protein almak performansı korur.",
        "Schoenfeld BJ et al., JISSN (2014); Hackett D & Hagstrom AD, J Funct Morphol Kinesiol (2017)",
    ),
    (
        "yesil-cay-vs-siyah-cay",
        "Yeşil Çay (EGCG) vs Siyah Çay: Yağ Yakımı, Kafein ve Sağlık",
        "Beslenme",
        "yesil cay siyah cay egcg katesin kafein termogenez yag yakimi demir",
        "Yeşil çay yüksek EGCG kateşini sayesinde günde ~50–80 kcal civarında çok mütevazı bir termojenik destek sunabilir; siyah çay ise biraz daha yüksek kafein ve teaflavin içerir. İkisi de şekersizse 0–2 kcal'dir.",
        "Hem yeşil çay hem siyah çay aynı bitkinin (Camellia sinensis) yapraklarından elde edilir; fark oksidasyon (fermantasyon) derecesindedir. Yeşil çay okside edilmediği için EGCG (epigallokateşin gallat) açısından çok zengindir. Meta-analizler (Hursel vd., 2009), düzenli EGCG + kafein alımının günlük enerji harcamasını ve yağ oksidasyonunu yaklaşık %3–4 (ortalama 50–80 kcal/gün) artırabildiğini, ancak bu etkinin yüksek kafein alışkanlığı olanlarda daha küçük kaldığını gösterir. Siyah çayda kateşinler teaflavin ve tearubijinlere dönüşür; antioksidan kapasitesi yine çok yüksektir ve fincan başına biraz daha fazla kafein (40–60 mg vs yeşil çayda 25–40 mg) sağlar. Önemli pratik kural: Her iki çaydaki tanenler bitkisel (non-heme) demir emilimini azaltabilir; bu yüzden demir eksikliğiniz varsa ana et/bakliyat öğünlerinden 45–60 dk sonra içmek idealdir. Yağ yakımında ikisinden biri 'mucize' değildir — şekersiz içildiklerinde ikisi de iştah yönetimine ve hidrasyona destek veren harika, sıfır kalorili içeceklerdir.",
        "Hursel R et al., Int J Obes (2009); Jurgens TM et al., Cochrane Review (2012)",
    ),
    (
        "kalori-bankaciligi-calorie-banking",
        "Kalori Bankacılığı (Calorie Banking): Kalan 180 kcal'i Yarına Patates Olarak Eklemek Doğru mu?",
        "Beslenme",
        "kalori bankaciligi calorie banking kalan kalori yarin patates 180 kcal haftalik ortalama",
        "Evet! Yağ yakımı gece yarısı sıfırlanan bir kronometre değil, haftalık ortalama enerji dengesine göre çalışır; günlük protein hedefin tamamsa 150–300 kcal'i yarına kompleks karbonhidrat olarak aktarmak tamamen bilimseldir.",
        "İnsan metabolizması saat 00:00'da defteri kapatıp sıfırlamaz; vücut yağ deposundaki değişim günler ve haftalar boyunca oluşan toplam enerji dengesinin integralidir. Bugün protein hedefini (örneğin 175 g) büyük ölçüde tutturduysan ve gece yatmadan önce 150–250 kcal açığın kaldıysa kendini zorla yemek zorunda değilsin. Bu 180 kcal'i yarına aktarıp özellikle ağır bir antrenman öncesinde ~200–220 g haşlanmış patates veya ~50 g çiğ pirinç olarak tüketmek (Calorie Banking / Karbonhidrat Döngüsü) hem antrenman glikojenini yükseltir hem de haftalık kalori açığını milimetrik olarak korur. Dikkat edilmesi gereken 3 bilimsel sınır vardır: (1) Bugünkü protein hedefin belirgin şekilde eksikse (ör. 30–40 g açık varsa) o 180 kcal'i bugün yağsız proteinle (whey/lor/yoğurt) kapatmak kas protein sentezini korumak için daha iyidir. (2) Tek günden 400–500 kcal'den fazla aktarmak aşırı açlık, uyku bozulması ve ertesi gün kontrolsüz yeme (binge) riskini artırır. (3) Ertesi gün aktardığın kaloriyi mutlaka planlı ve tartılı ekle ki tahmin hatası oluşmasın.",
        "Davoodi SH et al. Calorie Shifting Diet; Helms ER, The Muscle & Strength Nutrition Pyramid",
    ),
    (
        "cuttingde-guc-kaybi-nedenleri",
        "Definasyonda (Cutting) Ağırlık / Güç Düşüşünün 6 Fizyolojik Nedeni",
        "Antrenman",
        "guc kaybi agirlik dususu cutting definasyon bench press squat glikojen cns uyku kaldirac",
        "Definasyonda 2–5 kg ağırlık düşüşü hemen kas kaybı demek değildir; çoğu zaman düşük kas glikojeni, uyku/CNS yorgunluğu, yetersiz sodyum-hidrasyon veya vücut ağırlığı azalmasına bağlı kaldıraç değişimidir.",
        "Kalori açığındayken geçen haftaya göre Bench Press veya Squat ağırlığında küçük bir düşüş görmek sporcuları sıkça 'kas mı kaybediyorum?' paniığına sokar. Oysa gerçek kas dokusu kaybı yeterli protein (2 g/kg) ve düzenli ağırlık antrenmanı varken çok yavaştır. Kısa vadeli güç düşüşünün başlıca 6 fizyolojik sebebi şunlardır: (1) Kas Glikojen Azalması: Antrenman öncesi karbonhidrat düşükse set içi ATP yenilenmesi ve kas içi sıvı basıncı (turgor) azalır. (2) Uyku ve Merkezi Sinir Sistemi (CNS) Yorgunluğu: 6.5 saatin altında uyku motor ünite ateşleme hızını düşürür. (3) Kümülatif Kalori Açığı: Son 3–5 gündür agresif açıkta olmak sempatik aktiviteyi azaltır. (4) Kaldıraç ve Kütle Kaybı: Özellikle Bench Press ve Squat'ta vücut ağırlığı 4–6 kg düştüğünde gövde kalınlığı azalır, bar yolu uzar ve mekanik stabilite değişir (buna karşın Barfiks/Dips genellikle artar!). (5) Hidrasyon ve Sodyum Eksikliği: %2'lik hafif dehidrasyon bile kuvvet çıktısını %5–10 düşürebilir. (6) Aşırı Antrenman Hacmi: Toparlanma kapasitesi daraldığında gereksiz ekstra setler bir sonraki haftanın performansını ezer.",
        "Helms ER et al., JISSN (2014); Judelson DA et al., Sports Med (2007) Hydration & Strength",
    ),
    (
        "pre-workout-beslenme-yakiti",
        "Antrenman Öncesi Beslenme (Pre-Workout Yakıt) Fizyolojisi",
        "Antrenman",
        "antrenman oncesi pre workout karbonhidrat pirinc muz tuz sodyum sindirim",
        "Ağırlık antrenmanından 1.5–3 saat önce 40–80 g sindirimi kolay karbonhidrat, 25–40 g yağsız protein ve yeterli su + sodyum almak güç ve pompa performansını maksimize eder.",
        "Ağırlık antrenmanı ağırlıklı olarak fosfajen (ATP-CP) ve anaerobik glikoliz sistemlerini kullanır. Antrenmandan önce yetersiz karbonhidrat veya saatlerce süren açlık, karaciğer glikojenini düşürerek özellikle 6–15 tekrarlı hipertrofi setlerinde erken tükenmeye ve baş dönmesine yol açar. İdeal zamanlama: Antrenmandan 2–3 saat önce tam bir öğün (örneğin pirinç/patates + tavuk/hindi, düşük yağlı — çünkü yüksek yağ mide boşalmasını yavaşlatır). Zaman kısaysa (30–60 dk önce) pirinç patlağı, muz veya pirinç unu + whey gibi hızlı sindirilen seçenekler harikadır. Ayrıca antrenman öncesi 500–750 ml su ve 1–1.5 g tuz (~400–600 mg sodyum) plazma hacmini destekleyerek kas pompasını ve kuvveti belirgin artırır.",
        "Kerksick CM et al., ISSN Position Stand: Nutrient Timing (2017)",
    ),
    (
        "anabolik-pencere-gercegi",
        "Antrenman Sonrası Beslenme ve Anabolik Pencere Gerçeği",
        "Beslenme",
        "antrenman sonrasi post workout anabolik pencere protein zamani whey",
        "Antrenmandan hemen sonra 30 dakika içinde shake içmezseniz kaslarınız erimez; ancak toplam günlük proteinin yanında antrenman çevresinde 4–5 saatlik pencerede kaliteli protein almak optimaldir.",
        "Schoenfeld ve Aragon'un (2013) ünlü meta-analizi, toplam günlük protein alımı kontrol edildiğinde antrenmandan hemen sonraki 30–60 dakikalık dar 'anabolik pencere'nin sanıldığı kadar kritik olmadığını göstermiştir. Eğer antrenmandan 2–3 saat önce 30–40 g proteinli bir öğün yediyseniz, o öğünden gelen amino asitler antrenman bittiğinde hâlâ kan dolaşımındadır. Buna karşın antrenmanı tamamen aç karnına yaptıysanız kas protein yıkımı daha yüksek olacağından antrenman sonrası 1 saat içinde 30–40 g kaliteli protein + karbonhidrat tüketmek toparlanmayı hızlandırır.",
        "Aragon AA & Schoenfeld BJ, JISSN (2013)",
    ),
    (
        "protein-sentezi-ve-losin-esigi",
        "Kas Protein Sentezi (MPS), Lösin Eşiği ve Definasyonda 2.0–2.2 g/kg Protein",
        "Beslenme",
        "protein sentezi mps losin esigi kas koruma definasyon protein ihtiyaci",
        "Her ana öğünde yaklaşık 2.5–3 g lösin içeren 30–45 g kaliteli protein almak mTOR yolağını maksimum düzeyde aktive eder; definasyonda günlük 2.0–2.2 g/kg protein kas kaybını engeller.",
        "Kas kütlesi, Kas Protein Sentezi (MPS) ile Kas Protein Yıkımı (MPB) arasındaki dinamik dengedir. Kalori açığında MPB yükselme eğilimindedir ve MPS sinyali körelir. Bu nedenle definasyonda protein ihtiyacı bakım dönemine göre daha yüksektir (1.8–2.4 g/kg). Protein kalitesinde kilit amino asit lösindir: mTORC1 sinyal yolağını tetiklemek için öğün başına ~2.5–3.0 g lösin gerekir; bu da yaklaşık 30 g whey, 130–150 g tavuk/et/balık veya 4–5 yumurta karşılığıdır. Günlük proteini 3–4 dengeli öğüne bölmek, tüm proteini tek öğüne yığmaya göre gün boyu anabolik yanıtı ve tokluğu daha iyi destekler.",
        "Morton RW et al., Br J Sports Med (2018); Schoenfeld & Aragon, JISSN (2018)",
    ),
    (
        "ogun-sayisi-ve-aralikli-oruc",
        "Öğün Sayısı (2, 3, 5 Öğün) ve Aralıklı Oruç (IF) Karşılaştırması",
        "Beslenme",
        "ogun sayisi aralikli oruc intermittent fasting 16 8 metabolizma hizi",
        "Sık yemek metabolizmayı hızlandırmaz; kalori ve protein eşitlendiğinde 2, 3 veya 5 öğün aynı yağ kaybını üretir. Ancak kas koruma ve performans için 3–4 öğün genellikle en dengelisidir.",
        "'Günde 6 öğün ye, metabolizman hızlansın' düşüncesi bilimsel olarak çürütülmüştür; besinlerin termik etkisi (TEF) toplam alınan kalori ve makroya bağlıdır, öğün sayısına değil. Aralıklı oruç (ör. 16:8) kahvaltıyı atlayarak kalori açığı oluşturmayı kolaylaştıran pratik bir zaman kısıtlama aracıdır, fakat sihirli bir yağ yakım avantajı yoktur. Ağırlık çalışan ve kas korumayı önemseyen sporcular için günlük proteini 3–4 öğüne (ör. 3 ana + 1 ara/antrenman çevresi) bölmek hem açlık krizlerini azaltır hem de antrenman öncesi enerjiyi korur.",
        "Schoenfeld BJ et al., Nutr Rev (2015); Lowe DA et al., JAMA Intern Med (2020)",
    ),
    (
        "saglikli-yaglar-ve-hormonlar",
        "Diyet Yağları ve Hormonal Sağlık (Testosteron & Östrojen Tabanı)",
        "Fizyoloji",
        "yag alimi hormon testosteron zeytinyagi yumurta sarisi omega 3",
        "Kalori kısmak için yağı sıfırlamak testosteron, libido, ruh hali ve yağda eriyen vitamin emilimini bozar; vücut ağırlığı başına minimum 0.6–0.8 g/kg sağlıklı yağ korunmalıdır.",
        "Steroid hormonlar (testosteron, östrojen, D vitamini öncülleri) kolesterol ve yağ asitlerinden sentezlenir. Ayrıca A, D, E ve K vitaminlerinin emilimi için diyet yağı zorunludur. Uzun süre günlük kalorinin %15'inin veya 0.5 g/kg'ın altında yağ tüketmek (ör. 80 kg bir erkekte <40 g/gün) serbest testosteron düzeylerinde düşüşe, cilt kuruluğuna ve sürekli açlığa yol açabilir. Definasyonda 0.7–0.8 g/kg bandında (~55–65 g) zeytinyağı, yumurta sarısı, çiğ kuruyemiş, avokado ve yağlı balıklardan (somon, hamsi, uskumru) yağ almak hormonal dengeyi güvenceye alır.",
        "Whittaker J & Wu K, J Steroid Biochem Mol Biol (2021) Low-fat diets and testosterone",
    ),
    (
        "lif-tokluk-ve-bagirsak",
        "Lif (Fiber) Alımı, Tokluk Mekanizmaları ve Sindirim Sağlığı",
        "Beslenme",
        "lif fiber tokluk bagirsak kabizlik sebze yulaf bakliyat",
        "Her 1000 kcal başına ~14 g lif (günlük 28–38 g) mide boşalmasını yavaşlatır, kan şekerini dengeler ve definasyondaki açlığı belirgin azaltır.",
        "Çözünür lifler (yulaf, elma, bakliyat, chia) midede jel oluşturarak sindirimi yavaşlatır ve GLP-1, PYY gibi tokluk hormonlarının salınımını artırır. Çözünmez lifler (sebzeler, tam tahıllar, bulgur) hacim vererek bağırsak geçişini düzenler. Definasyonda toplam yemek miktarı azaldığı için kabızlık sık görülür; her ana öğüne salatalık, domates, brokoli, yeşillik gibi düşük kalorili sebzeler eklemek ve yeterli su içmek hem sindirimi hem de tokluk hissini dramatik biçimde iyileştirir. Aşırı lif (60+ g/gün) ise şişkinlik ve gaz yapabileceği için kademeli artırılmalıdır.",
        "Reynolds A et al., The Lancet (2019); Academy of Nutrition and Dietetics Fiber Guidelines",
    ),
    (
        "refeed-ve-diet-break",
        "Refeed Günleri ve Diet Break (Bakım Arası) Protokolü",
        "Fizyoloji",
        "refeed diet break leptin tiroid bakim kalorisi metabolizma molasi",
        "Uzun definasyonlarda 2–3 günlük yüksek karbonhidratlı refeed veya 1–2 haftalık bakım kalorisinde diet break, psikolojik yıpranmayı azaltır ve antrenman performansını tazeler.",
        "Uzun süreli kalori açığında yağ hücrelerinden salgılanan leptin hormonu düşer, açlık hormonu ghrelin artar, tiroid (T3) hafifçe yavaşlar ve antrenman kalitesi geriler. 1 günlük yüksek karbonhidratlı refeed leptin üzerinde yalnızca ~24 saatlik geçici bir kıpırdanma yaratsa da kas glikojenini doldurarak ertesi günkü antrenmanı uçurur ve diyete psikolojik uyum sağlar. Campbell vd. (2020) çalışması 2 günlük ardışık karbonhidrat refeed'inin (5 gün açık / 2 gün bakım) yağsız kütle ve dinlenme metabolizmasını korumada faydalı olabileceğini göstermiştir. Önemli nokta: Refeed 'sınırsız yağlı abur cubur günü' değildir; proteini sabit tutup yağı düşük (~40–50 g), karbonhidratı yüksek tutarak bakım kalorisine (TDEE) çıkmaktır.",
        "Byrne NM et al. MATADOR Study, Int J Obes (2018); Campbell BI et al., JFMK (2020)",
    ),
    (
        "neat-ve-adim-sayisi",
        "NEAT (Egzersiz Dışı Hareket) ve Günlük Adım Sayısının Gücü",
        "Fizyoloji",
        "neat adim sayisi 10000 adim yuruyus enerji harcamasi metabolik adaptasyon",
        "Kalori açığına girdiğinizde vücudunuz farkında olmadan günlük hareketinizi (NEAT) kısarak 200–500 kcal tasarruf edebilir; sabit adım hedefi bu gizli yavaşlamayı engeller.",
        "Toplam Günlük Enerji Harcamasının (TDEE) en değişken bileşeni NEAT'tir (Non-Exercise Activity Thermogenesis — yürümek, ayakta durmak, kıpırdanmak, günlük işler). Sporcular diyetin 4.–6. haftasında 'metabolizmam durdu' dediklerinde çoğu zaman bazal metabolizma çok az düşmüştür; asıl düşüş bilinçaltında daha çok oturmak, daha yavaş yürümek ve gün içi adımların 10.000'den 5.500'e gerilemesidir. 80 kg bir birey için her +2000 adım yaklaşık 80–100 kcal ek harcama demektir. Günlük sabit bir adım hedefi (ör. 10.000 adım) belirlemek, yemekten daha fazla kısmadan yağ yakımını sürdürmenin en konforlu yoludur.",
        "Levine JA, Best Pract Res Clin Endocrinol Metab (2002); Trexler ET et al., JISSN (2014)",
    ),
    (
        "metabolik-adaptasyon-ve-aclik-modu-efsanesi",
        "Metabolik Adaptasyon Nedir? 'Açlık Modu' Efsanesi vs Gerçeği",
        "Fizyoloji",
        "metabolik adaptasyon aclik modu yavaslayan metabolizma tdee dususu",
        "Vücut asla 'az yiyince yağ depolayan bir açlık moduna' girmez; ancak kilo verdikçe daha küçük bir vücut daha az kalori yakar ve NEAT + hafif termojenik adaptasyonla TDEE %5–15 azalabilir.",
        "İnternette sıkça tekrarlanan 'çok az yersen vücut açlık moduna geçip kilo almaya başlar' ifadesi fizik yasalarına aykırıdır. Gerçekte olan şudur: (1) 82 kg'dan 75 kg'a indiğinizde daha hafif bir kütleyi taşımak doğal olarak daha az kalori gerektirir. (2) Daha az yemek yediğiniz için besinlerin termik etkisi (TEF) düşer. (3) Bilinçaltı hareket (NEAT) azalır. (4) Leptin/tiroid adaptasyonuyla bazal metabolizma beklenenden ~50–150 kcal kadar daha düşük seyredebilir (adaptive thermogenesis). Bu dört etkinin toplamı TDEE'yi 250–450 kcal düşürebilir ve eski kalori hedefiniz yeni bakım kaloriniz haline gelir. Çözüm basittir: adım sayısını artırmak, küçük bir kalori revizyonu yapmak veya 1–2 haftalık bakım molası vermektir.",
        "Trexler ET, Smith-Ryan AE & Norton LE, JISSN (2014) Metabolic adaptation to weight loss",
    ),
    (
        "plato-teshisi-ve-cikis-protokolu",
        "Kilo Verme Platosu: Gerçek Plato Nasıl Anlaşılır ve Nasıl Kırılır?",
        "Fizyoloji",
        "plato kilo veremiyorum tarti durdu 14 gun cozum revizyon",
        "3–5 gün tartının oynamaması plato değildir; gerçek plato 10–14 gün boyunca 7 günlük hareketli ortalamanın düşmemesidir ve sistematik 4 adımlı kontrolle kırılır.",
        "Tartı 4 gün aynı kiloyu gösterdiğinde hemen kaloriyi 300 kcal düşürmek en sık yapılan definasyon hatasıdır. Önce 10–14 günlük hareketli ortalamaya bakılır. Gerçek bir plato tespit edildiğinde şu sırayla aksiyon alınmalıdır: (1) Gizli Kalori Denetimi: 3 gün boyunca zeytinyağı, fıstık ezmesi, soslar, sütlü kahveler ve atıştırmalıklar eksiksiz tartılır (çoğu 'plato' burada çözülür). (2) Adım ve NEAT Kontrolü: Günlük adım ortalaması düştüyse +1500–2000 adım eklenir. (3) Uyku & Ödem Kontrolü: Stres, tuz ve uyku eksikliği su tutumuyla yağ kaybını örtüyor olabilir; bel çevresi mezura ölçümü kontrol edilir. (4) Kalori veya Refeed Revizyonu: İlk 3 madde kusursuzsa günlük 100–150 kcal (çoğunlukla karb/yağdan) azaltılır veya 8+ haftadır kesimdeyseniz 3–7 günlük bakım kalorisi molası verilir.",
        "Hall KD & Kahan S, Med Clin North Am (2018)",
    ),
    (
        "uyku-ve-yag-yakimi",
        "Uyku Eksikliğinin Yağ Yakımı, Kas Kaybı ve İştaha Etkisi",
        "Fizyoloji",
        "uyku yag yakimi kas kaybi ghrelin leptin kortizol istah",
        "Aynı kalori açığında 5.5 saat uyuyanlar, 8.5 saat uyuyanlara kıyasla kaybettikleri kilonun çok daha büyük kısmını yağ yerine kastan kaybeder ve ertesi gün tatlı krizleri katlanır.",
        "Nedeltcheva ve arkadaşlarının (2010, Annals of Internal Medicine) çarpıcı çalışmasında iki gruba birebir aynı kalori açığı uygulandı; bir grup 8.5 saat, diğer grup 5.5 saat uyudu. İki grup da benzer toplam kilo verdi, ancak 5.5 saat uyuyan grupta yağ kaybı %55 daha azdı ve yağsız doku (kas) kaybı %60 daha fazlaydı! Ayrıca tek bir kötü uyku gecesi bile insülin duyarlılığını azaltır, iştah hormonu ghrelini artırır, tokluk hormonu leptini düşürür ve beynin ödül merkezini yüksek kalorili tatlı/fast-food besinlere karşı aşırı duyarlı hale getirir. Definasyonda 7–8.5 saat kaliteli uyku, en güçlü 'yağ yakıcı' ve 'kas koruyucu' silahtır.",
        "Nedeltcheva AV et al., Ann Intern Med (2010); Spiegel K et al., Ann Intern Med (2004)",
    ),
    (
        "kreatin-ve-su-tutumu",
        "Kreatin Monohidrat, Hücre İçi Su Tutumu ve Saç Dökülmesi (DHT) Gerçeği",
        "Supplement",
        "kreatin su tutumu odem definasyon 5 gram kas ici su tarti sac dokulmesi dht 2025",
        "Kreatin deri altında ödem yapmaz; kas hücresinin İÇİNE su çekerek kasları dolgun gösterir, güç kaybını önler ve 2025 tarihli 12 haftalık RCT dahil klinik kanıtlar kreatinin DHT artışı veya saç dökülmesine yol açmadığını gösterir.",
        "Definasyon yapan birçok sporcu 'su tutar, beni sulu gösterir' veya 'saç döker' endişesiyle kreatini keser — oysa bu bilimsel olarak yanlıştır. Kreatin monohidrat (günlük 3–5 g, yükleme fazı gerekmez) kas içi fosfokreatin depolarını artırarak ağır setlerde ekstra 1–2 tekrar gücü sağlar. İlk 1–2 haftada tartıda görülen +0.5 ila +1.5 kg artış tamamen intraselüler (kas hücresi içi) sudur; deri altı ödemi artırmaz, aksine kasların daha sert ve dolgun görünmesine yardımcı olur. Saç dökülmesi konusunda ise 2009'daki küçük bir ragbi çalışmasından türeyen korku, 2025 yılında yayımlanan 12 haftalık randomize kontrollü klinik çalışma (Lak vd., JISSN 2025) ile doğrudan test edilmiştir: günde 5 g kreatin alan sağlıklı direnç sporcularında plaseboya kıyasla DHT düzeylerinde, testosteron/DHT oranında veya foliküler saç yoğunluğu/dökülmesinde hiçbir anlamlı artış saptanmamıştır.",
        "Kreider RB et al., ISSN Position Stand: Creatine (2017); Antonio J et al., JISSN (2021); Lak M et al., JISSN (2025) 12-week Creatine & Hair Loss RCT",
    ),
    (
        "kafein-performans-ve-uyku",
        "Kafein: Yağ Mobilizasyonu, Performans ve Uyku Yarılanma Ömrü",
        "Supplement",
        "kafein kahve pre workout uyku yarilanma omru performans yag yakimi",
        "Antrenmandan 30–60 dk önce 3–6 mg/kg kafein kuvveti, dayanıklılığı ve odaklanmayı artırır; ancak uyku kalitesini korumak için yatmadan en az 6–8 saat önce kesilmelidir.",
        "Kafein, beyindeki adenozin reseptörlerini bloke ederek algılanan eforu (RPE) düşürür ve adrenalin artışıyla yağ mobilizasyonunu hafifçe destekler. Definasyonda enerji düşüklüğüne karşı etkili bir yardımcıdır (ör. 1–2 kupa filtre kahve veya 200 mg kafein). Ancak kafeinin ortalama yarılanma ömrü 5–6 saattir: saat 18:00'de 200 mg kafein aldığınızda gece 00:00'da kanınızda hâlâ ~100 mg aktif kafein dolaşır ve uykuya dalsanız bile derin uyku (slow-wave sleep) kaliteniz bozulur. Kötü uyku ertesi gün iştahı ve kortizolü bozduğu için akşam geç saatte kafeinden kaçınmak kritik önem taşır.",
        "Guest NS et al., ISSN Position Stand: Caffeine (2021); Drake C et al., J Clin Sleep Med (2013)",
    ),
    (
        "yuksek-hacimli-tok-tutan-besinler",
        "Yüksek Hacimli Besinler ve Gece Tatlı/Açlık Krizi Yönetimi",
        "Beslenme",
        "aclik krizi tatli krizi yuksek hacim tokluk patates yogurt meyve patlamis misir",
        "Midedeki gerilim reseptörleri kaloriye değil besin hacmine ve ağırlığına tepki verir; su, protein ve lif oranı yüksek besinler az kaloride maksimum tokluk sağlar.",
        "Holt ve arkadaşlarının Tokluk İndeksi (Satiety Index) çalışmasında haşlanmış patates, beyaz ekmeğe kıyasla 3.2 kat daha doyurucu çıkarak tüm besinler arasında birinci olmuştur. Definasyonda akşam açlık veya tatlı krizi geldiğinde düşük hacimli 200 kcal çikolata (35 g) yerine yüksek hacimli alternatifler seçmek oyunu değiştirir: 200 g yarım yağlı yoğurt/quark + 150 g çilek + tarçın (~165 kcal, 16–20 g protein), 30 g yağsız patlamış mısır (~115 kcal, devasa kase), 1 elma + 1 fincan tarçınlı yeşil çay (~85 kcal), 150 g lor + salatalık/domates (~180 kcal, 25 g protein) veya sıfır kalorili maden suyu + limon / zero kola.",
        "Holt SH et al., Eur J Clin Nutr (1995) A Satiety Index of Common Foods",
    ),
    (
        "plansiz-kacamak-ve-cheat-meal-fizyolojisi",
        "Plansız Yüksek Kalorili Öğün (Lahmacun/Kebap/Tatlı) Sonrası Fizyoloji",
        "Fizyoloji",
        "kacamak cheat meal lahmacun baklava doner dengeleme psikoloji su tutumu",
        "Tek bir plansız öğün haftalık emeğinizi çöpe atmaz; önemli olan suçlulukla tüm haftayı bozmamak ve kalan planlı öğünleri veya ertesi günü akıllıca dengelemektir.",
        "Diyetteyken dışarıda arkadaşlarla 2 lahmacun (~600 kcal) veya 2 dilim baklava (~340 kcal) yediğinizde en büyük düşman o öğünün kalorisi değil, 'zaten bozdum, bari akşama kadar her şeyi yiyeyim' düşüncesidir (ya hep ya hiç tuzağı). Matematik nettir: 600 kcal fazla aldıysanız bunun tamamı TDEE üzerinde bile olsa teorik üst sınırı ~78 g yağdır; üstelik o günün kalan planlı karbonhidrat/yağ porsiyonlarından (ör. akşam pilavından 120–150 g çiğ pirinç) kısarak gün sonunu sıfır aşım ile kapatabilirsiniz! Dengeleyemediğiniz bir günde bile ertesi gün açlık cezası vermek yerine normal plana dönüp +20–30 dk yürüyüş eklemek en sağlıklı çözümdür.",
        "Wing RR & Phelan S, Long-term weight loss maintenance, Am J Clin Nutr",
    ),
    (
        "cig-vs-pismis-tartim-hassasiyeti",
        "Çiğ vs Pişmiş Gramaj Hassasiyeti ve Dönüşüm Katsayıları",
        "Beslenme",
        "cig pismis gramaj pirinc tavuk makarna tartim hata orani",
        "Tahıllar pişerken 2.4–3 kat su çeker, et ve tavuklar ise %20–28 su kaybeder; en tutarlı kalori takibi çiğ tartımla yapılır, pişmiş tartımda doğru katsayı şarttır.",
        "100 g çiğ baldo veya basmati pirinç ~355 kcal içerir. Az suyla pişerse 230 g, bol suyla pişerse 310 g ağırlığa ulaşabilir — ama toplam kalorisi hâlâ 355 kcal'dir! Benzer şekilde 100 g çiğ tavuk göğsü (~114 kcal, 23 g protein) ızgarada çok kurutulursa 70 g'a, sulu pişerse 80 g'a düşer (ortalama katsayı 0.75). Bu yüzden sporcu mutfağında altın standart ham maddeyi ÇİĞ tartmaktır. Dışarıda veya ev yemeğinde yalnızca pişmiş ağırlığı biliyorsanız doğru dönüşüm oranları kullanılmalıdır: Pirinç ~2.8x, Bulgur ~2.6x, Makarna ~2.4x, Kuru Bakliyat ~2.5x, Tavuk/Hindi/Yağsız Dana ~0.75x, Balık ~0.78–0.80x.",
        "USDA FoodData Central Cooking Yield Factors",
    ),
    (
        "definasyonda-progresif-yuklenme",
        "Definasyonda Progresif Yüklenme, Hacim ve Şiddet Yönetimi",
        "Antrenman",
        "progresif yuklenme definasyon antrenman hacim siddet agirlik koruma",
        "Definasyonda kas korumanın bir numaralı kuralı temel hareketlerde ağırlığı (şiddeti) korumaktır; yorgunluk artarsa ağırlığı değil haftalık toplam set sayısını (hacmi) %15–25 azaltın.",
        "Kas dokusu vücut için metabolik olarak pahalıdır; kalori açığında vücuda 'bu kasa hâlâ ihtiyacım var' mesajını veren temel uyarı ağır mekanik gerilimdir. Klasik bir hata olan 'definasyonda hafif ağırlık + 20 tekrar yapıp kası yakayım' yaklaşımı, yüksek eşikli motor üniteleri uyarmadığı için kas kaybını hızlandırır. Doğru strateji: 5–12 tekrar aralığında kullandığınız ağırlıkları haftadan haftaya korumaya (mümkünse küçük artışlarla ilerlemeye) odaklanın. Toparlanma zorlaştığında ağırlığı düşürmek yerine haftalık çalışma seti sayısını (ör. kas grubu başına 16 setten 10–12 sete) çekmek çok daha iyi kas korur.",
        "Schoenfeld BJ, Science and Development of Muscle Hypertrophy; Israetel M Volume Landmarks",
    ),
    (
        "rpe-ve-rir-yorgunluk-yonetimi",
        "RPE ve RIR (Cepte Kalan Tekrar) ile Yorgunluk Yönetimi",
        "Antrenman",
        "rpe rir tukenis yorgunluk cns antrenman takibi",
        "Her seti mutlak tükenişe (RPE 10) götürmek yerine çalışma setlerinin çoğunu RPE 7.5–9 (RIR 1–2.5) bandında tutmak definasyonda sakatlık ve CNS yorgunluğunu önler.",
        "RPE (Algılanan Zorluk Derecesi, 1–10) ve RIR (Reps in Reserve — cepte kalan tekrar sayısı) antrenman şiddetini oto-regüle etmenin en akıllı yoludur. RPE 8 demek 'bu setten 2 temiz tekrar daha çıkarabilirdim' anlamına gelir. Bilimsel araştırmalar (Refalo vd., 2023) tükenişe 1–2 tekrar kala durmanın (RPE 8–9), mutlak tükenişe (RPE 10) neredeyse eşit hipertrofi sağlarken merkezi sinir sistemi yorgunluğunu ve toparlanma süresini ciddi ölçüde azalttığını gösterir. Özellikle kalori açığında uyku veya enerji düşükse RPE takibi sayesinde aşırı zorlamadan kaliteli uyarı verebilirsiniz.",
        "Helms ER et al., Strength Cond J (2016); Refalo MC et al., Sports Med (2023)",
    ),
    (
        "liss-vs-hiit-kardiyo",
        "LISS (Eğimli Yürüyüş / Zone 2) vs HIIT Kardiyo Karşılaştırması",
        "Kardiyo",
        "liss hiit egimli yuruyus zone 2 kardiyo interferans toparlanma",
        "Ağırlık çalışan sporcular için LISS (eğimli yürüyüş, bisiklet) eklem ve bacak toparlanmasını bozmadan sürdürülebilir kalori yakar; HIIT ise yüksek yorgunluk maliyeti nedeniyle sınırlı kullanılmalıdır.",
        "HIIT (Yüksek Yoğunluklu İnterval) dakikada daha çok kalori yakar ve kardiyorespiratuvar kapasiteyi (VO2max) hızla geliştirir. Ancak 'EPOC (antrenman sonrası yakım) gün boyu yüzlerce kalori yakar' iddiası abartılıdır — gerçek EPOC farkı genellikle yalnızca 30–60 kcal civarındadır. Üstelik sık yapılan HIIT (özellikle sprint), bacak kaslarında mikro hasar ve CNS yorgunluğu yaratarak Squat/RDL performansını düşürebilir (interferans etkisi). LISS (ör. %8–12 eğimde 4.5–5.5 km/s yürüyüş veya Zone 2 bisiklet) 40 dakikada 250–380 kcal yakarken bacak toparlanmasını neredeyse hiç bozmaz ve haftanın 5–7 günü yapılabilir.",
        "Wilson JM et al., J Strength Cond Res (2012) Concurrent Training Meta-analysis",
    ),
    (
        "hidrasyon-elektrolit-ve-pompa",
        "Hidrasyon, Elektrolitler (Sodyum, Potasyum, Magnezyum) ve Performans",
        "Fizyoloji",
        "su hidrasyon elektrolit sodyum potasyum magnezyum kramp pompa maden suyu",
        "Vücut ağırlığının yalnızca %2'si kadar sıvı kaybı bile güç ve odaklanmayı düşürür; günlük 35–45 ml/kg su + terleme kaybına göre sodyum, potasyum ve magnezyum kritik önem taşır.",
        "Kas dokusunun yaklaşık %75'i sudur. Yetersiz su ve elektrolit alımı kan plazma hacmini daraltır, kalp atım hızını artırır, kas içi besin taşınmasını yavaşlatır ve antrenmanda erken yorulma ile kramp riskini artırır. Sade doğal maden suyu (magnezyum ve bikarbonat desteği), yemeklerde ölçülü iyotlu tuz ve potasyum zengini patates/muz/yeşil sebzeler doğal bir elektrolit kalkanı oluşturur. Pratik hidrasyon göstergesi: Gün içinde idrar renginin açık saman sarısı olması ideal hidrasyona işaret eder.",
        "Sawka MN et al., ACSM Position Stand: Exercise and Fluid Replacement",
    ),
    (
        "su-icerek-odem-atma-adh",
        "Neden Daha Çok Su İçtikçe Ödem Azalır? (ADH / Vazopresin Mekanizması)",
        "Su Tutumu",
        "su icmek odem atmak adh vazopresin idrar tarti",
        "Az su içtiğinizde beyin ADH (antidiüretik hormon) salgılayarak böbreklere 'suyu sakla' emri verir; yeterli su içmek ADH'yi baskılayıp fazla sodyum ve ödemin atılmasını hızlandırır.",
        "Ödemli hisseden pek çok kişi 'su içmeyeyim ki şişmeyeyim' hatasına düşer. Fizyolojide bunun tam tersi geçerlidir: Dehidrasyon algılandığında hipofiz bezinden ADH (Arjinin Vazopresin) salgılanır ve böbrek tübülleri suyu vücutta hapseder. Günlük hedefinize uygun (ör. 3–4 litre) düzenli su tükettiğinizde kan ozmolaritesi dengelenir, ADH baskılanır ve böbrekler hem fazla sodyumu hem de birikmiş hücre dışı sıvıyı verimli şekilde dışarı atar.",
        "Guyton & Hall Medical Physiology — Renal Regulation of Body Fluid Osmolarity",
    ),
    (
        "kas-hafizasi-myonuclei",
        "Kas Hafızası (Myonuclei) ve Ara Sonrası Hızlı Geri Kazanım",
        "Antrenman",
        "kas hafizasi myonuclei ara vermek hastalik tatil kas kaybi",
        "Kısa süreli (1–2 haftalık) hastalık, tatil veya definasyon sonrası hafif küçülen kas lifleri çekirdeklerini (myonuclei) korur ve yeniden yüklenildiğinde haftalar içinde eski hacmine hızla döner.",
        "Ağırlık antrenmanıyla büyüyen kas lifleri uydu hücrelerinden yeni çekirdekler (myonuclei) kazanır. Araştırmalar (Gundersen vd.) kısa süreli antrenman aralarında veya kalori açığında kas içi glikojen ve su azalsa da bu çekirdeklerin uzun süre korunduğunu gösterir. 1–2 haftalık mecburi bir arada gördüğünüz hacim küçülmesinin büyük kısmı gerçek kas erimesi değil glikojen boşalmasıdır; salona dönüp normal beslenmeye geçtiğinizde güç ve dolgunluk şaşırtıcı hızda geri gelir.",
        "Bruusgaard JC et al., PNAS (2010); Snijders T et al., Front Physiol (2020)",
    ),
    (
        "vucut-rekompozisyonu-recomp",
        "Vücut Rekompozisyonu: Aynı Anda Yağ Yakıp Kas Yapmak Mümkün mü?",
        "Fizyoloji",
        "rekompozisyon recomp ayni anda yag yakip kas yapmak",
        "Evet — özellikle spora yeni başlayanlarda, spora geri dönenlerde, orta-yüksek yağ oranındaki bireylerde ve optimize edilmiş protein + uyku + hafif açıkta aynı anda yağ yakıp kas kazanmak mümkündür.",
        "Barakat ve arkadaşlarının (2020) derlemesi, direnç antrenmanı yapan ve yüksek protein (~2.0–2.4 g/kg) tüketen bireylerde hafif bir kalori açığında (200–350 kcal) veya bakım kalorisinde hem yağ oranının düşebildiğini hem de kas kütlesinin artabildiğini ortaya koymuştur. Bu durumda tartı çok yavaş düşebilir hatta sabit kalabilir; ancak bel çevresi incelirken ağırlıklar artıyorsa vücut rekompozisyonu başarıyla gerçekleşiyor demektir. İleri seviye ve çok düşük yağ oranlı sporcularda ise ayrı kesim (cut) ve hacim (bulk) dönemleri daha verimlidir.",
        "Barakat C et al., Strength Cond J (2020) Body Recomposition",
    ),
    (
        "yapay-tatlandiricilar-ve-zero-icecekler",
        "Yapay Tatlandırıcılar (Zero Kola, Stevia, Sukraloz) ve Yağ Yakımı",
        "Beslenme",
        "zero kola tatlandirici sukraloz aspartam stevia insulin yag yakimi",
        "Sıfır kalorili tatlandırıcılar doğrudan insülini yükseltmez ve yağ yakımını durdurmaz; kontrollü tüketildiklerinde tatlı krizlerini kalorisiz atlatmak için bilimsel olarak etkili bir araçtır.",
        "İnsanlarda yapılan randomize kontrollü çalışmalar (Rogers vd., 2016; Harrold vd., 2023), şekerli içecekler yerine yapay tatlandırıcılı (zero) içecek tüketen grupların su içen gruplarla benzer hatta kimi çalışmalarda tatlı isteğini bastırdığı için hafifçe daha iyi kilo kaybı sağladığını göstermiştir. Aspartam, sukraloz, asesülfam-K ve stevia belirgin bir insülin sıçramasına veya yağ depolanmasına neden olmaz. Tek pratik dikkat noktası: Bazı bireylerde aşırı şeker alkolü (maltitol, sorbitol — bazı protein barlarda bulunur) gaz/şişkinlik yapabilir ve aşırı tatlı tadı bazı kişilerde iştahı tetikleyebilir; kendinizde bunu gözlemliyorsanız ölçülü tüketin.",
        "Rogers PJ et al., Int J Obes (2016); McGlynn ND et al., JAMA Netw Open (2022)",
    ),
    (
        "alkol-ve-yag-yakimi",
        "Alkolün Yağ Oksidasyonu, Uyku ve Protein Sentezine Etkisi",
        "Fizyoloji",
        "alkol bira raki yag yakimi uyku protein sentezi kalori",
        "Alkol gram başına 7 kcal içerir, karaciğerde öncelikli metabolize olduğu için yağ yakımını geçici olarak durdurur, REM uykusunu bozar ve kas protein sentezini %20–30 azaltabilir.",
        "Vücut alkolü depolayamadığı ve toksik kabul ettiği için alkol alındığında karaciğer yağ ve karbonhidrat yakımını adeta 'beklemeye' alır (asetat oksidasyonu öncelik kazanır). Bu sırada alkolle birlikte yenen yüksek yağlı mezeler ve kuruyemişler doğrudan depolanmaya meyillidir. Ayrıca alkol hızlı uykuya daldırsa da gece yarısı uyanmalarına ve derin/REM uyku bozulmasına yol açar, antrenman sonrası protein sentezini baskılar. Definasyonda tüketilecekse nadir tutmak, düşük kalorili seçeneklere yönelmek, yanında yağsız protein tercih etmek ve bol su içmek hasarı minimize eder.",
        "Parr EB et al., PLoS ONE (2014) Alcohol ingestion impairs maximal post-exercise myofibrillar protein synthesis",
    ),
    (
        "kanitli-mikro-besin-takviyeleri",
        "D3 Vitamini, Omega-3, Magnezyum ve Çinko: Kanıta Dayalı Rehber",
        "Supplement",
        "d vitamini omega 3 magnezyum cinko zma mikro besin uyku",
        "Eksiklik durumunda D3, Omega-3 (EPA/DHA), Magnezyum (glisinat/sitrat) ve Çinko uyku, toparlanma, bağışıklık ve hormonal sağlığı doğrudan destekler.",
        "Kalori açığında toplam yiyecek miktarı azaldığı için mikro besin eksiklikleri daha kolay ortaya çıkar. (1) D3 Vitamini: Türkiye'de dahi kış/kapalı ortam nedeniyle yaygın eksiktir; kan tahliline göre 25(OH)D düzeyini 40–60 ng/mL bandında tutmak kas fonksiyonu ve bağışıklık için değerlidir. (2) Omega-3: Haftada 2–3 kez yağlı balık (somon, hamsi, uskumru) yenmiyorsa günde 1–2 g toplam EPA+DHA eklem ve inflamasyon yönetimine destek olur. (3) Magnezyum: Yoğun terleyen sporcularda ihtiyaç artar; yatmadan önce 200–400 mg magnezyum glisinat veya sitrat (oksit formu emilimi düşüktür) uyku kalitesi ve kas gevşemesine yardımcı olabilir. (4) Çinko: Aşırı terleme ve düşük et alımında destekleyicidir.",
        "ISSN Exercise & Sports Nutrition Review Update (2018)",
    ),
    (
        "glisemik-indeks-ve-karbonhidrat-secimi",
        "Glisemik İndeks vs Glisemik Yük: Pirinç, Patates, Bulgur, Yulaf Karşılaştırması",
        "Beslenme",
        "glisemik indeks pirinc baldo basmati bulgur patates yulaf kan sekeri",
        "Protein, sebze ve az yağla birlikte tüketilen karma bir öğünde beyaz pirinç ile esmer pirinç arasındaki glisemik fark küçülür; seçim sindirim, lif ve tokluğa göre yapılmalıdır.",
        "Tek başına yenildiğinde baldo pirinç ve patatesin glisemik indeksi yüksek görünse de yanında 150–200 g tavuk/et, yoğurt ve salata yediğinizde mide boşalması yavaşlar ve kan şekeri yanıtı dengelenir. Pratik sporcu kıyaslaması: (1) Baldo/Basmati Pirinç: Sindirimi çok kolay, şişkinlik yapmaz, antrenman öncesi/sonrası mükemmel yakıt (Basmati'nin GI'si Baldo'dan biraz daha düşüktür). (2) Haşlanmış Patates: Kalori başına en yüksek tokluk ve potasyum şampiyonu (300 g patates sadece ~230 kcal!). (3) Bulgur & Yulaf: Yüksek lif ve mineral sayesinde uzun süre tok tutar, kahvaltı ve yoğun iş günlerinde idealdir.",
        "Atkinson FS et al., Am J Clin Nutr (2021) International Tables of Glycemic Index",
    ),
    (
        "et-tavuk-balik-karsilastirmasi",
        "Tavuk/Hindi vs Kırmızı Et vs Balık: Sporcu İçin Protein Çeşitliliği",
        "Beslenme",
        "tavuk hindi dana kiyma kirmizi et balik somon ton baligi demir b12",
        "Tavuk ve hindi göğsü en yüksek protein/kalori oranını sunar; haftada 2–3 kez yağsız kırmızı et demir-B12-kreatin, haftada 2 kez balık ise Omega-3 açısından diyeti mükemmelleştirir.",
        "Sadece tavuk göğsüne bağlı kalmak kalori yönetimini kolaylaştırsa da mikro besin çeşitliliğini kısıtlar. 100 g çiğ tavuk/hindi göğsü ~112 kcal ve 23 g proteinle kalori açığının yıldızıdır. %5 yağlı dana kıyma veya bonfile ise ~137–148 kcal, 21–22 g proteinin yanında yüksek biyoyararlanımlı hem-demir, B12, çinko ve doğal kreatin içerir. Somon, hamsi, uskumru gibi balıklar EPA/DHA omega-3 sağlarken suda ton balığı (~108 kcal, 25 g protein) en pratik acil protein kaynağıdır (cıva açısından büyük ton balığını her gün 2–3 kutu yerine haftada birkaç kez tüketmek daha dengelidir).",
        "USDA FoodData Central; EFSA Seafood & Micronutrient Guidance",
    ),
    (
        "sut-urunleri-kazein-ve-gece-proteini",
        "Süt Ürünleri, Lor Peyniri, Süzme Yoğurt ve Gece Yavaş Sindirilen Protein",
        "Beslenme",
        "lor peyniri suzme yogurt quark kazein gece proteini laktoz",
        "Yatmadan önce tüketilen 30–40 g yavaş sindirilen protein (lor, süzme yoğurt, quark veya kazein) gece boyu kas protein sentezini destekler ve yağ yakımını engellemez.",
        "'Gece yemek yağ yapar' inancı yanlıştır — önemli olan toplam günlük kaloridir. Res vd. (2012) ve Trommelen & van Loon (2016) çalışmaları, akşam ağırlık antrenmanı yapan sporcularda yatmadan 30–60 dk önce tüketilen yavaş sindirilen süt proteinlerinin (kazein) gece uyku sırasındaki kas onarımını anlamlı düzeyde artırdığını göstermiştir. Türk mutfağında tuzsuz yağsız lor peyniri, sek quark veya yarım yağlı süzme yoğurt hem ekonomik hem yüksek proteinli mükemmel gece seçenekleridir. Laktoz hassasiyetiniz varsa laktozsuz süt/yoğurt veya whey izole tercih edilebilir.",
        "Trommelen J & van Loon LJC, Nutrients (2016) Pre-Sleep Protein Ingestion",
    ),
    (
        "tarti-psikolojisi-ve-7-gunluk-ortalama",
        "Tartı Psikolojisi ve 7 Günlük Hareketli Ortalama Yöntemi",
        "Su Tutumu",
        "tarti 7 gunluk ortalama kilo dalgalanmasi sabah tartisi psikoloji",
        "Tek bir sabahın tartı sonucu %70 oranında su, glikojen ve bağırsak içeriği gürültüsüdür; gerçek yağ kaybı trendini yalnızca 7 günlük hareketli ortalama gösterir.",
        "Her gün aynı koşullarda (sabah uyanınca, tuvalet sonrası, aç ve çıplak/aynı kıyafetle) tartılıp 7 günlük hareketli ortalamayı izlemek en bilimsel yaklaşımdır. Örneğin dün 81.4 kg iken bugün 82.1 kg görseniz bile 7 günlük ortalamanız geçen hafta 82.3'ten bu hafta 81.7'ye indiyse haftada 0.6 kg yağ kaybı yolunda harika ilerliyorsunuz demektir. Günlük +0.5/+1.0 kg dalgalanmalar normal insan fizyolojisidir; asla tek gün tartısına bakıp diyet bozulmamalı veya açlık cezası verilmemelidir.",
        "Zheng Y et al., J Acad Nutr Diet (2015) Self-weighing and weight loss",
    ),
    (
        "besinlerin-termik-etkisi-tef",
        "Besinlerin Termik Etkisi (TEF): Neden 100 kcal Protein ≠ 100 kcal Yağ?",
        "Fizyoloji",
        "termik etki tef protein sindirimi kalori harcamasi metabolizma",
        "Proteinlerin sindirilmesi ve işlenmesi sırasında aldığınız kalorinin %20–30'u ısı olarak harcanırken, karbonhidratta bu oran %5–10, yağlarda yalnızca %0–3'tür.",
        "Enerji dengesi geçerlidir; ancak makroların sindirim maliyeti farklıdır. 175 g protein (700 kcal) tüketen bir sporcu, yalnızca bu proteini sindirmek ve metabolize etmek için ~140–200 kcal enerji harcar. Aynı 700 kcal'i yağdan alsaydı sindirim harcaması sadece ~15–20 kcal olurdu. Ayrıca az işlenmiş tam gıdalar (ör. tam tahıl, et, sebze) aşırı işlenmiş gıdalara göre daha yüksek TEF üretir. Bu nedenle yüksek proteinli ve tam gıda ağırlıklı bir definasyon diyeti metabolik avantaj ve yüksek tokluk sunar.",
        "Westerterp KR, Nutr Metab (2004) Diet induced thermogenesis",
    ),
    (
        "cay-kahve-polifenol-ve-demir-emilimi",
        "Çay ve Kahve Zamanlaması: Polifenoller ve Demir/Kalsiyum Emilimi",
        "Beslenme",
        "cay kahve polifenol demir emilimi anemi ogun zamani",
        "Çay ve kahvedeki polifenol/tanenler yemekle hemen birlikte içildiğinde bitkisel demir emilimini azaltabilir; özellikle demir sınırda olanlar ana öğünden 45–60 dk sonra içmelidir.",
        "Siyah çay, yeşil çay ve kahve güçlü antioksidan polifenoller içerir ve uzun vadede kardiyometabolik sağlıkla pozitif ilişkilidir. Ancak kırmızı et dışı (bitkisel: mercimek, ıspanak, yulaf) demirle aynı anda tüketildiklerinde tanenler demire bağlanarak emilimi %30–60 azaltabilir. C vitamini (limon, biber, domates) ise demir emilimini artırır. Pratik kural: Sabah/öğle ana yemeklerinden 45–60 dakika sonra çay veya kahve içmek hem antioksidan hem mineral emilimi açısından en akıllı zamandır.",
        "Zijp IM et al., Crit Rev Food Sci Nutr (2000) Effect of tea and other dietary factors on iron absorption",
    ),
    (
        "asiri-kalori-acigi-riskleri",
        "Aşırı Kalori Açığının (Crash Diet) Riskleri ve Sınırları",
        "Fizyoloji",
        "asiri kalori acigi crash diet kas kaybi libido bagisiklik yorgunluk",
        "1000+ kcal gibi aşırı açıklar uzun süre uygulandığında kas kaybını, hormon düşüşünü, uyku bozulmasını, sakatlık riskini ve diyet sonrası hızla geri kilo alımını (yo-yo) tetikler.",
        "Kısa süreli (2–4 haftalık) kontrollü bir 'mini-cut' ileri sporcularda ve yüksek protein + ağırlık koruması altında işe yarayabilse de, aylarca bazal metabolizmanın çok altında beslenmek (RED-S / düşük enerji kullanılabilirliği) ciddi bedeller ödetir: kortizol yükselir, tiroid ve üreme hormonları baskılanır, bağışıklık zayıflar, antrenman kalitesi çöker ve beyin aşırı yeme (binge) dürtüsünü maksimuma çıkarır. Haftada vücut ağırlığının %0.5–%1.0'ı aralığında sabırlı ilerlemek her zaman daha estetik ve kalıcı sonuç verir.",
        "Mountjoy M et al., IOC Consensus Statement on RED-S (2023)",
    ),
    (
        "antrenman-gunlugu-1rm-ve-hacim-takibi",
        "Antrenman Günlüğü, Tahmini 1RM (Epley) ve Haftalık Hacim Takibinin Önemi",
        "Antrenman",
        "antrenman gunlugu 1rm epley hacim progresif yuklenme pr takip",
        "Ağırlık ve tekrarları kayıt altına alıp 1–2 hafta öncesiyle kıyaslamak, duygusal tahmin yerine nesnel veriyle kas korumasını ve progresif yüklenmeyi garantiye alır.",
        "Epley formülü [Tahmini 1RM = Ağırlık × (1 + Tekrar / 30)] farklı ağırlık ve tekrar kombinasyonlarını (örneğin geçen hafta 80 kg × 8 tekrar vs bu hafta 82.5 kg × 7 tekrar) tek bir kuvvet metriğinde kıyaslamanızı sağlar. Definasyonda tek bir antrenmana bakarak moral bozmak yerine 1 hafta ve 2 hafta önceki seanslarla ağırlık, tekrar ve toplam hacim (set × tekrar × ağırlık) farkını; o günkü uyku, antrenman öncesi karbonhidrat ve 3 günlük kalori açığıyla birlikte okumak gerçek fizyolojik nedeni saniyeler içinde ortaya çıkarır.",
        "Epley B (1985); Schoenfeld BJ et al., J Sports Sci (2017) Dose-response volume & hypertrophy",
    ),
    (
        "turk-mutfagi-disarida-akilli-secimler",
        "Türk Mutfağında Dışarıda Yemekte Akıllı Definasyon Seçimleri",
        "Beslenme",
        "disarida yemek tavuk sis izgaralar lahmacun ayran salata kebapci",
        "Dışarıda yemek zorunda kaldığınızda tavuk şiş, ızgara köfte (ekmeksiz/az lavaşlı), sade et/tavuk döner porsiyon, çorba + yoğurt ve bol salata yüksek proteinle planınızı kurtarır.",
        "Sosyal hayatı sıfırlamadan kilo vermek mümkündür. Kebapçıda veya lokantada yüksek yağlı tereyağlı iskender (~930 kcal) ya da pide (~800+ kcal) yerine şu akıllı seçimleri yapabilirsiniz: (1) Tavuk şiş porsiyon + közlenmiş biber/domates + ayran (~380–450 kcal, ~50 g protein). (2) Sadece et/tavuk döner porsiyon + çoban salata (~350–420 kcal, ~38 g protein). (3) Canınız gerçekten lahmacun istiyorsa 1–2 adet lahmacun + bol yeşillik + ayran yiyip günün kalan planlı pilav/ekmeğini dinamik olarak dengelemek (~600–670 kcal, ~30 g protein). Gizli kalori tuzakları genellikle masadaki tereyağı, soslar, şerbetli tatlılar ve şekerli içeceklerdir.",
        "Türk Beslenme Rehberi (TÜBER) & Pratik Sporcu Beslenmesi",
    ),
]


def seed_knowledge(conn: Any) -> int:
    """Idempotently seed 43+ Turkish human physiology & nutrition RAG articles (SQLite & Postgres)."""
    # Keep updated 2025 creatine + hair loss RCT card synchronized on existing DBs
    for slug, title, category, tags, summary, content, source_ref in KNOWLEDGE_DOCS:
        if slug == "kreatin-ve-su-tutumu":
            search_norm = normalize_tr(f"{title} {category} {tags} {summary} {content}")
            conn.execute(
                """
                UPDATE knowledge_docs
                SET title = ?, tags = ?, summary = ?, content = ?, source_ref = ?, search_norm = ?
                WHERE slug = ?
                """,
                (title, tags, summary, content, source_ref, search_norm, slug),
            )
            break

    existing_count = conn.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
    if existing_count >= len(KNOWLEDGE_DOCS):
        return existing_count

    existing_slugs = {
        row["slug"] for row in conn.execute("SELECT slug FROM knowledge_docs").fetchall()
    }
    batch: list[tuple] = []
    for slug, title, category, tags, summary, content, source_ref in KNOWLEDGE_DOCS:
        if slug in existing_slugs:
            continue
        search_norm = normalize_tr(f"{title} {category} {tags} {summary} {content}")
        batch.append((slug, title, category, tags, summary, content, source_ref, search_norm))
    if batch:
        conn.executemany(
            """
            INSERT INTO knowledge_docs (
                slug, title, category, tags, summary, content, source_ref, search_norm
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            batch,
        )

    return existing_count + len(batch)
