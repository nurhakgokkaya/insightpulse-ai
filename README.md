<div align="center">

# InsightPulse AI

**AI-Powered Business & Data Analytics Workbench (Safe NL-to-SQL, Profiling & Interactive Charts)**

[![CI](https://github.com/nurhakgokkaya/insightpulse-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/nurhakgokkaya/insightpulse-ai/actions/workflows/ci.yml)
![Release](https://img.shields.io/badge/Windows-.exe_Available-1D4ED8)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![React](https://img.shields.io/badge/React_19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini_4-8E75B2?logo=googlegemini&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-059669)

</div>

---

## Overview

**InsightPulse AI** is a full-stack **Business Intelligence & Data Analytics** platform that turns raw `.csv` and `.xlsx` spreadsheets into typed SQL tables, profiles data quality, translates plain-language questions into **verified read-only SQL**, renders interactive charts (**Bar, Line, Area, Pie**), and generates executive summary reports.

It works **out of the box** without an API key via its built-in **Smart SQL Mode** (supporting both Turkish and English business questions), and seamlessly upgrades to **`gemini-4-hydrogen` (`google-genai` Interactions API)** for complex natural-language-to-SQL translation and narrative insights when a key is provided.

<details>
<summary>🇹🇷 <b>Türkçe Özet</b> (Görüntülemek için tıklayın)</summary>

<br/>

**InsightPulse AI**, CSV ve Excel (`.xlsx`) verilerinizi gerçek SQL tablolarına dönüştüren, veri kalitesini otomatik profilleyen ve doğal dille sorulan soruları **güvenli (salt okunur) SQL** sorgularına çevirip etkileşimli grafikler + yönetici özetleri üreten uçtan uca bir **Bilişim Sistemleri & İş Analitiği** uygulamasıdır.

- **CSV / Excel Profilleme:** Türkçe noktalı virgül (`;`) CSV dosyalarını, ondalık biçimlerini (`1.250,50`) ve tarih sütunlarını otomatik tanır.
- **SQL Güvenlik Kalkanı:** `DROP`, `DELETE`, `UPDATE`, `INSERT`, `UNION`, yorum satırları (`--`, `/*`), çoklu sorgu (`;`) ve sistem tablolarına (`sqlite_master`, `datasets`, `analyses`) erişim katmanında engellenir.
- **İki Analiz Modu:** API anahtarı olmadan **Akıllı SQL Modu** ile çalışır; isteğe bağlı Gemini API anahtarı girildiğinde **`gemini-4-hydrogen`** devreye girer.
- **Windows `.exe` Desteği:** Kurulum gerektirmeyen tek dosya `InsightPulseAI.exe` sürümü doğrudan [GitHub Releases](https://github.com/nurhakgokkaya/insightpulse-ai/releases/latest) üzerinden indirilebilir.

</details>

---

## Architecture

```mermaid
flowchart LR
    U["Browser (React 19 + TypeScript + Recharts)"] -->|"/api/* (REST)"| API["FastAPI Backend"]
    API --> PROF["CSV/XLSX Profiler & Schema Coercer"]
    API --> PLAN["Smart SQL Engine / Gemini 4 (Interactions API)"]
    PLAN --> GUARD["Read-Only SQL Guardrail"]
    PROF --> DB[("PostgreSQL 16 / SQLite")]
    GUARD --> DB
    DB --> INS["Executive KPI & Insight Engine"]
    INS --> U
```

---

## Security: Read-Only SQL Guardrail

Every generated or planned query passes through [`backend/app/services/sql_guard.py`](backend/app/services/sql_guard.py) before execution:

- Allows **only** a single `SELECT` or `WITH` statement (rejects `;` multi-statement chaining, `--` / `/* */` comments, and `UNION`).
- Blocks mutating and administrative keywords (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `CREATE`, `REPLACE`, `TRUNCATE`, `ATTACH`, `PRAGMA`, `GRANT`, `REVOKE`, `COPY`, `EXECUTE`, `INTO`).
- Blocks system catalogs and metadata tables (`sqlite_master`, `pg_catalog`, `information_schema`, `datasets`, `analyses`).
- Restricts `FROM` / `JOIN` references strictly to the active isolated dataset table (`ds_<12hex>`) and CTE aliases.
- Enforces row limits automatically (`LIMIT 200` cap).

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health, database backend, and model info |
| `GET` | `/api/samples` | List built-in Turkish E-Commerce and English SaaS datasets |
| `GET` | `/api/datasets` | List uploaded datasets and profiles |
| `GET` | `/api/datasets/{id}` | Dataset schema, stats, and first 25 preview rows |
| `POST` | `/api/datasets/upload` | Upload & profile a `.csv` or `.xlsx` file (max 15 MB) |
| `POST` | `/api/datasets/sample` | Load a built-in business dataset in 1 click |
| `DELETE` | `/api/datasets/{id}` | Delete dataset metadata, history, and drop its SQL table |
| `POST` | `/api/datasets/{id}/query` | Run safe NL-to-SQL analysis and persist results |
| `POST` | `/api/datasets/{id}/report` | Generate KPI strip & executive summary report |
| `GET / DELETE` | `/api/datasets/{id}/analyses` | List or clear saved analysis history |
| `GET` | `/api/analyses/{id}/export.csv` | Export any analysis result as CSV |

---

## Quick Start

### Option 1: Windows Standalone (`.exe`) — Zero Setup

Download the latest **`InsightPulseAI.exe`** from [GitHub Releases](https://github.com/nurhakgokkaya/insightpulse-ai/releases/latest) and double-click to launch — no Python, Node.js, or Docker required.

### Option 2: Docker Compose (PostgreSQL 16 + FastAPI + React/Nginx)

```bash
cp .env.example .env
# Optional: set GEMINI_API_KEY in .env for Gemini 4 NL-to-SQL & narrative insights
docker compose up --build
```

Open **http://localhost:3000** (API docs at **http://localhost:8000/docs**).

### Option 3: Local Development (SQLite Fallback)

**Backend:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend (separate terminal):**
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.

---

## Testing & Verification

```bash
# Backend unit, SQL guardrail, profiler & API integration tests
cd backend && PYTHONPATH=. pytest -v

# Frontend TypeScript check & production build
cd frontend && npm run build
```

Both suites run automatically via [GitHub Actions CI](.github/workflows/ci.yml), and tagged releases (`v*`) compile and smoke-test `InsightPulseAI.exe` natively on `windows-latest` via [release-exe.yml](.github/workflows/release-exe.yml).

---

## License

Licensed under the [MIT License](LICENSE) — created by [Nurhak Gökkaya](https://github.com/nurhakgokkaya).
