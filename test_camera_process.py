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
with TemporaryDirectory() as tmp:
    portal.CAMERA_FILE = Path(tmp) / "camera.jpg"
    portal.start_camera()
    portal.start_camera()

assert len(calls) == 1, f"expected one shared camera process, got {len(calls)}"
print("camera process check OK")
