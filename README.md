# B2B Reddit Lead Parser & AI Validator (`reddit_clients`)

![Python](https://img.shields.io/badge/python-3.10%2B-green.svg)
![Playwright](https://img.shields.io/badge/Playwright-Browser_Automation-blue.svg)
![Groq AI](https://img.shields.io/badge/Groq-AI_Validation-orange.svg)
![Architecture](https://img.shields.io/badge/Architecture-SOLID_%2F_DI-purple.svg)

A modular, SOLID-compliant Reddit scraping and B2B lead qualification pipeline. Network fetching (**Playwright** with proxy rotation), DOM parsing (**BeautifulSoup**), AI lead validation (**Groq**), and persistence layers are fully decoupled via Dependency Injection.

---

## Key Features

- **SOLID & Dependency Injection:** Core orchestration (`RedditParserOrchestrator`) depends strictly on abstract interfaces (`IBrowserService`, `IDOMParser`, `IStorageService`), making it trivial to swap parsers (e.g., `selectolax`) or add new outputs (e.g., Telegram/SQLite) without touching pipeline logic.
- **Proxy Rotation & Anti-Bot Resilience:** Configurable residential/rotating proxy support via environment variables to avoid Reddit rate limits and IP blocks.
- **AI Lead Qualification (Groq):** Filters and validates scraped posts using the Groq API to surface high-intent B2B signals.
- **Strict Data Integrity:**
  - **Pydantic Models (`RedditPost`):** Validates non-empty fields and URL formats before persistence.
  - **Fail-Safe Layout Detection:** Raises `LayoutChangedError` on DOM structure shifts instead of silently returning empty records.
  - **Empty Output Protection:** Blocks storage writes with `DataValidationError` if zero records are parsed, preventing corrupted runs from overwriting historical data.

---

## Project Structure

```text
reddit_clients/
├── reddit_parser/
│   ├── config/
│   │   ├── settings.py            # Global settings (timeouts, min scores, output dirs)
│   │   └── selectors.py           # DOM CSS selectors decoupled from parsing logic
│   ├── core/
│   │   ├── interfaces/
│   │   │   ├── browser.py         # IBrowserService interface
│   │   │   ├── parser.py          # IDOMParser interface
│   │   │   └── storage.py         # IStorageService interface
│   │   └── orchestrator.py        # Pipeline workflow coordinator
│   ├── infrastructure/
│   │   ├── playwright_browser.py  # Playwright + proxy rotation implementation
│   │   ├── bs4_parser.py          # BeautifulSoup implementation of IDOMParser
│   │   └── local_storage.py       # Local JSON storage implementation
│   ├── models/
│   │   └── data_models.py         # Pydantic schemas for data validation
│   ├── exceptions/
│   │   └── custom_exceptions.py   # Custom domain exceptions
│   └── main.py                    # Entry point wiring dependencies
├── .env.example                   # Environment variables template
├── requirements.txt               # Python dependencies
└── README.md
```

---

## Setup & Usage

1. **Clone the repository and install dependencies:**
   ```bash
   git clone [https://github.com/k-i-t-m-e/reddit_clients.git](https://github.com/k-i-t-m-e/reddit_clients.git)
   cd reddit_clients
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   playwright install chromium
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your proxy and Groq credentials:
   ```env
   PROXY_SERVER=http://your_proxy_host:port
   PROXY_USERNAME=your_proxy_username
   PROXY_PASSWORD=your_proxy_password
   GROQ_API_KEY=your_groq_api_key_here
   ```

3. **Run the parser:**
   ```bash
   python -m reddit_parser.main
   ```
