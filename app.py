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
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HOST = os.getenv("MARS5_HOST", "10.0.0.245")
ALERT_URL = os.getenv("ALERT_URL", "")
PORT = int(os.getenv("MARS5_PORTAL_PORT", "8098"))
TIMEZONE = ZoneInfo(os.getenv("MARS5_TIMEZONE", "America/Chicago"))
HELPER = Path(os.getenv("MARS5_HELPER", Path(__file__).with_name("mars5_sdcp.py")))
MODEL_NAME = ""

spec = importlib.util.spec_from_file_location("mars5_sdcp", HELPER)
sdcp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdcp)

HTML = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#141715">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><circle cx='50' cy='50' r='36' fill='none' stroke='%238ccb3f' stroke-width='16' stroke-dasharray='170 57' stroke-linecap='round' transform='rotate(-90 50 50)'/></svg>">
<title>Resin Printer</title><style>
:root{color-scheme:dark;--green:#8ccb3f;--green-soft:#b8e47d;--surface:#1d221fd9;--line:#ffffff14;--muted:#9aa49c;--danger:#ef6b68}*{box-sizing:border-box}
@property --progress{syntax:"<number>";inherits:true;initial-value:0}
html{min-height:100%;background-color:#141715;background-image:radial-gradient(56rem 34rem at 84% -12%,#8ccb3f17,transparent 62%),radial-gradient(42rem 30rem at -12% 110%,#8ccb3f0c,transparent 58%),linear-gradient(#ffffff05 1px,transparent 1px),linear-gradient(90deg,#ffffff05 1px,transparent 1px);background-size:auto,auto,36px 36px,36px 36px;background-attachment:fixed}
body{max-width:1060px;margin:auto;padding:24px 22px;font:16px/1.45 system-ui,sans-serif;color:#f2f4f3}h1{font-size:1.6rem;margin:0;letter-spacing:-.02em}.muted{color:var(--muted)}a{color:var(--green-soft)}
header{display:flex;justify-content:space-between;align-items:end;gap:16px}.conn{display:inline-flex;align-items:center;gap:8px;font-size:.9rem;color:var(--muted)}.dot{width:8px;height:8px;border-radius:50%;background:#6b736d}.conn.ok{color:var(--green-soft)}.conn.ok .dot{background:var(--green);box-shadow:0 0 10px #8ccb3f80;animation:blink 2s infinite}.conn.bad{color:var(--danger)}.conn.bad .dot{background:var(--danger)}@keyframes blink{50%{opacity:.35}}
nav{display:inline-flex;gap:4px;margin:22px 0;padding:4px;background:#ffffff08;border:1px solid var(--line);border-radius:99px}.tab,button{font:inherit;font-weight:600;color:inherit;background:transparent;border:1px solid transparent;cursor:pointer}.tab{border-radius:99px;padding:8px 20px;color:var(--muted)}.tab.active{color:#16200d;background:var(--green)}.tab:not(.active):hover{color:#f2f4f3}
button:not(.tab){background:#ffffff0d;border-color:var(--line);border-radius:10px;padding:10px 16px;transition:background .15s,border-color .15s,box-shadow .15s}button:not(.tab):hover:not(:disabled){background:#ffffff1a;border-color:#ffffff30}button.primary{color:#16200d;background:var(--green);border-color:var(--green)}button.primary:hover:not(:disabled){background:var(--green-soft);box-shadow:0 0 20px #8ccb3f4d}#stop:not(:disabled){color:var(--danger);border-color:#ef6b684d}#stop:hover:not(:disabled){background:#ef6b681f}button:active:not(:disabled){transform:translateY(1px)}button:focus-visible,.tab:focus-visible{outline:3px solid #b8e47d;outline-offset:2px}button:disabled{opacity:.4;cursor:default}.panel[hidden]{display:none}
.overview{display:grid;grid-template-columns:minmax(280px,.8fr) minmax(360px,1.4fr);gap:16px}.status-panel,.camera-panel,.card{background:var(--surface);border:1px solid var(--line);border-radius:14px}.status-panel{position:relative;display:grid;place-items:center;align-content:center;min-height:410px;padding:52px 26px 46px;text-align:center}
.ring{--progress:0;position:relative;display:grid;place-items:center;width:min(230px,64vw);aspect-ratio:1;border-radius:50%;background:conic-gradient(var(--green-soft),var(--green) calc(var(--progress)*1%),#ffffff10 0);transition:--progress .9s ease;outline:1px solid #8ccb3f42;outline-offset:26px}.ring::before{content:"";position:absolute;inset:13px;border-radius:50%;background:#191d1a;border:1px solid #ffffff12}.ring::after{content:"";position:absolute;inset:-15px;border-radius:50%;background:repeating-conic-gradient(#ffffff17 0 .6deg,transparent .6deg 6deg);-webkit-mask:radial-gradient(closest-side,transparent 90%,#000 91%);mask:radial-gradient(closest-side,transparent 90%,#000 91%);outline:1px solid #5ac8b842;outline-offset:22px}.ring.printing{filter:drop-shadow(0 0 24px #8ccb3f30)}.ring.pulse{animation:ring-pulse .9s ease-out}.ring.exposing{animation:uv-pulse 1.8s ease-in-out infinite}.ring-inner{z-index:1}
.percent{font-size:3.3rem;font-weight:800;line-height:1;letter-spacing:-.03em;font-variant-numeric:tabular-nums}.pct{font-size:1.5rem;font-weight:700;color:var(--muted);margin-left:3px}.ring-state{color:var(--green-soft);margin-top:8px;font-size:.8rem;font-weight:700;text-transform:uppercase;letter-spacing:.14em}.job{max-width:300px;margin:48px 0 0;overflow-wrap:anywhere;color:var(--muted)}.preview-box{margin-top:12px;font-size:.85rem;color:var(--muted)}.preview-box summary{cursor:pointer;user-select:none}.preview-box summary:hover{color:#f2f4f3}.preview-box img{display:block;margin:10px auto 0;width:min(220px,60vw);border-radius:8px;background:#131614;border:1px solid var(--line)}.job-times{position:absolute;left:18px;right:18px;bottom:14px;display:flex;justify-content:space-between;font-size:.85rem;color:var(--muted);font-variant-numeric:tabular-nums}
.camera-panel{overflow:hidden;display:flex;flex-direction:column}.camera-head{display:flex;justify-content:space-between;align-items:center;padding:12px 16px}.live{display:inline-flex;align-items:center;gap:7px;font-size:.7rem;font-weight:750;letter-spacing:.12em;color:var(--green-soft);background:#8ccb3f14;border:1px solid #8ccb3f38;padding:4px 11px;border-radius:99px}.live-dot{width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 8px #8ccb3f;animation:blink 1.6s infinite}.camera-panel img{display:block;width:100%;flex:1;aspect-ratio:16/10;object-fit:cover;background:#131614;cursor:zoom-in}
.metrics{grid-column:1/-1;display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.card{padding:15px 16px;transition:border-color .15s,transform .15s}.card:hover{border-color:#8ccb3f45;transform:translateY(-2px)}.label{display:flex;align-items:center;gap:7px;font-size:.72rem;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:var(--muted)}.label svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}.value{font-size:1.4rem;font-weight:720;margin-top:7px;font-variant-numeric:tabular-nums}.value.good{color:var(--green)}.value.bad{color:var(--danger)}
@keyframes ring-pulse{0%{box-shadow:0 0 0 0 #8ccb3f8c,0 0 0 0 #8ccb3f47}55%{box-shadow:0 0 0 10px #8ccb3f47,0 0 0 24px #8ccb3f1f}100%{box-shadow:0 0 0 18px transparent,0 0 0 38px transparent}}@keyframes uv-pulse{0%,100%{box-shadow:0 0 0 0 #8ccb3f00,0 0 0 0 #8ccb3f00}50%{box-shadow:0 0 0 12px #8ccb3f2e,0 0 42px 12px #8ccb3f26}}
h2{font-size:.8rem;font-weight:750;text-transform:uppercase;letter-spacing:.14em;color:var(--muted);margin:30px 0 12px}.section-head{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin:30px 0 12px}.section-head h2{margin:0}#selected-model{overflow-wrap:anywhere;text-align:right}.controls{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin:0 0 6px}.controls button{padding:14px 28px;font-size:1.05rem}#action-result{min-height:1.5em}
.history-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:0 0 16px}table{width:100%;border-collapse:collapse;font-size:.9rem}th,td{text-align:left;padding:11px 10px;border-bottom:1px solid var(--line)}th{color:var(--muted);font-size:.72rem;text-transform:uppercase;letter-spacing:.1em}tbody tr:hover{background:#ffffff06}
.badge{display:inline-block;padding:2px 10px;border-radius:99px;font-size:.78rem;font-weight:650;background:#ffffff10;color:var(--muted)}.badge.ok{color:var(--green-soft);background:#8ccb3f1c}.badge.err{color:#f4a3a1;background:#ef6b6824}.badge.warn{color:#f0cd8a;background:#e8b74c1f}
dialog{width:min(840px,92vw);max-height:82vh;border:1px solid var(--line);border-radius:14px;background:#1b1f1c;color:inherit;padding:20px}dialog::backdrop{background:#0c0f0dc7;backdrop-filter:blur(3px)}.dialog-head{display:flex;justify-content:space-between;align-items:center;position:sticky;top:-20px;z-index:1;background:#1b1f1c;margin:-20px 0 8px;padding:16px 0 10px}.dialog-head h2{margin:0}.dialog-close{width:42px;height:42px;padding:0;display:grid;place-items:center;font-size:1.1rem;border-radius:10px}.dialog-tools{display:flex;gap:8px;align-items:center}#sort-files{height:42px;padding:0 14px;font-size:.9rem}.model-grid.single{grid-template-columns:1fr}.model-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px}.model-card{padding:9px;text-align:left;transition:border-color .15s,transform .15s}.model-card:hover{border-color:var(--green);transform:translateY(-2px)}.model-card img,.preview-empty{width:100%;aspect-ratio:4/3;object-fit:contain;background:#131614;border:0;border-radius:8px}.preview-empty{display:grid;place-items:center;color:var(--muted);font-size:.85rem}.model-name{display:block;margin-top:8px;overflow-wrap:anywhere;font-size:.88rem}
@media(max-width:720px){body{padding:15px}.overview{grid-template-columns:1fr}.status-panel{min-height:340px}.ring{width:200px}.metrics,.history-grid{grid-template-columns:repeat(2,1fr)}header{align-items:center}header .muted{display:none}table{min-width:670px}#pause,#resume,#stop{flex:1}.controls.models{flex-direction:column;align-items:stretch}.model-grid{grid-template-columns:repeat(2,1fr)}}
@media(prefers-reduced-motion:reduce){.ring{transition:none}.ring.pulse,.ring.exposing,.live-dot,.conn.ok .dot{animation:none}}
</style></head><body><header><div><h1 id="printer-title">Resin Printer</h1><div class="muted">Resin printer · SDCP</div></div><div id="connection" class="conn"><span class="dot"></span><span id="conn-text">Connecting...</span></div></header>
<nav aria-label="Portal sections"><button class="tab active" data-tab="overview">Overview</button><button class="tab" data-tab="controls">Controls</button></nav>
<section id="overview" class="panel overview"><div class="status-panel"><div id="progress-ring" class="ring" role="progressbar" aria-label="Print progress" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><div class="ring-inner"><div id="percent" class="percent">0%</div><div id="state" class="ring-state">Connecting</div></div></div><div id="job" class="job">Idle</div><details id="preview-box" class="preview-box" hidden><summary>Model preview</summary><img id="preview-img" alt="Model preview" loading="lazy"></details><div class="job-times"><span id="time-elapsed"></span><span id="time-left"></span></div></div>
<div class="camera-panel"><div class="camera-head"><strong>Camera</strong><span class="live"><span class="live-dot"></span>LIVE</span></div><img id="camera" src="/camera.jpg" alt="Printer camera view" title="Click for fullscreen"></div>
<div class="metrics"><div class="card"><div class="label"><svg viewBox="0 0 24 24"><path d="M12 3 3 8l9 5 9-5-9-5Zm-9 9 9 5 9-5m-18 4 9 5 9-5"/></svg>Layers</div><div id="layers" class="value">-</div></div><div class="card"><div class="label"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>Time remaining</div><div id="eta" class="value">-</div></div><div class="card"><div class="label"><svg viewBox="0 0 24 24"><path d="M10 14V5a2 2 0 1 1 4 0v9a4 4 0 1 1-4 0Z"/></svg>UV LED</div><div id="temp" class="value">-</div></div><div class="card"><div class="label"><svg viewBox="0 0 24 24"><path d="M7 8V4h10v4m-13 0h16v8h-3v4H7v-4H4V8Zm3 8h10"/></svg>Printer</div><div id="error" class="value good">Ready</div></div></div></section>
<section id="controls" class="panel" hidden><h2>Print controls</h2><div class="controls"><button id="pause">Pause</button><button id="resume">Resume</button><button id="stop">Stop</button></div>
<div class="section-head"><h2>Local models</h2><strong id="selected-model">Choose a model</strong></div><div class="controls models"><button id="browse-models">Browse models</button><button id="start" class="primary" disabled>Start print</button></div><div id="action-result" aria-live="polite" class="muted"></div>
<dialog id="model-dialog"><div class="dialog-head"><h2>Local models</h2><div class="dialog-tools"><button id="sort-files" aria-label="Toggle sort order">Date ↓</button><button id="grid-cols" class="dialog-close" aria-label="Toggle columns">▤</button><button id="close-models" class="dialog-close" aria-label="Close models">✕</button></div></div><div id="model-grid" class="model-grid"></div></dialog>
<h2>History</h2><div class="history-grid"><div class="card"><div class="label">Jobs</div><div id="history-jobs" class="value">-</div></div><div class="card"><div class="label">Completed</div><div id="history-completed" class="value">-</div></div><div class="card"><div class="label">Total print time</div><div id="history-time" class="value">-</div></div><div class="card"><div class="label">Layers printed</div><div id="history-layers" class="value">-</div></div></div>
<div style="overflow:auto"><table><thead><tr><th>Model</th><th>Result</th><th>Layers</th><th>Print time</th><th>Started</th></tr></thead><tbody id="history"><tr><td colspan="5">Loading...</td></tr></tbody></table></div>
<div id="alerts-section" hidden><div class="section-head"><h2>Phone alerts</h2></div><div class="muted">Install the <a href="https://ntfy.sh/app" target="_blank" rel="noopener">ntfy app</a> and subscribe to topic <strong id="alert-topic"></strong> to get print alerts on your phone — or <a id="alert-link" target="_blank" rel="noopener">open the topic in your browser</a>. Mute or unsubscribe anytime in the app.</div></div></section>
<script>
const ALERT_URL=__ALERT_URL__;
const $=id=>document.getElementById(id);let current={status:0},selectedFile='',previousProgress=null,etaBase=0,etaAt=0,elapsedBase=0,modelFiles=[],sortDesc=localStorage.mars5sort!=='0',singleCol=localStorage.mars5cols==='1';
const ACTIVE=[1,2,3,4,5,6,7,10],RESULT_BADGE={Completed:'ok',Error:'err',Stopped:'warn'};
function duration(s){const h=Math.floor(s/3600),m=Math.floor(s%3600/60);return h?`${h}h ${m}m`:`${m}m`}
function countdown(s){s=Math.max(0,Math.round(s));const h=Math.floor(s/3600),m=Math.floor(s%3600/60);return h?`${h}h ${m}m`:`${m}m ${String(s%60).padStart(2,'0')}s`}
function tick(){const e=$('time-elapsed'),l=$('time-left');if(!current.total){$('eta').textContent='-';e.textContent=l.textContent='';return}if(!ACTIVE.includes(current.status)){$('eta').textContent=duration(etaBase);e.textContent=l.textContent='';return}const run=current.status===6?0:(Date.now()-etaAt)/1000,rem=countdown(etaBase-run);$('eta').textContent=rem;e.textContent=`${duration(elapsedBase+run)} elapsed`;l.textContent=`${rem} left`}
async function get(url){const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw Error(await r.text());return r.json()}
async function update(){try{const s=await get('/api/status');current=s;etaBase=s.remaining;etaAt=Date.now();elapsedBase=s.elapsed||0;$('conn-text').textContent='Online';$('printer-title').textContent=s.model;$('connection').className='conn ok';$('job').textContent=s.file||'No active print';$('state').textContent=s.state;$('layers').textContent=s.total?`${s.current} / ${s.total}`:'-';$('temp').textContent=`${s.uv_temp.toFixed(1)} °C`;$('error').textContent=s.error||'Ready';$('error').className='value '+(s.error?'bad':'good');const pb=$('preview-box'),pi=$('preview-img');if(/^[0-9a-f-]{36}$/.test(s.task_id||'')){const src=`/api/preview/${s.task_id}`;if(pi.dataset.src!==src){pi.dataset.src=src;pi.src=src;pb.hidden=false}}else{pb.hidden=true;pi.dataset.src=''}const active=ACTIVE.includes(s.status),p=Math.max(0,Math.min(100,s.progress)),ring=$('progress-ring');ring.style.setProperty('--progress',p);ring.setAttribute('aria-valuenow',p.toFixed(1));ring.classList.toggle('printing',active);ring.classList.toggle('exposing',s.status===3);$('percent').innerHTML=`${p.toFixed(1)}<span class="pct">%</span>`;document.title=active&&s.total?`${p.toFixed(0)}% · ${s.model}`:s.model;if(previousProgress!==null&&p!==previousProgress&&s.status!==3){ring.classList.remove('pulse');void ring.offsetWidth;ring.classList.add('pulse')}previousProgress=p;tick();buttons()}catch{$('conn-text').textContent='Printer unavailable';$('connection').className='conn bad'}}
function buttons(){const active=ACTIVE.includes(current.status);$('pause').disabled=!active||current.status===6;$('resume').disabled=current.status!==6;$('stop').disabled=!active;$('start').disabled=active||!selectedFile}
function renderModels(files){const grid=$('model-grid');grid.replaceChildren();for(const f of files){const card=document.createElement('button');card.className='model-card';const preview=f.preview?Object.assign(document.createElement('img'),{src:f.preview,alt:`Preview of ${f.name}`}):Object.assign(document.createElement('div'),{className:'preview-empty',textContent:'No preview'});const name=Object.assign(document.createElement('span'),{className:'model-name',textContent:f.name});card.append(preview,name);card.onclick=()=>{selectedFile=f.path;$('selected-model').textContent=f.name;$('model-dialog').close();buttons()};grid.append(card)}if(!files.length)grid.textContent='No local models'}
function renderSorted(){$('sort-files').textContent='Date '+(sortDesc?'↓':'↑');renderModels([...modelFiles].sort((a,b)=>sortDesc?(b.printed||0)-(a.printed||0):(a.printed||0)-(b.printed||0)))}
function applyGrid(){$('model-grid').classList.toggle('single',singleCol);$('grid-cols').textContent=singleCol?'▤':'▦'}
async function loadControls(){try{const [files,h]=await Promise.all([get('/api/files'),get('/api/history')]);modelFiles=files;renderSorted();$('history-jobs').textContent=h.length;$('history-completed').textContent=h.filter(x=>x.result==='Completed').length;$('history-time').textContent=duration(h.reduce((n,x)=>n+x.duration,0));$('history-layers').textContent=h.reduce((n,x)=>n+x.printed_layers,0).toLocaleString();$('history').innerHTML=h.map(x=>`<tr><td>${esc(x.file)}</td><td><span class="badge ${RESULT_BADGE[x.result]||''}">${esc(x.result)}</span></td><td>${x.layers}</td><td>${duration(x.duration)}</td><td>${esc(x.started)}</td></tr>`).join('')||'<tr><td colspan="5">No history</td></tr>';buttons()}catch(e){$('action-result').textContent='Unable to load printer storage'}}
function esc(s){const d=document.createElement('div');d.textContent=String(s);return d.innerHTML}
async function control(action,file=''){if(!confirm(action==='stop'?'STOP the printer? The print cannot be resumed.':`${action.toUpperCase()} the printer?`))return;$('action-result').textContent='Sending...';try{const r=await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json','X-Mars-Control':'1'},body:JSON.stringify({action,file})});const body=await r.json();if(!r.ok)throw Error(body.error);$('action-result').textContent=body.message;await update()}catch(e){$('action-result').textContent='Failed: '+e.message}}
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('.panel').forEach(x=>x.hidden=x.id!==b.dataset.tab);if(b.dataset.tab==='controls')loadControls()});
$('pause').onclick=()=>control('pause');$('resume').onclick=()=>control('resume');$('stop').onclick=()=>control('stop');$('start').onclick=()=>control('start',selectedFile);$('browse-models').onclick=()=>$('model-dialog').showModal();$('close-models').onclick=()=>$('model-dialog').close();
$('sort-files').onclick=()=>{sortDesc=!sortDesc;localStorage.mars5sort=sortDesc?'1':'0';renderSorted()};$('grid-cols').onclick=()=>{singleCol=!singleCol;localStorage.mars5cols=singleCol?'1':'0';applyGrid()};applyGrid();
$('camera').onclick=()=>$('camera').requestFullscreen&&$('camera').requestFullscreen();$('preview-img').onerror=()=>{$('preview-box').hidden=true};
if(ALERT_URL){$('alerts-section').hidden=false;$('alert-topic').textContent=ALERT_URL.split('/').filter(Boolean).pop();$('alert-link').href=ALERT_URL}
if(location.hash==='#controls')document.querySelector('[data-tab="controls"]').click();
update();setInterval(update,3000);setInterval(tick,1000);setInterval(()=>{const i=new Image();i.onload=()=>{$('camera').src=i.src};i.src='/camera.jpg?t='+Date.now()},5000)
</script></body></html>'''

HTML = HTML.replace("__ALERT_URL__", json.dumps(ALERT_URL))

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
    previews, printed = {}, {}
    for detail in details:
        name, task_id = PurePosixPath(detail.get("TaskName") or "").name, detail.get("TaskId")
        if not name:
            continue
        printed[name] = max(printed.get(name, 0), int(detail.get("BeginTime") or 0))
        if detail.get("Thumbnail") and re.fullmatch(r"[0-9a-f-]{36}", task_id or ""):
            previews.setdefault(name, f"/api/preview/{task_id}")
    local = normalize_files(payload)
    for item in local:
        item["preview"] = previews.get(item["name"])
        item["printed"] = printed.get(item["name"], 0)  # ponytail: printer exposes no file dates; last-printed time from history is the only date there is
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


def enable_webcam():
    try:
        asyncio.run(connected_command(386, {"Enable": 1}))
    except Exception:
        pass  # camera() reports if the stream still is not up


def start_camera():
    global _camera_process
    with _camera_lock:
        if _camera_process and _camera_process.poll() is None:
            return
        enable_webcam()  # printers drop the RTSP stream on reboot; re-enable before each reader spawn
        # ponytail: one shared reader; add a supervisor only if this portal becomes a service.
        _camera_process = subprocess.Popen(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-timeout", "15000000", "-rtsp_transport", "udp", "-i", f"rtsp://{HOST}:554/video", "-vf", "fps=1/5", "-q:v", "3", "-update", "1", "-atomic_writing", "1", "-y", str(CAMERA_FILE)],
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


async def alert_poll():
    previous = sdcp.load_state()
    try:
        ws, frame = await sdcp.connect(HOST)
        async with ws:
            current = sdcp.snapshot(frame)
        message = sdcp.notification(previous, current)
        sdcp.save_state(current)
        return message
    except Exception as exc:
        sdcp.save_state(dict(previous or {}, online=False, updated=int(time.time())))
        if not previous or previous.get("online", True):
            return f"🚨 {printer_name()} is offline — {type(exc).__name__}"
        return ""


def send_alert(message):
    with urlopen(Request(ALERT_URL, data=message.encode(), headers={"Title": "Printer alert"}), timeout=10) as response:
        response.read()


def alert_loop():
    while True:
        try:
            message = asyncio.run(alert_poll())
            if message:
                send_alert(message)
        except Exception:
            pass  # ponytail: a dropped alert beats a dead thread; the next poll retries.
        time.sleep(60)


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
        if ALERT_URL:
            threading.Thread(target=alert_loop, daemon=True).start()
        print(f"Mars portal: http://0.0.0.0:{PORT}")
        ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
