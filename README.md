# Ultron

Control a Windows laptop from Safari on an iPhone. View the primary display, use your phone as a touchpad and keyboard, move files, and run named routines. Ultron runs on the laptop and serves a mobile web interface over [Tailscale Serve](https://tailscale.com/kb/1242/tailscale-serve).

<img src="docs/remote.png" width="300" alt="Ultron remote with sample system readings, live screen, touchpad, media and application controls">

## Install on Windows

Use Windows x64 with [Python 3.13](https://www.python.org/downloads/windows/) and [Git](https://git-scm.com/downloads/win). Run these commands in PowerShell as your normal Windows user.

```powershell
git clone https://github.com/himangs02/ultron.git
cd ultron
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
& ".\Start Ultron.cmd"
```

To launch from File Explorer, double-click **Start Ultron.cmd**. For a first test, type **LOCAL** and press Enter. Enter the eight digits from the terminal in the browser that opens. Tap **Notepad** and check that Windows opens it. Stop the test with **Ctrl+C** before connecting your phone.

## Pair an iPhone

1. Install [Tailscale](https://tailscale.com/download) on Windows and iPhone. Connect both to the same private tailnet. On iPhone, allow the VPN configuration when prompted.
2. Double-click **Start Ultron.cmd** on the laptop. Choose a mode below and press Enter. The launcher starts a foreground Serve process for phone modes. If Tailscale requests authorization, follow its setup link.
3. On your iPhone, open **Safari** and enter the private `https://…ts.net` address printed by Ultron. Keep the Windows launcher open.
4. Enter the eight-digit code within five minutes and tap **Connect**. Pair on the phone first. Keep the code private.
5. In **LIVE** mode, tap **View**, then **Expand**. Rotate the phone for more space. Enable **Tap screen to click** when you want touches to send left clicks.

| Mode | Access |
| --- | --- |
| `LOCAL` | Basic dashboard in a browser on this laptop. No Tailscale required. |
| `PHONE` | Private dashboard, named apps, web searches, media, files, chat, routines and stats. |
| `INPUT` | PHONE controls plus pointer and keyboard input in the active Windows app. |
| `LIVE` | INPUT controls plus the entire primary screen, including visible notifications. |

All modes include the basic controls and access to the transfer folders. Only pair trusted browsers. Restrict your tailnet to devices you trust. Keep Ultron on loopback and use Serve privately. Avoid public tunnels, Funnel and router port forwarding.

**Additional devices** — Press **P** in the running Windows launcher for a new two-minute code. Up to four browser sessions share the same laptop permissions. Closing a tab does not release its slot.

**Stop access** — Press **Ctrl+C** in the launcher or tap **Stop Ultron on laptop**. This ends all paired sessions. They expire after eight hours from the first pairing. Restart and pair again to change modes. The optional Chrome Remote Desktop link opens a separate service with its own access settings.

## Use the dashboard

- **Remote** shows CPU, memory, battery and free space. Slide one finger to move the pointer, tap to click and slide two fingers to scroll. Click a text field on Windows before sending a line of text. Enter and Backspace act on the foreground app.
- **Assistant** accepts typed requests. Tap **Listen** and say “Ultron, open Chrome” for one spoken request. Enable **Speak replies** for audio. Browser speech recognition may use an online service. Try keyboard dictation if the microphone is unavailable.
- **Files** sends a file to the laptop’s `From phone` folder. To download, put a file in `To phone` beside the launcher and tap **Refresh files**. Use unique filenames beginning with a letter or digit. Limits are 12 MiB per file, 256 MiB in the inbox and 100 listed downloads. Supported types include JPG, JPEG, PNG, HEIC, WebP, TXT, PDF, MP3, MP4, MOV, DOCX, XLSX and PPTX.
- **Routines** combines up to six named app and media actions. Save a name such as **Focus** and optionally choose a daily time using the Windows clock. Schedules run only while the paired host is awake. Re-enable schedules after restarting. Missed runs are skipped.
- **Activity** displays pairing, transfers, routine results and resource alerts while connected. Background push notifications are unavailable.

### Commands to try

| Request | What happens |
| --- | --- |
| “Open Chrome and Spotify” | Previews both app launches for confirmation. |
| “Open YouTube and search for piano lessons” | Opens YouTube results in the default browser. |
| “Open Bluetooth settings” | Opens the Windows Bluetooth page. |
| “How much RAM is in use?” | Reads system metrics. |
| “New tab”, “Copy” or “Paste” | Sends a keyboard shortcut in INPUT or LIVE mode. |
| “Run Focus” | Runs your saved Focus routine. |

Expand **Commands & shortcuts** in Assistant to browse available actions. Check the preview before confirming. Send typing and clicks separately so you can verify focus. App availability depends on your Windows installation. Media controls are toggles and playback depends on the active player.

To add an app or folder, create a trusted Windows shortcut (`.lnk`) in **My shortcuts** beside the launcher. Give it a distinct name such as **Study Desk**, restart Ultron and say “Open Study Desk”. Every paired browser can launch these shortcuts and schedule them. Only add shortcuts you intend to share.

## Optional local AI chat

Commands and system readings work without a language model. For conversational replies, stop Ultron and run the following from the project folder.

```powershell
.\.venv\Scripts\python.exe setup_ai.py
```

The script downloads the [Qwen2.5 0.5B Instruct Q4_K_M model](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) (about 491 MB), verifies its SHA-256 digest, installs the CPU runtime in `engine` and runs a short chat check. Restart Ultron. Chat runs locally and can make mistakes. Model replies do not execute commands or read the screen. Web searches send queries to the selected provider.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Blank page or 502 | Keep the laptop awake, verify Tailscale on both devices and check the launcher for an error. Use the printed HTTPS address on the phone. |
| “Unavailable” at 127.0.0.1 | Phone modes require the private Tailscale hostname. Use LOCAL for loopback testing. |
| Serve already configured | Stop an old Ultron Serve terminal with Ctrl+C. Inspect `tailscale serve status` before changing other services. |
| Pairing expired | Restart for a new first code, or press P if another browser is already paired. |
| Missing screen or keyboard | Restart in LIVE mode and refresh Safari. Elevated Windows apps may reject input. |
| Slow screen updates | Live view sends JPEG frames without audio. Latency and bandwidth affect refresh speed. Pause when finished. |

## Development

```powershell
.\.venv\Scripts\python.exe -B test_host.py
```

Tests use a temporary loopback port, synthetic screen frames and simulated desktop actions. The host loads `remote.html` at startup, so restart after UI edits. Personal transfers, saved routines, local shortcuts, virtual environments and model files are excluded from Git. The older `Ultron.html` is a separate Chrome Remote Desktop guide.
