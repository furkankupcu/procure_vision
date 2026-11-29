<div align="center">

# ◆ ProcureVision

**AI-assisted procurement offer analysis and comparison platform**

Upload supplier offers (PDF, Excel, Word). ProcureVision extracts the data, combines it with market and supplier-risk data, and gives you a reasoned recommendation.

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Gemini](https://img.shields.io/badge/Google%20Gemini-AI-8E75B2?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Supabase](https://img.shields.io/badge/Supabase-Storage-3FCF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![Vercel](https://img.shields.io/badge/Vercel-Ready-000000?logo=vercel&logoColor=white)](https://vercel.com/)

[Features](#-features) · [Getting started](#-getting-started) · [Architecture](#-architecture) · [API](#-api-endpoints)

<img src="docs/screenshots/analysis.png" alt="ProcureVision analysis screen" width="100%">

</div>

---

## ✨ Features

| | Feature | Description |
|---|---|---|
| 📄 | **Multiple formats** | Drag and drop offers as PDF (text + tables), Excel `.xlsx` (all sheets) or Word `.docx` (paragraphs + tables). |
| 🤖 | **AI data extraction** | Gemini extracts the supplier, line items, unit price, total, payment, delivery, warranty and validity terms from every offer as structured data. |
| ⚡ | **Executive summary** | The recommended offer, a short rationale, a critical warning and an alternative, summarised on a single card. |
| 📊 | **Comparison report** | All offers are scored side by side with their TRY equivalents; strengths and weaknesses, exchange-rate, logistics and commodity effects are assessed for each supplier. |
| 🛡️ | **Supplier trust analysis** | Tavily searches for complaints, lawsuits and references; Gemini produces a 1–100 risk score and an "Approve / Hold / Reject" recommendation. Suppliers with a risk above 50% are never recommended. |
| 🌍 | **Market intelligence** | Current exchange rates and commodity prices (gold, oil, copper, steel, etc.) from Yahoo Finance, and geopolitical and supply-chain news from GDELT. |
| 🔮 | **What-if simulator** | Offers are re-ranked under scenarios such as "What if the dollar hits 45 TRY?" or "What if the Suez Canal closes?". |
| 🎨 | **Corporate UI** | Light and dark themes (follows the system preference), responsive layout, process search and status filter, Turkish number formatting. The interface is in Turkish. |
| ☁️ | **Flexible storage** | JSON files locally; persistent storage with Supabase or Upstash Redis on Vercel. |

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/dashboard.png" alt="Process list"><p align="center"><sub>Procurement processes</sub></p></td>
    <td width="50%"><img src="docs/screenshots/offers.png" alt="Offer details"><p align="center"><sub>Offer details (dark theme)</sub></p></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/trust.png" alt="Trust report"><p align="center"><sub>Supplier trust report</sub></p></td>
    <td width="50%" align="center"><img src="docs/screenshots/mobile.png" alt="Mobile view" width="45%"><p align="center"><sub>Mobile view</sub></p></td>
  </tr>
</table>

> The companies and figures in the screenshots are sample data.

---

## 🚀 Getting started

### Requirements

- Python **3.11+**
- A [Google Gemini API key](https://aistudio.google.com/) (free)

### Installation

```bash
git clone https://github.com/furkankupcu/procure_vision.git
cd procure_vision
```

```bash
python -m venv venv
```

Activate the virtual environment. On Windows use `venv\Scripts\activate`; on macOS/Linux:

```bash
source venv/bin/activate
```

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set at least `GEMINI_API_KEY`:

```bash
cp .env.example .env
```

Start the server:

```bash
uvicorn app:app --reload
```

Open **http://localhost:8000** in your browser.

### Usage

1. Click **Yeni Süreç** (New process) and enter a process name, budget, currency and deadline.
2. Drag and drop the supplier offers (`.pdf`, `.xlsx`, `.docx`, up to 50 MB per file).
3. Click **AI ile analiz et** (Analyse with AI). Depending on the number of files this takes from 30 seconds to a few minutes.
4. Review the results in the tabs: *Karşılaştırma* (Comparison), *Teklif detayları* (Offer details), *Güven raporu* (Trust report), *Piyasa verileri* (Market data) and *What-If*.

> **Note:** The legacy `.xls` and `.doc` formats are not supported. Save those files as `.xlsx` / `.docx` and upload them again.

---

## ⚙️ Environment variables

| Variable | Required? | Description |
|---|---|---|
| `GEMINI_API_KEY` | ✅ Yes | Data extraction, comparison, trust score and scenario analysis. |
| `GEMINI_MODEL` | — | Model to use (default: `gemini-3.1-flash-lite-preview`). |
| `TAVILY_API_KEY` | Recommended | Supplier reputation research. Without it the trust score is based on the offer data only. |
| `COMMODITIES_API_KEY` | — | Fallback source if Yahoo Finance commodity data is unavailable. |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | ✅ on Vercel | Persistent process storage (recommended). |
| `SUPABASE_TABLE` | — | Table name (default: `processes`). |
| `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` | — | Alternative persistent storage to Supabase. |
| `UPLOAD_FOLDER` | — | Local upload folder (default: `uploads`). |

Exchange rates (Yahoo Finance, fallback: Frankfurter) and news (GDELT) need no API key.

---

## ☁️ Deploying to Vercel

There is no public demo; you can run the app locally or deploy it to your own Vercel account. The project is ready for Vercel's Python runtime via `vercel.json`. The file system is not persistent in a serverless environment, so **external storage is required**. If none is configured, the app refuses to create processes with a `503` error and an explanatory message.

1. Create the table once in the Supabase SQL Editor:

   ```sql
   create table if not exists public.processes (
     id   text primary key,
     data jsonb not null
   );
   ```

2. In Vercel → *Settings → Environment Variables*, add `GEMINI_API_KEY`, `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (and optionally `TAVILY_API_KEY`).
3. Deploy the project.

> **Timeouts:** The analysis makes several Gemini calls per offer. With many files it may hit the Vercel function time limit. In that case the UI shows a "Sunucu zaman aşımına uğradı" (server timed out) warning; try with fewer files or raise your plan's time limit.

---

## 🧭 Architecture

```mermaid
flowchart LR
    U(["User"]) -->|"PDF / XLSX / DOCX"| FP["file_parser<br/>text + tables"]
    FP --> AE["ai_analyzer<br/>Stage 1: data extraction"]
    AE --> IS["intel_service<br/>FX · commodities · news"]
    AE --> TS["trust_service<br/>reputation + risk score"]
    IS --> CR["ai_analyzer<br/>Stage 2: comparison & recommendation"]
    TS --> CR
    CR --> UI[["Report & executive summary"]]
    AE --> WI["whatif_service<br/>FX / logistics scenarios"]

    IS -.-> YF[("Yahoo Finance")]
    IS -.-> GD[("GDELT")]
    TS -.-> TV[("Tavily")]
    AE & CR & TS & WI -.-> GM[("Google Gemini")]
    PM["process_manager"] -.-> DB[("Supabase / Redis / JSON")]
```

### Project structure

```text
procure_vision/
├── app.py                   # FastAPI app: pages and API endpoints
├── config.py                # Environment variables and settings
├── services/
│   ├── gemini.py            # Shared Gemini client, JSON parsing, number normalisation
│   ├── file_parser.py       # PDF / Excel / Word → text
│   ├── ai_analyzer.py       # Offer data extraction + comparison report
│   ├── intel_service.py     # Exchange rates, commodities and geopolitical news
│   ├── trust_service.py     # Tavily search + Gemini risk scoring
│   ├── whatif_service.py    # Exchange-rate and logistics scenario simulation
│   └── process_manager.py   # Process CRUD (Supabase → Redis → JSON)
├── templates/               # Jinja2 templates (+ _icons.html SVG icon set)
├── static/                  # CSS (light/dark corporate theme) and JavaScript
├── docs/screenshots/        # README images
├── requirements.txt
├── vercel.json
└── .env.example
```

---

## 🔌 API endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Process list |
| `GET` / `POST` | `/process/new` | New-process form / create a process |
| `GET` | `/process/{id}` | Process details and analysis results |
| `POST` | `/api/upload/{id}` | Upload offer files (`multipart/form-data`, field name `files`) |
| `DELETE` | `/api/file/{id}/{file_id}` | Remove a file from a process |
| `POST` | `/api/analyze/{id}` | Start the full analysis |
| `GET` | `/api/status/{id}` | Process status |
| `GET` | `/api/result/{id}` | Analysis result as JSON |
| `DELETE` | `/api/process/{id}` | Delete a process and its files |
| `POST` | `/api/whatif/{id}/currency` | `{"senaryo_currency": "USD", "senaryo_rate": 45}` |
| `POST` | `/api/whatif/{id}/logistics` | `{"senaryo_aciklama": "Süveyş Kanalı kapanırsa"}` (scenario description) |

FastAPI's interactive docs: **http://localhost:8000/docs**

---

## 🛠️ Tech stack

- **Backend:** FastAPI, Uvicorn, Jinja2
- **AI:** Google Gemini (`google-genai`)
- **Document parsing:** pdfplumber, openpyxl, python-docx
- **Data sources:** Yahoo Finance (`yfinance`), Frankfurter, GDELT, Tavily, Commodities-API
- **Storage:** Supabase (PostgREST), Upstash Redis or local JSON
- **Frontend:** HTML, CSS and vanilla JS; IBM Plex Sans font, [Lucide](https://lucide.dev) icons, marked for Markdown, DOMPurify for HTML sanitisation

---

## 🎨 Customising brand colours

All colours are defined as variables at the top of `static/css/style.css`. To use your own corporate colours, change the **brand** values in the light theme (`:root`) and dark theme (`:root[data-theme="dark"]`) blocks:

```css
--brand: #0b57a4;        /* Primary colour: buttons, links, highlights */
--brand-hover: #094a8b;
--brand-soft: #e8f0fa;   /* Light background tints */
--navy: #0b1f3a;         /* Sidebar */
```

## ⚠️ Disclaimer

ProcureVision is a decision-support tool. AI output and risk scores may be wrong or incomplete. Always verify the offer documents and supplier information yourself before making procurement decisions.

## 👥 Contributors

- [@furkankupcu](https://github.com/furkankupcu)
- [@cihangiryaman](https://github.com/cihangiryaman)
- [@Shamsiaa](https://github.com/Shamsiaa)
