# Copilot Instructions for hudebnibazar

## Project Overview

This project is a Python-based web scraper for https://hudebnibazar.cz, focused on musical instrument ads. It scrapes listings, parses Czech date formats, and stores results in a local SQLite database for further analysis or alerting.

## Architecture & Data Flow

- **Scraper**: Main logic in `hudebnibazar.py`. Scrapes category pages using `requests` (with custom TLS adapter) and `BeautifulSoup`.
- **Database**: Ads are stored in SQLite (`ads_database.db`). Schema is defined in `hudebnibazar.py` and described in `dtb_popis.txt`.
- **Date Parsing**: Czech date/time strings are parsed via `parse_czech_datetime` in `util.py`.
- **Extensibility**: Designed for future LLM-based ad analysis and alerting.

## Key Files & Patterns

- `hudebnibazar.py`: Main scraper, DB setup, orchestration. Defines `CATEGORIES` for scraping.
- `util.py`: Utility functions, especially Czech date/time parsing.
- `dtb_popis.txt`: Database schema and field definitions.
- `ads_database.db`: SQLite database file.

## Developer Workflows

- **Run Scraper**:
  ```sh
  python hudebnibazar.py
  ```
- **Inspect Database**:
  ```sh
  sqlite3 ads_database.db
  ```
- **Install Dependencies**:
  ```sh
  pip install requests beautifulsoup4
  ```
- **Environment**: No enforced virtualenv; `.vscode/settings.json` may suggest conda usage.

## Project-Specific Conventions

- **Scraping**: Paginate through categories until previously-seen ads (by `bus_dt`) are found.
- **Date Handling**: Always use `parse_czech_datetime` for Czech date strings.
- **Database Schema**: Follow `dtb_popis.txt` and `hudebnibazar.py` for field names and types.
- **Extending**: Add new categories to `CATEGORIES` in `hudebnibazar.py`.
- **Error Handling**: Ads missing date info are skipped.

## Integration Points

- No external APIs; all scraping is local. Future integration with LLMs planned.

---

If any section is unclear or missing, please provide feedback for improvement.
