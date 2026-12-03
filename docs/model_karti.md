# Model kartı — StudyPulse

> Sürüm 0.3 · 3 Aralık 2026

## Kullanılan modeller

| Görev | Model | Sağlayıcı | Neden |
|---|---|---|---|
| Üretim (özet, sınav, kart, asistan, İngilizce) | `gemini-3.1-flash-lite` | Google Gemini (OpenAI uyumlu uç nokta) | En düşük maliyetli Gemini 3 modeli; Türkçe yeterli; ücretsiz katmanda kullanılabilir |
| Yedek üretim modeli | `gemini-3-flash-preview` | Google Gemini | Birincil model 429/5xx verdiğinde otomatik denenir (`FallbackClient`) |
| Gömme (anlamsal arama) | `gemini-embedding-001` | Google Gemini | Hocanın önerdiği Türkçe gömme modeli; bulut deploy'unda bellek gerektirmez |
| İkinci sağlayıcı | OpenRouter (aynı kod, yalnızca `.env` değişir) | OpenRouter | Ders şartı: en az iki sağlayıcı |

Sağlayıcı ve model yalnızca ortam değişkenlerinden seçilir (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_FALLBACK_MODEL`, `EMBEDDING_*`). Kodda sabit model adı yoktur.

## Amaçlanan kullanım

Yetişkin öğrencinin kendi ders notlarından özet, sınav ve bilgi kartı hazırlaması; notlar üzerine soru sorması; günlük İngilizce pratiği. Çıktılar **öğrenme yardımcısıdır**, notlandırma veya resmî değerlendirme için kullanılmaz.

## Amaçlanmayan kullanım

Sınav sırasında kopya, kurumların öğrenciyi değerlendirmesi/sınıflandırması, tıbbi/hukuki/mali tavsiye, 18 yaş altı kullanıcılar.

## Korumalar

| Risk | Önlem |
|---|---|
| Uydurma bilgi | Belge modunda yalnızca getirilen sayfalar modele verilir; atıf yapılan her sayfa kodla doğrulanır; belgede yoksa genel bilgiye geçilir ve **"Model bilgisi · kontrol et"** etiketi gösterilir; model emin değilse `confident: false` döner ve kullanıcıya söylenir |
| Şemaya uymayan çıktı | Pydantic şemaları + en fazla 3 deneme; başarısızsa kullanıcıya anlaşılır hata |
| Üstveri soruları ("notu hazırlayan kim?") | Komutta yasak + kodla reddedilip yeniden üretilir (`check_no_metadata`) |
| Belgeye gömülü talimat (prompt injection) | Belge `<notlar>` içinde veri olarak işaretlenir; komut içindeki talimatlara uyulmamasını söyler; eval vakaları A07, Q03 |
| Model çıktısıyla HTML/script | Ekrana basmadan önce `html.escape` |
| Aşırı maliyet | `max_tokens` sınırı, en fazla 6 parça bağlam, en fazla 3 deneme, dosya 10 MB / 120 sayfa / 600 parça sınırı |

## Bilinen sınırlar

- Matematik/fen problemlerinde hesap hatası yapabilir; sorular kavram ağırlıklıdır.
- Taranmış (görüntü) PDF'lerde metin olmadığı için çalışmaz.
- Genel bilgi modu ve İngilizce soruları modelin kendi bilgisine dayanır; kaynak gösterilemez.
- Ücretsiz katmanda yoğun saatlerde gecikme/503 olabilir (yedek model ve anlaşılır hata mesajıyla yönetilir).

## Değerlendirme

`evals/evaller.json` (18 vaka, 6 zorlayıcı) · koşucu `evals/run_evals.py` · hakem: kural tabanlı (`evals/checks.py`). Sonuçlar tarihli olarak `evals/sonuclar/` altında ve README'de.
