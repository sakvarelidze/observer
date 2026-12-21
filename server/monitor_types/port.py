from __future__ import annotations

import asyncio
import time

from .monitor_type import MonitorType
from .utils import exception_message


class Port(MonitorType):
    """UP when a TCP connection to hostname:port can be opened."""

    name = "port"

    async def check(self, monitor, heartbeat, server=None):
        host = getattr(monitor, "hostname", None)
        port = getattr(monitor, "port", None)
        try:
            if not host or not port:
                raise ValueError("Monitor must define a hostname and port")
            started = time.perf_counter()
            _, writer = await asyncio.wait_for(
                asyncio.open_connection(host, int(port)), timeout=10
            )
            heartbeat.ping = (time.perf_counter() - started) * 1000
            writer.close()
            await writer.wait_closed()
            heartbeat.status = 1
            heartbeat.msg = f"Port {port} open"
        except Exception as exc:
            heartbeat.status = 0
            heartbeat.msg = exception_message(exc)
