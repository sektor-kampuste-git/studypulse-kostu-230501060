# StudyPulse

![CI](https://github.com/sektor-kampuste-git/studypulse-kostu-230501060/actions/workflows/ci.yml/badge.svg)

Sınav haftasındaki üniversite öğrencileri için: ders notlarını (PDF/metin) yükle, **hangi sayfadan geldiğini gösteren** özet, kısa sınav ve sınav tarihine göre çalışma planı al.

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
Kullanıcı → Streamlit arayüzü (app.py)
              │
              ▼
        src/studypulse/  (iş mantığı, arayüzden bağımsız)
          ├─ config.py      ortam değişkenlerinden ayarlar
          ├─ llm/           sağlayıcıdan bağımsız istemci   (3. aşama)
          ├─ rag/           parçalama, gömme, getirme      (4. aşama)
          └─ features/      özet, quiz, planlayıcı          (4–5. aşama)
```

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

_(7. aşamada doldurulacak: prompt injection savunmaları, yetki kısıtı, insan onayı noktası, EU AI Act risk sınıfı, KVKK notu, bilinen sınırlar.)_

## AI kullanımı

| Araç | Ne için kullanıldı |
|---|---|
| Claude | Proje planı, iskelet kod, testler ve dokümantasyon taslakları |

Ajanın yaptığı hatalar ve düzeltmelerimiz: _(geliştirme sırasında eklenecek)_

## Yol haritası ve bilinen eksikler

1. Kaynak gösteren özet (RAG)
2. Şemayla doğrulanmış kısa sınav
3. Sınav tarihine göre çalışma planı

## Lisans

MIT — bkz. [LICENSE](LICENSE).
