# Education News Monitor & Editorial Structurer

![Type](https://img.shields.io/badge/Classification-Containerized%20Prototype-f59e0b?style=flat-square)
![Infra](https://img.shields.io/badge/Runtime-Docker%20Compose%20%2B%20n8n-0ea5e9?style=flat-square)
![Python](https://img.shields.io/badge/Collector-Python%20Requests%20%2B%20BS4-6366f1?style=flat-square)

Automated education notification collector (`Python` + `BeautifulSoup`), fact-checking draft generator (`Gemini API`), and Dockerized `n8n` workflow integration with JSON ID deduplication (`seen_notifications.json`) and Google Sheets tracking.

## Business Problem

Government and university examination portals publish critical timetable updates, admit cards, and notifications inconsistently, requiring frequent checks and careful fact verification before publishing editorial summaries.

## Solution Architecture

```mermaid
flowchart LR
  PY["Python Collector (monitor_engine.py)"] --> DED{"ID Seen in seen_notifications.json?"}
  DED -- "Yes" --> SKIP["Skip Duplicate"]
  DED -- "No" --> GEM["Gemini Draft Generator + Markdown Templates"]
  GEM --> QC["Programmatic Fact Checker (Dates & Docs)"]
  QC --> OUT["announcements.json + export_to_csv.py"]
  N8N["Dockerized n8n Container (Asia/Kolkata)"] --> SH["Google Sheets Tracking Sync"]
```

## Key Security & Engineering Details

- **Environment-Only Secret Loading:** All API keys load strictly from `GEMINI_API_KEY` via environment variables (no hardcoded fallback strings).
- **Fact-Check Critic (`verify_article_facts`):** Programmatically verifies that exam commencement dates, timetable release dates, and admit card dates present in scraped portal data are preserved in the AI draft, flagging discrepancies as `NEEDS_HUMAN_REVIEW`.
- **Dockerized Runtime (`docker-compose.yml`):** Configures n8n in `Asia/Kolkata` timezone with read-only mounts for prompt templates and workflow JSON blueprints.

## Setup & Usage

```bash
cp .env.example .env
# Populate GEMINI_API_KEY and GOOGLE_SPREADSHEET_ID in .env
pip install -r requirements.txt
python scripts/test_sources.py
python scripts/monitor_engine.py
python scripts/export_to_csv.py
docker compose up -d
```

## Known Limitations

- Portal HTML extractors target specific public examination table layouts and require selector updates if upstream sites change markup.
- Generated articles require human editorial sign-off prior to CMS publication.
