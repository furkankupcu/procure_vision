<div align="center">

# ◆ ProcureVision

**Yapay zekâ destekli satın alma teklif analizi ve karşılaştırma platformu**

Tedarikçi tekliflerini (PDF, Excel, Word) yükleyin. ProcureVision verileri çıkarır, piyasa ve firma risk verileriyle birleştirir ve size gerekçeli bir öneri sunar.

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Gemini](https://img.shields.io/badge/Google%20Gemini-AI-8E75B2?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Supabase](https://img.shields.io/badge/Supabase-Depolama-3FCF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![Vercel](https://img.shields.io/badge/Vercel-Uyumlu-000000?logo=vercel&logoColor=white)](https://vercel.com/)

[Özellikler](#-özellikler) · [Kurulum](#-hızlı-başlangıç) · [Mimari](#-mimari) · [API](#-api-uç-noktaları)

<img src="docs/screenshots/analysis.png" alt="ProcureVision analiz ekranı" width="100%">

</div>

---

## ✨ Özellikler

| | Özellik | Açıklama |
|---|---|---|
| 📄 | **Çoklu format desteği** | PDF (metin + tablolar), Excel `.xlsx` (tüm sayfalar) ve Word `.docx` (paragraf + tablolar) tekliflerini sürükle-bırak ile yükleyin. |
| 🤖 | **AI ile veri çıkarma** | Gemini her tekliften firma, ürün kalemleri, birim fiyat, toplam, ödeme, teslimat, garanti ve geçerlilik bilgilerini yapılandırılmış olarak çıkarır. |
| ⚡ | **Yönetici özeti** | Önerilen teklif, kısa gerekçe, kritik uyarı ve alternatif tek kartta özetlenir. |
| 📊 | **Karşılaştırma raporu** | Tüm teklifler TRY karşılıklarıyla yan yana tabloda puanlanır; her firma için güçlü/zayıf yönler, kur, lojistik ve emtia etkisi ayrı ayrı değerlendirilir. |
| 🛡️ | **Firma güven analizi** | Tavily ile şikâyet, dava ve referans aramaları yapılır; Gemini 1–100 arası risk puanı ve “Onay / Beklet / Reddet” tavsiyesi üretir. Riski %50'nin üzerindeki firmalar önerilmez. |
| 🌍 | **Piyasa istihbaratı** | Yahoo Finance'ten güncel döviz kurları ve emtia fiyatları (altın, petrol, bakır, çelik vb.), GDELT'ten jeopolitik ve tedarik zinciri haberleri toplanır. |
| 🔮 | **What-If simülatörü** | “Dolar 45 TL olursa?” veya “Süveyş Kanalı kapanırsa?” gibi senaryolarda teklifler yeniden sıralanır. |
| 🎨 | **Kurumsal arayüz** | Açık ve koyu tema (sistem tercihine uyar), mobil uyumlu düzen, süreç arama ve durum filtresi, Türkçe sayı biçimi. |
| ☁️ | **Esnek depolama** | Yerelde JSON dosyaları; Vercel'de Supabase veya Upstash Redis ile kalıcı depolama. |

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/dashboard.png" alt="Süreç listesi"><p align="center"><sub>Satın alma süreçleri</sub></p></td>
    <td width="50%"><img src="docs/screenshots/offers.png" alt="Teklif detayları"><p align="center"><sub>Teklif detayları (koyu tema)</sub></p></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/trust.png" alt="Güven raporu"><p align="center"><sub>Firma güven raporu</sub></p></td>
    <td width="50%" align="center"><img src="docs/screenshots/mobile.png" alt="Mobil görünüm" width="45%"><p align="center"><sub>Mobil görünüm</sub></p></td>
  </tr>
</table>

> Ekran görüntülerindeki firmalar ve rakamlar örnek verilerdir.

---

## 🚀 Hızlı Başlangıç

### Gereksinimler

- Python **3.11+**
- Bir [Google Gemini API anahtarı](https://aistudio.google.com/) (ücretsiz)

### Kurulum

```bash
git clone https://github.com/furkankupcu/procure_vision.git
cd procure_vision
```

```bash
python -m venv venv
```

Sanal ortamı etkinleştirin. Windows'ta `venv\Scripts\activate`, macOS/Linux'ta:

```bash
source venv/bin/activate
```

```bash
pip install -r requirements.txt
```

`.env.example` dosyasını `.env` olarak kopyalayın ve en azından `GEMINI_API_KEY` değerini girin:

```bash
cp .env.example .env
```

Sunucuyu başlatın:

```bash
uvicorn app:app --reload
```

Tarayıcıda **http://localhost:8000** adresini açın.

### Kullanım

1. **Yeni Süreç** ile süreç adı, bütçe, para birimi ve son tarihi girin.
2. Tedarikçi tekliflerini sürükleyip bırakın (`.pdf`, `.xlsx`, `.docx`, dosya başına en fazla 50 MB).
3. **🤖 AI Analiz Et** butonuna basın. Dosya sayısına göre 30 saniye ile birkaç dakika sürebilir.
4. Sonuçları sekmelerde inceleyin: *Karşılaştırma*, *Teklif Detayları*, *Güven Raporu*, *Piyasa İstihbaratı*, *What-If*.

> **Not:** Eski `.xls` ve `.doc` formatları desteklenmez. Bu dosyaları `.xlsx` / `.docx` olarak kaydedip yükleyin.

---

## ⚙️ Ortam Değişkenleri

| Değişken | Gerekli mi? | Açıklama |
|---|---|---|
| `GEMINI_API_KEY` | ✅ Evet | Veri çıkarma, karşılaştırma, güven skoru ve senaryo analizi. |
| `GEMINI_MODEL` | — | Kullanılacak model (varsayılan: `gemini-3.1-flash-lite-preview`). |
| `TAVILY_API_KEY` | Önerilir | Firma itibar araştırması. Yoksa güven skoru yalnızca teklif verisine dayanır. |
| `COMMODITIES_API_KEY` | — | Yahoo Finance emtia verisi alınamazsa kullanılan yedek kaynak. |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | Vercel'de ✅ | Kalıcı süreç depolama (önerilen). |
| `SUPABASE_TABLE` | — | Tablo adı (varsayılan: `processes`). |
| `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` | — | Supabase'e alternatif kalıcı depolama. |
| `UPLOAD_FOLDER` | — | Yerel yükleme klasörü (varsayılan: `uploads`). |

Döviz kurları (Yahoo Finance, yedek: Frankfurter) ve haberler (GDELT) API anahtarı gerektirmez.

---

## ☁️ Vercel'e Deploy

Projenin herkese açık bir demosu yoktur; uygulamayı yerelde çalıştırabilir ya da kendi Vercel hesabınıza deploy edebilirsiniz. Proje `vercel.json` ile Vercel'in Python çalışma ortamına hazırdır. Serverless ortamda dosya sistemi kalıcı olmadığı için **harici depolama zorunludur**. Hiçbiri tanımlı değilse uygulama süreç oluşturmayı `503` hatası ve açıklayıcı bir mesajla durdurur.

1. Supabase SQL Editor'de tabloyu bir kez oluşturun:

   ```sql
   create table if not exists public.processes (
     id   text primary key,
     data jsonb not null
   );
   ```

2. Vercel → *Settings → Environment Variables* bölümüne `GEMINI_API_KEY`, `SUPABASE_URL` ve `SUPABASE_SERVICE_ROLE_KEY` değerlerini (isteğe bağlı olarak `TAVILY_API_KEY`) ekleyin.
3. Projeyi deploy edin.

> **Zaman aşımı:** Analiz her teklif için birden fazla Gemini çağrısı yapar. Çok sayıda dosyada Vercel fonksiyon süre sınırına takılabilir. Böyle bir durumda arayüz “Sunucu zaman aşımına uğradı” uyarısı gösterir; daha az dosyayla deneyin veya planınızın süre sınırını artırın.

---

## 🧭 Mimari

```mermaid
flowchart LR
    U(["Kullanıcı"]) -->|"PDF / XLSX / DOCX"| FP["file_parser<br/>metin + tablo"]
    FP --> AE["ai_analyzer<br/>Aşama 1: veri çıkarma"]
    AE --> IS["intel_service<br/>kur · emtia · haber"]
    AE --> TS["trust_service<br/>itibar + risk puanı"]
    IS --> CR["ai_analyzer<br/>Aşama 2: karşılaştırma & öneri"]
    TS --> CR
    CR --> UI[["Rapor & Yönetici Özeti"]]
    AE --> WI["whatif_service<br/>kur / lojistik senaryoları"]

    IS -.-> YF[("Yahoo Finance")]
    IS -.-> GD[("GDELT")]
    TS -.-> TV[("Tavily")]
    AE & CR & TS & WI -.-> GM[("Google Gemini")]
    PM["process_manager"] -.-> DB[("Supabase / Redis / JSON")]
```

### Proje Yapısı

```text
procure_vision/
├── app.py                   # FastAPI uygulaması: sayfalar ve API uç noktaları
├── config.py                # Ortam değişkenleri ve ayarlar
├── services/
│   ├── gemini.py            # Ortak Gemini client'ı, JSON ayrıştırma, sayı normalizasyonu
│   ├── file_parser.py       # PDF / Excel / Word → metin
│   ├── ai_analyzer.py       # Teklif verisi çıkarma + karşılaştırma raporu
│   ├── intel_service.py     # Döviz, emtia ve jeopolitik haber verileri
│   ├── trust_service.py     # Tavily araması + Gemini risk skorlaması
│   ├── whatif_service.py    # Kur ve lojistik senaryo simülasyonu
│   └── process_manager.py   # Süreç CRUD (Supabase → Redis → JSON)
├── templates/               # Jinja2 şablonları (+ _icons.html SVG ikon seti)
├── static/                  # CSS (açık/koyu kurumsal tema) ve JavaScript
├── docs/screenshots/        # README görselleri
├── requirements.txt
├── vercel.json
└── .env.example
```

---

## 🔌 API Uç Noktaları

| Metot | Yol | Açıklama |
|---|---|---|
| `GET` | `/` | Süreç listesi |
| `GET` / `POST` | `/process/new` | Süreç oluşturma formu / süreç oluştur |
| `GET` | `/process/{id}` | Süreç detayı ve analiz sonuçları |
| `POST` | `/api/upload/{id}` | Teklif dosyası yükle (`multipart/form-data`, alan adı `files`) |
| `DELETE` | `/api/file/{id}/{file_id}` | Dosyayı süreçten sil |
| `POST` | `/api/analyze/{id}` | Tam analizi başlat |
| `GET` | `/api/status/{id}` | Süreç durumu |
| `GET` | `/api/result/{id}` | Analiz sonucunu JSON olarak al |
| `DELETE` | `/api/process/{id}` | Süreci ve dosyalarını sil |
| `POST` | `/api/whatif/{id}/currency` | `{"senaryo_currency": "USD", "senaryo_rate": 45}` |
| `POST` | `/api/whatif/{id}/logistics` | `{"senaryo_aciklama": "Süveyş Kanalı kapanırsa"}` |

FastAPI'nin otomatik dokümantasyonu: **http://localhost:8000/docs**

---

## 🛠️ Teknoloji Yığını

- **Backend:** FastAPI, Uvicorn, Jinja2
- **Yapay zekâ:** Google Gemini (`google-genai`)
- **Belge işleme:** pdfplumber, openpyxl, python-docx
- **Veri kaynakları:** Yahoo Finance (`yfinance`), Frankfurter, GDELT, Tavily, Commodities-API
- **Depolama:** Supabase (PostgREST), Upstash Redis veya yerel JSON
- **Frontend:** HTML, CSS ve vanilla JS; IBM Plex Sans yazı tipi, [Lucide](https://lucide.dev) ikonları, Markdown için marked, HTML temizleme için DOMPurify

---

## 🎨 Marka Renklerini Uyarlama

Tüm renkler `static/css/style.css` dosyasının başındaki değişkenlerde tanımlıdır. Kendi kurumsal renklerinizi kullanmak için açık tema (`:root`) ve koyu tema (`:root[data-theme="dark"]`) bloklarındaki **Marka** değerlerini değiştirmeniz yeterlidir:

```css
--brand: #0b57a4;        /* Ana renk: butonlar, bağlantılar, vurgular */
--brand-hover: #094a8b;
--brand-soft: #e8f0fa;   /* Açık arka plan tonları */
--navy: #0b1f3a;         /* Kenar çubuğu */
```

## ⚠️ Sorumluluk Reddi

ProcureVision karar destek aracıdır. AI çıktıları ve risk puanları hatalı veya eksik olabilir. Satın alma kararlarından önce teklif belgelerini ve tedarikçi bilgilerini mutlaka kendiniz doğrulayın.

## 👥 Katkıda Bulunanlar

- [@furkankupcu](https://github.com/furkankupcu)
- [@cihangiryaman](https://github.com/cihangiryaman)
- [@Shamsiaa](https://github.com/Shamsiaa)
