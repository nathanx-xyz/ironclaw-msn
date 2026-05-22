# 🤖 MSNIronClaw

> A retro **MSN Messenger-style** chat interface for [IronClaw by NEAR AI](https://ironclaw.com) - run it locally, talk to your AI agent like it's 2003.

## ⚡ Quick Start (Windows)

1. **Install [IronClaw](https://github.com/nearai/ironclaw/releases/latest)** if you haven't already
2. **Download `MSNIronClaw.exe`** from the [Releases](../../releases/latest) page
3. **Run `MSNIronClaw.exe`**

That's it. The launcher will:
- Start IronClaw automatically
- Capture the auth token from its console output
- Save it to `C:\Users\YourName\.MSNIronClaw\config.json`
- Open your browser to the MSN-style chat UI

---

## ⚠️ First Launch Behaviour (read this so you're not surprised)

### Console window flashes
You will see a console window open and close **2-3 times** before things settle. This is **completely normal** - it is PyInstaller extracting the app to a temporary folder before running it:

```
C:\Users\YourName\AppData\Local\Temp\_MEIxxxxxx\
```

This folder is created fresh each run and automatically deleted when you close the app. You never need to touch it.

### Antivirus / Windows Defender warning
Because `MSNIronClaw.exe` is an unsigned executable that extracts files to a temp folder at runtime, Windows Defender or other antivirus software may flag it. The full source code is in this repo for you to inspect and build yourself.

If you get a warning:
- Click **"More info"** → **"Run anyway"** on the Windows SmartScreen popup
- Or add `MSNIronClaw.exe` to your antivirus whitelist/exclusions

### One IronClaw console stays open
After launch you will have one IronClaw console window remaining open in the background. This is the IronClaw server running - **don't close it** or the chat will stop working. You can minimise it.

---

## 📁 Repo Structure

```
MSNIronClaw/
├── launcher.py          ← Everything: starts IronClaw, captures token, serves the UI
├── MSNIronClaw.ico      ← App icon
├── requirements.txt     ← Python dependencies
├── README.md
└── templates/
    └── index.html       ← MSN Messenger UI
```

---

## 🛠️ Run from Source

**Requirements:** Python 3.8+, IronClaw installed

```bash
git clone https://github.com/nathanx-xyz/ironclaw-msn
cd MSNIronClaw

pip install -r requirements.txt

python launcher.py
```

---

## 📦 Build the .exe Yourself

If you don't trust the pre-built binary (fair enough), build it yourself:

```bash
pip install pyinstaller pillow


pyinstaller --onefile --noconsole ^
  --icon=MSNIronClaw.ico ^
  --add-data "templates;templates" ^
  --hidden-import=flask ^
  --hidden-import=requests ^
  --name "MSNIronClaw" ^
  launcher.py
```

Your compiled exe will be at `dist\MSNIronClaw.exe`.

---

## 🔑 How the Token Works

IronClaw prints its auth token to the console when it starts. MSNIronClaw captures that automatically and saves it to:

```
C:\Users\YourName\.MSNIronClaw\config.json
```

```json
{ "token": "your_token_here" }
```

The token is only ever used to talk to your **local** IronClaw instance at `localhost:3000`. Nothing leaves your machine.

If the token ever stops working, just close everything and relaunch `MSNIronClaw.exe` - it will capture a fresh one.

---

## 💬 Features

- MSN Messenger-style UI - title bar, toolbar, contact panel, Nudge button
- Full markdown rendering - bold, headers, bullet lists, code blocks
- Animated **Thinking...** indicator while waiting for a response
- Auto-captures IronClaw token on every launch - zero manual setup
- Single-instance lock - double-clicking the exe just opens a new browser tab, not a second server
- Compiles to a single `.exe` for easy sharing

---

## 📋 requirements.txt

```
flask
requests
```

---

## 🐛 Troubleshooting

| Problem | Fix |
|---|---|
| Browser opens to "localhost refused to connect" | Wait a few more seconds - IronClaw may still be starting. Refresh the page. |
| Antivirus deleted the exe | Add it to your exclusions, or build it yourself from source |
| Chat says "Error: Could not send message" | Check the IronClaw console window is still open and not showing errors |
| Token not being captured | Run `ironclaw.exe` manually, find the token in its console, and paste it into `~\.MSNIronClaw\config.json` |

---

*Built with Flask + IronClaw. Not affiliated with Microsoft or MSN.*
