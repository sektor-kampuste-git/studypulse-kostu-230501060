# AGENTS.md — bu repoda çalışan kodlama ajanları için kurallar

> Ders reposu `week6/AGENTS.md`'den uyarlandı. Bu projede ajan olarak Claude (Anthropic) kullanıldı; ayrıntı README → "AI kullanımı".

## Proje
- Python 3.10+ (CI 3.12) · Streamlit · `openai` istemcisi (OpenAI uyumlu, sağlayıcıdan bağımsız) · Pydantic v2 · Supabase (pgvector)
- Düzen: `app.py` + `ui/` (arayüz, `st.*` yalnızca burada) · `src/studypulse/` (iş mantığı, `st.*` YOK) · `tests/` (ağsız) · `evals/` (gerçek modelle ölçüm)
- Spec: `SPEC.md`: kabul kriterleri numaralıdır (K1…); kriteri etkileyen her değişiklik ilgili testi de ekler

## Yapılacaklar
- Değişiklikten önce planı kısa maddelerle yaz; ürün kararını ekip verir
- Her kabul kriteri için en az bir test; `pytest -q` yeşil olmadan "bitti" deme
- Model çağrıları yalnızca `llm/` üzerinden; testlerde `tests/conftest.py`'deki `FakeLLM` / `FakeEmbedder`
- Model çıktısı her zaman bir şemadan geçer (`llm.structured.generate_structured`)
- Hata mesajları Türkçe ve anlaşılır; kod yığını arayüze sızmaz
- Commit öncesi `git diff --cached --stat` ile içeriği başlıkla karşılaştır; bir commit = bir konu
- Commit biçimi: `feat: …`, `fix: …`, `docs: …`, `test: …`, `ci: …`

## Yapılmayacaklar
- `.env`, `secrets.toml`, API anahtarı ya da token'ı hiçbir dosyaya yazma, loglama, commit'leme; Supabase'de yalnızca publishable anahtar
- Model adını koda sabitleme (`LLM_MODEL`)
- Yeni bağımlılık eklemeden önce sor
- Testi geçirmek için testi silme ya da `skip` etme
- `main` geçmişini yeniden yazma (force push yok)
- Gerçek kişisel veriyi (isim, TCKN, telefon) test/eval dosyalarına koyma; sentetik kullan

## Bittiğinde
- `pytest -q` çıktısını göster, değişen dosyaları listele
- Ajanın yaptığı hata varsa README → "Ne bozuldu, nasıl düzelttik" tablosuna ekle
