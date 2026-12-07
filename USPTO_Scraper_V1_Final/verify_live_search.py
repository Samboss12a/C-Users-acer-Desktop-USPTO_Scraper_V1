"""Run the requested live search using an isolated test database."""
import tempfile
from pathlib import Path

import app

test_dir = Path(tempfile.mkdtemp(prefix="uspto-live-check-"))
app.DB_PATH = test_dir / "state.sqlite3"
app.initialize()
app.headless_mode = False
app.vpn_mode = True
app.run_trademark_search("AD:[2021-01-01 TO 2021-01-30] AND NOT AT:*")
print("Status:", app.message, flush=True)
print("Test directory:", test_dir, flush=True)
if app.current_job:
    with app.app.test_request_context("/api/export"):
        response = app.export()
        if hasattr(response, "get_data"):
            (test_dir / "results.xlsx").write_bytes(response.get_data())
    print("Counts:", app.status_data()["job"], flush=True)
