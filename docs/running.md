# Running locally

Start in the directory containing `requirements.txt`. Choose one method. Each serves the same viewer at [http://127.0.0.1:8000](http://127.0.0.1:8000) and runs in the foreground. Stop it with `Ctrl+C`.

A service running on your own computer can send requests to this address. For an external provider that needs a public callback URL, use the [VPS guide](traefik.md).

## Python and pip

Use Python 3.13 or newer with `venv` and `pip`. These commands call the virtual environment directly, so shell activation is optional.

### Windows PowerShell

Set up once, then repeat the install command whenever `requirements.txt` changes.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the server.

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.main:app --no-access-log
```

If Windows only recognizes the Python launcher, use `py -3.13 -m venv .venv` with an installed version.

### Linux and macOS

Set up once.

```bash
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Start the server.

```bash
.venv/bin/python -m uvicorn src.main:app --no-access-log
```

## uv

With `uv` installed, run the following command on Windows, Linux or macOS. It resolves the interpreter and dependencies without a separate setup step.

```sh
uv run --python 3.13 --with-requirements requirements.txt python -m uvicorn src.main:app --no-access-log
```

## Docker

Start Docker Desktop or Docker Engine. Build the image once and rebuild after changing source files or dependencies.

```sh
docker build -t webhook-inspector .
docker run --rm -p 127.0.0.1:8000:8000 webhook-inspector
```

Only the loopback interface is published. The container runs as a non-root user and is removed when stopped. The Compose file targets [Traefik on a VPS](traefik.md).

## Verify delivery

Open the viewer and wait for **Live**. Click **Send test**, or run one of these examples in a second terminal.

**PowerShell**

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/hook/orders?source=checkout' -ContentType 'application/json' -Body '{"event":"order.paid","total":49.95}'
```

**Bash or zsh**

```bash
curl -i 'http://127.0.0.1:8000/hook/orders?source=checkout' \
  -H 'Content-Type: application/json' \
  -d '{"event":"order.paid","total":49.95}'
```

Expect HTTP 200 and a unique request ID. Select the new POST in the viewer. **Body** shows the order event and **Query** shows `source` with the value `checkout`.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Port 8000 is busy | Append `--port 8080` to the Uvicorn command or use `-p 127.0.0.1:8080:8000` with Docker. Open port 8080 in the browser. |
| Cannot import `src.main` | Run from the repository root. The Docker image uses a different working directory internally. |
| Old styles or oversized icons | Reload the page with the browser cache bypassed. For Docker, rebuild the image and start a new container. |
| The viewer keeps reconnecting | Check the server terminal and the WebSocket connection to `/ws`. Reinstall the dependencies from `requirements.txt` if WebSocket support is missing. |
| History disappears | History belongs to one process. A restart, code reload or confirmed **Clear** removes it. |
