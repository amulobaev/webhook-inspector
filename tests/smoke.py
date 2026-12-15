"""Check a freshly started Webhook Inspector container over HTTP and WebSocket."""

import json
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from websockets.sync.client import connect

BASE_URL = "http://127.0.0.1:8000"


def wait_for_viewer():
    deadline = time.monotonic() + 20
    while True:
        try:
            with urlopen(BASE_URL, timeout=3) as response:
                return response.read()
        except URLError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.25)


def main():
    page = wait_for_viewer()
    assert b"Webhook Inspector" in page
    for name in ("style.css", "app.js", "mark.svg"):
        path = f"/static/{name}"
        assert path.encode() in page, f"Missing asset link: {path}"
        with urlopen(BASE_URL + path, timeout=5) as response:
            assert response.read(), f"Empty asset: {path}"

    with connect("ws://127.0.0.1:8000/ws", origin=BASE_URL, open_timeout=5) as ws:
        assert json.loads(ws.recv(timeout=5)) == {"type": "history", "requests": []}
        payload = {"event": "order.paid"}
        request = Request(
            BASE_URL + "/hook/demo",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            receipt = json.load(response)
        assert receipt["status"] == "received"

        event = json.loads(ws.recv(timeout=5))
        assert event["type"] == "new_request"
        entry = event["request"]
        assert entry["id"] == receipt["id"]
        assert entry["method"] == "POST"
        assert entry["path"] == "/hook/demo"
        assert entry["body_parsed"] == payload

    print("Viewer assets and live webhook delivery passed.")


if __name__ == "__main__":
    main()
