import unittest
import sqlite3
import random
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import app
from app import classify_case, parse_case_fields, scrape_case
from playwright.sync_api import sync_playwright


class CaseRulesTests(unittest.TestCase):
    def test_worker_retries_navigation_timeout_without_losing_result(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DB_PATH', Path(folder) / 'test.sqlite3'), patch.object(app, 'current_job', None), patch.object(app, 'message', ''):
            app.initialize()
            with app.connect() as db:
                db.execute("INSERT INTO rows(job_id,row_num,serial,status) VALUES ('j',2,'12345678','pending')")
            app.stop_event.clear()
            context = MagicMock()
            session = MagicMock()
            session.__enter__.return_value = (context, None)
            with patch.object(app, 'sync_playwright'), patch.object(app, 'browser_session', return_value=session), patch.object(app, 'open_case', side_effect=[app.PlaywrightError('Page.goto: net::ERR_TIMED_OUT'), None]) as action, patch.object(app, 'scrape_case', return_value={'status':'no_attorney','name':'Owner','phone':'123','email':'a@example.com'}), patch.object(app.stop_event, 'wait', return_value=False):
                app.run_worker('j', True, False)
            self.assertEqual(action.call_count, 2)
            with app.connect() as db:
                row = db.execute("SELECT status,name FROM rows WHERE job_id='j'").fetchone()
                self.assertEqual((row['status'], row['name']), ('no_attorney', 'Owner'))

    def test_worker_pauses_after_three_navigation_timeouts(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DB_PATH', Path(folder) / 'test.sqlite3'), patch.object(app, 'current_job', None), patch.object(app, 'message', ''):
            app.initialize()
            with app.connect() as db:
                db.execute("INSERT INTO rows(job_id,row_num,serial,status) VALUES ('j',2,'12345678','pending')")
                db.execute("INSERT INTO rows(job_id,row_num,serial,status) VALUES ('j',3,'23456789','pending')")
            app.stop_event.clear()
            session = MagicMock()
            session.__enter__.return_value = (MagicMock(), None)
            with patch.object(app, 'sync_playwright'), patch.object(app, 'browser_session', return_value=session), patch.object(app, 'open_case', side_effect=app.PlaywrightError('Page.goto: net::ERR_TIMED_OUT')) as action, patch.object(app.stop_event, 'wait', return_value=False):
                app.run_worker('j', True, False)
            self.assertEqual(action.call_count, 3)
            with app.connect() as db:
                rows = db.execute("SELECT serial,status FROM rows WHERE job_id='j' ORDER BY row_num").fetchall()
                self.assertEqual([(row['serial'], row['status']) for row in rows], [('12345678', 'error'), ('23456789', 'pending')])
    def test_worker_pauses_after_three_403_attempts(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DB_PATH', Path(folder) / 'test.sqlite3'), patch.object(app, 'current_job', None), patch.object(app, 'message', ''):
            app.initialize()
            with app.connect() as db:
                db.execute("INSERT INTO rows(job_id,row_num,serial,status) VALUES ('j',2,'12345678','pending')")
            app.stop_event.clear()
            context = MagicMock()
            session = MagicMock()
            session.__enter__.return_value = (context, None)
            with patch.object(app, 'sync_playwright'), patch.object(app, 'browser_session', return_value=session), patch.object(app, 'open_case', side_effect=app.AccessRestricted(403)) as action, patch.object(app, 'REQUEST_INTERVAL_SECONDS', 0), patch.object(app.stop_event, 'wait', return_value=False) as wait:
                app.run_worker('j', True, False)
            self.assertEqual(action.call_count, 3)
            self.assertEqual(wait.call_args_list, [unittest.mock.call(3), unittest.mock.call(3)])
            self.assertIn('403', app.message)
            with app.connect() as db:
                self.assertEqual(db.execute("SELECT status FROM rows WHERE job_id='j'").fetchone()['status'], 'error')
    def test_worker_continues_when_403_retry_succeeds(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DB_PATH', Path(folder) / 'test.sqlite3'), patch.object(app, 'current_job', None), patch.object(app, 'message', ''):
            app.initialize()
            with app.connect() as db:
                db.execute("INSERT INTO rows(job_id,row_num,serial,status) VALUES ('j',2,'12345678','pending')")
            app.stop_event.clear()
            session = MagicMock()
            session.__enter__.return_value = (MagicMock(), None)
            values = {'status':'no_attorney','name':'Owner','phone':'','email':''}
            with patch.object(app, 'sync_playwright'), patch.object(app, 'browser_session', return_value=session), patch.object(app, 'open_case', side_effect=[app.AccessRestricted(403), None]) as action, patch.object(app, 'scrape_case', return_value=values), patch.object(app.stop_event, 'wait', return_value=False):
                app.run_worker('j', True, False)
            self.assertEqual(action.call_count, 2)
            with app.connect() as db:
                self.assertEqual(db.execute("SELECT status FROM rows WHERE job_id='j'").fetchone()['status'], 'no_attorney')

    def test_429_still_pauses_without_retry(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DB_PATH', Path(folder) / 'test.sqlite3'), patch.object(app, 'current_job', None), patch.object(app, 'message', ''):
            app.initialize()
            with app.connect() as db:
                db.execute("INSERT INTO rows(job_id,row_num,serial,status) VALUES ('j',2,'12345678','pending')")
            app.stop_event.clear()
            session = MagicMock()
            session.__enter__.return_value = (MagicMock(), None)
            with patch.object(app, 'sync_playwright'), patch.object(app, 'browser_session', return_value=session), patch.object(app, 'open_case', side_effect=app.AccessRestricted(429)) as action, patch.object(app.stop_event, 'wait', return_value=False):
                app.run_worker('j', True, False)
            self.assertEqual(action.call_count, 1)
            self.assertIn('429', app.message)
    def test_stopping_during_403_wait_keeps_serial_pending(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DB_PATH', Path(folder) / 'test.sqlite3'), patch.object(app, 'current_job', None), patch.object(app, 'message', ''):
            app.initialize()
            with app.connect() as db:
                db.execute("INSERT INTO rows(job_id,row_num,serial,status) VALUES ('j',2,'12345678','pending')")
            app.stop_event.clear()
            session = MagicMock()
            session.__enter__.return_value = (MagicMock(), None)
            def stop_on_wait(seconds):
                if seconds == app.ACCESS_RETRY_DELAY_SECONDS:
                    app.stop_event.set()
                    return True
                return False
            try:
                with patch.object(app, 'sync_playwright'), patch.object(app, 'browser_session', return_value=session), patch.object(app, 'open_case', side_effect=app.AccessRestricted(403)), patch.object(app.stop_event, 'wait', side_effect=stop_on_wait):
                    app.run_worker('j', True, False)
                with app.connect() as db:
                    self.assertEqual(db.execute("SELECT status FROM rows WHERE job_id='j'").fetchone()['status'], 'pending')
            finally:
                app.stop_event.clear()
    def test_worker_processes_serials_without_batch_break(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DB_PATH', Path(folder) / 'test.sqlite3'), patch.object(app, 'current_job', None), patch.object(app, 'message', ''):
            app.initialize()
            with app.connect() as db:
                db.executemany("INSERT INTO rows(job_id,row_num,serial,status) VALUES ('j',?,?,'pending')", [(i, str(i)) for i in range(2, 29)])
            app.stop_event.clear()
            session = MagicMock()
            session.__enter__.return_value = (MagicMock(), None)
            values = {'status':'no_attorney','name':'Owner','phone':'','email':''}
            with patch.object(app, 'sync_playwright'), patch.object(app, 'browser_session', return_value=session), patch.object(app, 'open_case'), patch.object(app, 'scrape_case', return_value=values), patch.object(app, 'REQUEST_INTERVAL_SECONDS', 0), patch.object(app.stop_event, 'wait', return_value=False) as wait:
                app.run_worker('j', True, False)
            self.assertEqual(wait.call_args_list, [])
            with app.connect() as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM rows WHERE status='no_attorney'").fetchone()[0], 27)
    def test_partial_search_is_saved_as_labeled_workbook(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DB_PATH', Path(folder) / 'test.sqlite3'), patch.object(app, 'current_job', None):
            app.initialize()
            job = app.store_search_job(['12345678', '23456789'], partial=True)
            with app.connect() as db:
                saved = db.execute('SELECT filename FROM jobs WHERE id=?', (job,)).fetchone()
                rows = db.execute('SELECT serial, status FROM rows WHERE job_id=? ORDER BY row_num', (job,)).fetchall()
            self.assertIn('partial', saved['filename'])
            self.assertEqual([(r['serial'], r['status']) for r in rows], [('12345678', 'pending'), ('23456789', 'pending')])
    def test_pending_selection_keeps_original_order_for_mixed_duplicates(self):
        db = sqlite3.connect(':memory:')
        db.row_factory = sqlite3.Row
        db.execute('CREATE TABLE rows(job_id TEXT,row_num INTEGER,serial TEXT,status TEXT,updated_at REAL)')
        db.executemany('INSERT INTO rows VALUES (?,?,?,?,?)', [
            ('j', 2, 'A', 'pending', 10), ('j', 3, 'B', 'pending', 0),
            ('j', 5, 'A', 'pending', 0), ('j', 6, 'C', 'pending', 10)])
        self.assertEqual(app.next_pending_serial(db, 'j'), 'A')
        db.execute("UPDATE rows SET status='done' WHERE serial IN ('A','B')")
        self.assertEqual(app.next_pending_serial(db, 'j'), 'C')
        db.execute("UPDATE rows SET status='done'")
        self.assertIsNone(app.next_pending_serial(db, 'j'))
        db.close()
    def test_pending_selection_matches_previous_grouping(self):
        db = sqlite3.connect(':memory:')
        db.row_factory = sqlite3.Row
        db.execute('CREATE TABLE rows(job_id TEXT,row_num INTEGER,serial TEXT,status TEXT,updated_at REAL)')
        rng = random.Random(7)
        for iteration in range(50):
            db.execute('DELETE FROM rows')
            db.executemany('INSERT INTO rows VALUES (?,?,?,?,?)', [('j', i, str(rng.randrange(12)), rng.choice(['pending', 'done']), rng.choice([0, 1, 2])) for i in range(60)])
            row = db.execute("SELECT serial FROM rows WHERE job_id=? AND status='pending' GROUP BY serial ORDER BY MIN(CASE WHEN updated_at=0 THEN 0 ELSE 1 END), MIN(row_num) LIMIT 1", ('j',)).fetchone()
            self.assertEqual(app.next_pending_serial(db, 'j'), row['serial'] if row else None, iteration)
        db.close()
    def test_page_count_supports_thousands_separator(self):
        self.assertEqual(app.parse_search_pagination('Page 1 of 1,672'), (1, 1672))
    def test_search_pagination_reports_access_restriction(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='chrome', headless=True)
            page = browser.new_page()
            page.set_content('<div>Sorry, something went wrong. Error Code: 403</div>')
            with self.assertRaises(app.AccessRestricted):
                app.wait_for_search_page(page, 2, ['12345678'])
            browser.close()
    def test_pagination_waits_past_stale_results(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='chrome', headless=True)
            page = browser.new_page()
            page.set_content("<div id='results'>Page 3 of 4<br>Check to tag for 11111111</div><script>setTimeout(() => document.querySelector('#results').innerHTML='Page 3 of 4<br>Check to tag for 33333333', 300)</script>")
            app.wait_for_search_page(page, 3, {'11111111', '22222222'})
            self.assertIn('33333333', page.locator('body').inner_text())
            browser.close()
    def test_search_collection_status_replaces_previous_job(self):
        with patch.object(app, 'search_progress', {'total': 100, 'collected': 50}), patch.object(app, 'is_running', return_value=True):
            data = app.status_data()
        self.assertTrue(data['collecting'])
        self.assertEqual(data['job']['total'], 100)
        self.assertEqual(data['job']['collected'], 50)
        self.assertEqual(data['job']['processed'], 0)
    def test_search_honors_vpn_choice(self):
        client = app.app.test_client()
        with patch.object(app, 'is_running', return_value=False), patch.object(app.threading, 'Thread'):
            for vpn in (False, True):
                response = client.post('/api/trademark-search', json={'query': 'SN:12345678', 'headless': True, 'vpn': vpn}, headers={'X-CSRF-Token': app.CSRF_TOKEN})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(app.vpn_mode, vpn)
    def test_either_attorney_excludes_contact_details(self):
        for staff, record in (("Jane Smith", "None"), ("None", "John Smith")):
            result = classify_case(staff, record, "Owner", "123", "a@example.com")
            self.assertEqual(result, {"attorney": "Attorney", "name": "", "phone": "", "email": ""})

    def test_no_attorney_keeps_all_addresses(self):
        result = classify_case("None", "None", "Owner", "123", "a@example.com; b@other.org")
        self.assertEqual(result, {"attorney": "No attorney", "name": "Owner", "phone": "123", "email": "a@example.com; b@other.org"})

    def test_unknown_attorney_status_is_not_treated_as_absent(self):
        with self.assertRaises(ValueError):
            classify_case(None, "None", "Owner", "123", "a@example.com")

    def test_present_but_blank_tm_attorney_is_absent(self):
        result = classify_case("", "None", "Owner", "123", "a@example.com")
        self.assertEqual(result['attorney'], 'No attorney')

    def test_case_fields_preserve_addresses_and_skip_attorney(self):
        fields = {"staff": "None", "record": "Attorney of Record - None", "owner": "Owner", "phone": "123", "emails": "one@example.com; two@example.org"}
        self.assertEqual(parse_case_fields(fields)["email"], "one@example.com; two@example.org")
        fields["staff"] = "Examiner"
        self.assertEqual(parse_case_fields(fields)["status"], "attorney")
        self.assertEqual(parse_case_fields(fields)["email"], "")

    def test_scrapes_sections_and_skips_examining_attorney(self):
        html = '''<div class="key">US Serial Number:</div><div>12345678</div>
        <div class="expand_wrapper"><span data-sectiontitle="TM Staff and Location Information"><a>Staff</a></span><div class="sectionContainer"><div class="key">TM Attorney:</div><div class="value">Examiner</div></div></div>
        <div class="expand_wrapper"><span data-sectiontitle="Attorney/Correspondence Information"><a>Attorney</a></span><div class="sectionContainer"><div class="caption">Attorney of Record - None</div><div class="caption">Correspondent</div><div><span class="key">Phone:</span><span class="value">123</span></div></div></div>
        <div class="expand_wrapper"><span data-sectiontitle="Current Owner(s) Information"><a>Owner</a></span><div class="sectionContainer"><div class="key">Owner Name:</div><div class="value">Owner</div></div></div>'''
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page()
            page.set_content(html)
            result = scrape_case(page, '12345678')
            browser.close()
        self.assertEqual(result['status'], 'attorney')
        self.assertEqual(result['phone'], '')

    def test_attorney_record_does_not_require_owner_section(self):
        html = '''<div class="key">US Serial Number:</div><div>12345678</div>
        <div class="expand_wrapper"><span data-sectiontitle="TM Staff and Location Information"><a>Staff</a></span><div class="sectionContainer"><div class="key">TM Attorney:</div><div class="value">Examiner</div></div></div>
        <div class="expand_wrapper"><span data-sectiontitle="Attorney/Correspondence Information"><a>Attorney</a></span><div class="sectionContainer"><div class="caption">Attorney of Record - None</div></div></div>'''
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page()
            page.set_content(html)
            result = scrape_case(page, '12345678')
            browser.close()
        self.assertEqual(result['status'], 'attorney')

    def test_scrapes_blank_tm_attorney_and_multiple_email_links(self):
        html = '''<div class="key">US Serial Number:</div><div>90315052</div>
        <div class="expand_wrapper"><span data-sectiontitle="TM Staff and Location Information"><a>Staff</a></span><div class="sectionContainer"><div class="key">TM Attorney:</div><div class="value"></div></div></div>
        <div class="expand_wrapper"><span data-sectiontitle="Attorney/Correspondence Information"><a>Attorney</a></span><div class="sectionContainer"><div class="caption">Attorney of Record - None</div><div class="caption">Correspondent</div><div><span class="key">Phone:</span><span class="value">323-538-6018</span></div><div><span class="key">Correspondent e-mail:</span><span class="value"><a href="mailto:one@example.com">one@example.com</a><a href="mailto:two@example.org">two@example.org</a></span></div></div></div>
        <div class="expand_wrapper"><span data-sectiontitle="Current Owner(s) Information"><a>Owner</a></span><div class="sectionContainer"><div class="key">Owner Name:</div><div class="value">Owner</div></div></div>'''
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page()
            page.set_content(html)
            result = scrape_case(page, '90315052')
            browser.close()
        self.assertEqual(result['status'], 'no_attorney')
        self.assertEqual(result['phone'], '323-538-6018')
        self.assertEqual(result['email'], 'one@example.com; two@example.org')

    def test_explicit_no_tm_staff_is_not_a_parse_error(self):
        html = '''<div class="key">US Serial Number:</div><div>50154660</div>
        <div class="expand_wrapper"><span data-sectiontitle="TM Staff and Location Information"><a>Staff</a></span><div class="sectionContainer"><div class="caption">TM Staff Information - None</div><div class="caption">File Location</div></div></div>
        <div class="expand_wrapper"><span data-sectiontitle="Attorney/Correspondence Information"><a>Attorney</a></span><div class="sectionContainer"><div class="caption">Attorney of Record - None</div><div class="caption">Correspondent</div><div><span class="key">Phone:</span><span class="value">123</span></div><div><span class="key">Correspondent e-mail:</span><span class="value"><a href="mailto:a@example.com">a@example.com</a></span></div></div></div>
        <div class="expand_wrapper"><span data-sectiontitle="Current Owner(s) Information"><a>Owner</a></span><div class="sectionContainer"><div class="key">Owner Name:</div><div class="value">Owner</div></div></div>'''
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='chrome', headless=True)
            page = browser.new_page()
            page.set_content(html)
            result = scrape_case(page, '50154660')
            browser.close()
        self.assertEqual(result['status'], 'no_attorney')
        self.assertEqual(result['phone'], '123')
        self.assertEqual(result['email'], 'a@example.com')


if __name__ == "__main__":
    unittest.main()
