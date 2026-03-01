# mynetdiary-scraper-export

Automates the MyNetDiary annual data export using [Playwright](https://playwright.dev/python/) — because MyNetDiary has no public API. Instead of clicking through the browser every time, this tool does it for you.

**What it automates:** Login → navigate to the Data Export page → trigger the per-year download → save the file with a clean timestamped name.

Works headless (unattended / cron) or headed (visible browser) with automatic CAPTCHA retry fallback.

---

## Why this exists

MyNetDiary is a solid food + health tracking app, but it offers no API for data access. The only export path is a manual browser flow:

1. Log in at mynetdiary.com
2. Go to **Analysis → Data Export**
3. Select the year
4. Click Download

This project automates that entire flow so you can get your own data without clicking through the UI every time.

---

## Requirements

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | ≥ 3.11 | |
| [uv](https://docs.astral.sh/uv/) | any | Fast Python package manager — replaces pip/venv |
| macOS | any | Credential storage uses macOS Keychain via the `keyring` library |
| MyNetDiary account | — | Free or Premium |

> **Linux/Windows note:** The credential storage (`keyring`) works on Linux (via SecretService) and Windows (Credential Manager) too — only the Keychain Access verification step is macOS-specific. Everything else is cross-platform.

---

## Installation

### 1. Install uv (if you don't have it)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Clone and set up the project

```bash
git clone https://github.com/brechichar/mynetdiary-scraper-export.git
cd mynetdiary-scraper-export

# Install Python dependencies into an isolated venv (automatic)
uv sync

# Install the Chromium browser used for automation
uv run playwright install chromium
```

---

## First-Run Setup

### Step 1 — Discover the login and export selectors

This opens a **visible** browser so you can log in manually and the script prints all relevant page selectors. Run this once before your first export to verify the selectors match the live site.

```bash
uv run python scripts/inspect_selectors.py
```

The browser will open at the MyNetDiary login page. Log in manually — once you land on the dashboard the script automatically navigates to the Data Export page and prints everything it finds.

> The selectors confirmed at the time of publishing are already hardcoded in `exporter.py`. Re-run this script if MyNetDiary updates their front-end and exports break.

### Step 2 — Store your credentials in the system keychain

```bash
uv run python scripts/setup_credentials.py
```

You'll be prompted for your MyNetDiary email and password. The password is entered silently (no echo). Credentials are stored in your system keychain under the service name `mynetdiary` — they are **never written to disk or any file**.

**macOS:** Verify in Keychain Access.app by searching "mynetdiary".

To update or remove credentials later:

```bash
uv run python scripts/setup_credentials.py --update   # rotate password
uv run python scripts/setup_credentials.py --delete   # remove from keychain
```

---

## Usage

### Export current year (headless)

```bash
uv run export-health
```

### Export specific years

```bash
uv run export-health --years 2023 2024 2025 2026
```

### Visible browser + debug logs (useful when troubleshooting)

```bash
uv run export-health --headed --verbose
```

### Save to a custom directory

```bash
uv run export-health --output-dir ~/downloads
```

### All options

```
usage: export-health [-h] [--years YEAR [YEAR ...]] [--headed]
                     [--output-dir DIR] [--slow-mo MS] [--verbose]

options:
  --years YEAR [YEAR ...]   Years to export (default: current year)
  --headed                  Run browser visibly (non-headless)
  --output-dir DIR          Output directory (default: data/raw/)
  --slow-mo MS              Slow each browser action by MS milliseconds
  --verbose                 Enable DEBUG logging
```

---

## Output Files

Files are saved to `data/raw/` (excluded from git) with the format:

```
mynetdiary_{year}_downloaded_{YYYYMMDD}_{HHMMSS}.csv
```

Example: `mynetdiary_2026_downloaded_20260301_183919.csv`

> **File format note:** Despite the `.csv` extension, MyNetDiary exports data as an **Excel `.xls` file** (OLE2 format). If you are processing with pandas, use `pd.read_excel()` rather than `pd.read_csv()`. The file contains multiple sheets: Food, Exercise, Measurements, Trackers, Water Glasses, Notes, and Vitamins.

---

## Scheduling (Automated Exports)

### macOS launchd (recommended for Mac)

Create `~/Library/LaunchAgents/com.mynetdiary.export.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.mynetdiary.export</string>
    <key>ProgramArguments</key>
    <array>
        <string>/path/to/mynetdiary-scraper-export/.venv/bin/export-health</string>
        <string>--verbose</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>7</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/tmp/mynetdiary-export.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/mynetdiary-export.log</string>
</dict>
</plist>
```

Load it:
```bash
launchctl load ~/Library/LaunchAgents/com.mynetdiary.export.plist
```

### cron (Linux / simple Mac alternative)

```bash
crontab -e
# Add: export at 7am every Sunday
0 7 * * 0 cd /path/to/mynetdiary-scraper-export && .venv/bin/export-health --verbose >> /tmp/mynetdiary-export.log 2>&1
```

---

## Project Structure

```
mynetdiary-scraper-export/
├── README.md
├── LICENSE
├── .gitignore
├── pyproject.toml                  # uv/hatchling project config + CLI entry point
├── uv.lock                         # Locked dependency versions
├── mynetdiary_export/
│   ├── __init__.py
│   ├── exporter.py                 # Playwright automation class + argparse CLI
│   ├── credentials.py              # Keychain get / store / delete (keyring)
│   └── utils.py                    # Paths, filename builder, logging setup
├── scripts/
│   ├── setup_credentials.py        # Interactive one-time credential setup
│   └── inspect_selectors.py        # Headed browser selector discovery/debug tool
└── data/
    └── raw/
        └── .gitkeep                # Directory tracked; CSVs excluded via .gitignore
```

---

## How It Works

```
┌──────────────────────────────────────────────────────┐
│  uv run export-health --years 2025 2026              │
└──────────────────┬───────────────────────────────────┘
                   │
                   ▼
       Retrieve credentials from keychain
                   │
                   ▼
       Launch Chromium (headless by default)
                   │
                   ▼
       Navigate to logonPage.do
       Fill #username-or-email, #password
       Press Enter to submit
       Verify URL left logonPage.do
                   │
                   ▼
       For each requested year:
         Navigate to exportData.do?year={year}
         via window.location.href (JS trigger)
         Intercept download with expect_download()
         Save as data/raw/mynetdiary_{year}_downloaded_{ts}.csv
                   │
                   ▼
       Close browser, print file list
```

**CAPTCHA handling:** If a CAPTCHA is detected in headless mode, the exporter automatically relaunches with a visible browser so you can solve it manually, then continues unattended.

---

## Troubleshooting

### "CredentialsNotFoundError"
Run `uv run python scripts/setup_credentials.py` first.

### Login fails / browser stays on logonPage.do
- Re-run `scripts/setup_credentials.py --update` to re-enter credentials
- Try `--headed --verbose` to watch what's happening in the browser
- MyNetDiary may have updated their login flow — re-run `scripts/inspect_selectors.py` to check selectors

### Download doesn't start
MyNetDiary may have changed the export URL or page structure. Run `scripts/inspect_selectors.py` while logged in and check the reported download links against `ANALYSIS_URL` / the export URL pattern in `exporter.py`.

### "Download is starting" error
This is a Playwright quirk when `page.goto()` hits a download URL directly. The code works around this using `page.evaluate("window.location.href = ...")` — if you see this error, ensure you're on the latest version of this repo.

### File opens as garbled text in Excel / Numbers
The file is `.xls` (Excel) format with a `.csv` extension — this is how MyNetDiary packages the export. Open it directly in Excel, Numbers, or with `pd.read_excel()` in Python.

---

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| [playwright](https://pypi.org/project/playwright/) | ≥ 1.52 | Browser automation (Chromium) |
| [keyring](https://pypi.org/project/keyring/) | ≥ 25.6 | Secure credential storage (macOS Keychain, SecretService, Windows Credential Manager) |
| [pandas](https://pypi.org/project/pandas/) | ≥ 2.3 | Included for downstream data processing — not used in the export itself |
| [hatchling](https://pypi.org/project/hatchling/) | any | Build backend (enables `uv run export-health` CLI entry point) |

Python runtime managed by [uv](https://docs.astral.sh/uv/).

---

## Contributing

Pull requests welcome. If MyNetDiary updates their UI and selectors break:

1. Run `uv run python scripts/inspect_selectors.py` to find the new selectors
2. Update `LOGIN_URL`, `ANALYSIS_URL`, or the selector strings in `exporter.py`
3. Open a PR with the updated selectors and a note about what changed

---

## Credits & Acknowledgments

Built with [Claude Code](https://claude.ai/code) by [Anthropic](https://www.anthropic.com) — an AI-powered CLI for software engineering. The entire project (automation logic, credential management, selector discovery tooling, and CLI) was designed and implemented in a single session using Claude Code.

**Open-source tools that make this possible:**

- [Playwright for Python](https://playwright.dev/python/) — Microsoft's browser automation library
- [keyring](https://github.com/jaraco/keyring) — cross-platform secure credential storage
- [pandas](https://pandas.pydata.org/) — data analysis library (Python)
- [uv](https://docs.astral.sh/uv/) — fast Python package and project manager by Astral
- [hatchling](https://hatch.pypa.io/) — Python build backend

---

## License

[MIT License](LICENSE) — free to use, modify, and distribute.

---

> **Disclaimer:** This tool automates your own account access for the purpose of exporting your own data. Use responsibly and in accordance with [MyNetDiary's Terms of Service](https://www.mynetdiary.com/terms.html).
