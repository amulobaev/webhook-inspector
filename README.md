# Webhook Inspector

[![CI](https://github.com/amulobaev/webhook-inspector/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/amulobaev/webhook-inspector/actions/workflows/ci.yml)

See exactly what a webhook sender delivered. Point it at `/hook/<path>` and inspect the method, path, headers, query parameters and body in your browser as each request arrives.

![Webhook Inspector showing six incoming requests and the formatted JSON payload for an order.paid event](docs/images/webhook-inspector.png)

## Quick start with Docker

Start Docker Desktop or Docker Engine, then run these commands from the repository root.

```sh
docker build -t webhook-inspector .
docker run --rm -p 127.0.0.1:8000:8000 webhook-inspector
```

Open [127.0.0.1:8000](http://127.0.0.1:8000), wait for **Live**, then click **Send test**. The browser sends a real POST to `/hook/demo`. Switch between **Body**, **Headers** and **Query** to inspect it. Use **Copy URL** to try your own sender. Press `Ctrl+C` in the terminal to stop.

## Run locally with Python

Run these commands from the repository root with Python 3.13 or newer. The first two commands create an isolated environment and install dependencies. On subsequent runs, use only the last command.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn src.main:app --no-access-log
```

**Linux and macOS**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn src.main:app --no-access-log
```

## Setup guides

| Environment | Guide |
| --- | --- |
| Docker on your computer | [Build and run the image](docs/running.md#docker) |
| Python with pip, or a single command with uv | [Local setup](docs/running.md) |
| VPS with an existing Traefik instance | [HTTPS and viewer authentication](docs/traefik.md) |

## What to expect

- Filter by HTTP method or path. Select a request to keep it in focus while new events arrive.
- Compare formatted JSON with the original text. **Copy** copies the original body.
- FastAPI streams updates over WebSocket to a plain JavaScript client. One process keeps the latest 100 requests in memory, with a 256 KiB limit per body.
- **Clear** removes history for every connected viewer after confirmation. Restarting the process also clears it.

Use test data. The local viewer is open by default. The VPS configuration requires a password for the viewer and leaves webhook delivery open. Some headers and query parameters are masked, but paths and bodies remain visible.

[HTTP and WebSocket API](docs/api.md) · [Development and testing](docs/development.md)
