Playwright scraper for Kingboost service pages

This workspace contains a Playwright-based scraper that discovers option groups on a service page (e.g. Pantheon Carry), interacts with each option, captures any XHR/Fetch responses that occur during interactions, and logs all price changes.

Files:
- `scrape_service_with_xhr.py` — main script (Python + Playwright)
- `requirements.txt` — dependencies

Quick start (Windows PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install
python scrape_service_with_xhr.py --url "https://kingboost.net/destiny-boost/raids/pantheon-carry/" --output pantheon_with_xhr.json
```

Options:
- `--headless` run without UI
- `--timeout N` wait timeout in ms for price changes (default 5000)

Output format:
- JSON containing `option_groups`, `interactions` and `xhr_responses`.
- Each `interaction` includes `triggered_xhr` list with captured XHR responses triggered by that action (if any).

Notes:
- The script is heuristic and may need minor selector tuning for edge cases.
- For exhaustive combinatoric scans, add a combination iterator (watch out for exponential blowup).
