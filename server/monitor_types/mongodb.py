from __future__ import annotations

import asyncio
import json

from pymongo import MongoClient

from .monitor_type import MonitorType
from .utils import evaluate_json_query, exception_message

_TIMEOUT_MS = 10_000


def _run_command(conn: str, command: dict) -> dict:
    client = MongoClient(
        conn,
        serverSelectionTimeoutMS=_TIMEOUT_MS,
        connectTimeoutMS=_TIMEOUT_MS,
        socketTimeoutMS=_TIMEOUT_MS,
    )
    try:
        return client.get_default_database(default="admin").command(command)
    finally:
        client.close()


class Mongodb(MonitorType):
    """Run a command (default: ping) and optionally check a JMESPath result."""

    name = "mongodb"

    async def check(self, monitor, heartbeat, server=None):
        conn = getattr(monitor, "database_connection_string", None)
        query = getattr(monitor, "database_query", None)
        json_path = getattr(monitor, "json_path", None)
        expected_value = getattr(monitor, "expected_value", None)
        operator = getattr(monitor, "json_path_operator", None) or "=="
        try:
            if not conn:
                raise ValueError("Monitor must define a connection string")
            command = json.loads(query) if query else {"ping": 1}
            # pymongo is blocking; keep it off the event loop that runs every check.
            result = await asyncio.to_thread(_run_command, conn, command)
            msg = "Command executed successfully"
            if expected_value is not None:
                ok, value = evaluate_json_query(result, json_path, operator, expected_value)
                if not ok:
                    raise ValueError(
                        f"Query executed but value is not equal to expected value, value was: [{value}]"
                    )
                msg = "Command executed successfully and expected value was found"
            heartbeat.status = 1
            heartbeat.msg = msg
        except Exception as exc:
            heartbeat.status = 0
            heartbeat.msg = exception_message(exc)
