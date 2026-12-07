USPTO Scraper - how to run
==========================

1. Install Python 3 from https://www.python.org/downloads/
   During install, tick "Add python.exe to PATH".
2. Google Chrome or Microsoft Edge is recommended. If neither is installed,
   the first run installs a built-in browser instead.
3. Double-click setup.bat ONCE. It creates a private Python environment in this
   folder (no administrator rights needed) and installs everything the scraper needs
   (takes a few minutes). Wait for "Setup complete!".
4. Double-click run.bat to start the scraper every time.
   (If you skip setup.bat, run.bat will still set things up on its first run.)
   Your browser opens to http://127.0.0.1:8765/ automatically.
5. Choose your Excel (.xlsx) file, pick the browser and VPN options, and click Start.
6. When finished, click Download to get the results workbook.

USPTO-style search builder
--------------------------
The local app also includes a search builder for USPTO Trademark Search. Select
a field tag, enter a value, and click Build criterion to create a field-tag
query. It supports mark, owner, goods/services, international and coordinated
classes, live/dead status, filing date, and abandonment date. The query remains
fully editable, so you can write or adjust the complete search manually.

Click Run USPTO search while the local app is running through run.bat. V1 opens
a visible browser, selects the official "Field tag and Search builder" mode,
enters the completed query, and clicks Search. You can then review the results
in the official USPTO browser window. The local app does not upload or store
searches on the USPTO website.

Notes
- Keep the black window open while using the scraper. Closing it stops the app.
- Progress is saved in scraper_state.sqlite3. Re-open the same file later to resume.
- If a search is stopped or fails after collecting serials, the app saves those
  serials as search-results-partial.xlsx. The search is incomplete; you can
  process the saved partial list, but it does not include all search results.
- A crash or forced close during search collection can still lose the serials
  collected in that phase. Processed case results are saved as the run proceeds.
- Cases run one at a time. Progress saves after each case.
- On a USPTO 403, the app waits 3 seconds between attempts, up to 3 total
  attempts per case; a third 403 pauses the run. A 429 pauses immediately.
- Use "Clear saved data" in the app to delete the saved progress.
- VPN option: CyberGhost must be installed in Chrome and connected to the
  United States. The scraper checks this before every request and stops if it is not.
