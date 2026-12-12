"""Open the live app in a headless browser so Streamlit Cloud does not put it to sleep.

Streamlit Community Cloud sleeps an app after a period with no visitors; the next
visitor then waits on a "waking up" screen. A real browser session (not a plain
HTTP request) counts as a visit. If the app is already asleep, this presses the
wake-up button and waits for the app to load.
"""
import sys

from playwright.sync_api import sync_playwright

URL = "https://nexus-solana.streamlit.app/"


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_timeout(5_000)
        wake = page.get_by_role("button", name="Yes, get this app back up!")
        if wake.count():
            print("App was asleep: waking it up")
            wake.first.click()
        # The app runs inside an iframe on streamlit.app; wait until it has drawn.
        for _ in range(36):
            frame = next((f for f in page.frames if "/~/+/" in f.url), None)
            target = frame or page
            if target.locator('[data-testid="stApp"]').count():
                print("App is up")
                browser.close()
                return 0
            page.wait_for_timeout(5_000)
        print("App did not finish loading in 3 minutes")
        browser.close()
        return 1


if __name__ == "__main__":
    sys.exit(main())
