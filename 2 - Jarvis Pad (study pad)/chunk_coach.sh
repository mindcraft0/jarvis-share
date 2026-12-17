#!/usr/bin/env bash
# Adaptive chunk coach (Alex 2026-10-22): every 20 min, read which page he's on, figure out his chunk, compare with the plan,
# re-split the time left until the END time over the chunks left, and have Jarvis say "ahead/behind, finish this chunk by HH:MM".
# usage: chunk_coach.sh "<pad path>" START_HHMM END_HHMM "p1 p2 p3 ..." (chunk start pages)   stop: touch data/stop_chunk_timer
PATHX="$1"; START=$(date -d "today $2" +%s); END=$(date -d "today $3" +%s); read -ra STARTS <<< "$4"
N=${#STARTS[@]}; STOP=/d/Projects/study-pad/data/stop_chunk_timer; rm -f "$STOP"; LOG=/d/Projects/study-pad/data/chunk_timer.log
say() { curl -s -m 10 -X POST localhost:8100/say -H "Content-Type: application/json" -d "{\"text\": \"$1\"}" >/dev/null; curl -s -m 5 -X POST localhost:8100/thinking_off >/dev/null; echo "$(date +%H:%M) $1" >> "$LOG"; }
next=$(( $(date +%s) + 1200 ))
while true; do
  while [ "$(date +%s)" -lt "$next" ]; do [ -f "$STOP" ] && exit 0; sleep 15; done
  now=$(date +%s)
  page=$(python -c "import json;d=json.load(open('D:/Projects/study-pad/data/latest.json'));print(d['page'] if d.get('path')=='''$PATHX''' else 0)" 2>/dev/null || echo 0)
  if [ "$page" = "0" ]; then say "<emote:Thinking><expr:relaxed> Quick check in: I can't see TBL 10 on your pad right now. Keep going, I'll check again in 20 minutes."; next=$(( now + 1200 )); continue; fi
  c=1; for i in "${!STARTS[@]}"; do [ "$page" -ge "${STARTS[$i]}" ] && c=$((i + 1)); done
  left=$(( N - c + 1 )); tleft=$(( END - now ))
  if [ "$tleft" -le 0 ]; then say "<emote:Cheering><expr:happy> Alex, that's time for TBL 10 part 2! You made it to chunk $c of $N. Dinner time, then the CIS review."; exit 0; fi
  per=$(( tleft / left )); target=$(date -d "@$(( now + per ))" +%-I:%M)
  plan=$(( (now - START) / ((END - START) / N) + 1 ))
  if [ "$c" -gt "$plan" ]; then mood="<emote:Cheering><expr:happy> Check in! You're on chunk $c, that's ahead of plan, nice work!"
  elif [ "$c" -eq "$plan" ]; then mood="<emote:Nod Yes><expr:happy> Check in! You're on chunk $c, right on track."
  else mood="<emote:Thinking><expr:relaxed> Check in! You're on chunk $c, a bit behind the plan, no stress. Skim faster and lean on the quizzes."; fi
  say "$mood <emote:Happy Idle><expr:relaxed> With $left chunks left, try to finish this one by $target."
  next=$(( now + 1200 ))
done
