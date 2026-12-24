# Yayına alma: Streamlit Community Cloud (ücretsiz)

Uygulama tek bir `app.py`; Streamlit Community Cloud GitHub reposundan doğrudan çalıştırır.
Anahtarlar koda ya da repoya girmez: Streamlit'in **Secrets** kutusuna yazılır ve uygulamaya
ortam değişkeni olarak gelir (`Settings.from_env` aynı değişkenleri okur).

## Adımlar

| # | Ne yapılır | Nerede |
|---|---|---|
| 1 | GitHub hesabıyla giriş | share.streamlit.io |
| 2 | **Create app** → **Deploy a public app from GitHub** | |
| 3 | Repository: `sektor-kampuste-git/studypulse-kostu-230501060`, Branch: `main`, Main file: `app.py` | |
| 4 | **Advanced settings** → Python 3.12 | |
| 5 | **Secrets** kutusuna aşağıdaki şablonu yapıştır, anahtarları doldur | |
| 6 | **Deploy** → ilk kurulum 2-4 dk | |
| 7 | Uygulama adresini README "Bağlantılar" tablosuna ve GitHub repo "About → Website" alanına yaz | |

## Secrets şablonu (TOML)

Değerler tırnak içinde yazılır. `TRACE_DIR="off"`: bulutta iz dosyası yazılmaz (sunucu diski kalıcı değil).

```toml
LLM_BASE_URL = "https://api.groq.com/openai/v1"
LLM_API_KEY = "gsk_..."
LLM_MODEL = "openai/gpt-oss-120b"
LLM_REASONING_EFFORT = "low"
LLM_FALLBACK_MODEL = "gemini-3.1-flash-lite"
LLM_FALLBACK_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
LLM_FALLBACK_API_KEY = "AIza..."
LLM_FALLBACK_REASONING_EFFORT = "minimal"
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
EMBEDDING_API_KEY = "AIza..."
LLM_MAX_TOKENS = "8192"
LLM_TEMPERATURE = "0.2"
SUPABASE_URL = "https://<proje>.supabase.co"
SUPABASE_KEY = "sb_publishable_..."
TRACE_DIR = "off"
# Görev bazlı yönlendirme (evals/saglayici_karsilastir.py çıktısı, 7 Ara 2026):
LLM_ROUTES = "kart=yedek,cornell=yedek"
```

Supabase'de yalnızca **publishable** anahtar kullanılır; `service_role` / `secret` anahtar hiçbir yere yazılmaz.

## Yayından sonra kontrol

| Kontrol | Beklenen |
|---|---|
| Giriş sayfası açılıyor | Defter örneği ve giriş formu |
| "Girişsiz dene" → bir konu yaz → **Sınav hazırla** | Pencerede 10 soru, altında "Yapay zekâ ile üretildi" satırı |
| Hesap oluştur → PDF yükle → **Özet hazırla** | Sayfa kaynaklı özet; Supabase'de `sources` tablosunda parçalar |
| Uygulama bir süre açılmazsa | Uyur; ölçülen ilk açılış 31,3 sn (15 Ara 2026), README "Sınırlar" |
