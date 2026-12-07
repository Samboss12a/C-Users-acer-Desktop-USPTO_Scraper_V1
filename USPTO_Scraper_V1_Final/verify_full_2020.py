"""Verify the full user-requested search against an isolated database."""
import io
import tempfile
import threading
import time
from pathlib import Path

from openpyxl import load_workbook
import app

folder = Path(tempfile.mkdtemp(prefix='uspto-full-2020-'))
app.DB_PATH = folder / 'state.sqlite3'
app.initialize()
app.headless_mode = True
app.vpn_mode = False
app.search_progress = {'total': 0, 'collected': 0}
app.stop_event.clear()
app.worker_thread = threading.Thread(target=app.run_trademark_search,
    args=('AD:[20200101 TO 20201231] AND NOT AT:*',), daemon=False)
print('TEST DIRECTORY:', folder, flush=True)
started = time.monotonic()
app.worker_thread.start()
while app.worker_thread.is_alive():
    app.worker_thread.join(timeout=20)
    data = app.status_data()
    job = data['job'] or {}
    print('PROGRESS:', round(time.monotonic() - started), 'seconds;',
          'collecting=', data['collecting'], 'total=', job.get('total'),
          'collected=', job.get('collected'), 'processed=', job.get('processed'),
          'pending=', job.get('pending'), 'message=', data['message'], flush=True)
print('FINAL:', app.message, flush=True)
if app.current_job:
    response = app.app.test_client().get('/api/export')
    if response.status_code != 200:
        raise RuntimeError('Export failed: ' + response.get_data(as_text=True))
    book = load_workbook(io.BytesIO(response.data), read_only=True, data_only=True)
    print('EXPORT:', sum(1 for _ in book['Results'].values) - 1,
          'ERRORS:', sum(1 for _ in book['Errors'].values) - 1, flush=True)
    book.close()
    (folder / 'results.xlsx').write_bytes(response.data)
