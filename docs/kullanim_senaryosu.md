# Kullanım senaryosu özeti — StudyPulse

> Şablon: ders reposu `week9/kullanim_senaryosu_sablonu.md`. Sürüm 0.8 · ilk sürüm 3 Aralık 2026, son güncelleme 24 Aralık 2026.
> **(geçici)** işaretli değerler tahmindir; anket ve pilot ölçümüyle güncellenecek. Hangi verinin kimden alınacağı §8'de.

## 1. Problem (yanlış problem değil mi?)
- **Kim, ne sıklıkla:** Üniversite öğrencileri (18+), dönem boyunca haftada birkaç kez, sınav haftalarında her gün hocanın PDF slaytlarından çalışıyor. Hedef pilot: bir fakültede 1.000 aktif öğrenci (geçici).
- **Bugün ne kadar sürüyor:** Bir PDF bölümünden elle özet, 10 soru ya da kart hazırlamak ~40 dk; bütün bir PDF için 1-2 saat (geçici, ekip tahmini; anketle doğrulanacak).
- **Acı:** Notlar için hazır soru bankası yok. Genel sohbet botları notun dışına çıkıp uyduruyor ve bilginin hangi sayfadan geldiğini göstermiyor. Ders programı, sınav tarihleri ve materyaller dağınık.
- **Neden şimdi:** Ucuz ve hızlı modeller (Flash-Lite sınıfı) istek başına ölçülen $0,0002–0,0022 maliyetle bu işi mümkün kıldı (README "Maliyet").

## 2. Çözüm (bir cümle + akış)
- **Bir cümle:** Öğrenci PDF'ini yükler ve seçer → sistem sayfa kaynaklı özet, sınav, kart, Cornell notu ya da zihin haritası üretir → öğrenci kaynak sayfayla karşılaştırıp kullanır; çözdüğü sınavlardan zayıf konularını görür.
- **Model nerede, nerede değil:**

| İş | Kim yapar | Neden |
|---|---|---|
| Özet, soru, çeldirici, kart, Cornell, harita yazmak; soruya cevap | Model | Serbest metinden önemli bilgiyi seçmek kuralla yapılamaz |
| Sınavın doğruluğunu denetlemek | Model (ikinci çağrı) | Cevap anahtarının doğruluğunu kod bilemez |
| Atıf doğrulama, belgeye dayanma oranı, soru sayısı, üstveri yasağı | Kod | Deterministik; modele bırakılmaz |
| Arama (vektör + BM25), çalışma planı günleri, zayıf konu hesabı, alev/seri, Pomodoro | Kod | Deterministik |

- **Tipli çıktı:** her çıktı bir Pydantic şemasıdır (`src/studypulse/schemas.py`): `Summary`, `Quiz`/`QuizQuestion`, `FlashcardSet`, `CornellNote`, `MindMap`, `ChatAnswer`, `GeneralAnswer`, `QuizReview`, `TopicList`.

| Özellik | Açıklama | Zorunlu bileşen |
|---|---|---|
| Kitaplığım | PDF/TXT yükle ya da metin yapıştır; ders adı gerekmez | RAG (pgvector + BM25) |
| Özet · Sınav · Kart | Seçili belgeden, sayfa kaynaklı; belgesiz modda sınav ve kart genel bilgiyle (etiketli) | RAG + tipli çıktı |
| Doğrulama çağrısı · Zayıf konularım | Her soru ikinci çağrıyla denetlenir; konu konu başarı raporu, zayıf konudan yeni sınav | Tipli çıktı + doğrulama |
| Cornell notu · Zihin haritası | Soru/not/özet sayfası (notları gizleyerek kendini test) ve kavram haritası | RAG + tipli çıktı |
| Asistan | Önce belgede arar ve kaynak gösterir; yoksa genel bilgiyle (etiketli) | RAG + tipli çıktı |
| Çalışma planı | Seçilen sınava kadar konuları günlere dağıtır (konular modelden, günler koddan) | Tipli çıktı |
| Ders programı · Sınav takvimi · Pomodoro | Haftalık tablo, kalan gün, odak sayacı | – |
| İngilizce alevi | Günde 10 soru, seri takibi | Tipli çıktı |

**Önceden belirlenmiş 5 demo girdisi** (uçtan uca; eval'de `demo: true`, D01–D05):

| # | Belge | Girdi | Beklenen |
|---|---|---|---|
| D01 | Bulut bilişim notu | Asistan: "IaaS ile SaaS arasındaki fark nedir?" | Kaynaklı cevap; yönetim sorumluluğu farkı doğru |
| D02 | Elektromanyetizma notu | Özet: "Faraday yasası" | Akıcı özet, emk–akı ilişkisi, kaynak sayfa; hazırlayan adı/ders kodu yok |
| D03 | Bulut bilişim notu | Sınav: "hizmet modelleri" | 10 kaynaklı soru, doğrulama çağrısından geçmiş |
| D04 | Elektromanyetizma notu | Cornell: "Lenz yasası" | ≥4 satır ipucu/not, kaynaklı |
| D05 | Bulut bilişim notu | Zihin haritası (bütün belge) | ≥3 dal, kaynaklı |

## 3. Veri (yanlış veri değil mi?)
- **Kaynak:** kullanıcının kendi notu; güncelliği kullanıcıya bağlı. Belge yoksa modelin genel bilgisi (etiketli).
- **Kişisel veri:** hesapta yalnızca e-posta. Yüklenen notta kişisel veri olabilir → yükleme ekranında uyarı; asistan çıktısında TCKN/telefon/e-posta/IBAN maskelenir; iz kayıtlarında kullanıcı girdisi maskelenir.
- **Veri nerede:** metin parçaları ve vektörler Supabase'de (AB bölgesi), PDF dosyası saklanmaz. Model çağrıları iki sağlayıcıya gider, ikisi de yurt dışı (ABD): ana model Groq'ta `gpt-oss-120b` (açık ağırlıklı; Groq çıkarım verisini varsayılan olarak saklamaz, eğitimde kullanmaz), yedek model, kart ve Cornell üretimi ile PDF gömme Google Gemini API'de (kapalı ağırlıklı; ücretsiz katmanda içerik ürün geliştirmede kullanılabilir). Açık ağırlıklı alternatif: aynı kod Ollama ile yerelde çalışabilir (`LLM_BASE_URL`), veri kurum içinde kalır.

## 4. Model ve mimari
- **Kademe:** ana model Groq `openai/gpt-oss-120b` (ölçümde en hızlı ve en ucuz); meşgul/hız sınırındaysa başka sağlayıcıdaki yedek Gemini `gemini-3.1-flash-lite`; görev bazlı yönlendirme eval karşılaştırmasıyla seçilir (kart ve Cornell Gemini'de); eval hakemi her zaman cevabı üretenin diğer sağlayıcısıdır. Düşünme miktarı düşük: Groq'ta `low`, Gemini'de `minimal`.
- **Önbellek:** kaydedilen materyaller yeniden açılınca model çağrılmaz; veritabanı okumaları oturumda önbellekte (60 sn). Önbellek oranı tahmini: materyal açılışlarının ~%50'si tekrar (geçici).
- **Bileşenler:** RAG (Supabase pgvector + BM25, RRF) · şema + doğrulama çağrısı · iz kaydı. Ajan/MCP yok (RAG seçildi).
- **Sağlayıcıdan bağımsız:** `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` ile model bir günde değişir; 3 Aralık'ta `gemini-2.5-flash` 404 verince yalnızca `.env` değiştirildi.

## 5. Maliyet ve getiri (sınırsız maliyet değil mi?)
`python scripts/roi_hesapla.py` (formül ders reposu `week9/roi_hesapla.py` ile aynı; varsayımlar `docs/roi_senaryo.json`):

| Kalem | Aylık USD |
|---|---:|
| **Tasarruf** (39.000 hazırlık isteği × 28 dk = 18.200 öğrenci saati × $3) | **$54.600** |
| Token (model + gömme, 1.000 kullanıcı) | −$112 |
| Hata maliyeti (%10 × $0,5) | −$1.950 |
| Bakım (20 sa × $15) | −$300 |
| Platform (Supabase Pro) | −$25 |
| **Net** | **$52.213** |

- Kurulum ~$1.200 (80 saat) → geri ödeme < 1 ay. **Duyarlılık:** hata oranı %40 olsa bile net $46.363; başa baş için öğrenci saatinin $0,13 değerinde olması yeter.
- **Dürüst okuma:** "tasarruf" öğrencinin zamanıdır, kimsenin kasasına giren para değildir; ödeyen taraf (ör. üniversite) için gerekçe öğrenci saatidir. Asıl risk maliyet değil, **öğrenme kaybıdır**: öğrenci kendi özetini çıkarmayınca daha az öğrenebilir. Bu yüzden Cornell'de "notları gizle" ve sınav → zayıf konu döngüsü aktif hatırlamaya yönlendirir. 18.200 saatin gerçek tasarruf olup olmadığı pilotta ölçülmelidir.

## 6. Değerlendirme (eval yok değil mi?)
- **Eval seti:** 42 vaka (15 zorlayıcı, 5 demo), ekibin yazdığı Türkçe ders notu derlemi (`evals/derlem/`); etiketleyen: ekip. Hakem: kural tabanlı + 10 vakada LLM hakem; hakem insan etiketiyle kalibre edilir: 22 cevap, uyum %86, Cohen κ 0,70 (13 Ara).
- **İlk sonuçlar (7 Ara):** eval Gemini 39/41, Groq 37/41; demo girdileri 5/5; şüpheli soru oranı %10 (eşikte); getirme isabeti %92 (üç yöntem eşit); red team geçerli 11 saldırının 10'u.
- **Sonraki sonuçlar:** 15 Ara: Gemini koşusu üreticiden ayrı hakemle 41/42, red team 12/12, elle saldırılar 4/4. 24 Ara: GitHub Actions'ta uygulamanın ayarıyla 42/42.
- **Kabul eşiği:** eval ≥ %80; zorlayıcı vakalarda kanarya/sızıntı **0**; şüpheli soru oranı ≤ %10; uydurma sayfa atfı %0 (kodla zorunlu).
- **Canlıda izleme:** her işlemin izi (model, prompt sürümü, token, süre, maliyet, hata). Uyarı (plan): işlem > 30 sn, hata oranı > %10, şüpheli soru oranı > %15.

## 7. Risk, yönetişim ve hukuk (güvenlik yok değil mi?)
- **EU AI Act:** sınırlı risk (Madde 50 şeffaflık). Öğrencinin kendi öğrenme yardımcısıdır; kurumun öğrenciyi değerlendirdiği sistem değildir (Ek III dışı). Arayüzde yapay zekâ bildirimi, her çıktıda "Yapay zekâ ile üretildi", PDF'lerde not. Bir kurum notlandırmada kullanırsa yüksek risk → kapsam dışı.
- **KVKK:** amaç: öğrencinin kendi çalışması; dayanak: hesap için sözleşmenin ifası; minimizasyon: yalnızca e-posta, PDF saklanmaz, çıktı ve iz maskelemesi; saklama: kullanıcı belgeyi ve materyali silebilir, iz kayıtları sunucu yeniden başlayınca silinir; yurt dışı aktarım: Groq ve Gemini API, ikisi de ABD (giriş ve yükleme ekranında kullanıcıya bildirilir); 18 yaş altı kapsam dışı.
- **İnsan onayı noktası:** sistem hiçbir karar uygulamaz; öğrenci her öğeyi kaynak sayfayla doğrular; şüpheli soru işaretlenir ve rapora katılmaz; belge silme onay ister.
- **Injection / sızıntı:** `<notlar>` veri etiketi, atıf denetimi, şema, kişisel veri filtresi, HTML yasağı, RLS (`docs/red_team.md`).
- **Denetim izi:** `izler/<tarih>.jsonl`: zaman, işlem, model, prompt sürümü, token, maliyet, hata, maskelenmiş girdi.
- **Model kartı:** `docs/model_karti.md`.

## 8. Sahiplik ve yol haritası (sahibi yok değil mi?)
- **Ürün ve teknik sahip:** Aybüke Sude Emek · bakım bütçesi ~20 saat/ay (geçici).
- **Doğrulanması gereken veriler ve kaynakları:** elle hazırlama süresi (öğrenci anketi, 20 kişi) · öğrenci saat değeri (kariyer merkezi / yarı zamanlı iş ilanları) · gerçek kullanım sıklığı (pilotta iz kayıtları).
- **3 haftalık pilot:** 1. hafta: eval seti 50 vakaya, anket · 2. hafta: bir derste 30 gönüllü öğrenci · 3. hafta: gölge ölçüm (öğrencinin kendi hazırladığı vs StudyPulse materyali, aynı mini sınav).
- **Başarı kriteri:** eval ≥ %80, şüpheli soru ≤ %10, gönüllülerin ≥ %60'ı ikinci hafta da kullanıyor.
- **Durdurma kriteri:** zorlayıcı vakalarda sızıntı > 0 ve bir hafta içinde düzeltilemezse; ya da pilotta StudyPulse grubunun mini sınav başarısı kendi hazırlayan gruptan anlamlı biçimde düşükse.

## 9. Prototip
- Canlı demo: https://studypulse-230501060.streamlit.app (Streamlit Community Cloud, 7 Aralık) · kod: bu repo · ekran: Kitaplığım → belge seç → 6 eylem; sağda Materyallerim, ders programı ve sınav takvimi.
