# JioFiber Call Queue

**Turn an Excel/CSV contact list into a one-at-a-time call queue and place the calls from your
Windows PC over your JioFiber landline.** No SIM, no mobile phone, no click-to-call subscription,
no server. The queue is a single HTML file; a tiny localhost bridge and the open-source
[RusTone](https://github.com/JFC-Group/JFC-RusTone) SIP client make the actual call.

![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6?style=flat-square)
![Python](https://img.shields.io/badge/python-3.x-3776AB?style=flat-square)
![Dependencies](https://img.shields.io/badge/dependencies-none-success?style=flat-square)
![Build](https://img.shields.io/badge/build-none%20needed-informational?style=flat-square)
![Calls](https://img.shields.io/badge/calls-JioFiber%20landline-0a0f1c?style=flat-square)

![Call queue with a contact list loaded](docs/screenshot.jpg)

## Why this exists

Jio ships **JioJoin for Android and iOS only** — there is no JioJoin for Windows. If you have a
JioFiber landline (JioFiberVoice) and a list of people to call, you normally have two bad options:
dial every number by hand, or use a paid cloud call-centre. This project does neither:

- your landline, your PC, your data — the call audio never touches a third party;
- the queue is a local HTML file, so there is nothing to install or host;
- a remark is captured for every call, and the sheet is exported with status, talk time and notes.

## Features

| | |
|---|---|
| **Excel / CSV import** | `.xlsx`, `.xls`, `.csv`, any delimiter, BOM and CRLF tolerant. Phone and name columns are auto-detected from the header. |
| **Queue control** | Start at any serial number, ascending or descending, jump anywhere, one call at a time. |
| **Real call-end detection** | RusTone hooks tell the bridge when the call ended, so the remark box opens by itself with the real talk time. |
| **Remarks & dispositions** | 8 disposition chips, free-text remark, quick phrases. |
| **Auto-advance** | After a remark the next contact dials itself after a cancellable countdown. |
| **Retry later** | Queue a copy of a contact at the end of the list, marked `1·2` (Sr 1, try 2). |
| **Export** | Writes Status, Try, Disposition, Talk time, Remark and Called-at back to CSV. |
| **Nothing phantom-dials** | Refuses to dial while a call is live or the remark box is open; stale call-end events from a previous call are ignored by number match. |

## Requirements

- Windows 10 or 11, [Python 3](https://www.python.org/downloads/), Chrome or Edge.
- A JioFiber connection with the **landline / JioFiberVoice** service active, and this PC on that
  router's network (Wi-Fi or LAN).
- [RusTone](https://github.com/JFC-Group/JFC-RusTone/releases) — installed by the setup script below.

## Quick start

```powershell
# 1. get the project
git clone https://github.com/Draft-Station/jio-call-queue.git
cd jio-call-queue

# 2. install RusTone (hash-verified), add the hooks, set the +91 prefix
powershell -ExecutionPolicy Bypass -File .\install-rustone.ps1

# 3. start the bridge (leave the window open)
.\start-bridge.bat

# 4. open the page
start jio-call-queue.html
```

Then, once: open RusTone → **Settings → Accounts → Connect JioFiber/AirFiber** → register the line
(permanent = OTP to the mobile on the account). Wait for **Registered**. Re-run
`install-rustone.ps1 -SkipInstall` if the app created a fresh settings file afterwards.

Finally, in the page: **Settings → Call through the local bridge → Test** must say
`connected · dialer: …`.

> **Dialing prefix `+91` is mandatory.** Jio's IMS only routes E.164 numbers, so a bare 10-digit
> number is dropped the instant it is dialled (`conn in 0ms` in RusTone's log). The setup script
> sets the account's *Dialing prefix* to `+91`; that is what turns `9876543210` from your sheet
> into `+919876543210`.

### Manual setup (if you skip the script)

1. Download `rustone_<version>_x64-setup.exe` from the
   [releases page](https://github.com/JFC-Group/JFC-RusTone/releases) and run it (per-user; it is
   unsigned, so *More info → Run anyway*).
2. Register the line: RusTone → Settings → Accounts → *Connect JioFiber/AirFiber*.
3. Set **Dialing prefix** to `+91` in the same screen.
4. Close RusTone, then add the hooks to `%APPDATA%\itsyourap\RusTone\config\settings.toml` and
   reopen it:

```toml
[hooks]
call_end  = 'curl "http://127.0.0.1:8765/event?e=end&n={number}&d={duration}"'
call_busy = 'curl "http://127.0.0.1:8765/event?e=busy&n={number}"'
```

`{number}`, `{duration}` (seconds) and `{time}` are filled in by RusTone. `curl` ships with
Windows 10+.

## How it works

```
┌────────────────────────┐   POST /call?n=9876543210   ┌──────────────────────┐
│ jio-call-queue.html    │ ──────────────────────────► │ jio-call-bridge.py   │
│  Excel → queue → calls │ ◄────────────────────────── │ 127.0.0.1:8765       │
└────────────────────────┘   GET /state (ended, secs)  └──────────┬───────────┘
                                                               spawn │ rustone.exe 9876543210
                                                                    ▼
                                                         ┌──────────────────────┐
                                                         │ RusTone (SIP phone)  │
                                                         │ registered on the    │
                                                         │ JioFiberVoice line   │
                                                         └──────────┬───────────┘
                                                                    │ [hooks] call_end
                                                                    ▼
                                                 curl http://127.0.0.1:8765/event?e=end…
```

A web page cannot place a call or observe when one ends. So the page hands the number to a
localhost HTTP server, which launches RusTone directly (`rustone.exe <number>`), and RusTone's
`[hooks]` report the end of the call back to that server, which the page polls once a second.

## Daily use

1. Double-click `start-bridge.bat`; run RusTone (it can sit in the tray).
2. Open `jio-call-queue.html`, drop the sheet, check the detected columns, **Load contacts**.
3. Set **Start at Sr** and the order (ascending / descending).
4. Press **Call**. When the callee hangs up the remark box opens on its own:
   - **Save & call next** — log it and auto-dial the next contact after the countdown;
   - **Save & stop here** — log it and stop (resume later with *Start at Sr*);
   - **Skip** — mark it skipped, nothing else;
   - **Retry later (try 2)** — mark this attempt skipped and append a copy at the end of the queue.
5. **Export results** writes the sheet back with your columns plus Status / Try / Disposition /
   Talk time / Remark / Called at.

Progress lives in the browser's `localStorage` (`jioCallQueue.v1`). Keep the file in one place and
use the same browser.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| Dialer protocol / URL | `tel:` | Fallback used only when the bridge is off or unreachable. `{n}` is the number position. |
| Remove +91 before dialling | on | `+919876543210` → `9876543210`; RusTone adds the prefix back. |
| Add a leading 0 | off | For dialling through a PBX. |
| Copy the number to clipboard | on | Handy when a call has to be placed by hand. |
| Call through the local bridge | on | Direct process launch + call-end detection. |
| Bridge URL | `http://127.0.0.1:8765` | Where the bridge listens. |
| Auto-advance | on | Dial the next contact automatically after a remark. |
| Countdown before next call | 3 s | Cancellable from the call bar. |

## Bridge API

| Endpoint | Purpose |
|---|---|
| `GET /health` | `{"ok":true,"dialer":"…","port":8765}` — used by the Settings *Test* button. |
| `GET /state` | `{"seq":7,"active":true,"number":"9876543210","event":"dial","duration":0,"started":…}` |
| `POST /call?n=9876543210` | Launch the dialer template and mark the call active. |
| `GET /event?e=end\|busy\|declined\|start&n=<number>&d=<seconds>` | What the RusTone hooks call. |

`seq` increases on every change, so the page can tell a new event from one it already handled.

```powershell
python jio-call-bridge.py --port 8765 --dial '"C:\Users\me\AppData\Local\RusTone\rustone.exe" {n}'
```

`--dial` defaults to the RusTone install of the current user, then `tel:{n}`.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Call dies instantly, log says `conn in 0ms` | No country code reaching Jio. Set the account's **Dialing prefix** to `+91`. |
| Registration fails with `gethostbyname` / `PJ_ERESOLVE` | The PC is not on the JioFiber router's network, so `jiofiber.local.html` cannot resolve. Reconnect to that Wi-Fi/LAN. |
| Registration fails with `407` / wrong password | Line not provisioned for third-party SIP, or the OTP/permanent credentials were rejected — a Jio-side issue. |
| "Call" opens Phone Link instead of RusTone | A packaged app owns `tel:`. Keep the bridge on (it launches `rustone.exe` directly), or remove `UserChoiceLatest` under `HKCU\…\UrlAssociations\tel` and pick RusTone once in *Default apps*. |
| Remark box never opens by itself | Hooks are in the wrong file. They belong in `%APPDATA%\itsyourap\RusTone\config\settings.toml` (not the parent folder), and RusTone must be restarted after editing. |
| `Bridge not running — using the tel: link` | `start-bridge.bat` is closed or the port changed. Start it, then **Test** in Settings. |
| Progress vanished after a reload | The page was opened in a preview pane with per-session storage. Use a normal browser tab. |

## FAQ

**Is this JioJoin for Windows?**
No. Jio does not ship a Windows client. RusTone is an independent, open-source SIP phone that
registers this PC on your own JioFiberVoice line; the queue drives it.

**Can it call a mobile SIM instead of the landline?**
No. Calls go out over the landline line that RusTone registers. For a SIM, use Phone Link instead
(the older `call_dialer.html` in this repo is that approach).

**Does it need a server or an internet service?**
No. The page is a local file, the bridge binds to `127.0.0.1`, and the only traffic is SIP/RTP to
Jio for the call itself.

**Can I run it on a laptop and take it elsewhere?**
Only on the JioFiber router's network — the SIP credentials are provisioned from that router.

## Privacy

Contact data never leaves the PC. Sheets are read in the browser, remarks are stored in the
browser's `localStorage`, and the bridge only listens on loopback. Keep files with personal data
out of version control — the included `.gitignore` already whitelists only the app files.

## Repository layout

```
jio-call-queue.html    the whole app (UI, import, queue, dialling, export)
jio-call-bridge.py     localhost bridge: dial + call-end events
start-bridge.bat       double-click launcher for the bridge
install-rustone.ps1    hash-verified RusTone install + hooks + +91 prefix
call_dialer.html       older Phone Link based dialer, kept for reference
docs/screenshot.jpg    screenshot used above
```

## Credits

- [JFC-RusTone](https://github.com/JFC-Group/JFC-RusTone) — GPL-3.0 SIP client for JioFiber, the
  piece that actually speaks to the line.
- [SheetJS](https://sheetjs.com/) — spreadsheet parsing in the browser.
