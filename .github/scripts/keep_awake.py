"""Open the dashboard so Streamlit Community Cloud does not put it to sleep.

Community Cloud hibernates an app after 12 hours without traffic. This script visits
the app, presses the wake-up button if the app is asleep, and waits until the
dashboard has loaded. It exits with an error if the dashboard never appears, so a
failed run shows up on the repository's Actions page.
"""
import os
import sys

from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright

URL = os.environ.get('APP_URL', 'https://inventory-model-advisor.streamlit.app/')
WAKE_BUTTON = 'Yes, get this app back up'
READY_TEXT = 'Inventory Model Advisor'
LOAD_TIMEOUT_MS = 5 * 60 * 1000  # a sleeping app can take a few minutes to start


def dashboard_loaded(page):
    """True once the dashboard's own text is visible, on the page or inside the app frame."""
    for frame in page.frames:
        try:
            if frame.get_by_text(READY_TEXT).first.is_visible():
                return True
        except Exception:
            continue
    return False


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 1400, 'height': 900})
        page.goto(URL, wait_until='domcontentloaded', timeout=120_000)
        page.wait_for_timeout(10_000)

        wake = page.get_by_role('button', name=WAKE_BUTTON)
        if wake.count() and wake.first.is_visible():
            print('App was asleep: pressing the wake-up button.')
            wake.first.click()
        else:
            print('App was awake.')

        waited = 0
        while not dashboard_loaded(page):
            if waited >= LOAD_TIMEOUT_MS:
                page.screenshot(path='keep-awake-failure.png', full_page=True)
                print('The dashboard did not load in time.', file=sys.stderr)
                return 1
            page.wait_for_timeout(5_000)
            waited += 5_000
        print('Dashboard is up.')
        browser.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
