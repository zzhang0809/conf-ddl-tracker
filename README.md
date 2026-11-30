# Conference Deadline Tracker
Serverless personal academic CFP monitor. Python + JSON + GitHub Actions + GitHub Pages.

## Deploy
1. Create a GitHub repository and upload all files, including `.github/workflows/monitor.yml` (keep the directory structure). Use a public repository if your GitHub plan requires it for Pages. Published JSON and CFP history are public; never put secrets in them.
2. Edit `data/conferences.json` using the example below. Use a unique ID per conference edition and track. Verify the official URL and timezone yourself.
3. In Settings → Pages, select GitHub Actions as the source. Enable Actions and allow the workflow to write repository contents (branch protection may require changes).
4. Add notification credentials under Settings → Secrets and variables → Actions. Telegram: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (start a conversation with the bot first). Or SMTP over SSL: `SMTP_HOST`, `SMTP_PORT` (optional, default 465), `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TO`. Telegram takes precedence if both are configured.
5. Run Actions → Monitor deadlines → Run workflow. Inspect logs and published dashboard. Subsequent runs are scheduled at minute 17 every six hours UTC; GitHub may delay or skip runs. The first run records and notifies newly announced dates. No credentials means notifications remain pending.

```json
[
  {"id":"example-2027-main","name":"Example 2027","url":"https://example.org/cfp","track":"main","timezone":"AoE","selector":"tr, li, p, dd"}
]
```
The example is not a real conference. For workshop tracks, use a workshop-specific URL or a selector that isolates its dates. Use IANA timezones such as `Europe/Paris`, `America/New_York`, `UTC`, or `AoE`. Date-only entries assume 23:59 local time. Verify this assumption for each CFP. Do not reuse IDs across editions or tracks.

## Dashboard
Filter by name or track; inspect four deadline types, days remaining, recent extensions, and history. Add/edit/remove entries using the local editor, export JSON, and commit it to `data/conferences.json` via GitHub. The dashboard is static and does not authenticate or write directly to GitHub. Local edits are not saved until exported. Removing a conference stops monitoring but preserves history.

## Local testing
```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests
python tracker.py
cp -r data docs/data
python -m http.server 8000 --directory docs
```
Open http://localhost:8000. The monitor saves last verified deadlines even if a fetch fails. Inspect missing deadline types in state.json. Ambiguous dates are skipped; a same-day change with an unspecified time is recorded for review. Notifications are retried on later runs if not marked delivered. Delivery is best effort: a crash after sending but before persisting/committing may cause duplicates. Git push conflicts can require a manual rerun. Scheduled workflows on inactive public repositories may be disabled by GitHub.

## Extraction limitations
The default conservative parser handles explicit English month dates with years and ISO dates in HTML rows, paragraphs and list items. It ignores struck-through HTML and conflicting dates, and filters obvious workshop labels for main tracks. Mixed-track pages need explicit selectors; it cannot reliably infer heading context, JavaScript-rendered content, PDFs, dates without years, or all timezone/time formats. It does not treat an absent date as a cancellation. A successful partial extraction is not proof that all dates were verified. Review evidence and source URLs in JSON. No LLM integration is included in this release; it is an optional future extraction backend. Respect website terms and rate limits. No live websites, credentials, or GitHub deployment were tested during creation.
