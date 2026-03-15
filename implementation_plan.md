# ProcureVision MVP — Implementation Plan

Satın alma süreçlerinde gelen teklifleri (PDF, Excel, Word) analiz eden, karşılaştırma tablosu oluşturan ve AI destekli en uygun teklif önerisini sunan bir web uygulaması.

## User Review Required

> [!IMPORTANT]
> **Gemini API Key gerekli.** AI analiz için Google Gemini (`gemini-3.1-flash-lite-preview`) kullanılacak. [Google AI Studio](https://aistudio.google.com/) üzerinden ücretsiz API key alınmalıdır.

> [!NOTE]
> **Ücretsiz API'ler:**
> - **Döviz kuru:** [Yahoo Finance](https://finance.yahoo.com) — API key gerektirmez, gerçek zamanlı veriler, 150+ para birimi
> - **AI:** Google Gemini free tier — günlük 1500 istek (MVP için yeterli)

---

## Mimari Genel Bakış

```
┌─────────────────────────────────────────────┐
│              FRONTEND (HTML/CSS/JS)          │
│  ┌──────────┐ ┌──────────┐ ┌──────────────┐ │
│  │ Süreç    │ │ Dosya    │ │ Sonuç &      │ │
│  │ Oluştur  │ │ Yükle    │ │ Karşılaştır  │ │
│  └────┬─────┘ └────┬─────┘ └──────┬───────┘ │
└───────┼─────────────┼──────────────┼─────────┘
        │             │              │
┌───────▼─────────────▼──────────────▼─────────┐
│             BACKEND (FastAPI/Python)           │
│  ┌──────────────────────────────────────────┐ │
│  │  Routes: /api/process, /api/upload,      │ │
│  │          /api/analyze, /api/result       │ │
│  ├──────────────────────────────────────────┤ │
│  │  Services:                               │ │
│  │  ├── FileParser (PDF/Excel/Word → text)  │ │
│  │  ├── AIAnalyzer (Gemini 3.1 Flash Lite)   │ │
│  │  ├── IntelService (Piyasa İstihbaratı)   │ │
│  │  │   ├─ Döviz (Yahoo Finance)          │ │
│  │  │   ├─ Haberler (GDELT + NewsData.io)  │ │
│  │  │   └─ Emtia (Commodities-API)        │ │
│  │  └── ProcessManager (In-memory store)    │ │
│  └──────────────────────────────────────────┘ │
└──────────────────────────────────────────────┘
```

---

## Proposed Changes

### 1. Proje Yapısı

```
ProcureVision/
├── app.py                    # FastAPI ana uygulama
├── config.py                 # Konfigürasyon (API keys vs.)
├── requirements.txt          # Python bağımlılıkları
├── .env                      # Ortam değişkenleri (API keys)
├── services/
│   ├── __init__.py
│   ├── file_parser.py        # PDF/Excel/Word ayrıştırma
│   ├── ai_analyzer.py        # Gemini AI entegrasyonu
│   ├── intel_service.py      # Piyasa istihbaratı (döviz, haber, emtia)
│   └── process_manager.py    # Süreç yönetimi (in-memory)
├── templates/
│   ├── base.html             # Ana layout
│   ├── index.html            # Ana sayfa
│   ├── process.html          # Süreç detay/analiz sayfası
│   └── components/
│       ├── upload_modal.html # Dosya yükleme bileşeni
│       └── result_card.html  # Sonuç kartı bileşeni
├── static/
│   ├── css/
│   │   └── style.css         # Ana stil dosyası
│   └── js/
│       └── app.js            # Frontend JS mantığı
├── uploads/                  # Yüklenen dosyalar (geçici)
└── setup.md                  # Proje açıklaması
```

---

### 2. Backend — FastAPI Uygulaması

#### [NEW] [app.py](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/app.py)

FastAPI ana uygulama. Jinja2 template'leri + async API endpoint'leri:

| Endpoint | Method | Açıklama |
|---|---|---|
| `/` | GET | Ana sayfa — aktif süreçleri listeler |
| `/process/new` | GET/POST | Yeni süreç oluşturma formu |
| `/process/{id}` | GET | Süreç detay sayfası |
| `/api/upload/{process_id}` | POST | Dosya yükleme (UploadFile) |
| `/api/analyze/{process_id}` | POST | AI analiz tetikleme (async) |
| `/api/status/{process_id}` | GET | Analiz durumu sorgulama |

#### [NEW] [config.py](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/config.py)

Ortam değişkenlerinden konfigürasyon yükleme (`GEMINI_API_KEY`, `UPLOAD_FOLDER` vb.)

---

### 3. Backend — Doküman Ayrıştırma

#### [NEW] [services/file_parser.py](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/services/file_parser.py)

Her dosya formatı için ayrıştırıcı:

| Format | Kütüphane | Çıktı |
|---|---|---|
| PDF | `pdfplumber` | Sayfa bazlı text + tablolar |
| Excel | `openpyxl` | Hücre bazlı veri (her sheet) |
| Word | `python-docx` | Paragraf + tablo verisi |

**Akış:** Dosya → Raw Text/Tablo → Yapılandırılmış metin bloğu (AI'a gönderilmek üzere)

---

### 4. Backend — AI Analiz Pipeline

#### [NEW] [services/ai_analyzer.py](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/services/ai_analyzer.py)

İki aşamalı AI analiz:

**Aşama 1 — Veri Çıkarma (Extraction):**
Her teklif dosyasından yapılandırılmış veri çıkarma. Gemini'ye gönderilecek prompt:
```
Bu bir teklif dosyasıdır. Aşağıdaki bilgileri JSON formatında çıkar:
- firma_adi, konum, iletisim
- urunler: [{ad, birim_fiyat, miktar, toplam, para_birimi}]
- toplam_fiyat, para_birimi
- odeme_kosullari, teslimat_suresi
- garanti_sartlari
- ozel_notlar
```

**Aşama 2 — Karşılaştırma & Öneri:**
Tüm teklifler çıkarıldıktan sonra **istihbarat verileriyle zenginleştirilmiş** karşılaştırmalı analiz:
```
Bu teklifleri karşılaştır. Aşağıdaki piyasa verileri ve güncel istihbaratı dikkate al:

[PİYASA VERİLERİ: Döviz kurları, emtia fiyatları, bölgesel haberler buraya enjekte edilir]

Değerlendirme kriterleri:
- Fiyat (kur dönüşümü yapılmış hali)
- Teslimat süresi + lojistik riskleri (rota güvenliği, boğaz/kanal durumu)
- Tedarikçi bölgesi riskleri (savaş, yaptırım, istikrarsızlık)
- Ödeme koşulları
- Emtia fiyat trendleri (teklifteki malzeme fiyatları yükseliyorsa uyar)
- Garanti ve ek hizmetler

En uygun teklifi öner, detaylı gerekçeleriyle açıkla.
```

---

### 5. Backend — Piyasa İstihbarat Servisi (🌍 Market Intelligence)

#### [NEW] [services/intel_service.py](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/services/intel_service.py)

Teklif analizine bölgesel, ekonomik ve jeopolitik bağlam kazandıran istihbarat katmanı.
4 farklı ücretsiz API’den veri toplanır ve AI’a analiz bağlamı olarak sunulur.

| Kaynak | API | Ücretsiz Limit | API Key | Veri |
|---|---|---|---|---|
| **Döviz Kuru** | [Yahoo Finance](https://finance.yahoo.com) | Sınırsız | ✗ Gerekmez | Gerçek zamanlı veriler, 150+ para birimi |
| **Jeopolitik Haberler** | [GDELT API](https://www.gdeltproject.org/) | Sınırsız | ✗ Gerekmez | Dünya çapında olay/haber takibi, bölgesel risk |
| **Bölgesel Haberler** | [NewsData.io](https://newsdata.io/) | 200 istek/gün | ✓ Ücretsiz key | Ülke/kategori bazında haber, Türkçe destek |
| **Emtia Fiyatları** | [Commodities-API](https://commodities-api.com/) | 100 istek/ay | ✓ Ücretsiz key | 600+ emtia (metal, petrol, tarım) |

**Veri Toplama Akışı:**
```
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│ Yahoo Finance  │  │   GDELT API    │  │  NewsData.io   │  │ Commodities   │
│     Döviz       │  │   Jeopolitik   │  │  Bölgesel      │  │     Emtia      │
└────────┬────────┘  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘
         └──────────┴──────────┼──────────┘
                          ┌────┴─────────────┐
                          │  IntelService      │
                          │  (cache + birleştir) │
                          └─────────┬─────────┘
                                  │
                          ┌───────┴──────────┐
                          │  Gemini AI Analiz   │
                          │  (Karşılaştırma +    │
                          │   Öneri Raporu)     │
                          └──────────────────┘
```

**Örnek İstihbarat Çıktısı (AI’a gönderilen):**
```json
{
  "exchange_rates": {
    "base": "TRY",
    "rates": {"USD": 0.028, "EUR": 0.026, "GBP": 0.022},
    "date": "2026-03-14"
  },
  "geopolitical_alerts": [
    {
      "region": "Orta Doğu",
      "summary": "Hürmüz Boğazı’nda artan gerilim — deniz taşımacılığı risk altında",
      "impact": "Teslimat sürelerinde 10-14 gün artış beklenebilir",
      "source": "GDELT"
    },
    {
      "region": "Kızıldeniz",
      "summary": "Süveyş Kanalı geçiş hacmi %42 düştü",
      "impact": "Avrupa-Asya rotalarında navlun maliyeti 2x arttı",
      "source": "GDELT"
    }
  ],
  "regional_news": [
    {
      "title": "İran’da yeni ticaret yaptırımları",
      "country": "IR",
      "category": "business",
      "source": "NewsData.io"
    }
  ],
  "commodity_prices": {
    "steel": {"price": 620, "unit": "USD/ton", "change_30d": "+8.2%"},
    "copper": {"price": 9450, "unit": "USD/ton", "change_30d": "-2.1%"},
    "brent_oil": {"price": 82.3, "unit": "USD/barrel", "change_30d": "+5.4%"}
  }
}
```

Bu veriler AI’ın karşılaştırma aşamasında kullanılır:
- İran’dan gelen teklif varsa → yaptırım ve lojistik riski uyarısı
- Farklı para biriminde teklif → güncel kur ile TL karşılaştırma
- Çelik/metal içeren teklif → emtia fiyat trendi değerlendirmesi
- Deniz yolu ile taşınacak ürün → rota risk analizi

#### [NEW] [services/process_manager.py](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/services/process_manager.py)

In-memory süreç yönetimi (Python dict). Her süreç:
```python
{
    "id": "uuid",
    "name": "Ofis Mobilyası Alımı",
    "deadline": "2026-04-01",
    "budget": 500000,
    "budget_currency": "TRY",
    "description": "...",
    "status": "draft|analyzing|completed",
    "files": [...],           # Yüklenen dosya bilgileri
    "extractions": [...],     # AI çıkarma sonuçları
    "comparison": {...},      # Karşılaştırma tablosu
    "recommendation": "..."   # AI önerisi
}
```

---

### 6. Frontend

#### [NEW] [templates/base.html](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/templates/base.html)

Koyu tema, modern layout. Sidebar + içerik alanı.

#### [NEW] [templates/index.html](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/templates/index.html)

- Süreç kartları listesi
- "Yeni Süreç" butonu

#### [NEW] [templates/process.html](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/templates/process.html)

Süreç detay sayfası — 3 bölüm:

| Bölüm | İçerik |
|---|---|
| **Dosyalar** | Yüklenen dosya listesi + sürükle-bırak yükleme |
| **Karşılaştırma** | AI tarafından oluşturulan teklif karşılaştırma tablosu |
| **Öneri** | AI'ın detaylı analiz ve öneri raporu |

#### [NEW] [static/css/style.css](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/static/css/style.css)

Koyu tema tasarım:
- Koyu arka plan (`#0f172a`), cam efekti (glassmorphism) kartlar
- Gradient aksan renkleri (mavi-mor)
- Responsive tablo tasarımı
- Dosya yükleme drag & drop alanı
- Animasyonlu durum göstergeleri

#### [NEW] [static/js/app.js](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/static/js/app.js)

- Dosya yükleme (drag & drop + file input)
- Analiz tetikleme ve progress tracking
- AJAX ile dinamik içerik güncelleme

---

### 7. Bağımlılıklar

#### [NEW] [requirements.txt](file:///c:/Users/furka/OneDrive/Documents/GitHub/ProcureVision/requirements.txt)

```
fastapi==0.115.*
uvicorn[standard]==0.34.*
python-multipart==0.0.*
jinja2==3.1.*
google-genai==1.*
pdfplumber==0.11.*
openpyxl==3.1.*
python-docx==1.1.*
python-dotenv==1.*
requests==2.*
aiohttp==3.11.*
```

---

## Kullanıcı Akışı (User Flow)

```mermaid
graph TD
    A[Ana Sayfa] -->|Yeni Süreç| B[Süreç Oluştur]
    B -->|İsim, Bütçe, Tarih| C[Süreç Sayfası]
    C -->|Dosya Yükle| D[PDF/Excel/Word]
    D --> E{Tüm dosyalar yüklendi?}
    E -->|Evet| F[Analiz Et Butonu]
    E -->|Hayır| D
    F -->|AI Processing| G[Veri Çıkarma]
    G --> H[Karşılaştırma Tablosu]
    H --> I[AI Öneri Raporu]
    I --> J[En Uygun Teklif ✓]
```

---

## Verification Plan

### Manuel Test (Uçtan Uca)
1. Uygulamayı `uvicorn app:app --reload` ile başlat
2. Tarayıcıda `http://localhost:8000` aç
3. "Yeni Süreç" oluştur (isim, bütçe, son tarih gir)
4. Oluşturulan sürece git
5. 2-3 örnek teklif dosyası yükle (farklı formatlarda)
6. "Analiz Et" butonuna tıkla
7. Karşılaştırma tablosunun doğru oluştuğunu kontrol et
8. AI önerisinin mantıklı ve detaylı olduğunu doğrula

### Tarayıcı Testi
Uygulama çalışırken browser subagent ile:
- Sayfa yüklenmesini doğrula
- Form elemanlarının çalışırlığını kontrol et
- Dosya yükleme arayüzünü test et

> [!NOTE]
> Gerçek AI analiz testi için geçerli bir `GEMINI_API_KEY` gereklidir. [Google AI Studio](https://aistudio.google.com/) üzerinden ücretsiz alınabilir. API key olmadan test yaparken mock response kullanılacaktır.
