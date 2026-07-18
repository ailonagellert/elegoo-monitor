#!/usr/bin/env python3
import asyncio
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("sdcp", Path(__file__).with_name("mars5_sdcp.py"))
sdcp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdcp)

BOARD = "0aef75a8dbd90100"


class FakeSocket:
    def __init__(self):
        self.sent = []
        self.frames = []

    async def send(self, text):
        self.sent.append(text)
        if text == "ping":
            return
        request = json.loads(text)
        if request.get("Data", {}).get("Cmd") == 0:
            self.frames = [
                json.dumps({"Data": {"Cmd": 0, "Data": {"Ack": 0}}}),
                json.dumps({
                    "Status": {"PrintInfo": {"Status": 0}},
                    "MainboardID": BOARD,
                    "Topic": f"sdcp/status/{BOARD}",
                }),
            ]

    async def recv(self):
        if not self.frames:
            raise TimeoutError("firmware sent no unsolicited status")
        return self.frames.pop(0)

    async def close(self):
        pass


fake = FakeSocket()


async def fake_connect(*_args, **_kwargs):
    return fake


sdcp.websockets.connect = fake_connect
sdcp.discover_mainboard_id = lambda _host: BOARD
ws, frame = asyncio.run(sdcp.connect("printer"))

assert frame["MainboardID"] == BOARD
assert any(
    text != "ping" and json.loads(text).get("Data", {}).get("Cmd") == 0
    for text in fake.sent
), "connect must explicitly request status after printer reboot"
print("SDCP reboot reconnect check OK")
