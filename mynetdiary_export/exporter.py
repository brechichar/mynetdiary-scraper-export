"""Playwright automation for MyNetDiary Excel export.

Run via pyproject.toml script entry:
    uv run export-health --years 2026 --verbose

Or directly:
    uv run python -m mynetdiary_export.exporter --years 2024 2025 2026
    uv run python -m mynetdiary_export.exporter --headed --verbose

Selectors confirmed via scripts/inspect_selectors.py on 2026-03-01.
Download URL pattern: /exportData.do?year={year} — no year-picker needed.
"""

from __future__ import annotations

import argparse
import logging
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from .credentials import CredentialsNotFoundError, get_credentials
from .utils import build_output_filename, get_raw_data_dir, setup_logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# URLs — update if MyNetDiary changes their routing
# ---------------------------------------------------------------------------
LOGIN_URL = "https://www.mynetdiary.com/logonPage.do"
ANALYSIS_URL = "https://www.mynetdiary.com/analysisNavigator.do?selectedItem=dataExport"


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class CaptchaDetectedError(Exception):
    """Raised when a CAPTCHA challenge is detected on the login page."""


class LoginFailedError(Exception):
    """Raised when login does not result in an authenticated session."""


class DownloadFailedError(Exception):
    """Raised when the CSV download does not complete successfully."""



# ---------------------------------------------------------------------------
# Main exporter class
# ---------------------------------------------------------------------------

class MyNetDiaryExporter:
    """Automates MyNetDiary login and annual Excel export via Playwright.

    Args:
        headless: Run browser without a visible window. Default True.
        output_dir: Directory to save downloaded XLS files. Defaults to data/raw/.
        slow_mo: Milliseconds to slow each Playwright action (useful for debugging).
    """

    def __init__(
        self,
        headless: bool = True,
        output_dir: Path | None = None,
        slow_mo: int = 0,
    ) -> None:
        self.headless = headless
        self.output_dir = output_dir or get_raw_data_dir()
        self.slow_mo = slow_mo

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(self, years: list[int]) -> list[Path]:
        """Export XLS files for each requested year.

        On CaptchaDetectedError in headless mode, automatically retries
        with a headed (visible) browser so you can solve the challenge.

        Args:
            years: List of calendar years to export (e.g. [2024, 2025, 2026]).

        Returns:
            List of Paths to downloaded XLS files.
        """
        try:
            username, password = get_credentials()
        except CredentialsNotFoundError as exc:
            logger.error(str(exc))
            raise

        try:
            return self._run_with_playwright(username, password, years)
        except CaptchaDetectedError:
            if self.headless:
                logger.warning(
                    "CAPTCHA detected in headless mode — retrying with visible browser."
                )
                original_headless = self.headless
                self.headless = False
                try:
                    return self._run_with_playwright(username, password, years)
                finally:
                    self.headless = original_headless
            raise

    # ------------------------------------------------------------------
    # Internal: Playwright lifecycle
    # ------------------------------------------------------------------

    def _run_with_playwright(
        self, username: str, password: str, years: list[int]
    ) -> list[Path]:
        """Own the full Playwright lifecycle and orchestrate the export."""
        downloaded: list[Path] = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=self.headless, slow_mo=self.slow_mo)
            # accept_downloads=True is required; do NOT set downloads_path so
            # we can use download.save_as() for full naming control.
            context = browser.new_context(accept_downloads=True)
            page = context.new_page()

            try:
                self._login(page, username, password)
                for year in years:
                    path = self._download_year(page, year)
                    downloaded.append(path)
                    logger.info("Downloaded %s", path.name)
            finally:
                context.close()
                browser.close()

        return downloaded

    # ------------------------------------------------------------------
    # Internal: Login
    # ------------------------------------------------------------------

    def _login(self, page: Page, username: str, password: str) -> None:
        """Navigate to login page, fill credentials, and submit.

        Uses click-then-type to properly trigger React/MUI synthetic events.

        Raises:
            CaptchaDetectedError: If a reCAPTCHA or similar challenge appears.
            LoginFailedError: If the URL after submit still looks like a login page.
        """
        logger.debug("Navigating to %s", LOGIN_URL)
        page.goto(LOGIN_URL, wait_until="domcontentloaded")

        # Wait for the React form to mount
        username_selector = "#username-or-email"
        password_selector = "#password"
        # Use exact text match to avoid hitting "SIGN IN WITH FACEBOOK/GOOGLE/APPLE"
        submit_selector = "button:text-is('SIGN IN')"

        try:
            page.wait_for_selector(username_selector, timeout=10_000)
        except Exception as exc:
            raise LoginFailedError(
                f"Login form did not appear within 10s. Original error: {exc}"
            ) from exc

        # ----- CAPTCHA check before filling -----
        self._check_for_captcha(page)

        # ----- Fill credentials via click+fill to fire React synthetic events -----
        try:
            page.click(username_selector)
            page.fill(username_selector, username)
            page.click(password_selector)
            page.fill(password_selector, password)
        except Exception as exc:
            raise LoginFailedError(
                f"Could not fill login form fields. Original error: {exc}"
            ) from exc

        # Submit by pressing Enter from the password field (avoids button selector issues)
        logger.debug("Submitting login form")
        page.press(password_selector, "Enter")

        # Wait for navigation away from the login page (up to 15s)
        try:
            page.wait_for_url(
                lambda url: (
                    url.startswith("https://www.mynetdiary.com/")
                    and "logonPage.do" not in url
                ),
                timeout=15_000,
            )
        except Exception:
            # Check if we're still on the login page
            pass

        # ----- CAPTCHA check after submit -----
        self._check_for_captcha(page)

        # ----- Verify login success -----
        if "logonPage.do" in page.url:
            raise LoginFailedError(
                f"Login failed — still on login page: {page.url}. "
                "Check credentials (run: uv run python scripts/setup_credentials.py --update)."
            )

        logger.info("Login successful (landed on %s)", page.url)

    def _check_for_captcha(self, page: Page) -> None:
        """Raise CaptchaDetectedError if a CAPTCHA iframe is present."""
        captcha_selectors = [
            "iframe[src*='recaptcha']",
            "iframe[src*='hcaptcha']",
            "div.g-recaptcha",
            "[data-sitekey]",
        ]
        for sel in captcha_selectors:
            if page.query_selector(sel):
                raise CaptchaDetectedError(
                    f"CAPTCHA detected (matched selector: {sel!r}). "
                    "Use --headed flag or solve manually."
                )

    # ------------------------------------------------------------------
    # Internal: Download one year
    # ------------------------------------------------------------------

    def _download_year(self, page: Page, year: int) -> Path:
        """Navigate directly to the export URL for a given year and save the XLS file.

        MyNetDiary encodes the year in the export URL directly:
            /exportData.do?year={year}
        There is no year-picker UI to interact with.

        Args:
            page: Active Playwright page (already logged in).
            year: Calendar year to export.

        Returns:
            Path to the saved XLS file.
        """
        export_url = f"https://www.mynetdiary.com/exportData.do?year={year}"
        output_path = self.output_dir / build_output_filename(year)

        logger.debug("Triggering export for %d via %s", year, export_url)

        try:
            # page.goto() raises "Download is starting" when the URL triggers a file download.
            # Use window.location.href via JS instead — Playwright intercepts the download
            # correctly without raising an error.
            with page.expect_download(timeout=60_000) as dl_info:
                page.evaluate(f"window.location.href = '{export_url}'")
            download = dl_info.value
            download.save_as(str(output_path))
        except Exception as exc:
            raise DownloadFailedError(
                f"Failed to download data for year {year} from {export_url}. "
                f"Original error: {exc}"
            ) from exc

        if not output_path.exists():
            raise DownloadFailedError(
                f"Download appeared to complete but file not found at: {output_path}"
            )

        logger.info("Saved %s (%.1f KB)", output_path.name, output_path.stat().st_size / 1024)
        return output_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """CLI entry point registered in pyproject.toml as 'export-health'."""
    parser = argparse.ArgumentParser(
        description="Automated MyNetDiary annual CSV export.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  uv run export-health                          # export current year, headless
  uv run export-health --years 2024 2025 2026   # export multiple years
  uv run export-health --headed --verbose       # visible browser + debug logs
  uv run export-health --output-dir ~/downloads
        """,
    )
    parser.add_argument(
        "--years",
        type=int,
        nargs="+",
        default=[datetime.now().year],
        metavar="YEAR",
        help="One or more years to export (default: current year).",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run browser in visible (non-headless) mode.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="Directory for downloaded XLS files (default: data/raw/).",
    )
    parser.add_argument(
        "--slow-mo",
        type=int,
        default=0,
        metavar="MS",
        help="Slow each Playwright action by MS milliseconds (useful for debugging).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG-level logging.",
    )
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)

    exporter = MyNetDiaryExporter(
        headless=not args.headed,
        output_dir=args.output_dir,
        slow_mo=args.slow_mo,
    )

    try:
        downloaded = exporter.run(years=args.years)
    except CredentialsNotFoundError:
        raise SystemExit(1)
    except (LoginFailedError, DownloadFailedError) as exc:
        logger.error("%s: %s", type(exc).__name__, exc)
        raise SystemExit(1)

    print(f"\nExported {len(downloaded)} file(s):")
    for path in downloaded:
        print(f"  {path}")


if __name__ == "__main__":
    main()
