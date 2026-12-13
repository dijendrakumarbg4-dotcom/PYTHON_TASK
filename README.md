# TaskTrack

A demo-mode to-do and reminder app built with Flask, SQLite, HTML, CSS, and JavaScript.

## Run on Windows

Open the project folder in the VS Code terminal and run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:FLASK_SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
python app.py
```

Open **http://127.0.0.1:5000**. Keep the same secret key while using the app; changing it signs out existing sessions. For a deployed app, configure a persistent secret through the hosting provider's environment settings instead of generating one at each start.

The app runs with debug mode off. Demo access is enabled by default. Choose **Open my task dashboard** to open the shared demo workspace. Set `$env:TASKTRACK_DEMO_MODE = 'false'` before starting Flask to disable demo access.

## Data and migration

The SQLite database is `todo.db` beside `database.py`, regardless of the directory used to launch the app. It is created automatically if missing.

The demo now uses one persistent local task space. On first startup after this upgrade, existing task rows with older or missing owners are assigned to that demo space. Before changing ownership, the app creates a timestamped SQLite backup beside the database. Keep that backup until you have confirmed your tasks are present.

## Deploy on Render

The root `render.yaml` configures a Python web service, a generated secret key, and a 1 GB persistent disk mounted at `/var/data`. The deployed SQLite database is stored on that disk so tasks survive restarts and deploys. The Blueprint uses a paid web-service plan because Render persistent disks are only available on paid services; review Render's current pricing before creating the service.

1. Push this project to a GitHub repository. `.gitignore` excludes the local database, backups, virtual environment, and unused `google-services.json`.
2. In Render, choose **New > Blueprint**, connect the GitHub repository, and select `render.yaml`.
3. Review the service plan and disk cost in Render before confirming creation.
4. After the first successful deploy, open the service's `onrender.com` URL.

The hosted database starts empty; the local `todo.db` is intentionally not uploaded. This is a public demo with one shared task space, so visitors can view and change tasks they add. Do not enter personal or sensitive tasks.

## Tests

Install dependencies as above, then run:

```powershell
python -m pytest
```

Tests use a temporary SQLite database and do not modify the project's `todo.db`.

## Main files

- `app.py`: Flask routes, demo session, CSRF protection, validation, and error pages.
- `database.py`: SQLite setup, safe connection handling, migration, and task queries.
- `templates/`: shared layout, welcome page, dashboard, edit page, and error pages.
- `static/`: responsive styling, light/dark themes, and browser interactions.
- `requirements.txt`: Flask, Flask-WTF (CSRF protection), and pytest.
