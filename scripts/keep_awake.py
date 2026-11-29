"""Open the deployed PGAMP Portal in a headless browser so Streamlit Community Cloud keeps it awake.

Community Cloud puts an app to sleep after 12 hours without visitors. A plain HTTP request
does not count as a visit, so this opens the page like a person would and, if the app is
already asleep, presses the "Yes, get this app back up!" button.

Run by .github/workflows/keep-awake.yml. Locally: python scripts/keep_awake.py https://<app>.streamlit.app
Needs `pip install playwright && playwright install chromium` (not in requirements.txt, so the
deployed app stays small).
"""
import sys

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

WAKE_TEXT = "get this app back up"


def main(url: str) -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=90_000)
        page.wait_for_timeout(15_000)
        button = page.get_by_role("button", name=WAKE_TEXT, exact=False)
        if button.count():
            print("App was asleep; pressing the wake button.")
            button.first.click()
            page.wait_for_timeout(90_000)  # give the app time to boot
        else:
            print("App is awake; the visit resets the 12-hour sleep timer.")
        try:
            # The app itself loads in an iframe titled "streamlitApp" (the sleep page only has a status iframe).
            page.wait_for_selector('iframe[title="streamlitApp"]', state="attached", timeout=60_000)
            print("App page loaded.")
            ok = True
        except PlaywrightTimeout:
            print("The app frame did not appear; check the app in a browser.")
            ok = False
        browser.close()
    return 0 if ok else 1  # a failed run makes GitHub email the repo owner


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        sys.exit("usage: python scripts/keep_awake.py https://<app>.streamlit.app")
    sys.exit(main(sys.argv[1]))
