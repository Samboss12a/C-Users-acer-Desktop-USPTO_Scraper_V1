"""Inspect USPTO pagination without writing user data."""
import re
from playwright.sync_api import sync_playwright
import app

with sync_playwright() as p:
    browser = app.launch_browser(p, True)
    page = browser.new_page()
    page.goto(app.TMSEARCH_URL, wait_until='domcontentloaded', timeout=60000)
    page.get_by_role('combobox', name='Search refinment').click()
    page.get_by_role('option', name='Field tag and Search builder').click()
    page.locator('#searchbar').fill('AD:[2021-01-01 TO 2021-01-30] AND NOT AT:*')
    page.get_by_role('button', name='search', exact=True).click()
    page.wait_for_function("() => /Check to tag for \\d+/i.test(document.body.innerText)", timeout=60000)
    page.get_by_role('button', name='Sort', exact=True).click()
    page.get_by_role('radio', name='Serial (0-9)').check()
    app.wait_for_search_page(page, 1, set())
    seen = set()
    for _ in range(20):
        body = page.locator('body').inner_text()
        batch = re.findall(r'Check to tag for\s+(\d{1,8})\b', body)
        page_info = re.search(r'Page\s+(\d+)\s+of\s+(\d+)', body)
        dupes = set(batch) & seen
        print('page', page_info.group(0) if page_info else '?', 'count', len(batch), 'first', batch[:3], 'duplicates', len(dupes), 'examples', list(dupes)[:5], flush=True)
        if not batch or dupes or not page_info: break
        seen.update(batch)
        page.get_by_role('link', name='navigate_next').click()
        try:
            app.wait_for_search_page(page, int(page_info.group(1)) + 1, seen)
        except Exception:
            body = page.locator('body').inner_text()
            batch = re.findall(r'Check to tag for\s+(\d{1,8})\b', body)
            print('AFTER WAIT:', page.url, re.findall(r'Page\s+\d+\s+of\s+\d+', body), 'count', len(batch), 'first', batch[:3], 'duplicates', len(set(batch) & seen), 'BODY', body[:1000], flush=True)
            raise
    browser.close()
