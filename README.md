# Findly — Campus Lost & Found

A responsive browser-based lost-and-found site built with Python's standard
library, SQLite, HTML, CSS, and JavaScript. Its clean dashboard and sidebar
navigation are inspired by the shared design references. No third-party
packages or build step are required.

## Run the website

From this directory:

```bash
python3 main.py
```

Open **http://127.0.0.1:8000** in your browser. Keep the terminal running while
you use the site; press **Ctrl+C** to stop it. The SQLite database is created
automatically at `database/lost_found.db`.

## Use

- **Overview** summarizes reports, recent activity, and possible matches.
- **Report lost** and **Report found** add an item to the campus board.
- **Browse items** searches and filters reports; mark items reunited or delete
  outdated reports.
- **Possible matches** shows suggested pairs based on item name, category,
  location, and description. Suggestions need human confirmation.

Reports require a name, category, description, location, and date. Contact
information is optional, and dates cannot be later than today. A confirmed
lost/found pair counts as one reunion; older recovered reports with a strong
similarity are linked automatically when the app starts. The site is responsive
and works on smaller screens.

## Tests

Run the database, matching, and web API tests with:

```bash
python3 -m unittest discover -s tests -v
```
