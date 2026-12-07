"""Exercise upload, live TSDR scraping, and export in an isolated database."""
import io
import tempfile
from pathlib import Path

from openpyxl import Workbook, load_workbook
import app

app.DB_PATH = Path(tempfile.mkdtemp(prefix='uspto-case-check-')) / 'state.sqlite3'
app.initialize()
data = io.BytesIO(Path(r'C:\Users\acer\Desktop\dead serials - Copy.xlsx').read_bytes())
client = app.app.test_client()
headers = {'X-CSRF-Token': app.CSRF_TOKEN}
response = client.post('/api/upload', data={'file': (data, 'case.xlsx')}, headers=headers)
assert response.status_code == 200, response.get_data(as_text=True)
app.stop_event.clear()
app.run_worker(app.current_job, True, False)
status = app.status_data()
print('STATUS:', status['message'], status['job'], flush=True)
response = client.get('/api/export')
assert response.status_code == 200
output = load_workbook(io.BytesIO(response.data), read_only=True, data_only=True)
print('EXPORTED ROWS:', sum(1 for _ in output['Results'].values) - 1, flush=True)
print('ERRORS:', list(output['Errors'].values), flush=True)
output.close()
