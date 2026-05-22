"""
IronClaw MSN Launcher
---------------------
Starts Iron Claw, captures the token, saves it, then serves the chat UI.
Runs Flask in-process so it works correctly when compiled with PyInstaller.
"""

import sys
import os
import re
import json
import time
import socket
import webbrowser
import threading
import subprocess

# === EDIT IF IRONCLAW IS INSTALLED ELSEWHERE ===
IRONCLAW_EXE = r"C:\Program Files\ironclaw\bin\ironclaw.exe"
FLASK_PORT   = 5000

CONFIG_DIR  = os.path.join(os.path.expanduser("~"), ".MSNIronClaw")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
LOCK_FILE   = os.path.join(CONFIG_DIR, "launcher.lock")

# When frozen by PyInstaller, files live in _MEIPASS
BASE_DIR = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))

TOKEN_PATTERNS = [
    r'gateway.*?token=([a-f0-9]{64})',
    r'token[:\s=]+([a-f0-9]{64})',
    r'bearer[:\s=]+([a-f0-9]{64})',
    r'([a-f0-9]{64})',
]

# ── Single-instance lock ──────────────────────────────────────────────────────

def already_running():
    # Port check is the only reliable signal — if port is free, we're not running
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", FLASK_PORT))
        except OSError:
            return True  # port genuinely in use

    # Port is free — stale lock file from a crashed session, clean it up
    if os.path.exists(LOCK_FILE):
        os.remove(LOCK_FILE)

    return False

def write_lock():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    open(LOCK_FILE, "w").write(str(os.getpid()))

def remove_lock():
    try:
        os.remove(LOCK_FILE)
    except Exception:
        pass

# ── Token helpers ─────────────────────────────────────────────────────────────

def find_token(line):
    for pattern in TOKEN_PATTERNS:
        m = re.search(pattern, line, re.IGNORECASE)
        if m:
            return m.group(1)
    return None

def save_token(token):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump({"token": token}, f, indent=2)
    print(f"Token saved → {CONFIG_FILE}")

# ── IronClaw ──────────────────────────────────────────────────────────────────

def kill_ironclaw():
    print("Ensuring Iron Claw is stopped...")
    subprocess.run(["taskkill", "/F", "/IM", "ironclaw.exe"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Wait until it's fully gone from the process list
    for _ in range(10):
        time.sleep(1)
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq ironclaw.exe"],
            capture_output=True, text=True
        )
        if "ironclaw.exe" not in result.stdout:
            print("Iron Claw stopped.")
            return
    print("Warning: Iron Claw may still be running.")

def start_ironclaw():
    if not os.path.exists(IRONCLAW_EXE):
        print(f"ERROR: Iron Claw not found at: {IRONCLAW_EXE}")
        print("Edit IRONCLAW_EXE at the top of launcher.py")
        sys.exit(1)
    print("Starting Iron Claw...")
    return subprocess.Popen(
        [IRONCLAW_EXE],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        encoding="utf-8",
        errors="replace",
    )

def capture_token(process, timeout=60):
    print("Waiting for token in Iron Claw output...")
    deadline = time.time() + timeout
    while time.time() < deadline:
        line = process.stdout.readline()
        if not line:
            if process.poll() is not None:
                print("Iron Claw exited unexpectedly.")
                break
            continue
        print(f"[IronClaw] {line.rstrip()}")
        token = find_token(line)
        if token:
            print(f"Token found: {token[:10]}...{token[-6:]}")
            return token
    return None

def drain_ironclaw_output(process):
    def _drain():
        for _ in process.stdout:
            pass
    threading.Thread(target=_drain, daemon=True).start()

# ── Flask (in-process) ────────────────────────────────────────────────────────

def run_flask():
    """Import and run Flask directly in this process — works frozen or from source."""
    # Add BASE_DIR to path so app.py's imports resolve correctly when frozen
    if BASE_DIR not in sys.path:
        sys.path.insert(0, BASE_DIR)

    # Point Flask's template/static folders at the right place
    os.environ["FLASK_BASE_DIR"] = BASE_DIR

    from flask import Flask, render_template, request, jsonify
    import requests as req_lib
    import json as json_lib

    IRONCLAW_URL = "http://localhost:3000"

    def load_token():
        try:
            with open(CONFIG_FILE) as f:
                return json_lib.load(f).get("token", "")
        except Exception:
            return ""

    token = load_token()
    if not token:
        print(f"WARNING: No token found at {CONFIG_FILE}")

    def headers():
        return {"Authorization": f"Bearer {token}"}

    app = Flask(__name__,
                template_folder=os.path.join(BASE_DIR, "templates"))

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/thread/new", methods=["POST"])
    def new_thread():
        try:
            res = req_lib.post(f"{IRONCLAW_URL}/api/chat/thread/new", headers=headers())
            res.raise_for_status()
            return jsonify(res.json())
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route("/send", methods=["POST"])
    def send():
        payload = request.json
        thread_id = payload.get("thread_id")
        content   = payload.get("content")
        if not thread_id or not content:
            return jsonify({"error": "Missing thread_id or content"}), 400
        try:
            req_lib.post(
                f"{IRONCLAW_URL}/api/chat/send",
                headers=headers(),
                json={"thread_id": thread_id, "content": content}
            ).raise_for_status()
        except Exception as e:
            return jsonify({"error": f"Send failed: {e}"}), 500

        ai_response = ""
        for attempt in range(8):
            time.sleep(1)
            try:
                hist = req_lib.get(
                    f"{IRONCLAW_URL}/api/chat/history",
                    headers=headers(),
                    params={"thread_id": thread_id, "limit": 50}
                )
                hist.raise_for_status()
                turns = hist.json().get("turns") or hist.json().get("messages") or []
                if turns:
                    last = turns[-1]
                    ai_response = (
                        last.get("response") or
                        last.get("content") or
                        last.get("text") or ""
                    ).strip()
                    if ai_response:
                        break
            except Exception as e:
                print(f"[poll {attempt+1}] {e}")

        return jsonify({"user_input": content, "response": ai_response})

    @app.route("/history/<thread_id>")
    def history(thread_id):
        try:
            res = req_lib.get(
                f"{IRONCLAW_URL}/api/chat/history",
                headers=headers(),
                params={"thread_id": thread_id, "limit": 50}
            )
            res.raise_for_status()
            messages = []
            for turn in res.json().get("turns", []):
                if turn.get("user_input"):
                    messages.append({"role": "user",      "content": turn["user_input"]})
                if turn.get("response"):
                    messages.append({"role": "assistant", "content": turn["response"]})
            return jsonify(messages)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    print(f"Flask running on http://localhost:{FLASK_PORT}")
    app.run(host="127.0.0.1", port=FLASK_PORT, debug=False, use_reloader=False)

# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("=" * 50)
    print("  IronClaw MSN Chat")
    print("=" * 50)
    print()

    if already_running():
        print("Already running — opening browser.")
        webbrowser.open(f"http://localhost:{FLASK_PORT}")
        sys.exit(0)

    write_lock()

    try:
        kill_ironclaw()
        ironclaw = start_ironclaw()

        token = capture_token(ironclaw, timeout=60)
        if not token:
            print("\nCould not capture token. Continuing with any previously saved token...\n")
        else:
            save_token(token)

        drain_ironclaw_output(ironclaw)

        # Open browser after a short delay to let Flask start
        def open_browser():
            time.sleep(2)
            webbrowser.open(f"http://localhost:{FLASK_PORT}")

        threading.Thread(target=open_browser, daemon=True).start()

        # Run Flask in THIS process — no subprocess needed
        run_flask()

    finally:
        remove_lock()

if __name__ == "__main__":
    main()
