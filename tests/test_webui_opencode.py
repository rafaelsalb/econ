import base64
import json
import subprocess
from pathlib import Path

import httpx
import pytest

from econ.webui import opencode
from econ.webui.opencode import OpenCodeClient, OpenCodeUnavailable

PASSWORD = "s3cret-pw"
BASE = "http://127.0.0.1:4096"


def _make(body=b"", status: int = 200, handler=None):
    seen: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        content = body if isinstance(body, bytes) else json.dumps(body).encode()
        return httpx.Response(status, content=content)

    transport = httpx.MockTransport(handler or answer)
    return OpenCodeClient(BASE, PASSWORD, Path("/work/repo"), transport=transport), seen


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    for name in ("ECON_OPENCODE_URL", "ECON_OPENCODE_PASSWORD", "ECON_OPENCODE_SERVICE_FILE"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def _fake_status(monkeypatch, stdout="", exc=None) -> list:
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if exc:
            raise exc
        return subprocess.CompletedProcess(argv, 0, stdout=stdout, stderr="")

    monkeypatch.setattr(opencode.subprocess, "run", run)
    return calls


def test_basic_auth_session_and_create_session_body():
    client, seen = _make({"data": {"id": "ses_1"}})
    assert client.session("s1") == {"id": "ses_1"}
    basic = base64.b64encode(f"opencode:{PASSWORD}".encode()).decode()
    assert seen[0].headers["Authorization"] == f"Basic {basic}"
    assert str(seen[0].url) == f"{BASE}/api/session/s1"
    assert client.create_session() == "ses_1"
    assert (seen[1].method, seen[1].url.path) == ("POST", "/api/session")
    body = {"location": {"directory": "/work/repo"}, "agent": "dev-pm", "title": "Authoring"}
    assert json.loads(seen[1].content) == body


def test_session_writes_replies_and_list_endpoints():
    client, seen = _make({"data": [{"id": "x1"}]})
    client.prompt("s1", "draft a task")
    client.interrupt("s1")
    assert json.loads(seen[0].content) == {"text": "draft a task", "resume": True, "delivery": "queue"}
    assert [(r.method, r.url.path) for r in seen] == [
        ("POST", "/api/session/s1/prompt"), ("POST", "/api/session/s1/interrupt")]
    assert client.messages("s1") == client.forms("s1") == client.permissions("s1") == [{"id": "x1"}]
    assert [r.url.path for r in seen[2:5]] == [
        "/api/session/s1/message", "/api/session/s1/form", "/api/session/s1/permission"]
    answer = {"name": "Coverage", "count": 3, "ok": True, "tags": ["a"]}
    client.reply_form("s1", "f1", answer)
    client.reply_permission("s1", "p1", "always")
    assert seen[5].url.path == "/api/session/s1/form/f1/reply"
    assert json.loads(seen[5].content) == {"answer": answer}
    assert seen[6].url.path == "/api/session/s1/permission/p1/reply"
    assert json.loads(seen[6].content) == {"decision": "always"}
    with pytest.raises(ValueError):
        client.reply_permission("s1", "p1", "maybe")  # type: ignore[arg-type]
    assert len(seen) == 7


def test_events_yield_only_this_session_including_nested_form_events():
    lines = [
        ": keep-alive",
        "data: {not json",
        'data: {"type": "heartbeat", "data": {}}',
        'data: {"type": "message.updated", "data": {"sessionID": "s1", "id": "m1"}}',
        'data: {"type": "message.updated", "data": {"sessionID": "s2", "id": "m2"}}',
        'data: {"type": "form.created", "data": {"form": {"sessionID": "s1", "id": "f1"}}}',
        'data: {"type": "form.created", "data": {"form": {"sessionID": "s2", "id": "f2"}}}',
    ]
    client, seen = _make("\n\n".join(lines).encode() + b"\n\n")
    events = list(client.events("s1"))
    assert seen[0].url.path == "/api/event"
    assert [e["type"] for e in events] == ["message.updated", "form.created"]
    assert events[1]["data"]["form"]["id"] == "f1"


def test_non_2xx_and_connection_errors_hide_password_and_body():
    client, _ = _make(b"bad token " + PASSWORD.encode(), status=401)
    with pytest.raises(OpenCodeUnavailable) as info:
        client.session("s1")
    message = str(info.value)
    assert "GET /api/session/s1 returned HTTP 401" in message
    assert "bad token" not in message
    assert PASSWORD not in message + repr(info.value) + repr(client)

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(OpenCodeUnavailable, match="POST /api/session/s1/prompt failed"):
        _make(handler=refused)[0].prompt("s1", "x")


def test_env_overrides_win_without_running_status(monkeypatch, clean_env):
    monkeypatch.setenv("ECON_OPENCODE_URL", "http://localhost:9999/")
    monkeypatch.setenv("ECON_OPENCODE_PASSWORD", PASSWORD)
    calls = _fake_status(monkeypatch)
    assert opencode.discover_service() == ("http://localhost:9999", PASSWORD)
    assert calls == []


def test_status_url_and_service_file_password_use_fixed_argv(monkeypatch, clean_env):
    service = clean_env / "service.json"
    service.write_text(json.dumps({"password": PASSWORD}), encoding="utf-8")
    monkeypatch.setenv("ECON_OPENCODE_SERVICE_FILE", str(service))
    stdout = "OpenCode service\nURL: http://127.0.0.1:4096\n"
    calls = _fake_status(monkeypatch, stdout=stdout)
    assert opencode.discover_service() == (BASE, PASSWORD)
    argv, kwargs = calls[0]
    assert argv == ["opencode", "service", "status"]
    assert kwargs["timeout"] == 10 and not kwargs.get("shell")


@pytest.mark.parametrize(("exc", "stdout", "match"), [
    (FileNotFoundError("opencode"), "", "FileNotFoundError"),
    (None, "service stopped\n", "no http:// URL"),
])
def test_status_failures_are_actionable(monkeypatch, clean_env, exc, stdout, match):
    monkeypatch.setenv("ECON_OPENCODE_PASSWORD", PASSWORD)
    _fake_status(monkeypatch, stdout=stdout, exc=exc)
    with pytest.raises(OpenCodeUnavailable, match=match):
        opencode.discover_service()


def test_missing_or_keyless_service_file_is_actionable(monkeypatch, clean_env):
    monkeypatch.setenv("ECON_OPENCODE_URL", BASE)
    service = clean_env / "absent.json"
    monkeypatch.setenv("ECON_OPENCODE_SERVICE_FILE", str(service))
    with pytest.raises(OpenCodeUnavailable, match="absent.json"):
        opencode.discover_service()
    service.write_text(json.dumps({"other": 1}), encoding="utf-8")
    with pytest.raises(OpenCodeUnavailable, match="no 'password' key"):
        opencode.discover_service()
