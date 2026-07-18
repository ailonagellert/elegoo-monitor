#!/usr/bin/env python3
"""Mars 5 Ultra SDCP monitor and explicit control helper."""

import argparse
import asyncio
import json
import os
import socket
import tempfile
import time
from pathlib import Path

import websockets

HOST = os.getenv("MARS5_HOST", "10.0.0.245")
STATE = Path(os.getenv("MARS5_MONITOR_STATE", Path.home() / ".local/state/mars5-monitor.json"))
STATUS_NAMES = {0: "idle", 1: "homing", 2: "dropping", 3: "exposing", 4: "lifting", 5: "pausing", 6: "paused", 7: "stopping", 8: "stopped", 9: "complete", 10: "checking file"}
ACTIVE = {1, 2, 3, 4, 5, 6, 7, 10}
ACTIONS = {
    "pause": (129, {}), "stop": (130, {}), "resume": (131, {}),
    "webcam-on": (386, {"Enable": 1}), "webcam-off": (386, {"Enable": 0}),
    "timelapse-on": (387, {"Enable": 1}), "timelapse-off": (387, {"Enable": 0}),
}
MAINBOARD_IDS = {}


def load_state():
    try:
        return json.loads(STATE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=STATE.parent, prefix=STATE.name, text=True)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(state, f, separators=(",", ":"))
        os.replace(name, STATE)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def snapshot(frame):
    status = frame.get("Status", {})
    info = status.get("PrintInfo", {})
    current = int(info.get("CurrentLayer") or 0)
    total = int(info.get("TotalLayer") or 0)
    progress = current * 100 / total if total else 0
    remaining = max(0, int(info.get("TotalTicks") or 0) - int(info.get("CurrentTicks") or 0)) // 1000
    return {
        "online": True,
        "task_id": info.get("TaskId") or "",
        "file": info.get("Filename") or "",
        "status": int(info.get("Status") or 0),
        "current": current,
        "total": total,
        "progress": round(progress, 1),
        "milestone": min(75, int(progress // 25) * 25),
        "remaining": remaining,
        "elapsed": int(info.get("CurrentTicks") or 0) // 1000,
        "error": int(info.get("ErrorNumber") or 0),
        "uv_temp": round(float(status.get("TempOfUVLED") or 0), 1),
        "release_film": int(status.get("ReleaseFilm") or 0),
        "updated": int(time.time()),
    }


def eta(seconds):
    hours, rem = divmod(max(0, seconds), 3600)
    minutes = rem // 60
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def summary(cur):
    name = cur["file"] or "idle"
    state = STATUS_NAMES.get(cur["status"], f"state {cur['status']}")
    if cur["total"]:
        return f"{name} — {cur['progress']:.1f}% ({cur['current']}/{cur['total']}), {state}, ETA {eta(cur['remaining'])}, UV {cur['uv_temp']:.1f}°C"
    return f"{name} — {state}, UV {cur['uv_temp']:.1f}°C"


def notification(prev, cur):
    if not prev:
        return f"🖨️ Mars monitor armed — {summary(cur)}"
    if not prev.get("online", True):
        return f"✅ Mars 5 Ultra is back online — {summary(cur)}"
    if cur["error"] and cur["error"] != prev.get("error"):
        return f"🚨 Mars printer error {cur['error']} — {summary(cur)}"
    new_task = cur["task_id"] and cur["task_id"] != prev.get("task_id")
    if new_task and cur["status"] in ACTIVE:
        return f"▶️ Resin print started — {summary(cur)}"
    if cur["task_id"] == prev.get("task_id"):
        old_status = prev.get("status")
        if cur["status"] != old_status:
            if cur["status"] == 6:
                return f"⏸️ Resin print paused — {summary(cur)}"
            if cur["status"] == 8:
                return f"⏹️ Resin print stopped — {summary(cur)}"
            if cur["status"] == 9:
                return f"✅ Resin print complete — {summary(cur)}"
        if cur["status"] in ACTIVE and cur["milestone"] > prev.get("milestone", 0):
            return f"🖨️ Resin print {cur['milestone']}% — {summary(cur)}"
    return ""


def discover_mainboard_id(host):
    if host in MAINBOARD_IDS:
        return MAINBOARD_IDS[host]
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(2)
            sock.sendto(b"M99999", (host, 3000))
            data = json.loads(sock.recvfrom(8192)[0])
        board = str(data.get("Data", {}).get("MainboardID") or "").strip()
        if board:
            MAINBOARD_IDS[host] = board  # ponytail: board ID survives reboots; restart after a mainboard swap.
        return board
    except (OSError, json.JSONDecodeError):
        return ""


async def connect(host):
    board = await asyncio.to_thread(discover_mainboard_id, host)
    ws = await websockets.connect(f"ws://{host}:3030/websocket", open_timeout=5)
    await ws.send("ping")
    if board:
        request_id = f"hermes-status-{int(time.time() * 1000)}"
        await ws.send(json.dumps({
            "Id": "hermes", "Data": {"Cmd": 0, "Data": {}, "RequestID": request_id,
            "MainboardID": board, "TimeStamp": int(time.time()), "From": 0},
            "Topic": f"sdcp/request/{board}"
        }, separators=(",", ":")))
    deadline = time.monotonic() + 7
    while time.monotonic() < deadline:
        raw = await asyncio.wait_for(ws.recv(), deadline - time.monotonic())
        if isinstance(raw, bytes):
            raw = raw.decode(errors="replace")
        try:
            frame = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if frame.get("Status") and frame.get("MainboardID"):
            return ws, frame
    await ws.close()
    raise TimeoutError("printer sent no status frame")


async def request(ws, host_frame, cmd, data):
    board = host_frame["MainboardID"]
    request_id = f"hermes-{int(time.time() * 1000)}-{cmd}"
    await ws.send(json.dumps({
        "Id": "hermes", "Data": {"Cmd": cmd, "Data": data, "RequestID": request_id,
        "MainboardID": board, "TimeStamp": int(time.time()), "From": 0},
        "Topic": f"sdcp/request/{board}"
    }, separators=(",", ":")))
    deadline = time.monotonic() + 7
    while time.monotonic() < deadline:
        raw = await asyncio.wait_for(ws.recv(), deadline - time.monotonic())
        if isinstance(raw, bytes):
            raw = raw.decode(errors="replace")
        try:
            frame = json.loads(raw)
        except json.JSONDecodeError:
            continue
        body = frame.get("Data", {})
        if body.get("Cmd") == cmd and body.get("RequestID") == request_id:
            return body.get("Data", {})
    raise TimeoutError(f"no response for SDCP command {cmd}")


async def run(args):
    if args.mode == "monitor":
        previous = load_state()
        try:
            ws, frame = await connect(args.host)
            async with ws:
                current = snapshot(frame)
            message = notification(previous, current)
            save_state(current)
            if message:
                print(message)
        except Exception as exc:
            offline = dict(previous or {}, online=False, updated=int(time.time()))
            first_failure = not previous or previous.get("online", True)
            save_state(offline)
            if first_failure:
                print(f"🚨 Mars 5 Ultra is offline — {type(exc).__name__}: {exc}")
        return

    ws, frame = await connect(args.host)
    async with ws:
        if args.mode == "status":
            print(summary(snapshot(frame)))
            return
        if args.action == "start":
            cmd, data = 128, {"Filename": args.file, "StartLayer": 0}
        else:
            cmd, data = ACTIONS[args.action]
        response = await request(ws, frame, cmd, data)
        ack = response.get("Ack")
        if ack != 0:
            raise SystemExit(f"SDCP {args.action} rejected: Ack {ack}")
        print(f"SDCP {args.action} accepted (Ack 0)")


def self_test():
    base = {"online": True, "task_id": "a", "file": "mini.goo", "status": 3, "current": 24,
            "total": 100, "progress": 24.0, "milestone": 0, "remaining": 600, "error": 0,
            "uv_temp": 50.0, "release_film": 24}
    assert "armed" in notification(None, base)
    quarter = dict(base, current=25, progress=25.0, milestone=25)
    assert "25%" in notification(base, quarter)
    done = dict(quarter, status=9, current=100, progress=100.0)
    assert "complete" in notification(quarter, done)
    assert notification(quarter, dict(quarter, status=4)) == ""
    print("self-test OK")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", nargs="?", choices=("monitor", "status", "action"), default="monitor")
    parser.add_argument("action", nargs="?", choices=tuple(ACTIONS) + ("start",))
    parser.add_argument("--file", help="printer-local path required for start")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if args.mode == "action" and not args.action:
        parser.error("action name required")
    if args.action == "start" and not args.file:
        parser.error("--file is required for start")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
