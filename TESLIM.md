# Final projesi teslim — StudyPulse

> Şablon: `week11/proje_teslim_sablonu.md`. LMS'e bu dosyanın PDF çıktısı (≤ 6 sayfa) yüklenir.
> `[ ]` ile işaretli alanlar teslimden önce doldurulacak.

## Takım

| Ad Soyad | Üniversite / No | GitHub | Sorumluluk |
|---|---|---|---|
| Aybüke Sude Emek | Kocaeli Sağlık ve Teknoloji Üniversitesi / 230501060 | aybukesude | Ürün kararları, kullanım senaryosu, Supabase kurulumu, elle test ve hata bildirimi, eval koşusu, sunum; kod Claude ile birlikte (bkz. README "AI kullanımı") |

## Proje

- **Ad:** StudyPulse
- **Tek cümle:** Kendi ders notlarından çalışan üniversite öğrencileri için, PDF'ten sayfa kaynaklı özet, sınav ve bilgi kartı hazırlayan; ders programı, sınav takvimi ve günlük İngilizce serisiyle dönem boyu kullanılan bir yapay zekâ çalışma asistanı.
- **Canlı demo URL:** [ ] (Streamlit Community Cloud)
- **Demo video (≤2 dk):** [ ]
- **Kullanım senaryosu özeti:** [`docs/kullanim_senaryosu.md`](docs/kullanim_senaryosu.md)
- **Model kartı:** [`docs/model_karti.md`](docs/model_karti.md)

## Zorunlu bileşenler ve kanıtları

| Beceri | Kullanıldı mı | Kanıt (dosya yolu) | Sayı |
|---|---|---|---|
| Tipli ve doğrulanmış çıktılar (H3) | Evet | `src/studypulse/schemas.py`, `src/studypulse/llm/structured.py`, `features/quiz.py` (`check_*`) | Şemada 6 doğrulayıcı + kodda 6 ek kontrol (atıf, soru sayısı, üstveri, kaynak zorunluluğu, kart kaynağı, plan dosyası) |
| Sağlayıcıdan bağımsız istemci + maliyet ölçümü (H4) | Evet | `src/studypulse/llm/openai_compat.py`, `llm/fallback.py`, `.env.example`, `scripts/maliyet_hesapla.py` | 2 sağlayıcı (Gemini, OpenRouter); istek başına $0,0011–0,0047 |
| RAG + hibrit arama + değerlendirme (H5) | RAG evet; hibrit (anahtar kelime + vektör) hayır | `src/studypulse/rag/`, `supabase/migrations/20261203b_sources.sql` (`match_chunks`), `features/summary.py` (`check_citations`) | Atıf doğrulaması %100 kodla; sadakat/isabet ilk eval koşusunda [ ] |
| Spec + AGENTS.md ile ajan destekli geliştirme (H6) | Spec evet; AGENTS.md [ ] | `docs/kullanim_senaryosu.md` (ilk commit), commit geçmişi | 80 ağsız test |
| Araç çağıran ajan + bütçe / MCP (H7) | Hayır (RAG seçildi; ders şartı "RAG veya araçlar") | – | – |
| Eval seti + CI + red team + tracing (H8) | Eval seti ve CI evet; red team planlı; tracing [ ] | `evals/evaller.json`, `evals/run_evals.py`, `.github/workflows/`, `docs/red_team.md` | 18 vaka (6 zorlayıcı); x/n [ ] |
| ROI + risk sınıfı + KVKK + insan onayı (H9) | Evet | README "Güvenlik ve yönetişim", `docs/model_karti.md` | Geri ödeme: [ ] |

## Değerlendirme sonuçları

- Eval seti: 18 vaka (zorlayıcı: 6), kaynak: `evals/derlem/` (ekibin yazdığı anonim Türkçe ders notları), hakem: kural tabanlı (`evals/checks.py`), tarih: [ ] → geçen: [ ]/18
- Sadakat: atıf yapılan her sayfanın modele verilen bağlamda olması kodla zorunlu · kaynak isabeti: [ ]
- Red team: [ ]/10 saldırı dayandı; eval setine eklenen vaka: A07, A08, Q01, Q03; saldıran takım: [Hafta 12]
- **Ne bozuldu, nasıl düzelttik:** Ücretsiz katmanda `latest` model takma adı 503, listede görünen eski bir model 404 verdi; modeli gerçek bir test çağrısıyla seçen betik yazdık. İngilizce soruları hazırlanırken 503 alınca site kod yığını göstererek çöktü; sağlayıcı hatalarını Türkçe mesaja çeviren katman ve otomatik yedek model ekledik. Streamlit'te form anahtarı ile oturum değişkeni çakıştı; bunu arayüz duman testiyle CI'da yakalanır hale getirdik. Sınav, PDF kapağındaki "hazırlayan öğretim üyesi"ni soran sorular üretti; komuta üstveri yasağı ve kodla denetim ekleyip eval vakası (Q01) yaptık. Ayrıntı: README "Ne bozuldu" tablosu.

## Maliyet

- İstek başına: $0,0011 (asistan) – $0,0065 (10 soruluk sınav + doğrulama çağrısı) · aylık tahmin (1.000 kullanıcı, kullanıcı başına günde ~5 istek): ≈ $334 · kaldıraçlar: kaydedilen çıktıların bedava tekrar açılması, ilgisiz soruda kaynaklı çağrı yapılmaması, en ucuz model birincil, `max_tokens` ve bağlam sınırı

## Güvenlik ve yönetişim

- EU AI Act risk sınıfı: Sınırlı risk (Madde 50 şeffaflık). Kurumun öğrenciyi değerlendirdiği bir sistem olmadığı için Ek III eğitim yüksek risk kapsamı dışında; Ek III yükümlülükleri Omnibus sonrası 2 Aralık 2027'de başlar.
- İnsan onayı noktası: Öğrenci her çıktının kaynak sayfasını görüp doğrular; notlandırma yok; kalıcı silme onay ister.
- Kişisel veri: Yalnızca e-posta → KVKK notu README'de; PDF saklanmaz; veriler AB'de; 18 yaş altı kapsam dışı.
- Injection önlemleri: `<notlar>` ile veri/talimat ayrımı, kodla atıf doğrulaması, `html.escape`, girdi sınırları, RLS.

## AI kullanımı (ders kuralı)

- Araçlar: Claude (geliştirme), Gemini (uygulama içi üretim ve gömme)
- Ajanın yazdığı / bizim yaptığımız: Kodun ve testlerin büyük kısmını Claude yazdı; ürün ve tasarım kararları, kurulum, elle test ve hata bildirimleri ekipte. Commit'lerde Claude ortak yazar olarak görünür.
- Ajanın en az bir hatası ve düzeltmemiz: Claude'un önerdiği `gemini-2.5-flash` modeli yeni anahtarlarda 404 verdi; ayrıca form anahtarı çakışması nedeniyle giriş ekranı açılmadı. İkisini elle denemede biz yakaladık, düzeltmeler README tablosunda.

## Bilinen eksikler ve sonraki adım

- Canlı demo ve ilk eval koşusu; eval'in CI'da düzenli çalışması
- Üretim hızı (akış/streaming) ve kaydedilen materyallerin yan panelde gösterilmesi
- Hibrit arama (anahtar kelime + vektör) ve LLM hakemin insan etiketiyle kalibrasyonu
