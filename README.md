# Mars 5 Monitor

A small LAN dashboard for monitoring and controlling an Elegoo Mars 5 Ultra over SDCP v3.

## Features

- Live print progress, layer count, ETA, UV LED temperature, and printer state
- Shared RTSP camera reader that supports multiple dashboard viewers
- Pause, resume, and stop controls with confirmation
- Browse and start models stored on the printer
- Print history, totals, and available model previews

## Requirements

- Python 3.11+
- FFmpeg
- Printer and dashboard host on the same LAN

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://<dashboard-host>:8098`.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `MARS5_HOST` | `10.0.0.245` | Printer IP address |
| `MARS5_PORTAL_PORT` | `8098` | Dashboard port |
| `MARS5_TIMEZONE` | `America/Chicago` | History timestamp timezone |
| `MARS5_HELPER` | `mars5_sdcp.py` beside `app.py` | SDCP helper path |

## Safety

The portal has no authentication and includes printer controls. Run it only on a trusted LAN and do not expose port 8098 to the internet.

Start, pause, resume, and stop always require an explicit browser confirmation. Starting also validates the selected path against the printer's current local file list.

## Check

```bash
python mars5_sdcp.py --self-test
python test_camera_process.py
python -m py_compile app.py mars5_sdcp.py
```
