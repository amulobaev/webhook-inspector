import base64

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.main import MAX_BODY_BYTES, METHODS, create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as session:
        yield session


def test_ui_and_assets(client):
    assert "Webhook Inspector" in client.get("/").text
    for name in ("style.css", "app.js", "mark.svg"):
        assert client.get(f"/static/{name}").status_code == 200


@pytest.mark.parametrize("method", METHODS)
def test_supported_methods(client, method):
    response = client.request(method, "/hook")
    assert response.status_code == 200
    with client.websocket_connect("/ws") as ws:
        (entry,) = ws.receive_json()["requests"]
        assert entry["method"] == method
        assert entry["path"] == "/hook"


@pytest.mark.parametrize(
    "body,valid",
    [
        ("false", True),
        ("0", True),
        ("null", True),
        ('{"name":"Zoë"}', True),
        ("", False),
        ("{", False),
        ("NaN", False),
        ("1e999", False),
        (r'"\ud800"', False),
        ("[" * 1500 + "]" * 1500, False),
    ],
)
def test_body_formats(client, body, valid):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"type": "history", "requests": []}
        response = client.post("/hook/orders/paid", content=body)
        event = ws.receive_json()
        assert event["type"] == "new_request"
        entry = event["request"]
        assert entry["path"] == "/hook/orders/paid"
        assert entry["is_json"] is valid
        assert entry["body_raw"] == body
        assert entry["timestamp"].endswith("Z")
        assert response.json() == {"status": "received", "id": entry["id"]}


def test_size_limit_includes_streamed_requests(client):
    data = b"x" * MAX_BODY_BYTES
    assert client.post("/hook", content=data).status_code == 200
    assert client.post("/hook", content=iter([data, b"x"])).status_code == 413
    with client.websocket_connect("/ws") as ws:
        assert len(ws.receive_json()["requests"]) == 1


def test_history_is_newest_first_and_bounded(client):
    ids = [client.get("/hook").json()["id"] for _ in range(102)]
    assert len(set(ids)) == len(ids)
    with client.websocket_connect("/ws") as ws:
        assert [r["id"] for r in ws.receive_json()["requests"]] == list(
            reversed(ids[-100:])
        )


def test_clear_syncs_viewers_and_reconnect(client):
    client.post("/hook/test")
    with (
        client.websocket_connect("/ws") as first,
        client.websocket_connect("/ws") as second,
    ):
        assert first.receive_json()["requests"]
        assert second.receive_json()["requests"]
        assert client.delete("/api/requests").status_code == 204
        for viewer in (first, second):
            assert viewer.receive_json() == {"type": "history", "requests": []}
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["requests"] == []


def test_redaction_applies_before_broadcast_and_replay(client):
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        client.post(
            "/hook?access_token=hidden&env=test",
            headers={"Authorization": "Bearer hidden", "X-API-Key": "hidden"},
            content="visible",
        )
        entry = ws.receive_json()["request"]
        assert "hidden" not in str(entry)
        assert entry["query"] == {"access_token": "[redacted]", "env": "test"}
        assert entry["body_raw"] == "visible"
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["requests"] == [entry]


def test_password_protects_viewers_only():
    with TestClient(create_app("test-secret")) as client:
        assert client.post("/hook").status_code == 200
        assert client.get("/").status_code == 401
        assert client.delete("/api/requests").status_code == 401
        with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws"):
            pass
        token = base64.b64encode(b"inspector:test-secret").decode()
        client.headers["Authorization"] = f"Basic {token}"
        assert client.get("/").status_code == 200
        with client.websocket_connect("/ws") as ws:
            assert len(ws.receive_json()["requests"]) == 1
        assert client.delete("/api/requests").status_code == 204


def test_cross_origin_viewer_is_denied(client):
    client.headers["Origin"] = "https://another.example"
    assert client.delete("/api/requests").status_code == 403
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws"):
        pass
    assert client.post("/hook/test").status_code == 200


def test_binary_input_preserves_original_byte_count(client):
    client.post("/hook/upload", content=b"\xff")
    with client.websocket_connect("/ws") as ws:
        (entry,) = ws.receive_json()["requests"]
        assert entry["body_raw"] == "\ufffd"
        assert entry["body_size"] == 1


def test_invalid_password_cannot_clear():
    with TestClient(create_app("secret")) as protected:
        protected.headers["Authorization"] = "Basic aW5zcGVjdG9yOndyb25n"
        assert protected.delete("/api/requests").status_code == 401
        assert protected.get("/").status_code == 401
