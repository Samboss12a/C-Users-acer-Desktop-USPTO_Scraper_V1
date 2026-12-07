"""Verify a small live search and export without touching saved user jobs."""
import io
import tempfile
from pathlib import Path
from openpyxl import load_workbook
import app

app.DB_PATH = Path(tempfile.mkdtemp(prefix='uspto-search-check-')) / 'state.sqlite3'
app.initialize()
app.headless_mode = True
app.vpn_mode = False
app.search_progress = {'total': 0, 'collected': 0}
app.run_trademark_search('SN:90315052 OR SN:88391057')
status = app.status_data()
print('STATUS:', status['message'], status['job'], flush=True)
if app.current_job:
    response = app.app.test_client().get('/api/export')
    if response.status_code != 200:
        raise RuntimeError('Export failed')
    book = load_workbook(io.BytesIO(response.data), read_only=True, data_only=True)
    rows = list(book['Results'].values)
    print('EXPORTED:', len(rows) - 1, 'STATUSES:', [row[-1] for row in rows[1:]], flush=True)
    print('ERRORS:', list(book['Errors'].values), flush=True)
    book.close()
