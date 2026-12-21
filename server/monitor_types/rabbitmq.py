from __future__ import annotations

import httpx
from urllib.parse import urljoin

from .monitor_type import MonitorType
from .utils import exception_message


class Rabbitmq(MonitorType):
    """UP when any node's management API reports no alarms."""

    name = "rabbitmq"

    async def check(self, monitor, heartbeat, server=None):
        nodes = getattr(monitor, "rabbitmq_nodes", None) or []
        auth = (
            getattr(monitor, "rabbitmq_username", None) or "",
            getattr(monitor, "rabbitmq_password", None) or "",
        )
        if not nodes:
            heartbeat.status = 0
            heartbeat.msg = "Monitor must define at least one RabbitMQ node"
            return

        last_error = "Unable to connect"
        for node in nodes:
            url = urljoin(node.rstrip("/") + "/", "api/health/checks/alarms/")
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    res = await client.get(
                        url,
                        headers={"Accept": "application/json"},
                        auth=auth,
                        follow_redirects=True,
                    )
                if res.status_code == 200:
                    heartbeat.status = 1
                    heartbeat.msg = "OK"
                    return
                if res.status_code == 503:
                    last_error = res.json().get("reason", "Service unavailable")
                else:
                    last_error = f"{res.status_code} - {res.reason_phrase}"
            except Exception as exc:
                last_error = exception_message(exc)

        heartbeat.status = 0
        heartbeat.msg = last_error
