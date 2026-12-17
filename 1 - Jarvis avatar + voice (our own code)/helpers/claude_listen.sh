#!/usr/bin/env bash
# Claude's "Hey Jarvis" / Ask Jarvis listener. Run it as a Claude Code Monitor.
# - Prints each new line of claude_inbox.jsonl (one event per line).
# - Remembers how many lines it has already printed (.claude_inbox_seen), so a restart
#   after the 30-minute Monitor timeout replays anything that arrived in the gap.
# - Touches claude_heartbeat every second from this same process, so the heartbeat stops
#   (and Alexa says "can't reach Claude") as soon as the listener dies. No orphan loops.
D="$(cd "$(dirname "$0")" && pwd)"
F="$D/claude_inbox.jsonl"; H="$D/claude_heartbeat"; S="$D/.claude_inbox_seen"
P="$D/.claude_listen.pid"
echo $$ > "$P"            # newest listener owns the inbox; older copies see this and exit
L="$D/.claude_listen.log"
# 11/9 guard: if claiming the inbox silently fails, say so loudly instead of quietly exiting
if [ "$(cat "$P" 2>/dev/null)" != "$$" ]; then
  echo "LISTENER ERROR: could not claim the inbox (pid file says $(cat "$P" 2>/dev/null), I am $$). Not listening! Check write access to $P."
  echo "$(date '+%F %T') $$ FAILED to claim (file=$(cat "$P" 2>/dev/null))" >> "$L"; exit 1
fi
echo "$(date '+%F %T') $$ started" >> "$L"
end=$((SECONDS + 1795))   # also quit on our own just before the Monitor's 30-minute timeout
touch "$F"
seen=$(cat "$S" 2>/dev/null || wc -l < "$F")
while [ "$SECONDS" -lt "$end" ] && [ "$(cat "$P" 2>/dev/null)" = "$$" ]; do
  touch "$H"
  n=$(wc -l < "$F")
  if [ "$n" -lt "$seen" ]; then seen=0; fi   # inbox was cleared
  if [ "$n" -gt "$seen" ]; then
    new_lines=$(sed -n "$((seen + 1)),${n}p" "$F" | grep .)
    echo "$new_lines"
    # Study pad (D:/Projects/study-pad): if Alex touched the pad more recently than Anki (and within 5 min),
    # say so, so Claude looks at the page he's on instead of the Anki card.
    PADL="/d/Projects/study-pad/data/pad_last_active"; ANKL="$D/anki_last_active"
    if echo "$new_lines" | grep -q '"text"' && [ -f "$PADL" ]; then
      pad_t=$(cut -d. -f1 "$PADL" 2>/dev/null || echo 0); ank_t=$(cut -d. -f1 "$ANKL" 2>/dev/null || echo 0); now_t=$(date +%s)
      if [ $((now_t - pad_t)) -lt 300 ] && [ "$pad_t" -ge "$ank_t" ]; then
        echo "PAD CONTEXT: Alex is on the study pad ($(cat /d/Projects/study-pad/data/latest.json 2>/dev/null)). Look at D:/Projects/study-pad/data/latest.png (refreshed when he started talking); the Anki card above is probably NOT what he means. Draw back with pad_annotate.py."
      fi
    fi
    # 🎙 Talk button on a pad quiz: the question was parked in quiz_ctx.json (< 3 min old) -> attach it to his voice message
    QC="/d/Projects/study-pad/data/quiz_ctx.json"
    if echo "$new_lines" | grep -q '"text"' && ! echo "$new_lines" | grep -q 'pad-quiz-ask' && [ -f "$QC" ] && [ $(( $(date +%s) - $(date -r "$QC" +%s) )) -lt 180 ]; then
      echo "QUIZ CONTEXT (he tapped 🎙 Talk on this quiz question; his voice message above is about it): $(cat "$QC")"
      rm -f "$QC"
    fi
    # Reminder for Claude (Alex asked): make her answers expressive. Shown with each home event.
    if echo "$new_lines" | grep -q '"text"' && ! echo "$new_lines" | grep -qE '"via": "(remote|discord)"|"source": "anki_restarted"|"typed": true'; then
      echo 'REPLY STYLE: answer via /say with a move + face per sentence, e.g. "<emote:Nod Yes><expr:happy> Great question! <emote:Thinking> So... <expr:surprised> And here is the twist..." Faces: happy sad angry relaxed surprised sleepy. Moves: Nod Yes, Shake Head No, Thinking, Clapping, Fist Pump, Peace_sign, Excited, Happy Idle, Waving, Surprised, Bashful, Disappointed, Relieved, Cheering, Fan Face Idle, Check Nails Idle. (Extreme Thumbs Up = huge wins only. No /say = POST /thinking_off.)'
    fi
    # Instant "let me look at that" in Claude's voice (Alex asked), so there's no silent wait while
    # Claude works. Not for laptop events (her voice is at home) or status lines like anki_restarted.
    if echo "$new_lines" | grep -q '"text"' && ! echo "$new_lines" | grep -qE '"via": "(remote|discord)"|"source": "anki_restarted"|"typed": true'; then
      acks=("Let me look into that." "Ooh, good question. One sec." "On it, give me a second." "Hmm, let me think about that." "Okay, give me a moment.")
      ack=${acks[$((RANDOM % ${#acks[@]}))]}
      moves=("Fan Face Idle" "Check Nails Idle" "Thinking" "Thoughtful Head Nod")
      move=${moves[$((RANDOM % ${#moves[@]}))]}
      curl -s -m 5 -X POST http://127.0.0.1:8100/say -H "Content-Type: application/json" -d "{\"text\": \"$ack\", \"ack\": true, \"thinking\": true, \"emote\": \"$move\"}" >/dev/null 2>&1 &
    fi
    seen=$n
    echo "$seen" > "$S"
  fi
  sleep 0.25
done
# say why we stopped, so a silent exit can't happen again
if [ "$(cat "$P" 2>/dev/null)" != "$$" ]; then
  why="handed off to newer listener $(cat "$P" 2>/dev/null)"; echo "LISTENER HANDOFF: $why (this copy $$ stopping; the new one is listening)."
else why="30-min timeout"; fi
echo "$(date '+%F %T') $$ stopped: $why" >> "$L"
