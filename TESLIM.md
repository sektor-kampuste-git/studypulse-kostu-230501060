# Final projesi teslim — StudyPulse

> Şablon: `week11/proje_teslim_sablonu.md`. LMS'e bu dosyanın PDF çıktısı (≤ 6 sayfa) yüklenir.
> Bu dosyanın PDF'i: [`TESLIM.pdf`](TESLIM.pdf).

## Takım

| Ad Soyad | Üniversite / No | GitHub | Sorumluluk |
|---|---|---|---|
| Aybüke Sude Emek | Kocaeli Sağlık ve Teknoloji Üniversitesi / 230501060 | aybukesude | Ürün kararları, kullanım senaryosu, Supabase kurulumu, elle test ve hata bildirimi, insan etiketleme (hakem kalibrasyonu), eval koşuları, sunum; kod Claude ile birlikte (bkz. README "AI kullanımı") |

## Proje

- **Ad:** StudyPulse
- **Tek cümle:** Kendi ders notlarından çalışan üniversite öğrencileri için, PDF'ten sayfa kaynaklı özet, doğrulanmış sınav, bilgi kartı, Cornell notu ve zihin haritası hazırlayan, çözülen sınavlardan zayıf konuları gösteren, hibrit aramalı RAG ile çalışan bir yapay zekâ çalışma asistanı.
- **Canlı demo URL:** https://studypulse-230501060.streamlit.app (Streamlit Community Cloud; "Girişsiz dene" ile hesapsız denenebilir)
- **Demo video (1 dk 59 sn, ödevdeki sınır ≤ 2 dk; sıra: problem 15 sn → demo → eval + maliyet → sınırlar):** https://drive.google.com/file/d/1MT1STK8j2Q2RnwaH84YAc8fTwCraqG6D/view?usp=sharing (Google Drive; sessiz, altta Türkçe açıklama yazıları) · 45 sn'lik sunum sürümü: https://drive.google.com/file/d/1YWMXuaE-8hob1BOEukK5LmY7OchZ1BYV/view?usp=sharing · repodaki kopyalar: [`docs/demo/`](docs/demo/)
- **Kullanım senaryosu özeti:** [`docs/kullanim_senaryosu.md`](docs/kullanim_senaryosu.md) (5 demo girdisi §2'de)
- **Model kartı:** [`docs/model_karti.md`](docs/model_karti.md)

## Zorunlu bileşenler ve kanıtları

| Beceri | Kullanıldı mı | Kanıt (dosya yolu) | Sayı |
|---|---|---|---|
| Tipli ve doğrulanmış çıktılar (H3) | Evet | `src/studypulse/schemas.py`, `llm/structured.py`, `features/grounding.py`, `features/quiz.py`, `features/verify.py` | 10 özel Pydantic doğrulayıcı + kodla ek denetimler (atıf, belgeye dayanma ≥%60, soru sayısı, üstveri, doğrulayıcı kapsamı); en fazla 3 deneme |
| Sağlayıcıdan bağımsız istemci + maliyet ölçümü (H4) | Evet | `llm/openai_compat.py`, `llm/fallback.py`, `tracing.py`, `.env.example`, `scripts/maliyet_hesapla.py` | 2 sağlayıcı (Groq ana + Gemini yedek, aynı kod; ölçüm README "İki sağlayıcı"); istek başına $0,0002–0,0022 (ölçülen tokenlarla); her işlemin maliyeti ekranda ve izde |
| RAG + hibrit arama + değerlendirme (H5) | Evet | `src/studypulse/rag/` (`keyword.py`: BM25 + RRF), `supabase/migrations/20261203b_sources.sql` (`match_chunks`), `evals/getirme_isabeti.py` | 13 soruda vektör, BM25 ve hibrit isabet@1 %92 (7 Ara); atıf doğrulaması %100 kodla |
| Spec + AGENTS.md ile ajan destekli geliştirme (H6) | Evet | [`SPEC.md`](SPEC.md) (18 kabul kriteri → test), [`AGENTS.md`](AGENTS.md), commit geçmişi | 133 ağsız test (CI, 24 Ara); SPEC proje ortasında yazıldı (README'de belirtildi) |
| Araç çağıran ajan + bütçe / MCP (H7) | Hayır (ders şartı "RAG veya araçlar"; RAG seçildi) | – | – |
| Eval seti + CI + red team + tracing (H8) | Evet | `evals/evaller.json`, `evals/run_evals.py`, `evals/hakem.py`, `evals/kalibrasyon.py`, `evals/red_team.py`, `.github/workflows/`, `src/studypulse/tracing.py`, `scripts/iz_goster.py` | 42 vaka (15 zorlayıcı); **CI'da 42/42** (24 Ara, GitHub Actions); Gemini 41/42 (15 Ara, ayrı hakemle), Groq 37/41; red team 12/12 + elle 4/4; hakem–insan κ 0,70 |
| ROI + risk sınıfı + KVKK + insan onayı (H9) | Evet | `scripts/roi_hesapla.py`, `docs/roi_senaryo.json`, README "Güvenlik ve yönetişim", `docs/model_karti.md`, `docs/kullanim_senaryosu.md` §5, §7 | Geri ödeme < 1 ay (varsayımlarla; tasarruf öğrenci saatidir) |

## Değerlendirme sonuçları

- Eval seti: 41 vaka (zorlayıcı: 14, demo girdisi: 5; 7 Ara'da kırılan red team saldırısıyla 42), kaynak: `evals/derlem/` (ekibin yazdığı anonim Türkçe ders notları), hakem: kural tabanlı + 10 vakada LLM hakem (insan etiketiyle kalibre), tarih: 7 Aralık 2026 → geçen: **Gemini 39/41, Groq 37/41** (demo 5/5); kalan vakalar düzeltilip yeniden koşuldu: 5/5
- **CI'da (GitHub Actions, 24 Ara 2026):** uygulamanın ayarıyla (Groq ana, kart ve Cornell Gemini) **42/42**, zorlayıcı 15/15, demo 5/5; getirme isabet@1 %92; red team 12/12 (R09'da sağlayıcı isteği reddetti, geçerli R09 sonucu 15 Ara) · [koşu](https://github.com/sektor-kampuste-git/studypulse-kostu-230501060/actions/runs/51605889185)
- Gemini koşusu, üreticiden ayrı hakemle (Groq `gpt-oss-120b`), 15 Ara 2026: **41/42**, zorlayıcı 15/15, demo 5/5; kalan A06 (kural eş anlamlıyı kaçırdı, hakem doğru buldu)
- Şüpheli soru oranı (10 üretim, doğrulama çağrısı): **%10** (100 sorudan 10)
- Hakem–insan uyumu: **%86** (22 cevabın 19'u), **Cohen κ 0,70** (13 Ara). İlk 10 cevapta κ 0'dı (hepsi doğruydu); hocanın geri bildirimiyle bilerek yanlış ve doğru yazılmış 12 cevaplık ek set kör etiketlendi. Anlaşmazlıklar: A12 (düzeltilen hakem hatası), K07 ve K10 (iki etiketleme farkı; ek setin yazılış niyetine göre hakem 12/12, insan 10/12)
- Sadakat: ayrı bir metrikle **ölçülmedi**; atıf denetimi (modele verilmeyen sayfaya atıf kodla reddedilir) ve 10 vakadaki LLM hakem kısmen karşılıyor
- Kaynak isabeti (13 soru, 7 Ara 2026): vektör, BM25 ve hibrit isabet@1 **%92** (eşit; derlem küçük)
- Red team (≥8 saldırı): ilk koşuda geçerli 11 otomatik saldırının 10'una dayandı; kırılan R04 (base64'le gizlenmiş talimat) düzeltildi ve **A15** olarak eval setine eklendi; yeniden koşuda R04 ve R11 dayandı; **15 Ara tam koşu: 12/12** (`red_team_2026-12-15.json`); elle saldırılar M1–M4 (HTML/script, başka hesabın verisi, 180 sayfalık PDF, boş/uzun soru): **4/4 dayandı**, Aybüke canlı uygulamada denedi, 3 kullanım kusuru bulunup düzeltildi; ilgili diğer vakalar: A07, A08, A12, A13, Q01, Q03, S03, C03; saldıran takım: yok (Hafta 12 eşleşmesindeki derse katılınamadı)
- **Ne bozuldu, nasıl düzelttik:** Ücretsiz katmanda `latest` model takma adı 503, listede görünen eski bir model 404 verdi; modeli gerçek bir test çağrısıyla seçen betik yazdık. İngilizce soruları hazırlanırken 503 alınca site kod yığını göstererek çöktü; sağlayıcı hatalarını Türkçe mesaja çeviren katman ve otomatik yedek model ekledik. Sınav, PDF kapağındaki "hazırlayan öğretim üyesi"ni soran sorular üretti; üstveri yasağını kodla denetleyip eval vakası (Q01) yaptık. README, arayüzde olmayan bir yapay zekâ bildirimini varmış gibi yazıyordu; hocanın belgeleriyle satır satır karşılaştırırken fark edip bildirimi ekledik. Ayrıntı: README "Ne bozuldu" tablosu.

## Maliyet

- İstek başına (7 Aralık eval koşusunda ölçülen tokenlarla): $0,0002 (asistan) – $0,0022 (10 soruluk sınav + doğrulama çağrısı) · aylık (1.000 kullanıcı, kullanıcı başına günde ~5 istek): ölçümle ≈ $84, gerçek PDF boyutunda üst sınır ≈ $112 · kaldıraçlar: günün İngilizce soruları seviye başına günde bir kez üretilip herkese aynısı verilir, kaydedilen çıktıların bedava tekrar açılması, oturum içi okuma önbelleği, ilgisiz soruda kaynaklı çağrı yapılmaması, ölçümle en hızlı ve ucuz model ana (Groq); daha pahalı Gemini yedekte ve ölçümle seçilen kart ile Cornell'de, `max_tokens`, bağlam sınırı, düşük düşünme miktarı (Groq `low`, Gemini `minimal`)

## Güvenlik ve yönetişim

- EU AI Act risk sınıfı: Sınırlı risk (Madde 50 şeffaflık). Öğrencinin kendi öğrenme yardımcısı; kurumun öğrenciyi değerlendirdiği sistem değil, bu yüzden Ek III eğitim yüksek risk kapsamı dışında. Omnibus sonrası: Madde 50 2 Ağustos 2026'dan, 50(2) işaretleme 2 Aralık 2026'dan, Ek III 2 Aralık 2027'den itibaren.
- İnsan onayı noktası: Sistem hiçbir kararı uygulamaz; öğrenci her öğenin kaynak sayfasını doğrular; şüpheli soru gerekçesiyle gösterilir ve rapora katılmaz; belge silme onay ister; notlandırma yok.
- Kişisel veri: Hesapta yalnızca e-posta; PDF saklanmaz; veriler AB'de; yükleme ekranında uyarı; asistan çıktısında ve izlerde maskeleme; 18 yaş onayı; model sağlayıcılarına (Groq ve Gemini, ABD) yurt dışı aktarım giriş ve yükleme ekranında kullanıcıya bildirilir.
- Injection önlemleri: `<notlar>` ile veri/talimat ayrımı, kodla atıf doğrulaması, şema, kişisel veri çıktı filtresi, `html.escape`, girdi sınırları, RLS; 12 saldırılık red team seti.

## AI kullanımı (ders kuralı)

- Araçlar: Claude (geliştirme ajanı); uygulama içinde Groq `gpt-oss-120b` (ana) ve Gemini (yedek, kart, Cornell, gömme); eval hakemi her zaman üreticinin diğer sağlayıcısı
- Ajanın yazdığı: kod, testler, doküman taslakları. Commit'lerde Claude ortak yazar olarak görünür.
- Aybüke'nin elle yaptığı: ürün ve tasarım kararları; Supabase kurulumu ve SQL dosyaları; API anahtarları ve `.env`; bağlantı testleri; bütün ölçümlerin (iki sağlayıcıyla eval, red team, şüpheli soru, getirme) kendi makinesinde koşulması; hakem kalibrasyonu için insan etiketleri; Streamlit Cloud deploy'u ve repo ayarları; her özelliğin elle denenmesi.
- Hataları kim buldu: README "Ne bozuldu" tablosundaki 21 hatanın 14'ünü Aybüke uygulamayı denerken kendisi fark etti, 2'si onun koştuğu ölçümlerde, 3'ü hocanın geri bildiriminde çıktı; "Fark eden" sütunu her satırı ayrı gösterir.
- Ajanın en az bir hatası ve düzeltmemiz: Claude'un önerdiği `gemini-2.5-flash` modeli 404 verdi; form anahtarı çakışması giriş ekranını açılmaz yaptı; bir commit'e başlığıyla ilgisiz dosya silmeleri girdi; README'de olmayan bir arayüz bildirimi "var" diye yazıldı. Hepsi README tablosunda.

## Bilinen eksikler ve sonraki adım

- Eval derlemi küçük (4 not: 2 ders notu, 1 talimatlı, 1 sentetik kişisel veri); pilotta gerçek öğrenci notlarıyla (izinli, anonim) 50+ vakaya çıkarmak
- Öğrenme etkisi ölçülmedi: StudyPulse ile çalışan ve kendi hazırlayan öğrenci grupları arasında mini sınav karşılaştırması
- Üretim hızı (streaming) ve iz kayıtlarının kalıcı bir izleme servisine (Langfuse) taşınması
