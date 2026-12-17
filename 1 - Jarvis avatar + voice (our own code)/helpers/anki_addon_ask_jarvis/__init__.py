"""Ask Jarvis: review-screen buttons that send the current card to Claude.

  🧠 Ask Jarvis (J)             lazy mode: "let's talk about this card", Claude audits and explains
  💬 Type to Jarvis (Shift+J)   popup text box; Enter sends your typed message with the card

Both append one JSON line to Riko's claude_inbox.jsonl, the same inbox "Hey Jarvis" uses.
Claude answers out loud through Alexa and improves the card through AnkiConnect.
"""
import json
import os
import re
import time

from aqt import gui_hooks, mw
from aqt.qt import QInputDialog, QLineEdit
from aqt.utils import tooltip

DEFAULT_INBOX = r"D:\Projects\jarvis-avatar\helpers\claude_inbox.jsonl"
DEFAULT_PROMPT = (
    "[Ask Jarvis button] Let's just talk about this card. Take a second to audit it first: Is it "
    "confusing or badly worded? Does it need a better visual? A mnemonic or fun metaphor/story? A "
    "better quick take? A word origin? The big picture (why it matters, where it fits)? Use your best "
    "judgment: explain it baby-simple out loud, then make the improvements that actually help. If you "
    "can't tell what's confusing, ask out loud which part is confusing."
)
TYPED_PREFIX = "[Typed to Jarvis about this card] "
HEARTBEAT_MAX_AGE = 20  # seconds; same rule Alexa uses


def _config():
    cfg = mw.addonManager.getConfig(__name__) or {}
    return cfg.get("inbox_path", DEFAULT_INBOX), cfg.get("prompt", DEFAULT_PROMPT)


def _plain(html):
    html = re.sub(r"(?is)<(script|style).*?</\1>", "", html or "")
    html = re.sub(r"(?is)<div id=\"ask-jarvis-wrap\".*?</div>", "", html)
    html = re.sub(r"(?i)<br\s*/?>|</div>|</p>|</li>", "\n", html)
    text = re.sub(r"<[^>]+>", "", html)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def _claude_connected(inbox_path):
    hb = os.path.join(os.path.dirname(inbox_path), "claude_heartbeat")
    try:
        return time.time() - os.path.getmtime(hb) < HEARTBEAT_MAX_AGE
    except OSError:
        return False


def _current_card():
    rev = mw.reviewer
    card = rev.card if rev else None
    if mw.state != "review" or card is None:
        tooltip("Ask Jarvis: open a card in review first.")
        return None
    return card


# --- Remote mode (laptop at school -> Jarvis bridge on the home PC over Tailscale) ---------------
# Set "bridge_url" (e.g. "http://100.x.y.z:8110") and "bridge_token" in this add-on's config.
# Events then go to the bridge instead of the local inbox file, and Claude's replies come back as
# text pop-ups + spoken audio played on this computer (headphones).
def _bridge():
    cfg = mw.addonManager.getConfig(__name__) or {}
    url = (cfg.get("bridge_url") or "").rstrip("/")
    return (url, cfg.get("bridge_token", "")) if url else (None, None)


def _bridge_call(path, body=None, timeout=5):
    import urllib.request
    url, token = _bridge()
    req = urllib.request.Request(url + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Jarvis-Token": token, "Content-Type": "application/json"},
                                 method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
        return json.loads(data) if r.headers.get("Content-Type", "").startswith("application/json") else data


def _send_remote(event):
    def work():
        _bridge_call("/inbox", event)
        return _bridge_call("/status").get("claude_listening")

    def done(fut):
        try:
            listening = fut.result()
        except Exception as e:
            tooltip(f"Ask Jarvis: can't reach home PC ({e})", period=5000)
            return
        tooltip("Sent to Jarvis 🧠" if listening else
                "Sent, but Jarvis isn't listening at home. It'll be answered when he's back.", period=3500)

    mw.taskman.run_in_background(work, done)


_replies = {"next": None, "busy": False}


def _poll_replies():
    if not _bridge()[0] or _replies["busy"]:
        return
    _replies["busy"] = True

    def work():
        res = _bridge_call(f"/replies?after={_replies['next'] or 0}")
        items = res.get("items", []) if _replies["next"] is not None else []   # first poll: skip old replies
        out = []
        for it in items:
            if it.get("cmd"):
                out.append((it, None))
                continue
            path = None
            if it.get("audio"):
                import tempfile
                path = os.path.join(tempfile.gettempdir(), "ask_jarvis_" + it["audio"])
                with open(path, "wb") as f:
                    f.write(_bridge_call("/audio/" + it["audio"], timeout=30))
            out.append((it.get("text", ""), path))
        return res.get("next", 0), out

    def done(fut):
        _replies["busy"] = False
        try:
            nxt, out = fut.result()
        except Exception:
            return   # home PC unreachable right now; try again next tick
        _replies["next"] = nxt
        for text, path in out:
            if isinstance(text, dict):
                _run_command(text)
                continue
            if text:
                _show_reply(text)
            if path:
                from aqt.sound import av_player
                av_player.play_file(path)

    mw.taskman.run_in_background(work, done)


def _run_command(item):
    """Commands Claude sends over the bridge: 'refresh' redraws the card he just edited, 'sync' syncs."""
    cmd = item.get("cmd")
    try:
        if cmd == "refresh":
            rev = mw.reviewer
            if mw.state == "review" and rev and rev.card and item.get("card_id") in (None, rev.card.id):
                rev.card.load()                       # re-read the edited note/fields
                rev._redraw_current_card()
                tooltip("Jarvis updated this card ✨", period=2000)
            elif item.get("card_id"):
                tooltip("Jarvis updated a card you already passed ✨", period=2000)
        elif cmd == "sync":
            mw.on_sync_button_clicked()
    except Exception as e:
        tooltip(f"Ask Jarvis: {cmd} failed ({e})")


def _show_reply(text):
    from aqt.qt import QMessageBox, Qt
    box = QMessageBox(mw)
    box.setWindowTitle("Jarvis")
    box.setText(text)
    box.setWindowModality(Qt.WindowModality.NonModal)
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.show()   # non-modal: keep reviewing while it's up


def _start_reply_poll():
    if not _bridge()[0]:
        return
    from aqt.qt import QTimer
    t = QTimer(mw)
    t.timeout.connect(_poll_replies)
    t.start(3000)
    mw._ask_jarvis_reply_timer = t
    _poll_replies()


gui_hooks.profile_did_open.append(_start_reply_poll)


def _send(card, text, source):
    inbox, _ = _config()
    event = {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "text": text,
        "source": source,
        "anki_card": {
            "deck": mw.col.decks.name(card.current_deck_id()),
            "note_id": card.nid,
            "card_id": card.id,
            "question": _plain(card.question()),
            "answer": _plain(card.answer()),
        },
    }
    if _bridge()[0]:
        _send_remote(event)
        return
    try:
        with open(inbox, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")
    except OSError as e:
        tooltip(f"Ask Jarvis: couldn't write inbox ({e})")
        return
    if _claude_connected(inbox):
        tooltip("Sent to Jarvis 🧠")
    else:
        tooltip("Sent, but Jarvis isn't listening. Tell Claude: connect to Alexa.", period=4000)


def ask_jarvis():
    card = _current_card()
    if card:
        _send(card, _config()[1], "anki_button")


def type_to_jarvis():
    card = _current_card()
    if not card:
        return
    msg, ok = QInputDialog.getText(
        mw, "Type to Jarvis", "What about this card? (Enter sends)", QLineEdit.EchoMode.Normal, ""
    )
    msg = (msg or "").strip()
    if ok and msg:
        _send(card, TYPED_PREFIX + msg, "anki_typed")


BTN_STYLE = (
    "font-size:14px;padding:6px 14px;margin:0 4px;border-radius:8px;border:1px solid #7a7af0;"
    "background:#2b2b55;color:#e6e6ff;cursor:pointer;"
)
BUTTONS = f"""
<div id="ask-jarvis-wrap" style="text-align:center;margin-top:18px;">
  <button onclick="pycmd('ask_jarvis')" title="Let's talk about this card (J)"
    style="{BTN_STYLE}">🧠 Ask Jarvis</button>
  <button onclick="pycmd('ask_jarvis_type')" title="Type a question about this card (Shift+J)"
    style="{BTN_STYLE}">💬 Type to Jarvis</button>
</div>
"""


def on_card_will_show(text, card, kind):
    if kind in ("reviewQuestion", "reviewAnswer"):
        try:   # "Alex was in Anki just now": the study pad / listener compare this with the pad's last touch
            with open(_side_file("anki_last_active"), "w", encoding="utf-8") as f:
                f.write(str(time.time()))
        except Exception:
            pass
        return text + BUTTONS
    return text


def on_js_message(handled, message, context):
    if message == "ask_jarvis":
        ask_jarvis()
        return (True, None)
    if message == "ask_jarvis_type":
        type_to_jarvis()
        return (True, None)
    return handled


# --- Anki remote helpers (anki_remote.py sends F13-F16 from the D-pad) -------------------------
SCROLL_STEP = 90        # pixels per press (hold the D-pad to repeat)
ZOOM_STEP = 1.1
_zoom = {"factor": None}


def _scroll(dy):
    if mw.state == "review" and mw.reviewer and mw.reviewer.web:
        # Scroll whichever element actually scrolls (the page, or a tall inner box).
        mw.reviewer.web.eval(f"""(() => {{
            const cands = [document.scrollingElement, document.documentElement, document.body,
                           ...document.querySelectorAll('#qa, #_flag, div, section')];
            const el = cands.find(e => e && e.scrollHeight > e.clientHeight + 2 &&
                                       getComputedStyle(e).overflowY !== 'hidden') || document.scrollingElement;
            el.scrollBy({{top: {dy}, behavior: 'auto'}});
        }})();""")


def _zoom_by(mult):
    web = mw.reviewer.web if mw.reviewer else None
    if mw.state != "review" or not web:
        return
    f = max(0.5, min(3.0, (_zoom["factor"] or web.zoomFactor()) * mult))
    _zoom["factor"] = f
    web.setZoomFactor(f)
    tooltip(f"Zoom {round(f * 100)}%", period=700)


def _reapply_zoom(*_args):
    # Anki can reset the zoom between cards; keep the remote's zoom.
    if _zoom["factor"] and mw.reviewer and mw.reviewer.web:
        mw.reviewer.web.setZoomFactor(_zoom["factor"])


def on_shortcuts(state, shortcuts):
    if state == "review":
        shortcuts.append(("j", ask_jarvis))
        shortcuts.append(("Shift+J", type_to_jarvis))
        shortcuts.append(("F13", lambda: _scroll(-SCROLL_STEP)))
        shortcuts.append(("F14", lambda: _scroll(SCROLL_STEP)))
        shortcuts.append(("F15", lambda: _zoom_by(ZOOM_STEP)))
        shortcuts.append(("F16", lambda: _zoom_by(1 / ZOOM_STEP)))


# --- Claude-triggered restart (uses the AnkiRestart add-on, 237169833) -------------------------
# Claude touches anki_restart_request next to the inbox. We restart Anki through AnkiRestart and
# leave anki_restart_pending behind; when Anki is back, we post an inbox event so Claude is pinged.
def _side_file(name):
    return os.path.join(os.path.dirname(_config()[0]), name)


def _check_restart_request():
    if _bridge()[0]:
        return   # remote laptop: restart requests are a home-PC thing
    req = _side_file("anki_restart_request")
    if not os.path.exists(req):
        return
    try:
        os.remove(req)
        with open(_side_file("anki_restart_pending"), "w", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
        import importlib
        importlib.import_module("237169833").restart_anki()
    except Exception as e:
        tooltip(f"Ask Jarvis: restart failed ({e})")


def _announce_if_restarted():
    pending = _side_file("anki_restart_pending")
    if not os.path.exists(pending):
        return
    try:
        os.remove(pending)
        with open(_config()[0], "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "source": "anki_restarted",
                                "text": "[Anki is back up after the restart you requested]"}) + "\n")
    except OSError:
        pass


def _start_restart_watch():
    from aqt.qt import QTimer
    _announce_if_restarted()
    # Ignore a request left over from before this launch.
    try:
        os.remove(_side_file("anki_restart_request"))
    except OSError:
        pass
    t = QTimer(mw)
    t.timeout.connect(_check_restart_request)
    t.start(1000)
    mw._ask_jarvis_restart_timer = t


gui_hooks.profile_did_open.append(_start_restart_watch)


# --- Claude-built custom study (Alex, 2026-10-18) -----------------------------------------------
# Claude writes anki_custom_study_request.json next to the inbox: {"search": "...", "limit": 10,
# "order": 6, "start": true}. We (re)build the "Custom Study Session" filtered deck from it, open it,
# and write anki_custom_study_result.json ({"ok", "count"} or {"ok": false, "error"}) for Claude.
CUSTOM_DECK = "Custom Study Session"


def _check_custom_study():
    if _bridge()[0]:
        return
    req = _side_file("anki_custom_study_request.json")
    if not os.path.exists(req):
        return
    result = {"ok": False}
    try:
        with open(req, encoding="utf-8") as f:
            r = json.load(f)
        os.remove(req)
        col = mw.col
        did = col.decks.id_for_name(r.get("name", CUSTOM_DECK))
        if did and not col.decks.get(did).get("dyn"):
            raise ValueError("a normal deck already has that name")
        if not did:
            did = col.decks.new_filtered(r.get("name", CUSTOM_DECK))
        deck = col.decks.get(did)
        deck["terms"] = [[r["search"], int(r.get("limit", 10)), int(r.get("order", 6))]]  # 6 = by due
        deck["resched"] = True
        col.decks.save(deck)
        count = col.sched.rebuild_filtered_deck(did).count
        col.decks.select(did)
        mw.moveToState("review" if count and r.get("start", False) else "overview")   # overview by default: auto-advance must not run while Alex is on the pad (2026-10-19)
        result = {"ok": True, "count": count, "search": r["search"]}
    except Exception as e:
        result = {"ok": False, "error": str(e)}
        tooltip(f"Ask Jarvis: custom study failed ({e})")
    try:
        with open(_side_file("anki_custom_study_result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f)
    except OSError:
        pass


def _start_custom_study_watch():
    from aqt.qt import QTimer
    try:
        os.remove(_side_file("anki_custom_study_request.json"))   # stale request from before launch
    except OSError:
        pass
    t = QTimer(mw)
    t.timeout.connect(_check_custom_study)
    t.start(1000)
    mw._ask_jarvis_custom_timer = t


gui_hooks.profile_did_open.append(_start_custom_study_watch)


# --- Alexa reacts to the review session ---------------------------------------------------------
# Plain NPC rules (no AI, no tokens); the server picks the actual emote/sound/light per mood.
# Switchable from her gear menu ("React to my Anki") or this add-on's config ("reactions": false).
# Built on a bit of learning science:
#   * streak cheers come at a RANDOM point (7-14 right in a row): an unpredictable (variable-ratio)
#     reward keeps motivation up longer than a predictable "every 10";
#   * breaks follow YOUR fatigue, not a timer: once you're 25+ min in, she compares your last 20
#     answers with your own start-of-session baseline (accuracy and answer speed) and nudges a short
#     break when you've clearly slipped; 60 min nonstop is only the backstop;
#   * mistakes stay light (cute pout, then a "you're back!" when you recover), and a slump after
#     30+ min is treated as tiredness: she suggests a break instead of crying;
#   * every session is logged (user_files/sessions.csv) so we can check whether she actually helps.
import random
import statistics

REACT_COOLDOWN = 40                  # seconds between reactions (big milestones ignore it)
STREAK_RANGE = (7, 14)               # random streak length that earns a cheer
FATIGUE_AFTER = 25 * 60              # only look for fatigue after this long
BREAK_BACKSTOP = 75 * 60             # nudge a break after this long even if no fatigue was detected
LONG_BREAK_AFTER = 100 * 60          # once a day, after this much total reviewing: offer a 15-min break
BREAK_COOLDOWN = 15 * 60             # don't nag: at most one break nudge per 15 min of reviewing
NEW_SITTING_GAP = 10 * 60            # a pause this long starts a new session
_session = {}


def _new_session(now):
    _session.clear()
    _session.update(started=now, prev_answer=now, answers=[], streak=0, since_cheer=0,
                    next_cheer=random.randint(*STREAK_RANGE), recent=[], slumping=False,
                    last=0.0, last_break=now, reactions={})


def _react(mood):
    def work():
        if _bridge()[0]:
            return _bridge_call("/react", {"mood": mood}, timeout=4)
        import urllib.request
        req = urllib.request.Request("http://127.0.0.1:8100/react", data=json.dumps({"mood": mood}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=4) as r:
            return r.read()

    _session["reactions"][mood] = _session["reactions"].get(mood, 0) + 1
    mw.taskman.run_in_background(work, lambda fut: None)   # Alexa not running = nothing happens


def _fatigued(answers):
    """Clearly worse than your own start of session? Rolling last 15 cards vs your first 30."""
    if len(answers) < 45:
        return False
    base, recent = answers[:30], answers[-15:]
    acc = lambda xs: sum(c for _, c, _ in xs) / len(xs)
    med = lambda xs: statistics.median(t for _, _, t in xs)
    return acc(recent) < acc(base) - 0.15 or med(recent) > med(base) * 1.4


def on_answer(reviewer, card, ease):
    now = time.time()
    if not _session or now - _session["prev_answer"] > NEW_SITTING_GAP:
        _log_session()
        _new_session(now)
    s = _session
    s["prev_answer"] = now
    correct = ease >= 2                       # Hard/Good/Easy keep the streak; Again breaks it
    try:
        secs = card.time_taken() / 1000
    except Exception:
        secs = 0.0
    s["answers"].append((now, correct, secs))
    _log_card(card, s, now, ease, secs)
    long_due = _add_daily(min(now - s.get("prev_prev", now), 120))
    s["prev_prev"] = now
    if now - s.get("last_activity", 0) > 15:          # tells her a break is over (throttled)
        s["last_activity"] = now
        _post("/activity", {})
    if (mw.addonManager.getConfig(__name__) or {}).get("reactions", True) is False:
        return
    miss_run = s.get("miss_run", 0)                   # Agains in a row before this answer
    s["miss_run"] = 0 if correct else miss_run + 1
    s["streak"] = s["streak"] + 1 if correct else 0
    s["since_cheer"] = s["since_cheer"] + 1 if correct else 0
    s["recent"] = (s["recent"] + [correct])[-10:]
    misses = s["recent"].count(False)
    minutes_in = now - s["started"]
    cooled = now - s["last"] > REACT_COOLDOWN
    break_ok = now - s["last_break"] > BREAK_COOLDOWN
    mood = None
    if s["streak"] and s["streak"] % 25 == 0:
        mood = "big_fire"                                         # 25, 50, 75... in a row
        s["since_cheer"] = 0
    elif correct and miss_run >= 3 and now - s["last"] > 6 and random.random() < 0.85:
        mood = "fire" if miss_run >= 6 else "recovered"           # hard-fought win after a run of misses (Alex)
    elif s["since_cheer"] >= s["next_cheer"] and cooled:
        mood = "fire"                                             # random 7-14 in a row
        s["since_cheer"], s["next_cheer"] = 0, random.randint(*STREAK_RANGE)
    elif s["slumping"] and s["streak"] == 3 and cooled:
        mood, s["slumping"] = "recovered", False
    elif not correct and (s["recent"][-3:] == [False] * 3 or misses >= 5) and cooled:
        mood = "struggle"                                         # she still cries (cute pout) either way
        if minutes_in > 30 * 60 and break_ok:                     # ...but a late slump = probably tired:
            s["last_break"] = now                                 # a few seconds later she suggests a break
            from aqt.qt import QTimer
            QTimer.singleShot(7000, lambda: _react("break_nudge"))
        s["slumping"], s["recent"] = True, []
    elif long_due and break_ok and cooled:
        mood, s["last_break"] = "long_break", now                 # once a day, ~100 min in
    elif break_ok and cooled and (
            (minutes_in > FATIGUE_AFTER and _fatigued(s["answers"])) or now - s["last_break"] > BREAK_BACKSTOP):
        mood, s["last_break"] = "break_nudge", now
    if mood:
        s["last"] = now
        _react(mood)


def _post(path, body):
    def work():
        if _bridge()[0]:
            return _bridge_call(path, body, timeout=4)
        import urllib.request
        req = urllib.request.Request("http://127.0.0.1:8100" + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=4) as r:
            return r.read()
    mw.taskman.run_in_background(work, lambda fut: None)


def _user_file(name):
    folder = os.path.join(os.path.dirname(__file__), "user_files")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name)


def _log_card(card, s, now, ease, secs):
    """cards.csv: one row per answer, so Claude can chart Alex's personal fatigue curve."""
    try:
        path = _user_file("cards.csv")
        new = not os.path.exists(path)
        with open(path, "a", encoding="utf-8") as f:
            if new:
                f.write("time,session_start,minutes_in,ease,correct,secs\n")
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now))},"
                    f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(s['started']))},"
                    f"{(now - s['started']) / 60:.1f},{ease},{int(ease >= 2)},{secs:.1f}\n")
    except OSError:
        pass


def _add_daily(seconds):
    """Adds review time to today's total; True once per day when it passes LONG_BREAK_AFTER."""
    path = _user_file("daily.json")
    try:
        d = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    today = time.strftime("%Y-%m-%d")
    t = d.setdefault(today, {"seconds": 0, "long_break_offered": False})
    t["seconds"] += seconds
    due = t["seconds"] >= LONG_BREAK_AFTER and not t["long_break_offered"]
    if due:
        t["long_break_offered"] = True
    try:
        json.dump(d, open(path, "w", encoding="utf-8"))
    except OSError:
        pass
    return due


def _log_session():
    """One CSV row per sitting: when, how long, cards, pace, accuracy, answer speed, reactions."""
    s = _session
    if not s or len(s.get("answers", [])) < 5:
        return
    ans = s["answers"]
    mins = max((ans[-1][0] - s["started"]) / 60, 0.1)
    row = [time.strftime("%Y-%m-%d %H:%M", time.localtime(s["started"])), f"{mins:.1f}", len(ans),
           f"{len(ans) / mins:.2f}", f"{sum(c for _, c, _ in ans) / len(ans):.3f}",
           f"{statistics.median(t for _, _, t in ans):.1f}",
           " ".join(f"{k}:{v}" for k, v in sorted(s["reactions"].items())),
           "on" if (mw.addonManager.getConfig(__name__) or {}).get("reactions", True) is not False else "off"]
    folder = os.path.join(os.path.dirname(__file__), "user_files")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "sessions.csv")
    new = not os.path.exists(path)
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write("start,minutes,cards,cards_per_min,accuracy,median_secs_per_card,reactions,reactions_on\n")
        f.write(",".join(str(x) for x in row) + "\n")


def on_review_end():
    """Leaving the reviewer after a real session (20+ answers) = she claps; the sitting is logged."""
    if not _session:
        return
    if len(_session["answers"]) >= 20 and             (mw.addonManager.getConfig(__name__) or {}).get("reactions", True) is not False:
        _react("done")
    _log_session()
    _session.clear()


def on_audio_start(player, tag):
    """Anki started playing a pronunciation clip (say_*.mp3): Alexa mouths along. Her server skips
    it if she or Claude is talking (speech always wins)."""
    name = os.path.basename(getattr(tag, "filename", "") or "")
    if not (name.startswith("say_") and name.endswith(".mp3")):
        return

    def work():
        if _bridge()[0]:
            return _bridge_call("/mouth", {"file": name}, timeout=3)
        import urllib.request
        req = urllib.request.Request("http://127.0.0.1:8100/mouth", data=json.dumps({"file": name}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.read()

    mw.taskman.run_in_background(work, lambda fut: None)


gui_hooks.av_player_did_begin_playing.append(on_audio_start)
gui_hooks.reviewer_did_answer_card.append(on_answer)
gui_hooks.reviewer_will_end.append(on_review_end)
gui_hooks.reviewer_did_show_question.append(_reapply_zoom)
gui_hooks.reviewer_did_show_answer.append(_reapply_zoom)


gui_hooks.card_will_show.append(on_card_will_show)
gui_hooks.webview_did_receive_js_message.append(on_js_message)
gui_hooks.state_shortcuts_will_change.append(on_shortcuts)


# ---- idle guard: auto-advance left running with nobody there keeps pressing Again (10-16: 400+ fake
# misses overnight). Any key or click (the remote sends keys) counts as a human; after 5 idle min, pause it.
IDLE_STOP_S = 300
_last_human = [time.time()]


def _install_idle_guard():
    from aqt.qt import QEvent, QObject, QTimer

    class _Human(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.Wheel):
                _last_human[0] = time.time()
            return False

    mw._jarvis_human = _Human(mw)
    mw.app.installEventFilter(mw._jarvis_human)

    def check():
        r = getattr(mw, "reviewer", None)
        if mw.state != "review" or not r or not getattr(r, "auto_advance_enabled", False):
            return
        if time.time() - _last_human[0] >= IDLE_STOP_S:
            r.toggle_auto_advance()
            tooltip("Auto-advance paused: no buttons for 5 minutes.", period=8000)

    t = QTimer(mw)
    t.timeout.connect(check)
    t.start(15000)
    mw._jarvis_idle_timer = t


gui_hooks.profile_did_open.append(_install_idle_guard)


# ---- mute card audio while she talks (Alex's pick over holding it): a card sound that would start
# mid-sentence is skipped, and one already playing stops when she starts. Press R to replay it after.
# Home PC only (the laptop's bridge doesn't forward /voice_state); if her server is down, audio plays normally.
_speaking = {"on": False, "busy": False}


def _she_is_speaking():
    if _bridge()[0]:
        return False
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:8100/voice_state", timeout=0.4) as r:
            return bool(json.loads(r.read()).get("speaking"))
    except Exception:
        return False


def mute_audio_while_speaking(tags, side, context):
    if tags and (_speaking["on"] or _she_is_speaking()):
        tags.clear()
        tooltip("🔇 Card audio muted while she talks (R to replay)", period=2000)


def _install_speech_mute():
    from aqt.qt import QTimer
    from aqt.sound import av_player

    def poll():
        if mw.state != "review" or _speaking["busy"] or _bridge()[0]:
            return
        _speaking["busy"] = True

        def done(fut):
            _speaking["busy"] = False
            try:
                on = fut.result()
            except Exception:
                return
            if on and not _speaking["on"] and getattr(av_player, "current_player", None):
                av_player.stop_and_clear_queue()   # she just started talking over a card sound
            _speaking["on"] = on

        mw.taskman.run_in_background(_she_is_speaking, done)

    t = QTimer(mw)
    t.timeout.connect(poll)
    t.start(500)
    mw._jarvis_mute_timer = t


gui_hooks.av_player_will_play_tags.append(mute_audio_while_speaking)
gui_hooks.profile_did_open.append(_install_speech_mute)


# ---- tell the remote which screen Anki is on (review / overview / deckBrowser). The remote's X only
# rebuilds + starts studying on the "overview" screen; asking AnkiConnect for the current card was
# racy (between cards it said "no card", so X sent R = replay audio).
def _write_state(new_state, old_state=None):
    try:
        with open(_side_file("anki_state.txt"), "w", encoding="utf-8") as f:
            f.write(new_state)
    except Exception:
        pass


gui_hooks.state_did_change.append(_write_state)
gui_hooks.profile_did_open.append(lambda: _write_state(mw.state))


# ---- keep Speed Focus Mode's "More Time" pause (p / remote A) when a card refreshes. When Claude edits a
# note, Anki redraws the card and Speed Focus restarts its auto-answer timer, un-pausing it. Remember which
# card was paused and pause it again after any redraw of that same card.
_paused = {"card": None, "side": None}


def _install_pause_keeper():
    try:
        import importlib
        sfm = importlib.import_module("1046608507.reviewer")
    except Exception:
        return
    orig = sfm.suspend_timers

    def suspend_and_remember(reviewer):
        _paused["card"] = getattr(getattr(reviewer, "card", None), "id", None)
        _paused["side"] = getattr(reviewer, "state", None)      # "question" or "answer"
        return orig(reviewer)

    sfm.suspend_timers = suspend_and_remember   # on_more_time looks this up at call time

    def repause(*_args):
        card = getattr(mw.reviewer, "card", None)
        if not card or card.id != _paused["card"]:
            _paused["card"] = None              # a new card: pause doesn't carry over
            return
        if mw.reviewer.state != _paused["side"]:
            return                              # you flipped it yourself: normal timers for the new side
        from aqt.qt import QTimer
        QTimer.singleShot(150, lambda: orig(mw.reviewer))   # after Speed Focus has set its timers

    gui_hooks.reviewer_did_show_question.append(repause)
    gui_hooks.reviewer_did_show_answer.append(repause)


gui_hooks.profile_did_open.append(_install_pause_keeper)
