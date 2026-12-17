"""Claude's reply to Alex on Discord (DM from the bot). Usage: python discord_reply.py "message"  (or pipe text on stdin)
   --file <path>  attach a picture/file (sent with the last part of the message), e.g. a diagram or schedule"""
import json
import sys
import urllib.request
from pathlib import Path

D = Path(__file__).resolve().parent
TOKEN = (D / "discord_bot_token.txt").read_text(encoding="utf-8-sig").strip()
OWNER = (D / "discord_owner.txt").read_text().strip()


def api(path, body):
    req = urllib.request.Request("https://discord.com/api/v10" + path, json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bot {TOKEN}", "Content-Type": "application/json",
                                          "User-Agent": "DiscordBot (local-bridge, 1.0)"})
    return json.load(urllib.request.urlopen(req, timeout=15))


args = sys.argv[1:]
attach = None
channel = reply_to = None
if "--channel" in args:          # 🤝 post in a server channel (e.g. #jarvis-coaching) instead of DMing Alex
    k = args.index("--channel"); channel = args[k + 1]; del args[k:k + 2]
if "--reply" in args:
    k = args.index("--reply"); reply_to = args[k + 1]; del args[k:k + 2]
if "--file" in args:
    k = args.index("--file"); attach = Path(args[k + 1]); del args[k:k + 2]
text = args[0] if args else sys.stdin.read()
chan = channel or api("/users/@me/channels", {"recipient_id": OWNER})["id"]
parts = [text[i:i + 1900] for i in range(0, len(text), 1900)] or [""]   # Discord caps messages at 2000 chars
for n, part in enumerate(parts):
    if attach and n == len(parts) - 1:
        import requests
        with attach.open("rb") as fh:
            r = requests.post(f"https://discord.com/api/v10/channels/{chan}/messages", timeout=60,
                              headers={"Authorization": f"Bot {TOKEN}", "User-Agent": "DiscordBot (local-bridge, 1.0)"},
                              data={"payload_json": json.dumps({"content": part})}, files={"files[0]": (attach.name, fh)})
        r.raise_for_status()
    else:
        body = {"content": part, "allowed_mentions": {"parse": []}}
        if reply_to and n == 0: body["message_reference"] = {"message_id": reply_to}
        api(f"/channels/{chan}/messages", body)
print("sent" + (f" + {attach.name}" if attach else ""))
