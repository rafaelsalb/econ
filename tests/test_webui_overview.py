from __future__ import annotations

import json
import os
import time
from datetime import date

import pytest
from fastapi.testclient import TestClient
from webui_support import make_repo, snapshot, write_file, write_task

from econ.webui import create_console_app

TODAY = date.today().isoformat()


def _page(repo) -> str:
    response = TestClient(create_console_app(repo)).get("/")
    assert response.status_code == 200
    return response.text


def test_cards_show_pause_budget_and_canaries(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "runs/dev/PAUSED", "quota reset")
    write_file(repo, "runs/dev/budget.json", {"date": TODAY, "spent_usd": 4.25})
    write_file(repo, "runs/dev/canaries/latest.json", {"results": [{"ok": True}, {"ok": False}, {"ok": True}]})
    page = _page(repo)
    assert "Paused: quota reset" in page
    assert "Spent $4.25 of $20.00; remaining $15.75." in page
    assert "2/3 passed." in page
    assert "Not held." in page


@pytest.mark.parametrize(
    ("payload", "label"),
    [
        ({"pid": os.getpid(), "ts": time.time()}, "live"),
        ({"pid": 999999999, "ts": time.time()}, "stale"),  # holder process is gone
        ({"pid": os.getpid(), "ts": time.time() - 7 * 3600}, "stale"),  # older than six hours
        ("{truncated", "stale"),  # unreadable payload has no live holder
    ],
)
def test_lock_holder_and_staleness(tmp_path, payload, label):
    repo = make_repo(tmp_path)
    write_file(repo, "runs/dev/.daemon.lock", payload)
    assert f"({label})" in _page(repo)


def test_budget_from_earlier_date_reads_as_zero_without_writing(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "runs/dev/budget.json", {"date": "2001-01-02", "spent_usd": 19.5, "tasks": 3})
    before = snapshot(repo)
    page = _page(repo)
    assert "Spent $0.00 of $20.00; remaining $20.00." in page
    assert "reading as zero" in page
    assert snapshot(repo) == before


def test_ready_queue_follows_scheduler_order(tmp_path):
    repo = make_repo(tmp_path)
    write_task(repo, "DEV-0003", priority=50, risk=1, created="2026-11-02")
    write_task(repo, "DEV-0004", priority=50, risk=1, created="2026-11-02")
    write_task(repo, "DEV-0001", priority=90, risk=2, created="2026-11-05")
    write_task(repo, "DEV-0002", priority=50, risk=0, created="2026-11-09")
    write_task(repo, "DEV-0005", priority=50, risk=1, created="2026-11-01")
    page = _page(repo)
    expected = ["DEV-0001", "DEV-0002", "DEV-0005", "DEV-0003", "DEV-0004"]
    positions = [page.index(f"<td>{task_id}</td>") for task_id in expected]
    assert positions == sorted(positions)


def test_bad_task_files_are_reported_on_the_page_not_raised(tmp_path):
    repo = make_repo(tmp_path)
    write_task(repo, "DEV-0010", raw="id: [unclosed")
    write_task(repo, "DEV-0011", scope={"allow": ["specs/x.yaml"]})
    write_task(repo, "DEV-0012", title="Good task")
    page = _page(repo)
    assert "DEV-0010.yaml" in page
    assert "DEV-0011.yaml" in page and "protected" in page
    assert "<td>Good task</td>" in page
    assert "<td>DEV-0011</td>" not in page


def test_ready_dir_task_with_another_status_is_reported_and_not_queued(tmp_path):
    repo = make_repo(tmp_path)
    write_task(repo, "DEV-0014", status="done").rename(repo / "tasks" / "ready" / "DEV-0014.yaml")
    page = _page(repo)
    assert "DEV-0014.yaml" in page and "does not belong in tasks/ready/" in page
    assert "<td>DEV-0014</td>" not in page


def test_unreadable_policy_is_reported_and_page_still_renders(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "config/dev_policy.yaml", "budget: [1, 2]\n")
    assert "config/dev_policy.yaml:" in _page(repo)


def test_malformed_index_lines_are_skipped_and_last_fifteen_show_newest_first(tmp_path):
    repo = make_repo(tmp_path)
    rows = [
        {"task_id": f"DEV-{i:04d}", "status": "done", "risk": 1, "rounds": 1, "reason": "ok", "cost_usd": 0.5}
        for i in range(1, 18)
    ]
    lines = [json.dumps(row) for row in rows]
    lines.insert(3, "{not json")
    lines.append('{"task_id": "DEV-9999", "stat')  # truncated final line
    write_file(repo, "runs/dev/index.jsonl", "\n".join(lines))
    page = _page(repo)
    assert "Last 15 outcomes" in page
    assert "<td>0.5</td>" in page
    assert "DEV-0002" not in page and "DEV-9999" not in page
    assert page.index("DEV-0017") < page.index("DEV-0003")


def test_missing_runs_dir_renders_an_empty_page(tmp_path):
    repo = make_repo(tmp_path)
    page = _page(repo)
    assert "Running." in page and "Not held." in page and "No ready tasks." in page
    assert "0/0 passed." in page and "No outcomes recorded." in page
    assert not (repo / "runs").exists()


def test_repo_data_is_html_escaped(tmp_path):
    repo = make_repo(tmp_path)
    script = "<script>alert(1)</script>"
    write_task(repo, "DEV-0020", title=f"Title {script}")
    write_file(repo, "runs/dev/.daemon.lock", {"pid": 999999999, "started_at": script})
    write_file(repo, "runs/dev/index.jsonl", json.dumps({"task_id": "DEV-0020", "status": "failed", "reason": script}))
    page = _page(repo)
    assert "<script>" not in page
    assert page.count("&lt;script&gt;alert(1)&lt;/script&gt;") == 3


def test_get_leaves_every_path_and_byte_unchanged(tmp_path):
    repo = make_repo(tmp_path, policy={"budget": {"daily_usd": 10}})
    write_task(repo, "DEV-0030")
    write_task(repo, "DEV-0031", raw="id: [bad")
    write_file(repo, "runs/dev/PAUSED", "pause")
    write_file(repo, "runs/dev/budget.json", {"date": "2001-01-01", "spent_usd": 9})
    write_file(repo, "runs/dev/.daemon.lock", {"pid": 999999999, "ts": 0})
    write_file(repo, "runs/dev/canaries/latest.json", {"results": [{"ok": True}]})
    write_file(repo, "runs/dev/index.jsonl", '{"task_id": "DEV-0030", "status": "done"}\n{"trunc')
    before = snapshot(repo)
    page = _page(repo)
    assert "remaining $10.00" in page
    assert snapshot(repo) == before
