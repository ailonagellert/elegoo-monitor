#!/usr/bin/env python3
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory

spec = importlib.util.spec_from_file_location("portal", Path(__file__).with_name("app.py"))
portal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(portal)

class FakeProcess:
    def poll(self): return None

calls = []
portal.subprocess.Popen = lambda *a, **kw: calls.append((a, kw)) or FakeProcess()
portal.enable_webcam = lambda: None
with TemporaryDirectory() as tmp:
    portal.CAMERA_FILE = Path(tmp) / "camera.jpg"
    portal.start_camera()
    portal.start_camera()

assert len(calls) == 1, f"expected one shared camera process, got {len(calls)}"

class FakeSocket:
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def settimeout(self, *_): pass
    def sendto(self, data, address): assert data == b"M99999" and address[1] == 3000
    def recvfrom(self, *_): return b'{"Data":{"MachineName":"Saturn 4 Ultra"}}', ("printer", 3000)

portal.socket.socket = lambda *_: FakeSocket()
portal.MODEL_NAME = ""
assert portal.printer_name() == "Saturn 4 Ultra"
print("camera process check OK")
