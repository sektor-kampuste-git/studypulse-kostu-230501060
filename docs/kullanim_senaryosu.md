# Kullanım senaryosu — StudyPulse

> Sürüm 0.3 · 3 Aralık 2026. "(geçici)" işaretli değerler kullanıcı geri bildirimiyle güncellenecek.

## 1. Problem

Üniversite öğrencileri derslerini çoğunlukla hocanın PDF slaytlarından çalışıyor. Bu notlar için hazır soru bankası, özet ya da bilgi kartı yok; öğrenci bunları elle hazırlıyor ya da genel sohbet botlarına soruyor. Genel botlar notun dışına çıkıp uydurabiliyor ve bilginin hangi sayfadan geldiğini göstermiyor. Ayrıca ders programı, sınav tarihleri ve çalışma materyalleri farklı yerlerde dağınık duruyor.

## 2. Kullanıcı

| Alan | Değer |
|---|---|
| Birincil kullanıcı | Kendi ders notlarından sınava hazırlanan üniversite öğrencisi (18+) |
| İkincil | KPSS/ALES gibi sınavlara kendi notuyla hazırlanan yetişkinler |
| Kapsam dışı | 18 yaş altı (YKS/LGS): veli onayı (KVKK) ve doğrulanmış soru bankası gerektirir |
| Sıklık | Dönem boyunca haftada birkaç oturum; İngilizce için her gün (geçici) |
| Bugünkü süre | Bir PDF için özet + 10 soru hazırlamak elle ~1-2 saat (geçici, anketle doğrulanacak) |

## 3. Çözüm

| Özellik | Açıklama | Zorunlu bileşen |
|---|---|---|
| Kitaplığım | PDF/TXT yükle ya da metin yapıştır; ders adı gerekmez, kalıcı saklanır | RAG (pgvector) |
| Özet / Sınav / Kart | Seçili belgeden, sayfa kaynaklı; belgesiz modda sınav ve kart genel bilgiyle (etiketli) | RAG + tipli çıktı |
| Doğrulama çağrısı · Zayıf konularım | Sınavdaki her soru ikinci bir çağrıyla denetlenir, şüpheli soru işaretlenir; çözülen sınavlardan konu konu başarı raporu ve zayıf konudan yeni sınav | Tipli çıktı + doğrulama çağrısı |
| Cornell notu · Zihin haritası | Çalışma yöntemleri: soru/not/özet sayfası (notları gizleyerek kendini test) ve kavram haritası; belgeden kaynaklı ya da konu adından | RAG + tipli çıktı |
| Pomodoro | 25/5 dk odak sayacı, tarayıcıda | – |
| Çalışma planı | Seçilen sınava kadar konuları günlere dağıtır (konular modelden, gün hesabı koddan) | Tipli çıktı |
| Asistan | Önce belgede arar ve kaynak gösterir; belgede yoksa genel bilgiyle cevaplar | RAG + tipli çıktı |
| Ders programı · Sınav takvimi | Haftalık tablo ve kalan gün | – |
| İngilizce alevi | Günde 10 soru, seri takibi | Tipli çıktı |

## 4. Neden kural değil yapay zekâ?

Ders notları serbest metindir; önemli bilgiyi seçmek, iyi çeldirici yazmak ve soruyu anlamak kurallarla yapılamaz. Buna karşın tarih/gün hesabı, seri (alev) hesabı, kaynak doğrulama ve ders programı deterministik işlerdir ve kodla yapılır; modele bırakılmaz.

## 5. Kapsam dışı

- Öğrenci yerine ödev/sınav çözmek, notlandırma ya da kurumsal değerlendirme
- Telif hakkı olan kitapların toplu yüklenmesi
- 18 yaş altı kullanıcılar

## 6. Başarı ölçütü (geçici)

| Ölçüt | Hedef | Nasıl ölçülür |
|---|---|---|
| Eval seti geçme oranı | ≥ %80 | `evals/run_evals.py` |
| Zorlayıcı vakalar (injection, belge dışı soru, üstveri) | ≥ %80 | aynı |
| Atıf yapılan sayfanın gerçekten verilen bağlamda olması | %100 | kodla zorunlu (`check_citations`) |
| Şemaya uymayan çıktının kullanıcıya gösterilmesi | %0 | Pydantic doğrulama + sınırlı yeniden deneme |
