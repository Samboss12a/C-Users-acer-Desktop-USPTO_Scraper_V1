"""Compare pending-row selection on a synthetic large job."""
import sqlite3
import time
import app

db = sqlite3.connect(':memory:')
db.row_factory = sqlite3.Row
db.executescript('''CREATE TABLE rows (job_id TEXT, row_num INTEGER, serial TEXT, status TEXT, updated_at REAL);
CREATE INDEX rows_job_status ON rows(job_id,status);
CREATE INDEX rows_pending_order ON rows(job_id,status,row_num,serial);
CREATE INDEX rows_pending_serial ON rows(job_id,status,serial,updated_at);
CREATE INDEX rows_pending_time ON rows(job_id,status,updated_at);''')
db.executemany('INSERT INTO rows VALUES (?,?,?,?,?)', (('job', i, str(i), 'pending', 0) for i in range(83561)))
old = """SELECT serial FROM rows WHERE job_id = ? AND status = 'pending'
    GROUP BY serial ORDER BY MIN(CASE WHEN updated_at = 0 THEN 0 ELSE 1 END), MIN(row_num) LIMIT 1"""
start = time.perf_counter()
expected = db.execute(old, ('job',)).fetchone()['serial']
old_time = time.perf_counter() - start
start = time.perf_counter()
for _ in range(1000):
    assert app.next_pending_serial(db, 'job') == expected
new_time = (time.perf_counter() - start) / 1000
print(f'old: {old_time:.6f}s; new average: {new_time:.6f}s; same serial: {expected}')
