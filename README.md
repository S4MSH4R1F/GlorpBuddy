# GlorpBuddy

A calendar and time tracker that shows where your hours go.

**Built with:** Python, Flask, SQLAlchemy, SQLite, JavaScript, FullCalendar, Chart.js

## Features

- Year, month, week and day views
- Add, edit, drag, resize and delete time entries
- Custom categories, each with its own color
- Bar chart and circle graph of hours for whatever period is on screen
- Filter the calendar and chart by category

## Run it

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. You need to be online, because the calendar and
chart libraries load from the web. Your data is saved in `instance/glorpbuddy.db`,
which git ignores, so each person has their own.

## Run the tests

```bash
python -m pytest
```

## Where things are

| File | What it does |
|---|---|
| `app.py` | Routes: the URLs the page calls to load and save data |
| `models.py` | Database tables |
| `templates/index.html` | The page |
| `static/app.js` | Calendar, chart and form behavior |
| `static/style.css` | Styling |
| `tests/test_app.py` | Tests, run by GitHub on every push to main and every pull request |

## Changing the database

`create_all()` only creates missing tables. If you add a column in `models.py`,
delete `instance/glorpbuddy.db` and restart. This erases your local entries, so
switch to Flask-Migrate once you have data you want to keep.
