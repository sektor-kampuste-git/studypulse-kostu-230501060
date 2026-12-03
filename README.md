# StudyPulse

![CI](https://github.com/sektor-kampuste-git/studypulse-kostu-230501060/actions/workflows/ci.yml/badge.svg)

Sınav haftasındaki üniversite öğrencileri için: ders notlarını (PDF/metin) yükle, **hangi sayfadan geldiğini gösteren** özet ve sınav soruları al; sınav tarihine kadar her gün 10 soruluk testle **alevi** söndürme.

| Özellik | Ne yapar |
|---|---|
| Kaynak gösteren özet | Her madde dosya ve sayfa atfıyla; isteğe bağlı "daha anlaşılır anlatım" ayrı etiketle; PDF olarak indirilebilir |
| Konuya göre kısa sınav | Yazılan konuya en yakın sayfalardan 10 soru |
| Günlük test ve alev | Ders + sınav tarihi girilir; notlardan bir kez 30 soruluk banka üretilir; her gün bankadan 10 soru gelir, yanlışlar ertesi gün tekrar sorulur; gün kaçırılırsa alev söner |

## Bağlantılar ve durum

| | |
|---|---|
| Canlı demo | _(6. aşamada eklenecek — Streamlit Community Cloud)_ |
| Tanıtım videosu (≤ 2 dk) | _(8. aşamada eklenecek)_ |
| Durum | Prototip — geliştirme sürüyor |

## Problem ve kullanıcı

Ayrıntı: [`docs/kullanim_senaryosu.md`](docs/kullanim_senaryosu.md).

Öğrenci, bir dersin notlarından özet çıkarmak ve kendini test etmek için saatler harcıyor. Genel sohbet botları notun dışına çıkıp uydurabiliyor ve kaynak göstermiyor. Notlar serbest metin olduğu için önemli bilgiyi seçmek ve iyi çeldirici yazmak kurallarla yapılamaz; bu yüzden dil modeli kullanılıyor. Tarih/gün hesabı gibi deterministik işler ise kodla yapılıyor.

## Mimari

```
Kullanıcı → Streamlit arayüzü (app.py)  — yalnızca ekran
              │
              ▼
        service.py  StudyService (arayüzün konuştuğu tek kapı)
              │
   ┌──────────┼─────────────────────────────┐
   ▼          ▼                             ▼
 rag/       features/summary.py           llm/
 documents  getir → bağlam → modele sor   base.py        LLMClient arayüzü
 embeddings → şema + atıf kontrolü        openai_compat  OpenRouter / Gemini / Groq / Ollama
 store      → gerekirse yeniden dene      structured.py  JSON + doğrulama + sınırlı tekrar
```

**Akış:** PDF sayfalara ayrılır → sayfa numarası korunarak parçalanır → `gemini-embedding-001` ile gömülür → bellek içi depoda tutulur. Özet isteğinde soruya en yakın 6 parça getirilir, model yalnızca bunları görür; her maddenin kaynağı şemayla zorunlu tutulur ve atıf yapılan sayfanın gerçekten getirilen parçalardan biri olduğu kodla doğrulanır.

- **Sağlayıcıdan bağımsızlık:** `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` ortam değişkenlerinden okunur; OpenRouter ve Gemini ile çalışacak şekilde tasarlandı.
- **Model kademesi, önbellek, bütçe:** _(3–6. aşamalarda doldurulacak)_

## Kurulum ve çalıştırma

```bash
git clone https://github.com/sektor-kampuste-git/studypulse-kostu-230501060.git
cd studypulse-kostu-230501060
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env  → sonra anahtarınızı yazın
streamlit run app.py
```

Testler (ağ bağlantısı gerektirmez):

```bash
pytest -q
```

## Değerlendirme (eval)

| Metrik | Değer | Nasıl ölçüldü | Tarih |
|---|---|---|---|
| _(6. aşamada ≥ 15 vaka ile doldurulacak)_ | | | |

Ölçülmeyenler: _(doldurulacak)_

## Maliyet

| Kalem | İstek başına | 1.000 kullanıcı / ay |
|---|---|---|
| _(7. aşamada doldurulacak)_ | | |

## Güvenlik ve yönetişim

Şu ana kadar uygulananlar (tam bölüm 7. aşamada):

| Risk | Savunma | Kod |
|---|---|---|
| Notların içine gizlenmiş talimat (prompt injection) | Notlar `<notlar>` etiketiyle veri olarak işaretlenir; sistem mesajı içindeki talimatlara uyulmamasını söyler | `features/summary.py` |
| Uydurma kaynak | Atıf yapılan her dosya/sayfa, modele verilen parçalarla karşılaştırılır; uymazsa çıktı reddedilir | `check_citations` |
| Model çıktısıyla HTML/script enjeksiyonu (XSS) | Model metni ekrana basılmadan önce `html.escape` ile kaçışlanır | `app.py` |
| Aşırı büyük dosya / maliyet | 10 MB, 120 sayfa, 600 parça sınırı; modele en fazla 6 parça; en fazla 3 deneme | `rag/documents.py`, `llm/structured.py` |
| Kişisel veri (KVKK) | Notlar yalnızca oturum belleğinde tutulur, diske/veritabanına yazılmaz; arayüzde kişisel veri yüklememe uyarısı | `rag/store.py`, `app.py` |

_(EU AI Act risk sınıfı, insan onayı noktası ve model kartı 7. aşamada eklenecek.)_

## AI kullanımı

| Araç | Ne için kullanıldı |
|---|---|
| Claude | Proje planı, iskelet kod, testler ve dokümantasyon taslakları |

### Ne bozuldu, nasıl düzelttik

| Tarih | Ne oldu | Neden | Düzeltme |
|---|---|---|---|
| 3 Ara 2026 | `gemini-flash-latest` takma adı 503 (sunucu meşgul) verdi | Takma ad en yeni modele yönlenir; yeni modeller ücretsiz katmanda sık yoğunlaşıyor | Sürümü sabitlenmiş modele geçildi |
| 3 Ara 2026 | Model listesinde görünen `gemini-2.5-flash` 404 (bulunamadı) verdi | Emekliye ayrılan modeller bir süre listede kalabiliyor; asistanın önerdiği varsayılan model güncel değildi | Model seçimi `scripts/baglanti_testi.py` ile gerçek çağrıyla doğrulanıyor; varsayılan `gemini-3.1-flash-lite` yapıldı |
| 3 Ara 2026 | Giriş ekranı açılırken `StreamlitValueAssignmentNotAllowedError` | Asistanın yazdığı kodda formun anahtarı (`"auth"`) ile oturum değişkeninin adı aynıydı; Streamlit form anahtarlarını salt okunur tutar. Günlük test formunda da aynı çakışma vardı | Oturum değişkenleri ve form anahtarları ayrı adlandırıldı (`auth_service`, `login_form`, `...-form`) |

## Sınırlar

| Sınır | Etkisi |
|---|---|
| Supabase ücretsiz projesi 1 hafta kullanılmazsa uykuya geçer | Panelden "Restore" ile yeniden açılır |
| Özet ve konuya göre sınav için notlar oturumda tutulur | Sayfa yenilenince notları tekrar yüklemek gerekir (bilinçli tercih: PDF sunucuda saklanmaz) |
| Soru bankası ders oluşturulurken bir kez üretilir (≈ 3 model çağrısı) | Günlük testler bankadan gelir; model çağrısı yoktur |
| Taranmış (resim) PDF'lerde metin yoktur | Kullanıcıya "seçilebilir metin yok" uyarısı gösterilir |

## Yol haritası ve bilinen eksikler

1. Bilgi kartları (flashcard)
2. Eval seti ve CI'da otomatik değerlendirme
3. Canlı demo (Streamlit Community Cloud)

## Lisans

MIT — bkz. [LICENSE](LICENSE).
