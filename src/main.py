import asyncio
import base64
import json
import os
import secrets
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import HTTPConnection

ROOT = Path(__file__).resolve().parent
HISTORY_SIZE = 100
MAX_BODY_BYTES = 256 * 1024
METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
SENSITIVE_FIELDS = {
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "api-key",
    "apikey",
    "key",
    "password",
    "secret",
    "token",
    "access-token",
    "refresh-token",
    "x-auth-token",
    "signature",
}


def redact(fields):
    return {
        name: "[redacted]"
        if name.lower().replace("_", "-") in SENSITIVE_FIELDS
        else value
        for name, value in fields.items()
    }


async def read_body(request: Request) -> tuple[str, int]:
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BODY_BYTES:
            raise HTTPException(413, "Request body exceeds 256 KiB")
        data.extend(chunk)
    return data.decode("utf-8", errors="replace"), len(data)


def check_depth(value, depth=0):
    if depth > 64:
        raise ValueError("JSON too deeply nested for formatting")
    if isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            check_depth(child, depth + 1)


def parse_body(text: str):
    try:
        value = json.loads(text)
        check_depth(value)
        # Reject non-finite numbers and unmatched surrogates before broadcasting.
        json.dumps(value, allow_nan=False, ensure_ascii=False).encode("utf-8")
        return value, True
    except (ValueError, RecursionError):
        return None, False


def same_origin(connection: HTTPConnection) -> bool:
    origin = connection.headers.get("origin")
    host = connection.headers.get("host")
    return origin is None or origin in (f"http://{host}", f"https://{host}")


class History:
    def __init__(self):
        self.requests = deque(maxlen=HISTORY_SIZE)
        self.listeners: set[asyncio.Queue] = set()

    def snapshot(self):
        return {"type": "history", "requests": list(self.requests)}

    def publish(self, event):
        for queue in self.listeners:
            # Slow viewers catch up with a snapshot without blocking webhook senders.
            if queue.full():
                queue.get_nowait()
                queue.put_nowait(self.snapshot())
            else:
                queue.put_nowait(event)

    async def stream(self, ws: WebSocket):
        queue = asyncio.Queue(maxsize=1)
        self.listeners.add(queue)
        try:
            await ws.send_json(self.snapshot())
            while True:
                await ws.send_json(await queue.get())
        finally:
            self.listeners.remove(queue)


def create_app(password: str = "") -> FastAPI:
    app = FastAPI(title="Webhook Inspector", openapi_url=None)
    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    history = History()
    credentials = base64.b64encode(f"inspector:{password}".encode()).decode()

    def authorized(connection: HTTPConnection) -> bool:
        scheme, _, token = connection.headers.get("authorization", "").partition(" ")
        return not password or (
            scheme.lower() == "basic"
            and secrets.compare_digest(token.encode(), credentials.encode())
        )

    def require_viewer(request: Request):
        if not authorized(request):
            raise HTTPException(
                401,
                "Sign in to inspect requests",
                headers={
                    "WWW-Authenticate": 'Basic realm="Webhook Inspector", charset="UTF-8"'
                },
            )

    @app.get("/")
    async def index(request: Request):
        require_viewer(request)
        return FileResponse(
            ROOT / "templates" / "index.html",
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
                "Referrer-Policy": "no-referrer",
            },
        )

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket):
        if not authorized(ws) or not same_origin(ws):
            await ws.close(code=1008)
            return
        await ws.accept()
        sender = asyncio.create_task(history.stream(ws))
        try:
            async for _ in ws.iter_text():
                pass
        finally:
            sender.cancel()
            try:
                await sender
            except (asyncio.CancelledError, WebSocketDisconnect):
                pass

    @app.delete("/api/requests", status_code=204)
    async def clear_history(request: Request):
        require_viewer(request)
        if not same_origin(request):
            raise HTTPException(403, "Cross-origin request denied")
        history.requests.clear()
        history.publish(history.snapshot())

    @app.api_route("/hook", methods=METHODS)
    @app.api_route("/hook/{path:path}", methods=METHODS)
    async def catch_webhook(request: Request):
        text, size = await read_body(request)
        parsed, is_json = parse_body(text)
        entry = {
            "id": uuid4().hex,
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "method": request.method,
            "path": request.scope["path"],
            "query": redact(request.query_params),
            "headers": redact(request.headers),
            "body_raw": text,
            "body_size": size,
            "body_parsed": parsed,
            "is_json": is_json,
            "client": request.client.host if request.client else "unknown",
        }
        history.requests.appendleft(entry)
        history.publish({"type": "new_request", "request": entry})
        return {"status": "received", "id": entry["id"]}

    return app


app = create_app(os.getenv("INSPECTOR_PASSWORD", ""))
