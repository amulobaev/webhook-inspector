# Development and testing

The app uses FastAPI and Uvicorn. The browser loads plain HTML, CSS and JavaScript from the same server. There is no frontend build step or database.

## Run tests

From the repository root, create the virtual environment described in [Running locally](running.md#python-and-pip). The development requirements include the application dependencies.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

**Linux and macOS**

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

**uv**

```sh
uv run --python 3.13 --with-requirements requirements-dev.txt python -m pytest -q
```

The tests use isolated FastAPI instances and in-process HTTP and WebSocket clients. They cover capture, history limits, reconnects, body parsing, redaction, authentication and clearing across viewers.

## Continuous integration

The [CI workflow](../.github/workflows/ci.yml) runs two jobs in parallel on pushes to `main` and on pull requests. The Python job checks dependencies and runs pytest on Python 3.13. The Docker job builds the image and starts a fresh container with only its loopback interface enabled.

The [Docker smoke test](../tests/smoke.py) loads the viewer and its local assets, opens a WebSocket and posts a sample webhook. It checks that the live event contains the same ID as the HTTP response and the original JSON payload. The test runs inside the container without a published port, Traefik or deployment credentials.

## Work on the app

- [src/main.py](../src/main.py) defines the application factory, HTTP handlers, access checks and WebSocket broadcast logic.
- [src/templates/index.html](../src/templates/index.html) loads the layout and local assets. [app.js](../src/static/app.js) handles selection, live updates and clipboard operations. [style.css](../src/static/style.css) defines both themes and the narrow-screen layout.
- [tests/test_app.py](../tests/test_app.py) exercises the server contract described in the [API guide](api.md).

For development, append `--reload` to the Uvicorn command. Reloading Python code resets history. Refresh the browser after editing static files. Run one worker because each process owns its own history and viewer connections.

## Browser checks

1. Open two tabs. Click **Send test** in one and confirm the same event arrives in both.
2. Inspect **Body**, **Headers** and **Query**. Toggle **Raw**, then copy the body and compare it with the original text.
3. Filter the list by method and path. Switch themes and reload to check that the choice persists.
4. On a disposable test instance, confirm **Clear** in one tab. Both tabs should empty and remain empty after a refresh.
5. For a protected instance, check that signing in opens the live stream while a sender can still POST without viewer credentials.
