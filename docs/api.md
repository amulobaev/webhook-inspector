# HTTP and WebSocket API

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Open the viewer. |
| GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD | `/hook` or `/hook/{path}` | Capture one request. Nested paths are allowed. |
| WebSocket | `/ws` | Receive a snapshot and subsequent updates. |
| DELETE | `/api/requests` | Clear history for everyone. Returns 204. |

Setting a non-empty `INSPECTOR_PASSWORD` enables HTTP Basic authentication for the viewer, WebSocket handshake and clear endpoint. The username is `inspector`. Webhook paths remain open. Cross-host browser origins are rejected for the WebSocket and history deletion.

## Capture a request

```http
POST /hook/orders?source=checkout HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json
Content-Length: 22

{"event":"order.paid"}
```

A successful delivery returns HTTP 200 with a unique ID. HEAD responses have no body.

```json
{"status":"received","id":"5c95159eb25b40e79369e10f468cb4ab"}
```

A body larger than 256 KiB (262,144 bytes) returns **413** and leaves history unchanged. Malformed JSON is still captured as text.

## Live stream

Connect to `ws://127.0.0.1:8000/ws` locally or use `wss://` on HTTPS. No subscription message is required.

1. A `history` message contains up to 100 requests in newest-first order. Replace your local list with the supplied snapshot.
2. A `new_request` message contains one request. Prepend it and retain the newest 100 entries.
3. Reconnecting, clearing history or falling behind can produce a fresh snapshot. Clearing sends an empty list.

Example snapshot after clearing the history.

```json
{"type":"history","requests":[]}
```

Example delivery with representative headers.

```json
{
  "type": "new_request",
  "request": {
    "id": "5c95159eb25b40e79369e10f468cb4ab",
    "timestamp": "2026-12-15T10:04:39.123456Z",
    "method": "POST",
    "path": "/hook/orders",
    "query": {"source": "checkout"},
    "headers": {"host": "127.0.0.1:8000", "content-type": "application/json", "content-length": "22"},
    "body_raw": "{\"event\":\"order.paid\"}",
    "body_size": 22,
    "body_parsed": {"event": "order.paid"},
    "is_json": true,
    "client": "127.0.0.1"
  }
}
```

## Data handling

- Timestamps use UTC. The client address is the peer reported by the server.
- Headers and query parameters are single-value maps. Repeated names are collapsed.
- Before storage, the app replaces selected field values with `[redacted]`. Matching ignores case and treats underscores as hyphens. The list includes authorization, cookies, API keys, passwords and common token names. See [SENSITIVE_FIELDS](../src/main.py) for the exact list.
- Paths and bodies are visible to all viewers. Arbitrary custom headers, nested secrets and personal data may also be visible.
- `body_size` counts incoming bytes. `body_raw` is UTF-8 text with replacement characters for invalid bytes. Binary data cannot be recovered exactly.
- The parser tries JSON regardless of content type. JSON values such as `false`, `0` and `null` set `is_json` to true. Excessive nesting (more than 64 levels), unsupported numbers and invalid JSON fall back to text. Use **Raw** to check original number formatting or duplicate object keys.
