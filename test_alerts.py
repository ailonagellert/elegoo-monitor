#!/usr/bin/env python3
import asyncio
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("portal", Path(__file__).with_name("app.py"))
portal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(portal)

saved = []
portal.sdcp.save_state = saved.append
portal.printer_name = lambda: "Mars 5 Ultra"

ONLINE = {"online": True, "task_id": "a", "status": 3, "error": 0, "milestone": 0}


async def broken_connect(host):
    raise TimeoutError("no route")

portal.sdcp.connect = broken_connect

portal.sdcp.load_state = lambda: dict(ONLINE)
message = asyncio.run(portal.alert_poll())
assert "offline" in message and saved[-1]["online"] is False

portal.sdcp.load_state = lambda: dict(ONLINE, online=False)
assert asyncio.run(portal.alert_poll()) == "", "offline alert must not repeat"


class FakeWS:
    async def __aenter__(self): return self
    async def __aexit__(self, *_): return False


async def working_connect(host):
    return FakeWS(), {"Status": {"PrintInfo": {"Status": 3, "CurrentLayer": 1, "TotalLayer": 10}}, "MainboardID": "x"}

portal.sdcp.connect = working_connect
portal.sdcp.load_state = lambda: None
message = asyncio.run(portal.alert_poll())
assert "armed" in message and saved[-1]["online"] is True

posts = []
portal.urlopen = lambda request, timeout: posts.append(request) or __import__("io").BytesIO(b"")
portal.ALERT_URL = "https://ntfy.example/topic"
portal.send_alert("test message")
assert posts[0].full_url == "https://ntfy.example/topic" and posts[0].data == b"test message"
print("alerts check OK")
