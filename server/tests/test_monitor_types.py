import types
import pytest

from server.monitor_types.manual import Manual
import httpx
import asyncio
import shutil
import platform

from server.monitor_types import HTTPMonitor

class DummyResponse:
    def __init__(self, status_code=200):
        self.status_code = status_code
        self.ping_ms = 100

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=None, response=None)

class DummyClient:
    def __init__(self, response):
        self.response = response
        self.requested_url = None
        self.requested_method = None
        self.headers = None
        self.content = None
        self.auth = None
        self.verify = None
        self.proxies = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        pass

    def stream(self, method, url, headers=None, content=None, timeout=None, auth=None):
        self.requested_method = method
        self.requested_url = url
        self.headers = headers
        self.content = content
        self.auth = auth
        client = self

        class _Ctx:
            async def __aenter__(self):
                return client.response

            async def __aexit__(self, *exc):
                pass

        return _Ctx()


def _mock_transport(monkeypatch, handler):
    real = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *a, **k: real(*a, transport=httpx.MockTransport(handler), **k),
    )


@pytest.mark.asyncio
async def test_http_monitor_follows_redirects(monkeypatch):
    def handler(request):
        if request.url.path == "/":
            return httpx.Response(301, headers={"Location": "/ok"})
        return httpx.Response(200)

    _mock_transport(monkeypatch, handler)
    monitor = types.SimpleNamespace(url="http://example.com/", maxredirects=10)
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    await HTTPMonitor().check(monitor, heartbeat)
    assert (heartbeat.status, heartbeat.msg) == (1, "HTTP 200")

    monitor.maxredirects = 0
    await HTTPMonitor().check(monitor, heartbeat)
    assert (heartbeat.status, heartbeat.msg) == (0, "HTTP 301")


@pytest.mark.asyncio
async def test_http_monitor_does_not_wait_for_endless_body(monkeypatch):
    class Endless(httpx.AsyncByteStream):
        async def __aiter__(self):
            while True:
                await asyncio.sleep(0.5)
                yield b"."

    _mock_transport(monkeypatch, lambda request: httpx.Response(200, stream=Endless()))
    monitor = types.SimpleNamespace(url="http://example.com/sse")
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    await asyncio.wait_for(HTTPMonitor().check(monitor, heartbeat), timeout=3)
    assert heartbeat.status == 1

@pytest.mark.asyncio
async def test_http_monitor_up(monkeypatch):
    monitor = types.SimpleNamespace(url="http://example.com")
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    dummy = DummyClient(DummyResponse(200))
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: dummy)
    await HTTPMonitor().check(monitor, heartbeat)
    assert heartbeat.status == 1
    assert heartbeat.msg == "HTTP 200"
    assert dummy.requested_url == "http://example.com"
    assert dummy.requested_method == "GET"

@pytest.mark.asyncio
async def test_http_monitor_ignore_tls(monkeypatch):
    monitor = types.SimpleNamespace(url="https://example.com", ignore_tls=True)
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    dummy = DummyClient(DummyResponse(200))
    def factory(*a, **k):
        dummy.verify = k.get("verify")
        return dummy
    monkeypatch.setattr(httpx, "AsyncClient", factory)
    await HTTPMonitor().check(monitor, heartbeat)
    assert dummy.verify is False

@pytest.mark.asyncio
async def test_http_monitor_not_accepted(monkeypatch):
    monitor = types.SimpleNamespace(url="http://example.com", accepted_statuscodes=["200-201"])
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    dummy = DummyClient(DummyResponse(404))
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: dummy)
    await HTTPMonitor().check(monitor, heartbeat)
    assert heartbeat.status == 0
    assert heartbeat.msg == "HTTP 404"


@pytest.mark.asyncio
async def test_http_monitor_custom_range(monkeypatch):
    monitor = types.SimpleNamespace(url="http://example.com", accepted_statuscodes=["500-502"])
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    dummy = DummyClient(DummyResponse(500))
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: dummy)
    await HTTPMonitor().check(monitor, heartbeat)
    assert heartbeat.status == 1
    assert heartbeat.msg == "HTTP 500"


@pytest.mark.asyncio
async def test_http_monitor_custom_method(monkeypatch):
    monitor = types.SimpleNamespace(
        url="http://example.com", method="POST", body="data", headers={"X-Test": "1"}
    )
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    dummy = DummyClient(DummyResponse(200))
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: dummy)
    await HTTPMonitor().check(monitor, heartbeat)
    assert dummy.requested_method == "POST"
    assert dummy.content == "data"
    assert dummy.headers == {"X-Test": "1"}


@pytest.mark.asyncio
async def test_http_monitor_basic_auth(monkeypatch):
    monitor = types.SimpleNamespace(
        url="http://example.com", basic_auth_user="u", basic_auth_pass="p"
    )
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    dummy = DummyClient(DummyResponse(200))
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: dummy)
    await HTTPMonitor().check(monitor, heartbeat)
    assert dummy.auth == ("u", "p")


@pytest.mark.asyncio
async def test_http_monitor_proxy(monkeypatch):
    proxy = types.SimpleNamespace(
        protocol="http",
        host="proxy.local",
        port=8080,
        auth=True,
        username="a",
        password="b",
        active=True,
    )
    monitor = types.SimpleNamespace(url="http://example.com", proxy=proxy)
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    dummy = DummyClient(DummyResponse(200))

    def factory(*a, **k):
        dummy.proxies = k.get("proxy")
        return dummy

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    await HTTPMonitor().check(monitor, heartbeat)
    assert dummy.proxies == "http://a:b@proxy.local:8080"

from server.monitor_types.group import Group
from server.monitor_types.ping import Ping


@pytest.mark.asyncio
async def test_group_monitor_returns_ok():
    monitor = types.SimpleNamespace()
    heartbeat = types.SimpleNamespace(status=None, msg=None)
    await Group().check(monitor, heartbeat)
    assert heartbeat.status == 1
    assert heartbeat.msg == "OK"


@pytest.mark.asyncio
async def test_ping_monitor_success():
    monitor = types.SimpleNamespace(
        hostname="127.0.0.1",
        ping_count=1,
        ping_per_request_timeout=1,
        packet_size=16,
        ping_numeric=True,
        timeout=5,
    )
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)
    await Ping().check(monitor, heartbeat)
    assert heartbeat.status == 1
    assert heartbeat.msg == "OK"
    assert heartbeat.ping is not None


@pytest.mark.asyncio
async def test_ping_monitor_windows_output(monkeypatch):
    monitor = types.SimpleNamespace(
        hostname="example.com",
        ping_count=1,
        ping_per_request_timeout=1,
        packet_size=16,
        timeout=5,
    )
    heartbeat = types.SimpleNamespace(status=None, msg=None, ping=None)

    windows_output = (
        "Ping statistics for 123.123.123.123:\r\n"
        "    Packets: Sent = 1, Received = 1, Lost = 0 (0% loss),\r\n"
        "Approximate round trip times in milli-seconds:\r\n"
        "    Minimum = 14ms, Maximum = 14ms, Average = 14ms\r\n"
    ).encode()

    class DummyProcess:
        def __init__(self, stdout):
            self._stdout = stdout
            self.returncode = 0

        async def communicate(self):
            return self._stdout, b""

    async def fake_exec(*args, **kwargs):
        return DummyProcess(windows_output)

    monkeypatch.setattr(shutil, "which", lambda cmd: "/bin/ping")
    monkeypatch.setattr(platform, "system", lambda: "Windows")
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)

    await Ping().check(monitor, heartbeat)
    assert heartbeat.status == 1
    assert heartbeat.msg == "OK"
    assert heartbeat.ping == 14.0


@pytest.mark.asyncio
async def test_port_monitor_open_and_closed():
    from server.monitor_types.port import Port

    server = await asyncio.start_server(lambda r, w: w.close(), "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    hb = types.SimpleNamespace(status=None, msg=None, ping=None)
    await Port().check(types.SimpleNamespace(hostname="127.0.0.1", port=port), hb)
    assert hb.status == 1
    server.close()
    await server.wait_closed()
    await Port().check(types.SimpleNamespace(hostname="127.0.0.1", port=port), hb)
    assert hb.status == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("status,expected,msg", [(None, 2, "No status"), (1, 1, "Up"), (0, 0, "Down")])
async def test_manual_monitor(status, expected, msg):
    heartbeat = types.SimpleNamespace(status=None, msg=None)
    await Manual().check(types.SimpleNamespace(manual_status=status), heartbeat)
    assert heartbeat.status == expected
    assert msg in heartbeat.msg
