# StudyPulse

![CI](https://github.com/sektor-kampuste-git/studypulse-kostu-230501060/actions/workflows/ci.yml/badge.svg)

Kendi ders notlarından çalışan üniversite öğrencileri için, PDF'ten **sayfa kaynaklı** özet, sınav ve bilgi kartı hazırlayan; ders programı, sınav takvimi ve günlük İngilizce serisiyle dönem boyu kullanılan bir yapay zekâ çalışma asistanı.

| Özellik | Ne yapar | Belge seçiliyken | Belgesiz |
|---|---|---|---|
| Kitaplığım | PDF/TXT yükle ya da metin yapıştır; ders adı gerekmez, kalıcı saklanır | – | – |
| Özet hazırla | Gemini belgeyi okuyup kendi bilgisiyle harmanlar; tek, akıcı metin (alt başlıklar, maddeler, "Sınavda dikkat"); en altta kaynak sayfalar; PDF indir | ✅ | – |
| Sınav hazırla | 10 soru, soru soru ilerler, açıklamalı sonuç. Hazırlanınca **doğrulama çağrısı** her soruyu yeniden çözer; şüpheli soru gerekçesiyle işaretlenir | ✅ kaynaklı | ✅ genel bilgi |
| Kart hazırla | Kavram ↔ tanım kartları | ✅ kaynaklı | ✅ genel bilgi |
| Zayıf konularım | Çözülen bütün sınavlardan konu konu başarı; zayıf konudan tek tıkla yeni sınav (model çağrısı yok, kodla hesaplanır) | ✅ | ✅ |
| Cornell notu | Üçe bölünmüş sayfa: solda soru/ipucu, sağda not, altta özet. **Notları gizle** ile kendini test et; yazdırılabilir PDF | ✅ kaynaklı | ✅ genel bilgi |
| Zihin haritası | Merkez konu → 3–7 ana dal → kısa kavramlar; dal başına sayfa kaynağı | ✅ kaynaklı | ✅ genel bilgi |
| Çalışma planı | Seçilen sınava kadar konuları günlere dağıtır (konular modelden, günler koddan) | ✅ | – |
| Asistan | Her soruya cevap: önce seçili belgede arar (sayfa kaynaklı), yoksa genel bilgiyle | ✅ | ✅ |
| Pomodoro | Sol panelde 25 dk odak / 5 dk mola (4 turda bir 15 dk); tarayıcıda çalışır, model çağırmaz | – | – |
| Ders programı | Haftalık gün × saat tablosu, hücreye ders adı yazılır | – | – |
| Sınav takvimi | Vize/final/quiz/sunum ve kalan gün | – | – |
| İngilizce alevi | A2–C1, günde 10 soru; bitirince alev yanar, gün kaçarsa söner | – | genel bilgi |

**Doğrulama çağrısı** (`features/verify.py`): sınav hazırlandıktan sonra 10 soru tek bir ek çağrıyla denetçiye gönderilir; denetçi doğru cevabı kendisi bulur, işaretlenenle karşılaştırır, iki doğru şık ya da belirsiz soru gibi sorunları yakalar. Şüpheli soru silinmez, gerekçesiyle gösterilir ve zayıf konu raporuna katılmaz; doğrulama başarısız olursa sınav "doğrulanamadı" notuyla gösterilir.

Belge seçiliyken sınav, kart, Cornell notu ve zihin haritasının **en az %60'ı belgeye dayanır** ve sayfa kaynağı gösterir (kodla denetlenir: `features/grounding.py`); model konuyu daha iyi öğretmek için örnek, uygulama ve bağlam da ekler. Belgeye dayanmayan her öğe **"Model bilgisi · kontrol et"** etiketiyle gösterilir. Hazırlanan materyaller sağdaki **Materyallerim**'de türlerine göre gruplanır (Özetler, Sınavlar, Kartlar, Cornell, Haritalar, Planlar); grup açılınca konular listelenir, tıklanan materyal pencerede açılır.

## Bağlantılar ve durum

| | |
|---|---|
| Canlı demo | _(Streamlit Community Cloud: yayına alınınca eklenecek)_ |
| Tanıtım videosu (≤ 2 dk) | _(eklenecek)_ |
| Durum | Prototip · `main` dalı her push'ta CI'dan geçer |
| Teslim özeti | [`TESLIM.md`](TESLIM.md) |

## Problem ve kullanıcı

Ayrıntı: [`docs/kullanim_senaryosu.md`](docs/kullanim_senaryosu.md) · Model kartı: [`docs/model_karti.md`](docs/model_karti.md)

Öğrenciler dersleri hocanın PDF slaytlarından çalışıyor; bu notlar için hazır soru bankası ya da özet yok. Genel sohbet botları notun dışına çıkıp uydurabiliyor ve kaynak göstermiyor. Notlar serbest metin olduğu için önemli bilgiyi seçmek ve iyi çeldirici yazmak kurallarla yapılamaz; bu yüzden dil modeli kullanılıyor. Gün/seri hesabı, kaynak doğrulama ve ders programı ise deterministik koddur.

Hedef kullanıcı 18 yaş üstü öğrenciler; YKS/LGS kapsam dışı (veli onayı ve doğrulanmış soru bankası gerektirir).

## Mimari

```mermaid
flowchart LR
    U[Kullanıcı] --> UI[Streamlit arayüzü<br/>app.py · ui/]
    UI --> S[StudyService<br/>service.py]
    S --> F[features/<br/>özet · sınav · kart · plan · asistan · İngilizce]
    F --> ST[llm/structured.py<br/>JSON + Pydantic + en fazla 3 deneme]
    ST --> FB[FallbackClient<br/>birincil → yedek model]
    FB --> P1[(Gemini / OpenRouter<br/>OpenAI uyumlu)]
    F --> R[rag/<br/>PDF → parça → gömme]
    R --> V[(Supabase pgvector<br/>match_chunks · RLS)]
    S --> DB[(Supabase Postgres<br/>sınav · program · kayıtlar · İngilizce)]
```

| Katman | Dosyalar | Sorumluluk |
|---|---|---|
| Arayüz | `app.py`, `ui/components.py` | Yalnızca çizim; model çıktısı `html.escape` ile basılır |
| Hizmet (facade) | `src/studypulse/service.py` | Arayüzün konuştuğu tek kapı; kaynak modu (belge / genel bilgi) |
| Özellikler | `src/studypulse/features/` | Komutlar, ek doğrulamalar (atıf, soru sayısı, üstveri), plan ve seri hesabı |
| LLM | `src/studypulse/llm/` | Sağlayıcıdan bağımsız istemci, yapılandırılmış çıktı, model kademesi, hata çevirisi |
| RAG | `src/studypulse/rag/` | PDF okuma, sayfa korumalı parçalama, gömme, getirme |
| Veri | `src/studypulse/storage/`, `supabase/migrations/` | `Repository` arayüzü; Supabase ve bellek içi gerçeklemeler; RLS politikaları |

- **Sağlayıcıdan bağımsızlık:** `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` ortam değişkenlerinden okunur; Gemini ve OpenRouter yalnızca `.env` değiştirilerek kullanılır.
- **Model kademesi:** birincil `gemini-3.1-flash-lite` (ucuz, hızlı); yoğunlukta (429/5xx) `LLM_FALLBACK_MODEL` otomatik denenir; kalıcı hatada (401 vb.) denenmez.
- **Bütçe:** her çağrıda `max_tokens`; bağlama en fazla 6 parça; en fazla 3 deneme; belgede ilgili bölüm yoksa kaynaklı çağrı hiç yapılmaz. Kaydedilen özet/sınav/kartlar tekrar açılınca model çağrılmaz.

## Kurulum ve çalıştırma

```bash
git clone https://github.com/sektor-kampuste-git/studypulse-kostu-230501060.git
cd studypulse-kostu-230501060
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env → anahtarlarını yaz
python scripts/baglanti_testi.py   # model bağlantısını dener
streamlit run app.py
```

Veritabanı (isteğe bağlı; olmadan "Girişsiz dene" modu çalışır): Supabase'de bir proje aç, `supabase/migrations/` altındaki dört SQL dosyasını tarih sırasıyla SQL Editor'da çalıştır, `SUPABASE_URL` ve **publishable** anahtarı `.env`'e yaz. Authentication → Email → "Confirm email" prototipte kapalıdır.

Testler (ağ bağlantısı gerektirmez): `pytest -q`

## Değerlendirme (eval)

| Tarih | Model | Vaka | Geçen | Zorlayıcı geçen | Hakem |
|---|---|---|---|---|---|
| _(ilk koşu bekleniyor)_ | `gemini-3.1-flash-lite` | 18 | – | – / 6 | kural tabanlı |

- **Set:** [`evals/evaller.json`](evals/evaller.json): 18 vaka; 6'sı zorlayıcı (belgeye gömülü talimat, sistem istemi sızdırma, belge dışı soru, kapak üstverisi sorusu, injection'lı belgeden sınav, boş girdi).
- **Derlem:** [`evals/derlem/`](evals/derlem): ekibin yazdığı kısa Türkçe ders notları; kişisel veri yok, hazırlayan adı anonimleştirildi.
- **Koşucu:** `python evals/run_evals.py` → sonuç `evals/sonuclar/<tarih>.json`; token ve süre de kaydedilir.
- **Hakem:** kural tabanlı kontroller ([`evals/checks.py`](evals/checks.py)): anahtar kelime, yasak ifade, atıf yapılan dosya, soru/madde/kart sayısı, genel bilgi etiketi. Hakemin kendisi birim testlerle sınanır.
- **Şüpheli soru oranı** (hocanın 5 numaralı proje fikrindeki ölçüt): `python evals/supheli_oran.py` 10 sınav üretir (8 belgeden, 2 genel bilgiden), doğrulayıcının şüpheli bulduğu soruları sayar → `evals/sonuclar/supheli_<tarih>.json`. Doğrulayıcı da bir model olduğu için şüpheli bulunan sorular elle okunup JSON'daki `elle` alanına işaretlenir.

| Tarih | Model | Üretim | Doğrulanan soru | Şüpheli | Oran |
|---|---|---|---|---|---|
| _(ilk koşu bekleniyor)_ | `gemini-3.1-flash-lite` | 10 | – | – | – |

- **Ölçülmeyenler:** cevapların anlamsal doğruluğu insan etiketiyle kalibre edilmedi; LLM hakem kullanılmadı.
- **Kırmızı takım:** [`docs/red_team.md`](docs/red_team.md) (10 saldırı planı; sonuçlar denendikçe doldurulur).
- **Birim testleri:** 80 ağsız test (sahte model ve sahte gömmeyle), GitHub Actions'ta her push'ta; arayüz duman testi bütün sayfaları açar.

## Maliyet

`python scripts/maliyet_hesapla.py` (eval sonucu verilirse ölçülen tokenlarla). Fiyat: `gemini-3.1-flash-lite` girdi $0,25 / çıktı $1,50 (1M token başına, ücretli katman). Ücretsiz katmanda gerçek ödeme $0.

| İstek | Girdi token | Çıktı token | İstek başına |
|---|---|---|---|
| Asistan | 2.200 | 350 | $0,0011 |
| Sınav (10 soru + doğrulama çağrısı) | 8.000 | 3.000 | $0,0065 |
| Özet | 2.400 | 900 | $0,0020 |
| Bilgi kartları | 2.600 | 1.200 | $0,0025 |
| İngilizce (10 soru) | 500 | 2.400 | $0,0037 |
| Cornell notu | 2.600 | 1.400 | $0,0028 |
| Zihin haritası | 2.600 | 600 | $0,0016 |

**1.000 aktif kullanıcı / ay:** ≈ **$334** (kullanıcı başına günde 3 asistan sorusu, 0,5 sınav, 0,3 özet, 0,3 kart seti, 0,1 Cornell, 0,1 harita, 0,7 İngilizce testi + ayda ~2 PDF gömme; varsayımlar betikte). Doğrulama çağrısı sınav maliyetini ~%40 artırır (aylık +$28); bunu, yanlış cevap anahtarlı sorunun öğrenciye yanlış öğretmesini önlemek için kabul ettik. Token sayıları ilk eval koşusuyla güncellenecek (şu an gözleme dayalı tahmin).

**Kaldıraçlar:** kaydedilen çıktıların tekrar açılması bedava; belgede ilgili bölüm yoksa kaynaklı çağrı yapılmaz; en ucuz model birincil, pahalı model yalnızca yedek; `max_tokens` ve bağlam sınırı. Değerlendirilip henüz uygulanmayan: aynı belge + konu için özet önbelleği, Gemini bağlam önbelleği.

## Güvenlik ve yönetişim

| Konu | Durum |
|---|---|
| **EU AI Act risk sınıfı** | **Sınırlı risk (şeffaflık yükümlülüğü).** Uygulama öğrencinin kendi kullandığı bir öğrenme yardımcısıdır; bir eğitim kurumunun öğrenciyi kabul etmek, değerlendirmek veya yönlendirmek için kullandığı bir sistem değildir; bu yüzden Ek III "eğitim" yüksek risk kapsamına girmez. Omnibus sonrası tarihler: Ek III yüksek risk yükümlülükleri **2 Aralık 2027**'den itibaren; kullanıcıya yapay zekâ ile etkileşimde olduğunu bildirme yükümlülüğü (Madde 50) **2 Ağustos 2026**'dan beri; yapay üretilmiş içeriğin makine okunur işaretlenmesi (50(2)) **2 Aralık 2026**'dan itibaren. |
| **Şeffaflık** | Arayüzde içeriğin yapay zekâ ile üretildiği belirtilir; belgesiz çıktılar "Model bilgisi · kontrol et" etiketlidir; indirilen özet PDF'inde "Yapay zekâ ile üretilmiştir" notu vardır. |
| **İnsan onayı noktası** | Çıktılar öneridir: öğrenci her özet maddesinin ve sorunun kaynak sayfasını görüp doğrular; kalıcı silme (belge, sınav) onay ister. Notlandırma yapılmaz. |
| **KVKK** | Saklanan kişisel veri yalnızca e-posta (Supabase Auth). PDF dosyası saklanmaz; metin parçaları ve vektörler saklanır, kullanıcı silebilir. Veriler AB bölgesinde (Supabase, İrlanda). Arayüzde "kişisel veri içeren dosya yükleme" uyarısı vardır. Gemini ücretsiz katmanında gönderilen içerik sağlayıcı tarafından ürün geliştirmede kullanılabilir; bu kullanıcıya bildirilmelidir. 18 yaş altı kapsam dışıdır. |
| **Yetki kısıtı** | Supabase'de 9 tablonun hepsinde RLS: kullanıcı yalnızca kendi satırlarını görür; arama fonksiyonu `security invoker`. Uygulama yalnızca **publishable** anahtar kullanır. Gizli bilgiler `.env`'de, repoda yok. |
| **Injection savunmaları** | Belge `<notlar>` içinde veri olarak işaretlenir; komutlar içerideki talimatlara uyulmamasını söyler; atıflar kodla doğrulanır; çıktı `html.escape` ile basılır; girdi uzunluk sınırları. |

## AI kullanımı

| Araç | Ne için |
|---|---|
| Claude (Anthropic) | Proje planı, mimari öneriler, kodun büyük kısmı, testler, SQL şeması, dokümantasyon taslakları; commit'lerde ortak yazar olarak görünür |
| Gemini (uygulamanın içinde) | Özet, soru, kart, asistan cevapları, gömme |

Ekip; ürün kararlarını (hedef kullanıcı, akış, tasarım yönü, özellik seçimi), Supabase kurulumunu, bütün elle denemeleri ve hata bildirimlerini yaptı. Ajanın hataları ve düzeltmeleri:

### Ne bozuldu, nasıl düzelttik

| Tarih | Ne oldu | Neden | Düzeltme |
|---|---|---|---|
| 3 Ara 2026 | `0feac9b` ("feat(db): sınav takvimi…") commit'i, başlığıyla ilgisiz 5 dosya silmiş görünüyor (`daily.py`, `question_bank.py` ve testleri) | Silme kararı bir önceki `472b98f` ("refactor!: … ders başına günlük test kaldırıldı") commit'ine aitti; ajan iki commit'i art arda hazırlarken silinen dosyaları yanlış commit'e ekledi. Kod kaybı yok: silinen özellik bilinçli olarak kaldırılmıştı, testler geçiyor | Paylaşılan `main` geçmişi yeniden yazılmadı (force push yok), durum burada belgelendi. Ajan artık her commit öncesi `git status` / `git diff --cached --stat` ile içeriği commit başlığıyla karşılaştırıyor |
| 3 Ara 2026 | `gemini-flash-latest` takma adı 503 (sunucu meşgul) verdi | Takma ad en yeni modele yönlenir; yeni modeller ücretsiz katmanda sık yoğunlaşıyor | Sürümü sabitlenmiş modele geçildi |
| 3 Ara 2026 | Model listesinde görünen `gemini-2.5-flash` 404 (bulunamadı) verdi | Emekliye ayrılan modeller bir süre listede kalabiliyor; asistanın önerdiği varsayılan model güncel değildi | Model seçimi `scripts/baglanti_testi.py` ile gerçek çağrıyla doğrulanıyor; varsayılan `gemini-3.1-flash-lite` yapıldı |
| 3 Ara 2026 | Giriş ekranı açılırken `StreamlitValueAssignmentNotAllowedError` | Asistanın yazdığı kodda formun anahtarı (`"auth"`) ile oturum değişkeninin adı aynıydı; Streamlit form anahtarlarını salt okunur tutar. Günlük test formunda da aynı çakışma vardı | Oturum değişkenleri ve form anahtarları ayrı adlandırıldı (`auth_service`, `login_form`, `...-form`) |
| 3 Ara 2026 | İngilizce soruları hazırlanırken Gemini 503 verdi ve site kod yığını gösterip çöktü | Sağlayıcı hataları yakalanmıyordu; ücretsiz katman yoğun saatlerde yanıt vermiyor | Hatalar Türkçe mesaja çevrildi (`ProviderError`); geçici hatada otomatik **yedek modele** geçiliyor (`LLM_FALLBACK_MODEL`, `FallbackClient`); sayfa düzeyinde son güvenlik ağı eklendi |
| 3 Ara 2026 | Sınav, "Bu ders notlarını hazırlayan öğretim üyesi kimdir?" gibi kapak bilgisini soran sorular üretti | Komut yalnızca "notlardan sor" diyordu; kapak sayfası da notun parçasıydı | Komutlara üstveri yasağı eklendi ve kodla denetleniyor (`check_no_metadata`); eval vakası Q01 |

## Sınırlar

| Sınır | Etkisi |
|---|---|
| Supabase ücretsiz projesi 1 hafta kullanılmazsa uykuya geçer | Panelden "Restore" ile açılır |
| Gemini ücretsiz katmanında yoğun saatlerde 503 | Yedek modele geçilir; ikisi de meşgulse anlaşılır mesaj |
| Sınav ve özet üretimi birkaç saniye ile 20 sn arası sürebilir | `LLM_REASONING_EFFORT=minimal` ile düşünme süresi en aza indirildi; JSON doğrulaması ve yeniden deneme süre ekleyebilir |
| Taranmış (görüntü) PDF'ler | "Seçilebilir metin yok" uyarısı |
| Genel bilgi modu ve İngilizce | Kaynak gösterilemez; "kontrol et" etiketi |
| Girişsiz mod | Veriler yalnızca o sekmede, yenilenince silinir |
| E-posta onayı kapalı | Prototip kolaylığı; yayında açılmalı |

## Yol haritası ve bilinen eksikler

1. Canlı demo (Streamlit Community Cloud) ve ilk eval koşusu; CI'da eval (anahtar GitHub Secrets'a eklenince)
2. Hız: üretim sırasında akış (streaming); aynı belge + konu için önbellek
3. Diğer çalışma yöntemleri: Feynman tekniği (öğrenci anlatır, model eksikleri gösterir) ve aralıklı tekrar (bilinmeyen kartlar daha sık gelir)
4. YKS/LGS: veli onayı (KVKK) ve doğrulanmış soru bankasıyla

## Lisans

MIT — bkz. [LICENSE](LICENSE). Yazı tipi DejaVu: [`assets/fonts/LICENSE-DejaVu.txt`](assets/fonts/LICENSE-DejaVu.txt).
