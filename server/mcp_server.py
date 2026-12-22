"""MCP endpoint: lets AI assistants read Observer and pause monitors with an API key.

Every tool calls Observer's own REST API in-process with the caller's
X-API-Key, so roles, expiry and "last used" behave exactly as for any other
API client: read keys can use the read tools, write keys the write tools.
"""
import asyncio
from typing import Any, Optional

import httpx
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import ToolAnnotations
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from server.db import database
from server.routers import api

STATUS = {0: "down", 1: "up", 2: "pending", 3: "maintenance"}
READ = ToolAnnotations(readOnlyHint=True)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True)


def build(app) -> tuple[Any, StreamableHTTPSessionManager]:
    """Return the ASGI handler for /mcp and the session manager the app lifespan must run."""
    # Stateless JSON: each request stands alone, no SSE stream or session to keep open.
    # host="0.0.0.0" only switches off the SDK's localhost-only Host check; the
    # API key below is what protects the endpoint, and it works behind a proxy.
    mcp = FastMCP(
        "Observer",
        instructions="Uptime monitor. Read monitor status, uptime, incidents, status pages "
        "and maintenance windows; pause or resume monitors and maintenance with a write key.",
        stateless_http=True,
        json_response=True,
        host="0.0.0.0",
    )

    async def call(ctx: Context, method: str, path: str, **kwargs) -> Any:
        key = ctx.request_context.request.headers["x-api-key"]
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://observer") as client:
            res = await client.request(method, f"/api{path}", headers={"X-API-Key": key}, **kwargs)
        if res.status_code >= 400:
            try:
                detail = res.json().get("detail", res.text)
            except ValueError:
                detail = res.text
            raise ToolError(f"{method} {path} failed ({res.status_code}): {detail}")
        return res.json()

    async def monitors_by_id(ctx: Context) -> dict[int, dict]:
        return {m["id"]: m for m in await call(ctx, "GET", "/monitors")}

    def summary(m: dict, beat: Optional[dict], uptime: Optional[float]) -> dict:
        return {
            "id": m["id"],
            "name": m["name"],
            "type": m.get("type"),
            "target": m.get("url") or m.get("hostname"),
            "active": bool(m.get("active")),
            "status": STATUS.get(beat["status"], "unknown") if beat else "unknown",
            "last_check": beat.get("time") if beat else None,
            "last_ping_ms": beat.get("ping") if beat else None,
            "last_message": beat.get("msg") if beat else None,
            "uptime_24h": uptime,
        }

    @mcp.tool(annotations=READ)
    async def list_monitors(ctx: Context) -> list[dict]:
        """Every monitor with its current status, last check and 24h uptime (percent)."""
        monitors, beats = await asyncio.gather(
            call(ctx, "GET", "/monitors"),
            call(ctx, "GET", "/status-page/heartbeat/default",
                 params={"limit": 1, "uptime_windows": "24"}),
        )
        latest = beats.get("heartbeatList", {})
        uptime = beats.get("uptimeList", {})
        return [
            summary(m, (latest.get(str(m["id"])) or [None])[-1], uptime.get(f"{m['id']}_24"))
            for m in monitors
        ]

    @mcp.tool(annotations=READ)
    async def get_monitor(ctx: Context, monitor_id: int, recent_checks: int = 10) -> dict:
        """One monitor: settings, its most recent checks (newest first) and uptime over 24h, 30d and 1y."""
        monitors, beats, uptime = await asyncio.gather(
            monitors_by_id(ctx),
            call(ctx, "GET", f"/monitors/{monitor_id}/heartbeats",
                 params={"limit": max(1, min(recent_checks, 100))}),
            call(ctx, "GET", f"/monitors/{monitor_id}/uptime"),
        )
        if monitor_id not in monitors:
            raise ToolError(f"No monitor with id {monitor_id}")
        checks = [
            {"time": b.get("time"), "status": STATUS.get(b.get("status"), "unknown"),
             "ping_ms": b.get("ping"), "message": b.get("msg")}
            for b in beats.get("data", [])
        ]
        return {"monitor": monitors[monitor_id], "recent_checks": checks, "uptime": uptime}

    @mcp.tool(annotations=READ)
    async def list_incidents(ctx: Context, monitor_id: int) -> Any:
        """Past outages of one monitor: when each started, ended and how long it lasted."""
        return await call(ctx, "GET", f"/monitors/{monitor_id}/incidents")

    @mcp.tool(annotations=READ)
    async def list_events(ctx: Context, limit: int = 50, status: Optional[str] = None) -> Any:
        """Recent status changes across all monitors, newest first. status: up, down, pending or maintenance."""
        params = {"limit": limit, **({"status": status} if status else {})}
        return await call(ctx, "GET", "/events", params=params)

    @mcp.tool(annotations=READ)
    async def list_status_pages(ctx: Context) -> list[dict]:
        """Status pages: slug, title and whether they are public."""
        pages = await call(ctx, "GET", "/status-page")
        return [{"slug": p["slug"], "title": p["title"], "public": p.get("public")} for p in pages]

    @mcp.tool(annotations=READ)
    async def list_maintenance(ctx: Context) -> Any:
        """Maintenance windows and their schedules. While one is active, alerts for its monitors are suppressed."""
        return await call(ctx, "GET", "/maintenance")

    @mcp.tool(annotations=WRITE)
    async def pause_monitor(ctx: Context, monitor_id: int) -> Any:
        """Stop checking a monitor until it is resumed. Needs a write API key."""
        return await call(ctx, "POST", f"/monitors/{monitor_id}/pause")

    @mcp.tool(annotations=WRITE)
    async def resume_monitor(ctx: Context, monitor_id: int) -> Any:
        """Start checking a paused monitor again. Needs a write API key."""
        return await call(ctx, "POST", f"/monitors/{monitor_id}/resume")

    @mcp.tool(annotations=WRITE)
    async def set_maintenance_active(ctx: Context, maintenance_id: int, active: bool) -> Any:
        """Switch a maintenance window on or off (its schedule still applies when on). Needs a write API key."""
        windows = {w["id"]: w for w in await call(ctx, "GET", "/maintenance")}
        if maintenance_id not in windows:
            raise ToolError(f"No maintenance window with id {maintenance_id}")
        data = {k: v for k, v in windows[maintenance_id].items() if k != "id"}
        return await call(ctx, "POST", f"/maintenance/{maintenance_id}", json={**data, "active": active})

    mcp.streamable_http_app()  # creates mcp.session_manager
    return RequireKey(mcp.session_manager.handle_request), mcp.session_manager


class RequireKey:
    """ASGI app (a class, so Starlette's Route doesn't treat it as a request handler)."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        key = Headers(scope=scope).get("x-api-key")
        if not key:
            return await JSONResponse({"detail": "missingAPIKey"}, status_code=401)(scope, receive, send)
        async with database.async_session_maker() as session:
            try:
                await api.verify_api_key(key, session, "read")
            except api.HTTPException as e:
                return await JSONResponse({"detail": e.detail}, status_code=e.status_code)(scope, receive, send)
        await self.inner(scope, receive, send)
