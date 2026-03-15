# ProcureVision MVP

AI destekli satın alma teklif analizi ve karşılaştırma platformu.

## Özellikler

- PDF, Excel, Word teklif dosyalarını yükleme ve ayrıştırma
- Gemini AI ile otomatik teklif verisi çıkarma
- Piyasa istihbaratı (döviz kurları, jeopolitik haberler, emtia fiyatları)
- AI destekli teklif karşılaştırma ve öneri raporu
- Modern koyu tema web arayüzü

## Kurulum

```bash
# 1. Sanal ortam oluştur
python -m venv venv
venv\Scripts\activate

# 2. Bağımlılıkları kur
pip install -r requirements.txt

# 3. .env dosyasını düzenle — API key'leri gir
# GEMINI_API_KEY (zorunlu): https://aistudio.google.com/
# NEWSDATA_API_KEY (opsiyonel): https://newsdata.io/
# COMMODITIES_API_KEY (opsiyonel): https://commodities-api.com/

# 4. Sunucuyu başlat
uvicorn app:app --reload
```

Tarayıcıda: http://localhost:8000

## Vercel Notları (Kalıcı Depolama)

Vercel serverless ortamında dosya sistemi kalıcı değildir. Bu nedenle süreç verileri için harici veritabanı gerekir.

Önerilen: Supabase

Vercel Environment Variables:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `SUPABASE_TABLE` (opsiyonel, varsayılan: `processes`)

Supabase SQL Editor'de bir kez şu tabloyu oluşturun:

```sql
create table if not exists public.processes (
	id text primary key,
	data jsonb not null
);
```

Alternatif olarak Upstash Redis de kullanılabilir:

- `UPSTASH_REDIS_REST_URL`
- `UPSTASH_REDIS_REST_TOKEN`

Bu değerlerden hiçbiri yoksa uygulama Vercel'de süreç oluşturma/yükleme işlemlerini `503` ile durdurur ve net hata mesajı döner.
Yerelde ise otomatik olarak `data/` klasörüne JSON yazıldığı için uygulama kalıcı şekilde çalışır.

## Teknoloji

- **Backend:** FastAPI + Python
- **AI:** Google Gemini (gemini-3.1-flash-lite-preview)
- **Frontend:** HTML/CSS/JS (koyu tema)
- **API'ler:** Yahoo Finance (yfinance), GDELT, NewsData.io, Commodities-API (yedek)
