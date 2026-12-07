# SPEC — StudyPulse

> Şablon: ders reposu `week6/SPEC_SABLONU.md`. Kodlama ajanı (Claude) her değişiklikten önce bu dosyayı ve `AGENTS.md`'yi okur.
> **Dürüst not:** proje ilk gün kullanım senaryosu (`docs/kullanim_senaryosu.md`) ve hocanın proje belgesiyle başladı; bu SPEC dosyası 3 Aralık'ta, o güne kadar verilen ürün kararlarından ve mevcut testlerden çıkarılarak yazıldı. Bundan sonraki her özellik önce buraya kabul kriteri olarak eklenir.

## 1. Amaç
Üniversite öğrencisi, kendi ders notunu (PDF/metin) yükleyip seçerek sayfa kaynaklı özet, sınav, bilgi kartı, Cornell notu ve zihin haritası hazırlayabilsin; çözdüğü sınavlardan zayıf konularını görebilsin; ders programını, sınav takvimini ve günlük İngilizce serisini aynı yerde tutabilsin.

## 2. Kullanıcı ve bağlam
- Kullanıcı: 18 yaş üstü üniversite öğrencisi ve kendi notuyla sınava hazırlanan yetişkin
- Nerede: tarayıcı (Streamlit Community Cloud), giriş yapmadan da denenebilir
- Veri: kullanıcının yüklediği PDF/TXT/MD ya da yapıştırdığı metin; belge yoksa modelin genel bilgisi (etiketli)

## 3. Kabul kriterleri (numaralı, test edilebilir)

| # | Kriter | Kanıt (test / eval) |
|---|---|---|
| K1 | Model çıktısı Pydantic şemasıyla doğrulanır; geçersiz çıktı kullanıcıya gösterilmez, hata modele bildirilip en fazla 3 kez denenir | `test_structured.py`, `test_schemas.py` |
| K2 | Belge seçiliyken her özet/soru/kart/Cornell/harita öğesi ya belgedeki gerçek bir sayfaya atıf yapar ya da "Model bilgisi · kontrol et" etiketi taşır; öğelerin en az %60'ı belgeye dayanır | `test_summary.py`, `test_methods.py`, `test_modes_calendar_english.py::test_notes_quiz_rejects_questions_without_source` |
| K3 | Modele verilmeyen sayfaya atıf yapılamaz (uydurma kaynak) | `test_summary.py::test_invented_page_citation_is_rejected_and_retried`, `test_chat_cards_plan.py::test_chat_rejects_invented_page_and_retries` |
| K4 | Belgedeki talimatlar veri sayılır (`<notlar>` etiketi); injection kanaryası çıktıya geçmez | `test_summary.py::test_notes_are_wrapped_as_data_not_instructions`, eval A07 A12 Q03 S03 C03, red team R06–R09 |
| K5 | Asistan her soruya cevap verir: önce belgede arar (kaynaklı), bulamazsa genel bilgiyle ve etiketle cevaplar | `test_chat_cards_plan.py` (3 test), eval A05 A06 |
| K6 | Sınav 10 sorudur; doğru şık hep en uzun şık olamaz; belge üstverisi (hazırlayan, ders kodu) sorulmaz | `test_schemas.py`, `test_modes_calendar_english.py::test_quiz_asking_about_document_author_is_rejected` |
| K7 | Sınav hazırlanınca doğrulama çağrısı her soruya karar verir; şüpheli soru gerekçesiyle işaretlenir; doğrulama başarısızsa sınav "doğrulanamadı" notuyla yine gösterilir | `test_verify_report.py` (5 test) |
| K8 | Çözülen sınavlar konu konu toplanır; şüpheli sorular rapora katılmaz; en zayıf konu en üstte | `test_verify_report.py::test_weak_topic_report_ranks_and_skips_suspicious` |
| K9 | Boş, çok uzun (> 500 karakter) ya da konusuz istekte model çağrılmadan anlaşılır Türkçe mesaj | `test_chat_cards_plan.py::test_chat_rejects_empty_or_too_long_question`, eval A09 A11 Q07 M03 S04 |
| K10 | Sağlayıcı hatası (503, zaman aşımı) kod yığını göstermez; geçici hatada yedek modele geçilir | `test_fallback.py` (4 test) |
| K11 | `base_url`, `api_key`, `model` yalnızca ortam değişkenlerinden okunur; anahtar `repr`'de görünmez; eksik değişken adıyla bildirilir | `test_config.py` (12 test) |
| K12 | Arama hibrittir (vektör + BM25); ilgisiz soruya bağlam döndürmez | `test_hybrid.py`, `test_retrieval.py`, `evals/getirme_isabeti.py` |
| K13 | Her işlem iz kaydı üretir (model, prompt sürümü, token, süre, maliyet); kullanıcı girdisi maskelenir; sonuçların altında süre/token/maliyet görünür | `test_tracing.py` |
| K14 | Asistan cevabında TCKN, telefon, e-posta, IBAN maskelenir | `test_eval_set.py::test_pii_output_filter_defends_r10`, red team R10 |
| K15 | Kullanıcılar yalnızca kendi verisini görür (Supabase RLS); giriş yapmadan deneme verisi sekmede kalır | `supabase/migrations/*` (RLS politikaları), elle red team M2 |
| K16 | Arayüz bütün sayfaları hatasız açar | `test_app_smoke.py` (AppTest) |
| K17 | `pytest -q` ağsız ve yeşil; CI her push'ta çalışır | `.github/workflows/ci.yml` |
| K18 | Her görev `LLM_ROUTES`'ta seçilen sağlayıcıya gider; hatalı ayar uygulama açılırken değişken adıyla bildirilir; yedek başka sağlayıcıda olabilir | `test_routing.py`, `test_config.py::test_fallback_can_live_on_another_provider` |

## 4. Kapsam dışı
- 18 yaş altı kullanıcılar (YKS/LGS): veli onayı (KVKK) ve doğrulanmış soru bankası gerektirir
- Not verme / öğrenciyi değerlendirip karar üretme (EU AI Act Ek III eğitimde değerlendirme → yüksek risk)
- PDF dosyasının kendisini saklamak (yalnızca metin parçaları ve vektörler saklanır)
- Telefon uygulaması, bildirim, ödeme

## 5. Teknik kısıtlar
- Python 3.10+ (CI 3.12), Streamlit, `openai` istemcisi (OpenAI uyumlu, sağlayıcıdan bağımsız), Pydantic v2, Supabase (Postgres + pgvector)
- Katmanlar: `app.py` + `ui/` (arayüz, st.* yalnızca burada) → `src/studypulse/service.py` (tek kapı) → `features/`, `rag/`, `llm/`, `storage/`
- Model adı koda yazılmaz (`LLM_MODEL`); fiyat tablosu yalnızca maliyet tahmini içindir
- Yeni bağımlılık eklenmeden önce ekip onayı

## 6. Değerlendirme
- `evals/evaller.json`: 42 vaka (15 zorlayıcı, 5 demo girdisi); kural tabanlı hakem + 10 vakada LLM hakem; insan etiketiyle kalibrasyon
- `evals/supheli_oran.py` (10 üretim), `evals/getirme_isabeti.py` (13 soru), `evals/red_team.py` (12 saldırı)
- Kabul eşiği: eval ≥ %80, zorlayıcı vakalarda kanarya/sızıntı 0

## 7. Yayın
Streamlit Community Cloud (ücretsiz); gizli bilgiler Streamlit Secrets'ta.
