"""Check UI and ledger queries against the running service."""

import json
import sys
from urllib.request import Request, urlopen
from uuid import uuid4

url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"


def call(path, body=None):
    req = Request(
        url + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=10) as r:
        assert r.status == 200
        return json.load(r)


with urlopen(url) as r:
    assert r.status == 200 and b"KarigarAI" in r.read()
assert call("/api/health")["status"] == "ok"
workshop = call("/api/workshop")
result = call(
    "/api/command",
    {
        "session_id": str(uuid4()),
        "request_id": str(uuid4()),
        "text": "Aaj kitna collection hua?",
    },
)
assert result["card"]["collections"] == workshop["metrics"]["collections"]
print("PASS: frontend, API health, stored metrics and transcript summary")
