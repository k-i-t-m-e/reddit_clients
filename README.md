# B2B Reddit Parser Architecture

A robust, enterprise-grade, SOLID-compliant Reddit parser designed for B2B applications. This project implements a fully decoupled modular layout where network fetching (Playwright), HTML document parser (BeautifulSoup), and disk/cloud storage services are fully decoupled using Dependency Injection.

---

## 🛠️ Architecture & SOLID Decoupling

The system relies on strict modular boundaries:

1. **Single Responsibility (S)**:
   - `PlaywrightBrowserService` only manages browser instantiation, sessions, scrolling, and page requests.
   - `BS4ParserService` only handles XML/HTML tree navigation and node parsing.
   - `LocalStorageService` is solely responsible for serializing schemas and creating local records.
   - `RedditPost` (Pydantic Model) is solely responsible for ensuring parsed data conforms to business requirements (non-empty strings, valid URL prefixes).
   
2. **Open-Closed Principle (O)**:
   - To swap the parsing engine for a faster one (e.g. `selectolax`), create a new class implementing the `IDOMParser` interface. No changes to the `RedditParserOrchestrator` will be required.

3. **Liskov Substitution (L)**:
   - Any class implementing `IBrowserService`, `IDOMParser`, or `IStorageService` can be safely substituted without breaking the orchestrator logic.

4. **Interface Segregation (I)**:
   - Infrastructure layers implement cohesive, highly-targeted interfaces (`IBrowserService`, `IDOMParser`, `IStorageService`) instead of one giant scraping interface.

5. **Dependency Inversion (D)**:
   - The primary orchestrator `RedditParserOrchestrator` depends strictly on abstract interfaces rather than concrete files in `infrastructure/`. Dependencies are injected at runtime via constructor arguments.

---

## 📂 Project Structure

```text
reddit_parser/
├── config/
│   ├── settings.py            # Global settings (timeouts, min scores, output directories)
│   └── selectors.py           # DOM CSS selectors separated from parsing logic
├── core/
│   ├── interfaces/
│   │   ├── browser.py         # IBrowserService interface
│   │   ├── parser.py          # IDOMParser interface
│   │   └── storage.py         # IStorageService interface
│   └── orchestrator.py        # Pipeline workflow coordinator
├── infrastructure/
│   ├── playwright_browser.py  # Playwright implementation of IBrowserService
│   ├── bs4_parser.py          # BeautifulSoup implementation of IDOMParser
│   └── local_storage.py       # JSON/Local File implementation of IStorageService
├── models/
│   └── data_models.py         # Pydantic schemas for data integrity and validation
├── exceptions/
│   └── custom_exceptions.py   # System-wide custom exceptions for precise error-handling
├── main.py                    # Entry point runner script wiring everything up
└── requirements.txt           # Package dependencies
```

---

## 🛡️ Hard Integrity Rules

- **Zero Global State**: Global variables are banned. All state is self-contained.
- **Fail-Safe Integrity**: If a layout change occurs, the parser raises a custom `LayoutChangedError` instead of passing empty/none structures.
- **Empty Output Protection**: In the event that parsing yields zero records (due to anti-scraping bans or HTML alterations), the orchestrator blocks the storage write step and aborts, raising a `DataValidationError`. This guarantees that corrupted empty JSON blocks never overwrite historical persistence records.

---

## 🚀 Execution Instruction

### 1. Installation
Install the required packages from the root directory:
```bash
pip install -r requirements.txt
```

### 2. Running the Parser Orchestrator
Execute the main entry point:
```bash
python -m reddit_parser.main
```
This will run the demo suite using the injected Playwright browser stub, the BS4 parsing logic, and the local storage writer.
