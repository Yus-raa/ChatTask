from pathlib import Path

import pytest

pytest.importorskip("httpx")  # needed by FastAPI's TestClient

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def upload(name, data):
    return client.post("/extract-tasks-ai", files={"file": (name, data, "text/plain")})


def test_upload_synthetic_chat():
    path = Path(__file__).parent.parent / "synthetic_whatsapp_internship_chat.txt"
    body = upload("chat.txt", path.read_bytes()).json()
    assert body["success"] and body["total_messages"] == 129
    assert body["total_tasks"] == len(body["tasks"]) > 0


@pytest.mark.parametrize("name, data, status", [
    ("chat.pdf", b"x", 400), ("chat.txt", b"", 400), ("chat.txt", b"not a chat", 422),
])
def test_bad_uploads(name, data, status):
    assert upload(name, data).status_code == status
