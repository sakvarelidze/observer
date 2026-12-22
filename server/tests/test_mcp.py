import json
import os

import pytest
from fastapi.testclient import TestClient

from server.server import create_app

MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


@pytest.fixture
def client(tmp_path):
    os.environ["DATABASE_URL"] = "sqlite+aiosqlite:////" + (tmp_path / "t.db").as_posix().lstrip("/")
    with TestClient(create_app()) as c:
        token = c.post("/api/setup", json={"username": "admin", "password": "admin"}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        c.post("/api/monitors", json={"name": "Site", "type": "http", "url": "http://example.com", "active": False})
        yield c


def new_key(client, role):
    return client.post("/api/api-keys", json={"name": role, "role": role}).json()["key"]


def rpc(client, key, method, params=None):
    res = client.post(
        "/mcp",
        headers={**MCP_HEADERS, "Authorization": "", **({"X-API-Key": key} if key else {})},
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
    )
    return res


def tool(client, key, name, **args):
    res = rpc(client, key, "tools/call", {"name": name, "arguments": args})
    assert res.status_code == 200, res.text
    result = res.json()["result"]
    if result.get("isError"):
        return True, result["content"][0]["text"]
    if "result" in (result.get("structuredContent") or {}):  # lists come back wrapped
        return False, result["structuredContent"]["result"]
    return False, json.loads(result["content"][0]["text"])


def test_mcp_needs_a_valid_api_key(client):
    assert rpc(client, None, "tools/list").status_code == 401
    assert rpc(client, "not-a-key", "tools/list").status_code == 403


def test_read_key_can_read_but_not_write(client):
    key = new_key(client, "read")
    names = {t["name"] for t in rpc(client, key, "tools/list").json()["result"]["tools"]}
    assert {"list_monitors", "get_monitor", "pause_monitor", "set_maintenance_active"} <= names

    error, monitors = tool(client, key, "list_monitors")
    assert not error
    assert [(m["name"], m["target"]) for m in monitors] == [("Site", "http://example.com")]
    assert monitors[0]["status"] in {"up", "down", "pending", "maintenance", "unknown"}

    error, detail = tool(client, key, "get_monitor", monitor_id=monitors[0]["id"])
    assert not error and detail["monitor"]["name"] == "Site" and "uptime" in detail

    error, message = tool(client, key, "pause_monitor", monitor_id=monitors[0]["id"])
    assert error and "insufficientAPIKeyPermissions" in message


def test_write_key_pauses_monitors_and_maintenance(client):
    key = new_key(client, "readwrite")
    monitor_id = client.get("/api/monitors").json()[0]["id"]
    client.post(f"/api/monitors/{monitor_id}/resume")

    assert tool(client, key, "pause_monitor", monitor_id=monitor_id)[0] is False
    assert client.get("/api/monitors").json()[0]["active"] in (False, 0)

    window = client.post("/api/maintenance", json={"title": "db upgrade", "active": True}).json()["maintenanceID"]
    assert tool(client, key, "set_maintenance_active", maintenance_id=window, active=False)[0] is False
    assert client.get("/api/maintenance").json() == [{"id": window, "title": "db upgrade", "active": False}]

    error, message = tool(client, key, "set_maintenance_active", maintenance_id=999, active=True)
    assert error and "No maintenance window" in message
