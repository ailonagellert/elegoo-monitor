#!/usr/bin/env python3
import asyncio
import atexit
import importlib.util
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from zoneinfo import ZoneInfo

HOST = os.getenv("MARS5_HOST", "10.0.0.245")
PORT = int(os.getenv("MARS5_PORTAL_PORT", "8098"))
TIMEZONE = ZoneInfo(os.getenv("MARS5_TIMEZONE", "America/Chicago"))
HELPER = Path(os.getenv("MARS5_HELPER", Path(__file__).with_name("mars5_sdcp.py")))
MODEL_NAME = ""

spec = importlib.util.spec_from_file_location("mars5_sdcp", HELPER)
sdcp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdcp)

HTML = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Resin Printer</title><style>
:root{color-scheme:dark;font:16px system-ui,sans-serif;background:#202322;color:#f2f4f3;--green:#8ccb3f;--surface:#2b2f2d;--surface-2:#353a37;--line:#464c48;--muted:#a7afa9;--danger:#ef6b68}*{box-sizing:border-box}body{max-width:1040px;margin:auto;padding:22px}h1{font-size:1.55rem;margin:0 0 4px}.muted{color:var(--muted)}
header{display:flex;justify-content:space-between;align-items:end;gap:16px}.ok{color:var(--green)}.bad{color:var(--danger)}nav{display:flex;gap:4px;margin:22px 0;border-bottom:1px solid var(--line)}.tab,button{font:inherit;font-weight:650;color:inherit;background:transparent;border:1px solid transparent;border-radius:7px;padding:10px 15px}.tab{border-radius:7px 7px 0 0}.tab.active{color:#182014;background:var(--green);border-color:var(--green)}button:not(.tab){background:var(--surface-2);border-color:var(--line)}button.primary{color:#182014;background:var(--green);border-color:var(--green)}button:hover:not(:disabled){filter:brightness(1.1)}button:active:not(:disabled){transform:translateY(1px)}button:focus-visible{outline:3px solid #b8e47d;outline-offset:2px}button:disabled{opacity:.4}.panel[hidden]{display:none}
.overview{display:grid;grid-template-columns:minmax(280px,.8fr) minmax(360px,1.4fr);gap:18px}.status-panel,.camera-panel,.card{background:var(--surface);border:1px solid var(--line);border-radius:8px}.status-panel{display:grid;place-items:center;align-content:center;min-height:410px;padding:24px;text-align:center}.ring{--progress:0;display:grid;place-items:center;width:min(260px,72vw);aspect-ratio:1;border-radius:50%;background:conic-gradient(var(--green) calc(var(--progress)*1%),#454b47 0);position:relative}.ring.pulse{animation:ring-pulse .9s ease-out}.ring:before{content:"";position:absolute;inset:22px;border-radius:50%;background:#242826;border:1px solid #515751}.ring-inner{z-index:1}.percent{font-size:3.25rem;font-weight:750;line-height:1}.ring-state{color:var(--muted);margin-top:7px}.job{max-width:290px;margin:20px 0 0;font-size:1rem;overflow-wrap:anywhere}.camera-panel{overflow:hidden}.camera-head{display:flex;justify-content:space-between;align-items:center;padding:13px 15px}.camera-panel img{display:block;width:100%;aspect-ratio:16/10;object-fit:cover;background:#171a18}.metrics{grid-column:1/-1;display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.card{padding:14px;color:var(--muted)}.value{font-size:1.35rem;font-weight:720;color:#f2f4f3;margin-top:5px}.value.good{color:var(--green)}
@keyframes ring-pulse{0%{box-shadow:0 0 0 0 #8ccb3f8c,0 0 0 0 #8ccb3f47}55%{box-shadow:0 0 0 10px #8ccb3f47,0 0 0 24px #8ccb3f1f}100%{box-shadow:0 0 0 18px transparent,0 0 0 38px transparent}}@media(prefers-reduced-motion:reduce){.ring.pulse{animation:none}}
.controls{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin:14px 0 24px}.history-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:18px 0}table{width:100%;border-collapse:collapse;font-size:.9rem}th,td{text-align:left;padding:10px;border-bottom:1px solid var(--line)}th{color:var(--muted)}
dialog{width:min(820px,90vw);max-height:80vh;border:1px solid var(--line);border-radius:8px;background:#242826;color:inherit;padding:18px}dialog::backdrop{background:#111512d9}.dialog-head{display:flex;justify-content:space-between;align-items:center}.model-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px}.model-card{padding:8px;text-align:left}.model-card img,.preview-empty{width:100%;aspect-ratio:4/3;object-fit:contain;background:#171a18;border:0;border-radius:5px}.preview-empty{display:grid;place-items:center;color:var(--muted)}.model-name{display:block;margin-top:7px;overflow-wrap:anywhere}
@media(max-width:720px){body{padding:15px}.overview{grid-template-columns:1fr}.status-panel{min-height:340px}.ring{width:220px}.metrics,.history-grid{grid-template-columns:repeat(2,1fr)}header{align-items:start;flex-direction:column;gap:5px}table{min-width:670px}}
</style></head><body><header><div><h1 id="printer-title">Resin Printer</h1><div class="muted">Resin printer</div></div><div id="connection" class="muted">Connecting...</div></header>
<nav aria-label="Portal sections"><button class="tab active" data-tab="overview">Overview</button><button class="tab" data-tab="controls">Controls</button></nav>
<section id="overview" class="panel overview"><div class="status-panel"><div id="progress-ring" class="ring" role="progressbar" aria-label="Print progress" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><div class="ring-inner"><div id="percent" class="percent">0%</div><div id="state" class="ring-state">Connecting</div></div></div><div id="job" class="job">Idle</div></div>
<div class="camera-panel"><div class="camera-head"><strong>Camera</strong><span class="muted">Live view</span></div><img id="camera" src="/camera.jpg" alt="Printer camera view"></div>
<div class="metrics"><div class="card">Layers<div id="layers" class="value">-</div></div><div class="card">Time remaining<div id="eta" class="value">-</div></div><div class="card">UV LED<div id="temp" class="value">-</div></div><div class="card">Printer<div id="error" class="value good">Ready</div></div></div></section>
<section id="controls" class="panel" hidden><h2>Print controls</h2><div class="controls"><button id="pause">Pause</button><button id="resume">Resume</button><button id="stop">Stop</button></div>
<h2>Local models</h2><div class="controls"><button id="browse-models">Browse models</button><strong id="selected-model">Choose a model</strong><button id="start" class="primary" disabled>Start print</button></div><div id="action-result" aria-live="polite" class="muted"></div>
<dialog id="model-dialog"><div class="dialog-head"><h2>Local models</h2><button id="close-models">Close</button></div><div id="model-grid" class="model-grid"></div></dialog>
<h2>History</h2><div class="history-grid"><div class="card">Jobs<div id="history-jobs" class="value">-</div></div><div class="card">Completed<div id="history-completed" class="value">-</div></div><div class="card">Total print time<div id="history-time" class="value">-</div></div><div class="card">Layers printed<div id="history-layers" class="value">-</div></div></div>
<div style="overflow:auto"><table><thead><tr><th>Model</th><th>Result</th><th>Layers</th><th>Print time</th><th>Started</th></tr></thead><tbody id="history"><tr><td colspan="5">Loading...</td></tr></tbody></table></div></section>
<script>
const $=id=>document.getElementById(id);let current={status:0},selectedFile='',previousProgress=null;
function duration(s){const h=Math.floor(s/3600),m=Math.floor(s%3600/60);return h?`${h}h ${m}m`:`${m}m`}
async function get(url){const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw Error(await r.text());return r.json()}
async function update(){try{const s=await get('/api/status');current=s;$('printer-title').textContent=s.model;document.title=s.model;$('connection').textContent='Online - updated '+new Date().toLocaleTimeString();$('connection').className='ok';$('job').textContent=s.file||'No active print';$('state').textContent=s.state;$('layers').textContent=s.total?`${s.current} / ${s.total}`:'-';$('eta').textContent=s.total?duration(s.remaining):'-';$('temp').textContent=`${s.uv_temp.toFixed(1)} °C`;$('error').textContent=s.error||'Ready';$('error').className='value '+(s.error?'':'good');const p=Math.max(0,Math.min(100,s.progress)),ring=$('progress-ring');ring.style.setProperty('--progress',p);ring.setAttribute('aria-valuenow',p.toFixed(1));$('percent').textContent=`${p.toFixed(1)}%`;if(previousProgress!==null&&p!==previousProgress){ring.classList.remove('pulse');void ring.offsetWidth;ring.classList.add('pulse')}previousProgress=p;buttons()}catch{$('connection').textContent='Printer unavailable';$('connection').className='bad'}}
function buttons(){const active=[1,2,3,4,5,6,7,10].includes(current.status);$('pause').disabled=!active||current.status===6;$('resume').disabled=current.status!==6;$('stop').disabled=!active;$('start').disabled=active||!selectedFile}
function renderModels(files){const grid=$('model-grid');grid.replaceChildren();for(const f of files){const card=document.createElement('button');card.className='model-card';const preview=f.preview?Object.assign(document.createElement('img'),{src:f.preview,alt:`Preview of ${f.name}`}):Object.assign(document.createElement('div'),{className:'preview-empty',textContent:'No preview'});const name=Object.assign(document.createElement('span'),{className:'model-name',textContent:f.name});card.append(preview,name);card.onclick=()=>{selectedFile=f.path;$('selected-model').textContent=f.name;$('model-dialog').close();buttons()};grid.append(card)}if(!files.length)grid.textContent='No local models'}
async function loadControls(){try{const [files,h]=await Promise.all([get('/api/files'),get('/api/history')]);renderModels(files);$('history-jobs').textContent=h.length;$('history-completed').textContent=h.filter(x=>x.result==='Completed').length;$('history-time').textContent=duration(h.reduce((n,x)=>n+x.duration,0));$('history-layers').textContent=h.reduce((n,x)=>n+x.printed_layers,0).toLocaleString();$('history').innerHTML=h.map(x=>`<tr><td>${esc(x.file)}</td><td>${esc(x.result)}</td><td>${x.layers}</td><td>${duration(x.duration)}</td><td>${esc(x.started)}</td></tr>`).join('')||'<tr><td colspan="5">No history</td></tr>';buttons()}catch(e){$('action-result').textContent='Unable to load printer storage'}}
function esc(s){const d=document.createElement('div');d.textContent=String(s);return d.innerHTML}
async function control(action,file=''){if(!confirm(`${action.toUpperCase()} the printer?`))return;$('action-result').textContent='Sending...';try{const r=await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json','X-Mars-Control':'1'},body:JSON.stringify({action,file})});const body=await r.json();if(!r.ok)throw Error(body.error);$('action-result').textContent=body.message;await update()}catch(e){$('action-result').textContent='Failed: '+e.message}}
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('.panel').forEach(x=>x.hidden=x.id!==b.dataset.tab);if(b.dataset.tab==='controls')loadControls()});
$('pause').onclick=()=>control('pause');$('resume').onclick=()=>control('resume');$('stop').onclick=()=>control('stop');$('start').onclick=()=>control('start',selectedFile);$('browse-models').onclick=()=>$('model-dialog').showModal();$('close-models').onclick=()=>$('model-dialog').close();
update();setInterval(update,3000);setInterval(()=>{$('camera').src='/camera.jpg?t='+Date.now()},5000)
</script></body></html>'''

CAMERA_FILE = Path("/tmp/mars5-camera.jpg")
_camera_process = None
_camera_lock = threading.Lock()


async def connected_command(cmd=None, data=None):
    ws, frame = await sdcp.connect(HOST)
    try:
        return frame if cmd is None else await sdcp.request(ws, frame, cmd, data or {})
    finally:
        await ws.close()


def printer_name():
    global MODEL_NAME
    if MODEL_NAME:
        return MODEL_NAME
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(2)
            sock.sendto(b"M99999", (HOST, 3000))
            payload = json.loads(sock.recvfrom(8192)[0])
        name = payload.get("Data", {}).get("MachineName")
        if isinstance(name, str) and name.strip():
            MODEL_NAME = name.strip()  # ponytail: cache forever; restart after changing printers.
    except (OSError, json.JSONDecodeError):
        pass
    return MODEL_NAME or "Resin Printer"


async def status():
    data = sdcp.snapshot(await connected_command())
    data["state"] = sdcp.STATUS_NAMES.get(data["status"], f"state {data['status']}")
    data["model"] = printer_name()
    return data


def normalize_files(payload):
    return [{"name": PurePosixPath(x["name"]).name, "path": x["name"]} for x in payload.get("FileList", []) if x.get("type") == 1 and x.get("name")]


async def history_details():
    ids = (await connected_command(320, {})).get("HistoryData", [])
    if not ids:
        return []
    return (await connected_command(321, {"TaskIdList": ids, "Id": ids})).get("HistoryDetailList", [])


async def files():
    payload, details = await asyncio.gather(connected_command(258, {"Url": "/local/"}), history_details())
    previews = {}
    for detail in details:
        name, task_id = PurePosixPath(detail.get("TaskName") or "").name, detail.get("TaskId")
        if name and detail.get("Thumbnail") and re.fullmatch(r"[0-9a-f-]{36}", task_id or ""):
            previews.setdefault(name, f"/api/preview/{task_id}")
    local = normalize_files(payload)
    for item in local:
        item["preview"] = previews.get(item["name"])
    return local


def format_history(payload):
    labels = {0: "Other", 1: "Completed", 2: "Error", 3: "Stopped"}
    rows = []
    for x in payload.get("HistoryDetailList", []):
        info = x.get("SliceInformation", {})
        begin, end = int(x.get("BeginTime") or 0), int(x.get("EndTime") or 0)
        printed, total = int(x.get("AlreadyPrintLayer") or 0), int(info.get("total_layer_numbers") or 0)
        rows.append({"file": PurePosixPath(x.get("TaskName") or "Unknown").name, "result": labels.get(x.get("TaskStatus"), "Unknown"),
                     "layers": f"{printed} / {total}", "printed_layers": printed, "total_layers": total,
                     "duration": max(0, end - begin), "started": datetime.fromtimestamp(begin, TIMEZONE).strftime("%b %-d, %-I:%M %p") if begin else "—"})
    return rows


async def history():
    return format_history({"HistoryDetailList": await history_details()})


def preview(task_id):
    if not re.fullmatch(r"[0-9a-f-]{36}", task_id):
        raise ValueError("invalid preview id")
    url = f"http://{HOST}:3030/media/mmcblk0p1/history_image/{task_id}.bmp"
    with urlopen(url, timeout=8) as response:
        image = response.read(2_000_001)
    if len(image) > 2_000_000 or not image.startswith(b"BM"):
        raise ValueError("invalid preview image")
    return image


def validate_control(action, filename, available, printer_status):
    if action not in {"pause", "resume", "stop", "start"}:
        raise ValueError("unsupported action")
    if action == "start":
        if printer_status in sdcp.ACTIVE:
            raise ValueError("printer is already active")
        if filename not in {x["path"] for x in available}:
            raise ValueError("select a valid local model")


async def control(action, filename):
    current = await status()
    available = await files() if action == "start" else []
    validate_control(action, filename, available, current["status"])
    cmd = {"start": 128, "pause": 129, "stop": 130, "resume": 131}[action]
    data = {"Filename": filename, "StartLayer": 0} if action == "start" else {}
    response = await connected_command(cmd, data)
    if response.get("Ack") != 0:
        raise ValueError(f"printer rejected {action} (Ack {response.get('Ack')})")
    return {"message": f"{action.capitalize()} accepted"}


def start_camera():
    global _camera_process
    with _camera_lock:
        if _camera_process and _camera_process.poll() is None:
            return
        # ponytail: one shared reader; add a supervisor only if this portal becomes a service.
        _camera_process = subprocess.Popen(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-rw_timeout", "15000000", "-rtsp_transport", "udp", "-i", f"rtsp://{HOST}:554/video", "-vf", "fps=1/5", "-q:v", "3", "-update", "1", "-atomic_writing", "1", "-y", str(CAMERA_FILE)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop_camera():
    if _camera_process and _camera_process.poll() is None:
        _camera_process.terminate()


def camera():
    start_camera()
    if not CAMERA_FILE.exists() or time.time() - CAMERA_FILE.stat().st_mtime > 20:
        raise RuntimeError("camera feed unavailable")
    image = CAMERA_FILE.read_bytes()
    if not image.startswith(b"\xff\xd8"):
        raise RuntimeError("invalid camera frame")
    return image


class Handler(BaseHTTPRequestHandler):
    def send(self, code, content_type, body):
        self.send_response(code); self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

    def send_json(self, code, data):
        self.send(code, "application/json", json.dumps(data, separators=(",", ":")).encode())

    def do_GET(self):
        try:
            if self.path == "/" or self.path.startswith("/?"): return self.send(200, "text/html; charset=utf-8", HTML.encode())
            if self.path.startswith("/api/status"): return self.send_json(200, asyncio.run(status()))
            if self.path.startswith("/api/files"): return self.send_json(200, asyncio.run(files()))
            if self.path.startswith("/api/history"): return self.send_json(200, asyncio.run(history()))
            if self.path.startswith("/api/preview/"): return self.send(200, "image/bmp", preview(self.path.removeprefix("/api/preview/")))
            if self.path.startswith("/camera.jpg"): return self.send(200, "image/jpeg", camera())
            if self.path == "/healthz": return self.send(200, "text/plain", b"ok\n")
            self.send(404, "text/plain", b"not found\n")
        except Exception as exc:
            self.send_json(503, {"error": str(exc)})

    def do_POST(self):
        try:
            if self.path != "/api/control": return self.send(404, "text/plain", b"not found\n")
            if self.headers.get("X-Mars-Control") != "1" or not self.headers.get("Content-Type", "").startswith("application/json"):
                return self.send_json(403, {"error": "control request rejected"})
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096: return self.send_json(400, {"error": "invalid request size"})
            body = json.loads(self.rfile.read(length))
            self.send_json(200, asyncio.run(control(body.get("action"), body.get("file", ""))))
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json(400, {"error": str(exc)})
        except Exception as exc:
            self.send_json(503, {"error": str(exc)})

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}")


def self_test():
    assert "/api/control" in HTML and "Controls" in HTML
    live = asyncio.run(status()); local = asyncio.run(files()); old = asyncio.run(history()); jpeg = camera()
    sample = next(x["preview"].rsplit("/", 1)[-1] for x in local if x["preview"])
    assert live["online"] and local and old and sum(x["printed_layers"] for x in old) > 0 and jpeg.startswith(b"\xff\xd8") and preview(sample).startswith(b"BM")
    try: validate_control("start", "/not/a/model", local, 0)
    except ValueError: pass
    else: raise AssertionError("invalid model accepted")
    print(f"self-test OK: {len(local)} models, {sum(bool(x['preview']) for x in local)} previews, {len(old)} history records")


if __name__ == "__main__":
    if "--self-test" in sys.argv: self_test()
    else:
        atexit.register(stop_camera)
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        print(f"Mars portal: http://0.0.0.0:{PORT}")
        ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
