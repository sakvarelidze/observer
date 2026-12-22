from __future__ import annotations

import asyncio

from puresnmp import Client, ObjectIdentifier, V2C

from .monitor_type import MonitorType
from .utils import evaluate_json_query, exception_message


class Snmp(MonitorType):
    """SNMP v2c GET, optionally comparing the value with an expected one."""

    name = "snmp"

    async def check(self, monitor, heartbeat, server=None):
        host = getattr(monitor, "hostname", None)
        port = getattr(monitor, "port", None) or 161
        community = getattr(monitor, "snmp_community", None) or "public"
        oid = getattr(monitor, "snmp_oid", None)
        json_path = getattr(monitor, "json_path", None)
        operator = getattr(monitor, "json_path_operator", None) or "=="
        expected_value = getattr(monitor, "expected_value", None)
        try:
            if not host or not oid:
                raise ValueError("Monitor must define a hostname and an OID")
            client = Client(host, V2C(community), port=int(port))
            raw = await asyncio.wait_for(client.get(ObjectIdentifier(oid)), timeout=10)
            # puresnmp returns X.690 objects; str() of those is "Integer(42)".
            result = raw.pythonize() if hasattr(raw, "pythonize") else raw
            if isinstance(result, bytes):
                result = result.decode(errors="replace")
            if expected_value is not None:
                ok, value = evaluate_json_query(result, json_path, operator, expected_value)
                if not ok:
                    raise ValueError(f"JSON query does not pass (comparing {value} {operator} {expected_value})")
                heartbeat.msg = f"JSON query passes (comparing {value} {operator} {expected_value})"
            else:
                heartbeat.msg = f"OK ({result})"
            heartbeat.status = 1
        except Exception as exc:
            heartbeat.status = 0
            heartbeat.msg = exception_message(exc)
