# Kullanım senaryosu — StudyPulse

> Durum: **taslak v0.1** (3 Aralık 2026). "(geçici)" işaretli maddeler veri toplandıkça güncellenecek.

## 1. Problem

Üniversite öğrencileri sınav haftasında slayt ve PDF ders notlarından özet çıkarmak, kendini test etmek ve kalan günlere konu dağıtmak için saatler harcıyor. Genel sohbet botları notun dışına çıkıp uydurabiliyor ve bilginin hangi slayttan geldiğini göstermiyor.

## 2. Kullanıcı

| Alan | Değer |
|---|---|
| Birincil kullanıcı | Türkçe ders materyaliyle çalışan lisans öğrencisi |
| Sıklık | Dönemde 2–3 sınav haftası, haftada birkaç oturum (geçici) |
| Bugünkü süre | Bir ders için özet + soru hazırlama: ~2–3 saat (geçici, anketle doğrulanacak) |

## 3. Çözüm (kapsam)

| Özellik | Açıklama | Zorunlu bileşen |
|---|---|---|
| Kaynak gösteren özet | Yüklenen nottan özet; her madde dosya ve sayfa atfıyla | RAG |
| Kısa sınav | Çoktan seçmeli sorular, şemayla doğrulanmış | Tipli çıktı |
| Çalışma planı | Sınav tarihine göre konuları günlere dağıtır | – |
| Farklılaştırıcılar | Zayıf konu haritası, yanlışları tekrar (geçici, 5. aşamada seçilecek) | – |

## 4. Neden kural değil yapay zeka?

Ders notları serbest metindir; hangi cümlenin önemli olduğunu ve iyi bir çeldiricinin ne olduğunu kurallarla belirlemek mümkün değildir. Buna karşın planlayıcıdaki gün hesabı gibi deterministik işler kodla yapılır, modele bırakılmaz.

## 5. Kapsam dışı

- Not yazma ya da notlandırma (öğrenci yerine sınav çözmek)
- Telif hakkı olan kitapların toplu yüklenmesi
- Kişisel veri işleme (hesap/kimlik bilgisi tutulmaz)

## 6. Başarı ölçütü (geçici)

| Ölçüt | Hedef |
|---|---|
| Özet maddelerinin doğru kaynağa atfı | ≥ %90 |
| Şemaya uymayan quiz çıktısı | %0 (doğrulayıcı reddeder, yeniden denenir) |
| Notta olmayan soruya "notlarda yok" deme | ≥ %80 |
