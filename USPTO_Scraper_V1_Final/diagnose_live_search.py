from playwright.sync_api import sync_playwright
import app

with sync_playwright() as playwright:
    with app.browser_session(playwright, False, True) as (context, popup):
        page = context.new_page()
        app.check_cyberghost(popup)
        page.goto(app.TMSEARCH_URL, wait_until="domcontentloaded", timeout=60000)
        print('INITIAL:', page.url, page.locator('#searchbar').input_value(), flush=True)
        page.get_by_role("combobox", name="Search refinment").click()
        page.get_by_role("option", name="Field tag and Search builder").click()
        page.locator("#searchbar").fill("AD:[2021-01-01 TO 2021-01-30] AND NOT AT:*")
        print('SUBMITTING:', page.url, page.locator('#searchbar').input_value(), flush=True)
        app.check_cyberghost(popup)
        page.get_by_role("button", name="search", exact=True).click()
        try:
            page.wait_for_function("() => document.querySelector('[aria-label^=\"Check to tag for \"]') || /Result 1 of 1|0 results/i.test(document.body.innerText)", timeout=60000)
        except Exception as exc:
            print("WAIT ERROR:", exc, flush=True)
        print("URL:", page.url, flush=True)
        print("BODY:", page.locator('body').inner_text()[:5000], flush=True)
        print("CHECKBOXES:", page.locator('input[type=checkbox]').count(), flush=True)
        print("CHECKBOX HTML:", page.locator('input[type=checkbox]').nth(1).evaluate('(e) => e.outerHTML + " PARENT " + e.parentElement.outerHTML.slice(0,800)'), flush=True)
