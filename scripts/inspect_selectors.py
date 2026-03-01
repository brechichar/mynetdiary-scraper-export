#!/usr/bin/env python3
"""Headed browser tool to discover real MyNetDiary page selectors.

Run BEFORE finalizing exporter.py. Opens a visible Chromium window so you
can observe the login flow and let the script report all relevant selectors.

Usage:
    uv run python scripts/inspect_selectors.py

What it does:
    1. Opens https://www.mynetdiary.com in a headed browser
    2. Prints all <input> fields (id, name, type, placeholder)
    3. Prints all submit / button elements
    4. Waits up to 2 minutes for you to log in manually (detects URL change)
    5. Navigates to the Analysis tab
    6. Prints all <select> elements + their options (finds the year picker)
    7. Prints any element with "download", "export", or "csv" in text/class/href
    8. Keeps browser open for 60 s so you can use DevTools freely
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from playwright.sync_api import sync_playwright

LOGIN_URL = "https://www.mynetdiary.com/logonPage.do"
ANALYSIS_URL = "https://www.mynetdiary.com/analysisNavigator.do?selectedItem=dataExport"

# How long to wait for the user to log in manually (ms)
LOGIN_WAIT_MS = 120_000
# How long to keep the browser open after inspection so DevTools can be used (ms)
DEVTOOLS_LINGER_MS = 60_000


def print_section(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}")


def inspect_login_page(page) -> None:
    # Wait for the login form to render (JS-heavy page)
    try:
        page.wait_for_selector("input", timeout=10_000)
    except Exception:
        pass

    print_section("INPUT FIELDS on login page")
    inputs = page.query_selector_all("input")
    if not inputs:
        print("  (no <input> elements found — page may still be loading)")
    for inp in inputs:
        attrs = {
            "id": inp.get_attribute("id"),
            "name": inp.get_attribute("name"),
            "type": inp.get_attribute("type"),
            "placeholder": inp.get_attribute("placeholder"),
            "class": inp.get_attribute("class"),
        }
        print({k: v for k, v in attrs.items() if v})

    print_section("BUTTONS / SUBMIT ELEMENTS on login page")
    buttons = page.query_selector_all("button, input[type='submit'], a[href*='login']")
    for btn in buttons:
        try:
            print({
                "tag": btn.evaluate("el => el.tagName.toLowerCase()"),
                "type": btn.get_attribute("type"),
                "id": btn.get_attribute("id"),
                "class": btn.get_attribute("class"),
                "text": btn.inner_text()[:80].strip(),
            })
        except Exception:
            pass


def inspect_analysis_page(page) -> None:
    # Wait for dynamic content to settle
    page.wait_for_timeout(3000)

    print_section("SELECT ELEMENTS on Analysis page (year pickers etc.)")
    selects = page.query_selector_all("select")
    if not selects:
        print("  (no <select> elements found)")
    for sel in selects:
        sel_id = sel.get_attribute("id")
        sel_name = sel.get_attribute("name")
        sel_class = sel.get_attribute("class")
        options = sel.query_selector_all("option")
        option_values = [(o.get_attribute("value"), o.inner_text().strip()) for o in options]
        print({
            "id": sel_id,
            "name": sel_name,
            "class": sel_class,
            "options": option_values[:20],
        })

    print_section("DOWNLOAD / EXPORT / CSV elements on Analysis page")
    candidates = page.query_selector_all(
        "a, button, input[type='button'], input[type='submit']"
    )
    found_any = False
    for el in candidates:
        try:
            text = el.inner_text().lower()
            href = (el.get_attribute("href") or "").lower()
            cls = (el.get_attribute("class") or "").lower()
            if any(kw in text or kw in href or kw in cls for kw in ["download", "export", "csv"]):
                print({
                    "tag": el.evaluate("el => el.tagName.toLowerCase()"),
                    "id": el.get_attribute("id"),
                    "class": el.get_attribute("class"),
                    "href": el.get_attribute("href"),
                    "text": el.inner_text()[:80].strip(),
                })
                found_any = True
        except Exception:
            pass
    if not found_any:
        print("  (no download/export/csv elements found)")

    print_section("ALL LINKS containing 'csv', 'export', or 'download'")
    links = page.query_selector_all("a[href]")
    found_links = False
    for link in links:
        href = (link.get_attribute("href") or "").lower()
        if any(kw in href for kw in ["csv", "export", "download"]):
            print({
                "href": link.get_attribute("href"),
                "text": link.inner_text()[:80].strip(),
            })
            found_links = True
    if not found_links:
        print("  (no matching links found)")

    # Dump all visible text links as a fallback reference
    print_section("ALL NAV/ACTION LINKS on Analysis page (for reference)")
    nav_links = page.query_selector_all("a[href], button")
    for el in nav_links[:40]:
        try:
            text = el.inner_text().strip()
            if text:
                print({
                    "tag": el.evaluate("el => el.tagName.toLowerCase()"),
                    "text": text[:60],
                    "href": el.get_attribute("href"),
                    "id": el.get_attribute("id"),
                    "class": (el.get_attribute("class") or "")[:60],
                })
        except Exception:
            pass


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=200)
        context = browser.new_context()
        page = context.new_page()

        print(f"Opening {LOGIN_URL} ...")
        page.goto(LOGIN_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(2000)  # let JS render

        inspect_login_page(page)

        print_section("ACTION REQUIRED — LOG IN NOW")
        print(f"The browser is open on the login page.")
        print(f"Please log in manually in the browser window.")
        print(f"This script will automatically continue once you are logged in")
        print(f"(it watches for the URL to leave login.do — timeout: 2 minutes).")

        try:
            page.wait_for_url(
                lambda url: (
                    url.startswith("https://www.mynetdiary.com/")
                    and "logonPage.do" not in url
                    and "signup" not in url.lower()
                ),
                timeout=LOGIN_WAIT_MS,
            )
            print(f"\nLogin detected! Current URL: {page.url}")
        except Exception:
            print("\nTimeout waiting for login — proceeding anyway.")

        # Navigate to Analysis page
        print(f"\nNavigating to {ANALYSIS_URL} ...")
        page.goto(ANALYSIS_URL, wait_until="domcontentloaded")

        inspect_analysis_page(page)

        secs = DEVTOOLS_LINGER_MS // 1000
        print_section(f"BROWSER STAYS OPEN for {secs}s — use DevTools (F12) freely")
        print("Copy selector details you need into mynetdiary_export/exporter.py.")
        print(f"Browser will close automatically in {secs} seconds ...")
        try:
            page.wait_for_timeout(DEVTOOLS_LINGER_MS)
        except Exception:
            pass  # browser was closed manually — that's fine

        try:
            browser.close()
        except Exception:
            pass
        print("\nDone. Update the selectors in mynetdiary_export/exporter.py.")


if __name__ == "__main__":
    main()
