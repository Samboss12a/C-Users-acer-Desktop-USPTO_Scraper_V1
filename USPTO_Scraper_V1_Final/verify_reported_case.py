"""Verify the reported public TSDR case without changing saved jobs."""
from playwright.sync_api import sync_playwright
import app

with sync_playwright() as p:
    with app.browser_session(p, True, False) as (context, _):
        page = context.new_page()
        app.open_case(page, '50154660')
        result = app.scrape_case(page, '50154660')
        print('Status:', result['status'])
        print('Owner present:', bool(result['name']))
        print('Phone present:', bool(result['phone']))
        print('Email present:', bool(result['email']))
