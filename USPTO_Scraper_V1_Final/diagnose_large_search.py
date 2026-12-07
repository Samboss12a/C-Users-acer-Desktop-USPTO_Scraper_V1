from playwright.sync_api import sync_playwright
import app

with sync_playwright() as playwright:
    browser = app.launch_browser(playwright, True)
    page = browser.new_page()
    page.on('response', lambda response: print('HTTP ERROR:', response.status, response.url, flush=True) if response.status >= 400 else None)
    page.goto(app.TMSEARCH_URL, wait_until='domcontentloaded', timeout=60000)
    page.get_by_role('combobox', name='Search refinment').click()
    page.get_by_role('option', name='Field tag and Search builder').click()
    page.locator('#searchbar').fill('AD:[20200101 TO 20201231] AND NOT AT:*')
    page.get_by_role('button', name='search', exact=True).click()
    page.wait_for_function("() => /results\\b/i.test(document.body.innerText) && /Check to tag for \\d+/i.test(document.body.innerText)", timeout=60000)
    page.get_by_role('button', name='Sort', exact=True).click()
    page.get_by_role('radio', name='Serial (0-9)').check()
    app.wait_for_search_page(page, 1, [])
    page.locator('#pageSizeButton').click()
    page.get_by_text('100 per page', exact=True).click()
    page.wait_for_function("() => [...document.body.innerText.matchAll(/Check to tag for\\s+\\d+/g)].length === 100", timeout=30000)
    app.wait_for_search_page(page, 1, [])
    import re
    for _ in range(102):
        text = page.locator('body').inner_text()
        current, total = app.parse_search_pagination(text)
        serials = re.findall(r'Check to tag for\s+(\d{1,8})\b', text)
        print('PAGE:', current, 'OF:', total, 'RECORDS:', len(serials), flush=True)
        if current == total:
            break
        page.get_by_role('link', name='navigate_next').click()
        try:
            app.wait_for_search_page(page, current + 1, serials[-1:])
        except Exception:
            print('PAGE FAILURE:', page.url, page.locator('body').inner_text()[-3000:], flush=True)
            raise
    browser.close()
