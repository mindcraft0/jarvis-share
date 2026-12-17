"""📱 Phone Link text watcher (Alex 11/8): READ-ONLY. When a text reaches the iPhone (and Phone Link shows it on the PC),
Jarvis says "New text from <name>" out loud and drops the full message into Claude's inbox (via: phone-text), so Claude can
help draft a reply. NOTHING is ever sent from here; replies need Alex's OK every time.

How: Phone Link puts each incoming text into a Windows notification; Windows keeps them in wpndatabase.db (SQLite).
We read it (read-only) every 3 s and only look at Phone Link's notifications.
Run hidden:  pythonw phone_watch.py        stop: create data/stop_phone_watch
"""
import html, json, os, re, sqlite3, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent; DATA = HERE / "data"
DB = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Notifications\wpndatabase.db")
INBOX = Path(r"D:\Projects\jarvis-avatar\helpers\claude_inbox.jsonl")
STATE = DATA / "phone_watch_state.json"; STOP = DATA / "stop_phone_watch"; LOG = DATA / "phone_watch.log"
FEED = DATA / "phone_feed.jsonl"   # Outlook, Amazon, Gmail... (read-only log of the phone's other notifications)
QUIET = DATA / "phone_watch_quiet"   # create this file = no voice alerts (still logs to Claude's inbox)

def log(m): LOG.open("a", encoding="utf-8").write(time.strftime("%m-%d %H:%M:%S ") + m + "\n")

def say(t):
    try:
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8100/say", json.dumps({"text": t}).encode(),
                               {"Content-Type": "application/json"}), timeout=15).read()
    except Exception as e: log(f"say failed: {e}")

def fetch(after_id):
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
    try:
        return con.execute("""select n.Id, n.ArrivalTime, n.Payload from Notification n join NotificationHandler h on h.RecordId = n.HandlerId
                              where h.PrimaryId like '%YourPhone%' and n.Type = 'toast' and n.Id > ? order by n.Id""", (after_id,)).fetchall()   # toasts only (badges = unread counters)
    finally: con.close()

def parse(payload):
    x = payload.decode("utf-8", "replace") if isinstance(payload, bytes) else str(payload)
    texts = [html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for t in re.findall(r"<text[^>]*>(.*?)</text>", x, re.S)]
    texts = [t for t in texts if t]
    return (texts[0] if texts else "Unknown"), (" ".join(texts[1:]) if len(texts) > 1 else "")

def main():
    STOP.unlink(missing_ok=True)
    try: last = json.loads(STATE.read_text())["last_id"]
    except Exception:
        rows = fetch(0); last = rows[-1][0] if rows else 0     # first run: start from NOW (don't replay old ones)
    log(f"started (last id {last})")
    while not STOP.exists():
        try:
            for nid, t, payload in fetch(last):
                last = nid; sender, body = parse(payload)
                raw = payload.decode("utf-8", "replace") if isinstance(payload, bytes) else str(payload)
                pkg = re.search(r"ToastNotificationPackageId=([^&\"]+)", raw)
                app = pkg.group(1) if pkg else ""
                if app and "MobileSMS" not in app:   # other phone apps: every one goes to the feed file (Claude reads it on demand, no wake-up)
                    FEED.open("a", encoding="utf-8").write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "app": app,
                                                                      "title": sender, "text": body[:400]}, ensure_ascii=False) + chr(10))
                    full = (sender + " " + body).lower()
                    if False and "amazon" in app.lower() and re.search(r"deliver|arriving|shipped|out for", full):   # 📦 OFF (Alex 11/9): shared family account, the updates are mostly not his. Still logged to the feed.
                        INBOX.open("a", encoding="utf-8").write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "phone-amazon",
                            "text": body[:300], "reply_with": "📦 Amazon package update from Alex's phone. Only mention it if it matters; no voice needed (already announced)."}, ensure_ascii=False) + chr(10))
                        if not QUIET.exists(): say(f"<emote:Excited><expr:happy> Amazon update. {body[:120]}")
                    log(f"feed {app}"); continue
                if not body and sender == "Unknown": continue          # nothing readable (system / empty notification)
                if sender.startswith("{") or "{incomingCallLabel}" in body: continue   # incoming-CALL popups (unfilled template), not texts
                ev = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "phone-text", "from": sender, "text": body,
                      "reply_with": "📱 Alex got a TEXT (read-only Phone Link test). Do NOT send anything. If it needs an answer, "
                                    "draft a short reply in his voice and show it to him (pad chat or Discord) and wait for his OK."}
                INBOX.open("a", encoding="utf-8").write(json.dumps(ev, ensure_ascii=False) + "\n")
                log(f"text from {sender}")
                if not QUIET.exists(): say(f"<emote:Waving><expr:happy> New text from {sender}.")
            STATE.write_text(json.dumps({"last_id": last}))
        except Exception as e:
            log(f"error: {e}"); time.sleep(10)
        time.sleep(3)
    log("stopped")

if __name__ == "__main__":
    main()
