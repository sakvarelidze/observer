class MonitorType:
    name: str = "base"

    async def check(self, monitor, heartbeat, server=None):
        raise NotImplementedError
