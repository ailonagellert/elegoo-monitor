# Elegoo Monitor

A lightweight LAN dashboard for Elegoo resin printers speaking SDCP v3 — one Python file, one dependency, no frontend build. The UI is styled after the printer's own touchscreen: animated progress dial, live camera, ticking ETA.

![Overview](docs/overview.png)

## Features

- Progress dial with layer count, state, and a UV pulse while exposing
- Ticking time-remaining countdown plus elapsed / remaining at a glance
- Live RTSP camera view — one shared ffmpeg reader serves every viewer, webcam stream auto-enabled after printer reboots, click for fullscreen
- Printer model auto-detected for the title (Mars, Saturn — any SDCP v3 Elegoo)
- Pause / resume / stop, always behind a confirmation
- Browse on-printer models with slicer thumbnails, sorted by last printed, and start prints (validated against the printer's file list)
- Expandable preview of the model currently printing
- Print history with totals and per-job results
- Phone-friendly: responsive layout, thumb-sized controls, progress in the tab title

| Controls | Mobile |
| --- | --- |
| ![Controls](docs/controls.png) | ![Mobile](docs/mobile.png) |

## Quick start

Prebuilt image (amd64 / arm64):

```bash
docker run -d --name elegoo-monitor --restart unless-stopped \
  -p 8098:8098 -e MARS5_HOST=<printer-ip> \
  ghcr.io/ailonagellert/elegoo-monitor:latest
```

Or build from source:

```bash
git clone https://github.com/ailonagellert/elegoo-monitor.git
cd elegoo-monitor
MARS5_HOST=<printer-ip> docker compose up -d --build
```

Or run bare (Python 3.11+ and FFmpeg on PATH):

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
MARS5_HOST=<printer-ip> python app.py
```

Open `http://<dashboard-host>:8098`.

### Synology DSM

Use Container Manager's Compose UI, or the full Docker path if `docker` is not in the SSH shell's `PATH`:

```bash
/var/packages/ContainerManager/target/usr/bin/docker compose up -d --build
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `MARS5_HOST` | `192.168.1.100` | Printer IP address |
| `MARS5_PORTAL_PORT` | `8098` | Dashboard port |
| `MARS5_TIMEZONE` | `America/Chicago` | History timestamp timezone |
| `MARS5_HELPER` | `mars5_sdcp.py` beside `app.py` | SDCP helper path |
| `ALERT_URL` | unset | Push alerts to this URL (e.g. an [ntfy](https://ntfy.sh) topic) |

The `MARS5_` prefix is historical — the variables apply to any supported printer.

## Phone alerts

Set `ALERT_URL` to an ntfy topic (pick an unguessable name — ntfy.sh topics are open to anyone who knows them):

```bash
ALERT_URL=https://ntfy.sh/my-printer-x7q2v docker compose up -d --build
```

The portal then polls the printer once a minute and pushes print started / paused / stopped / complete, 25/50/75% milestones, printer errors, and offline/back-online transitions. Anyone in the household installs the ntfy app, subscribes to the topic, and mutes or unsubscribes whenever they like — no accounts. Any service that accepts a plain HTTP POST body (Gotify, Slack/Discord-compatible relays) works the same way.

## Compatibility

Tested against an Elegoo Mars 5 Ultra. The dashboard speaks SDCP v3 over the printer's LAN websocket (port 3030) and RTSP camera (port 554), and reads the printer's model name at startup — other SDCP v3 Elegoo printers (e.g. Saturn 4 Ultra) are expected to work. The printer caps concurrent RTSP sessions and only reclaims leaked ones on reboot; the dashboard uses a single shared reader to stay well under the cap.

## Safety

The portal has no authentication and includes printer controls. Run it only on a trusted LAN and do not expose the port to the internet.

Start, pause, resume, and stop always require an explicit browser confirmation. Starting also validates the selected path against the printer's current local file list.

## Check

```bash
python mars5_sdcp.py --self-test
python test_camera_process.py
python test_sdcp_reconnect.py
python test_alerts.py
python -m py_compile app.py mars5_sdcp.py
```

## License

[MIT](LICENSE)
