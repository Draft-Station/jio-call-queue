# JioFiber Call Queue

A browser page that turns an Excel/CSV contact list into a one-at-a-time call queue and places
each call **from this Windows PC over the JioFiber landline** — no phone, no SIM, no click-to-call
service.

The queue itself is a single HTML file. Because a web page cannot place a call or see when one
ends, a small localhost bridge plus [JFC-RusTone](https://github.com/JFC-Group/JFC-RusTone) (an
open-source SIP softphone that registers this PC on your JioFiberVoice line) provide the dialling
and the call-end signal.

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

## Files

| File | What it is |
|---|---|
| `jio-call-queue.html` | The whole app: import, mapping, queue, live call bar, remark dialog, export, settings, help. No build step, no dependencies to install (SheetJS comes from a CDN). |
| `jio-call-bridge.py` | Localhost HTTP bridge. Dials numbers, remembers the live call, receives RusTone hook events. Standard library only. |
| `start-bridge.bat` | Double-click launcher for the bridge. Keep its window open while dialling. |
| `call_dialer.html` | Older Phone Link based dialer, kept for reference. Not part of this flow. |

## Requirements

- Windows 10/11, Python 3, and a JioFiber connection with the **landline / JioFiberVoice** service
  active.
- [JFC-RusTone](https://github.com/JFC-Group/JFC-RusTone/releases) (`rustone_1.0.0_x64-setup.exe`,
  per-user install, unsigned → *More info → Run anyway*).
- Chrome or Edge. Open the page from Explorer, **not** an embedded preview pane — those often give
  the page a fresh storage area on every reload.

## One-time setup

1. **Install RusTone** and open it.
2. **Connect the line:** Settings → Accounts → *Connect JioFiber/AirFiber* → pick the line →
   register (permanent = OTP to the mobile on the account). Wait for status **Registered**.
3. **Dialling prefix = `+91`** (Settings → Accounts). Jio's IMS only routes E.164, so a bare
   10-digit number dies instantly (`conn in 0ms` in the log). The prefix is what makes a plain
   `9876543210` from the sheet become `+919876543210`.
4. **Start the bridge:** double-click `start-bridge.bat`, leave the window open.
5. **Open `jio-call-queue.html`**, Settings → *Call through the local bridge* → **Test** should say
   `connected · dialer: …`.
6. **Call-end detection:** add the hooks in the next section to RusTone's settings, restart RusTone.

### RusTone hooks

RusTone's real settings file (it rewrites `settings.toml` on exit, so close the app before editing):

```
%APPDATA%\itsyourap\RusTone\config\settings.toml
```

Add or edit the `[hooks]` block:

```toml
[hooks]
call_end  = 'curl "http://127.0.0.1:8765/event?e=end&n={number}&d={duration}"'
call_busy = 'curl "http://127.0.0.1:8765/event?e=busy&n={number}"'
```

`{number}`, `{duration}` (seconds) and `{time}` are filled by RusTone; the command is a plain
command line, `curl` is present on Windows 10+. With these hooks the page closes the call itself,
writes the real talk time, opens the remark box and dials the next contact — you never press "End
call" in the page.

## Daily use

1. Double-click `start-bridge.bat`. Run RusTone (it can sit in the tray).
2. Open `jio-call-queue.html` → drop the `.xlsx`/`.csv` → check the detected **phone** and **name**
   columns → **Load contacts**.
3. Pick the starting serial (Start at Sr) and the order (ascending / descending).
4. **Call.** When the callee hangs up, the remark box opens on its own with the real duration.
   Fill a disposition chip and a remark, then:
   - **Save & call next** — logs it and auto-dials the next contact after the delay.
   - **Save & stop here** — logs it and stops (resume later with Start at Sr).
   - **Skip** — marks it skipped, nothing else.
   - **Retry later (try 2)** — marks this attempt skipped and appends a copy at the end of the
     queue. The copy shows as `1·2` (Sr 1, try 2) and is called after the rest.
5. **Export results** writes the sheet back with Status / Try / Disposition / Talk time / Remark /
   Called at appended.

Progress lives in `localStorage` under `jioCallQueue.v1`; use the same browser and the same file
location to keep it.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| Dialer protocol / URL | `tel:` | Fallback used only when the bridge is off/unreachable. `{n}` is the number position. |
| Remove +91 before dialling | on | `+919876543210` → `9876543210`; RusTone adds the prefix back. |
| Add a leading 0 | off | For dialling through a PBX. |
| Copy the number to clipboard | on | Handy when a call has to be placed manually. |
| Call through the local bridge | on | Direct process launch + call-end detection. |
| Bridge URL | `http://127.0.0.1:8765` | Where the bridge listens. |
| Auto-advance | on | Dial the next contact automatically after a remark. |
| Countdown before next call | 3 s | Cancellable from the bar. |

## Bridge API

`GET /health` → `{"ok":true,"dialer":"...","port":8765}`

`GET /state` → `{"seq":7,"active":true,"number":"9876543210","event":"dial","duration":0,"started":…}`

`POST /call?n=9876543210` → launches the dialer template, marks the call active.

`GET /event?e=end|busy|declined|start&n=<number>&d=<seconds>` → what the RusTone hooks call.
`seq` increases on every change; the page uses it to tell new events from ones it already handled.

Run with options:

```
python jio-call-bridge.py --port 8765 --dial "\"C:\Users\me\AppData\Local\RusTone\rustone.exe\" {n}"
```

`--dial` defaults to the RusTone install of the current user, then `tel:{n}`.

## How the page avoids double calls

- Nothing dials while the call bar already shows a live call, or while the remark box is open.
- Opening the remark box cancels any pending auto-advance countdown; the countdown also re-checks
  before it fires.
- A call-end event must match the number currently being dialled (compared by suffix, so `+91`
  prefixes don't matter). A late hook from a call the page already moved past is ignored.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Call dies instantly, log shows `conn in 0ms` | No country code reaching Jio. Set the account's **Dialing prefix** to `+91`. |
| "Call" opens Phone Link instead of RusTone | A packaged app owns `tel:`. Turn the bridge on (it launches `rustone.exe` directly), or remove the `UserChoiceLatest` key under `HKCU\…\UrlAssociations\tel` and pick RusTone once in *Default apps*. |
| Remark box never opens by itself | Hooks are in the wrong file. They belong in `%APPDATA%\itsyourap\RusTone\config\settings.toml` (not the parent folder), and RusTone must be restarted after editing. |
| `Bridge not running — using the tel: link` | `start-bridge.bat` is closed or the port changed. Start it, then **Test** in Settings. |
| Bridge reports `not running` on port 8765 | Another instance still holds the port; close old console windows. |
| Registration fails (`407`, wrong password) | Line not provisioned for third-party SIP, or the OTP/permanent credentials were rejected — a Jio-side issue. |
| Progress disappeared after a reload | The page was opened in a preview pane with per-session storage. Use a normal browser tab. |

## Privacy

Contact data never leaves the PC: the page is a local file, the bridge binds to `127.0.0.1`, and
the only network traffic is the SIP/RTP to Jio's IMS for the call itself. Keep sheets with personal
data out of version control.
