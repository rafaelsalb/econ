"""Client for the local OpenCode V2 HTTP API. No FastAPI/Jinja; the password never leaks."""

import json
import os
import subprocess
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, Literal, Protocol, get_args
from urllib.parse import quote

import httpx

Answer = str | int | float | bool | list[str]
Decision = Literal["once", "always", "reject"]
_FORM_EVENTS = ("form.created", "form.replied")  # tuple: a JSON "type" may be unhashable


class OpenCodeUnavailable(RuntimeError):
    """The local OpenCode service is missing, unreachable, or refused the request."""


class OpenCodeAPI(Protocol):
    def session(self, session_id: str) -> dict[str, Any]: ...
    def create_session(self, title: str = "Authoring") -> str: ...
    def prompt(self, session_id: str, text: str) -> None: ...
    def messages(self, session_id: str) -> list[dict[str, Any]]: ...
    def forms(self, session_id: str) -> list[dict[str, Any]]: ...
    def reply_form(self, session_id: str, form_id: str, answer: Mapping[str, Answer]) -> None: ...
    def permissions(self, session_id: str) -> list[dict[str, Any]]: ...
    def reply_permission(self, session_id: str, request_id: str, decision: Decision) -> None: ...
    def interrupt(self, session_id: str) -> None: ...
    def events(self, session_id: str) -> Iterator[dict[str, Any]]: ...


def discover_service() -> tuple[str, str]:
    """Return ``(base_url, password)``; each ``ECON_OPENCODE_*`` override wins when set."""
    base_url = os.environ.get("ECON_OPENCODE_URL") or _url_from_status()
    password = os.environ.get("ECON_OPENCODE_PASSWORD") or _password_from_file()
    return base_url.rstrip("/"), password


def _url_from_status() -> str:
    cmd = ["opencode", "service", "status"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OpenCodeUnavailable(
            f"`opencode service status` failed ({type(exc).__name__}); set ECON_OPENCODE_URL"
        ) from None
    for line in out.splitlines():
        if (start := line.find("http://")) >= 0:
            return line[start:].split()[0]
    raise OpenCodeUnavailable("no http:// URL from `opencode service status`; start the service")


def _password_from_file() -> str:
    default = Path.home() / ".config/opencode/service.json"
    path = Path(os.environ.get("ECON_OPENCODE_SERVICE_FILE") or default)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise OpenCodeUnavailable(f"cannot read {path}; start the service or set ECON_OPENCODE_PASSWORD") from None
    password = data.get("password") if isinstance(data, dict) else None
    if not isinstance(password, str) or not password:
        raise OpenCodeUnavailable(f"{path} has no 'password' key")
    return password


def _path(*segments: str) -> str:
    return "/api/session/" + "/".join(quote(seg, safe="") for seg in segments)


def _check(response: httpx.Response, method: str, path: str) -> None:
    # Method, path, and status only: never echo the body or headers.
    if not response.is_success:
        raise OpenCodeUnavailable(f"{method} {path} returned HTTP {response.status_code}")


def _decode(line: str) -> Any:
    if not line.startswith("data:"):
        return None
    try:
        return json.loads(line[5:])
    except ValueError:
        return None


def _event_session(event: Any) -> Any:
    if not isinstance(event, dict) or not isinstance(event.get("data"), dict):
        return None
    scope = event["data"].get("form") if event.get("type") in _FORM_EVENTS else event["data"]
    return scope.get("sessionID") if isinstance(scope, dict) else None


class OpenCodeClient:
    """Synchronous client for the OpenCode V2 session API of one local service."""

    def __init__(self, base_url: str, password: str, repo: Path, *,
                 transport: httpx.BaseTransport | None = None, timeout: float = 30.0) -> None:
        self._base_url, self.repo = base_url, Path(repo)
        self._http = httpx.Client(
            base_url=base_url, auth=("opencode", password), transport=transport, timeout=timeout
        )

    def __repr__(self) -> str:
        return f"OpenCodeClient(base_url={self._base_url!r}, repo={str(self.repo)!r})"

    def _send(self, method: str, path: str, body: Mapping[str, Any] | None = None) -> Any:
        try:
            response = self._http.request(method, path, json=body)
            _check(response, method, path)
            payload = response.json() if response.content else None
        except (httpx.HTTPError, ValueError) as exc:
            raise OpenCodeUnavailable(f"{method} {path} failed: {type(exc).__name__}") from None
        return payload["data"] if isinstance(payload, dict) and "data" in payload else payload

    def session(self, session_id: str) -> dict[str, Any]:
        return self._send("GET", _path(session_id))

    def create_session(self, title: str = "Authoring") -> str:
        body = {"location": {"directory": str(self.repo)}, "agent": "dev-pm", "title": title}
        return self._send("POST", "/api/session", body)["id"]

    def prompt(self, session_id: str, text: str) -> None:
        body = {"text": text, "resume": True, "delivery": "queue"}
        self._send("POST", _path(session_id, "prompt"), body)

    def messages(self, session_id: str) -> list[dict[str, Any]]:
        return self._send("GET", _path(session_id, "message"))

    def forms(self, session_id: str) -> list[dict[str, Any]]:
        return self._send("GET", _path(session_id, "form"))

    def reply_form(self, session_id: str, form_id: str, answer: Mapping[str, Answer]) -> None:
        self._send("POST", _path(session_id, "form", form_id, "reply"), {"answer": dict(answer)})

    def permissions(self, session_id: str) -> list[dict[str, Any]]:
        return self._send("GET", _path(session_id, "permission"))

    def reply_permission(self, session_id: str, request_id: str, decision: Decision) -> None:
        if decision not in get_args(Decision):
            raise ValueError(f"decision must be once, always, or reject, not {decision!r}")
        path = _path(session_id, "permission", request_id, "reply")
        self._send("POST", path, {"decision": decision})

    def interrupt(self, session_id: str) -> None:
        self._send("POST", _path(session_id, "interrupt"))

    def events(self, session_id: str) -> Iterator[dict[str, Any]]:
        """Yield this session's events. The stream is volatile: re-fetch state after an error."""
        try:
            with self._http.stream("GET", "/api/event") as response:
                _check(response, "GET", "/api/event")
                for line in response.iter_lines():
                    event = _decode(line)
                    if _event_session(event) == session_id:
                        yield event
        except httpx.HTTPError as exc:
            raise OpenCodeUnavailable(f"GET /api/event failed: {type(exc).__name__}") from None
