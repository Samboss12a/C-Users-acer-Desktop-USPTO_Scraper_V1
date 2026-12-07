"""Check basic browser connectivity with and without the optional VPN."""
from playwright.sync_api import sync_playwright
import app

for vpn in (False, True):
    try:
        with sync_playwright() as playwright:
            with app.browser_session(playwright, True, vpn) as (context, popup):
                if popup is not None:
                    app.check_cyberghost(popup)
                page = context.new_page()
                response = page.goto('https://www.uspto.gov/', wait_until='domcontentloaded', timeout=30000)
                print('CyberGhost', 'on' if vpn else 'off', 'HTTP:', response.status if response else 'no response', flush=True)
    except Exception as exc:
        print('CyberGhost', 'on' if vpn else 'off', 'error:', type(exc).__name__, str(exc)[:350], flush=True)
