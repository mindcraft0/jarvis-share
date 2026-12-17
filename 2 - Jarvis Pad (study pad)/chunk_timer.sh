#!/usr/bin/env bash
# Chunk pacing announcer (Alex 2026-10-22): Jarvis says "time's up, move to chunk N (page X)" at each time. Stop: touch /d/Projects/study-pad/data/stop_chunk_timer
# usage: chunk_timer.sh "HH:MM|chunk|page" ...
STOP=/d/Projects/study-pad/data/stop_chunk_timer; rm -f "$STOP"
for spec in "$@"; do
  IFS='|' read -r at n pg <<< "$spec"
  target=$(date -d "today $at" +%s)
  while [ "$(date +%s)" -lt "$target" ]; do [ -f "$STOP" ] && exit 0; sleep 15; done
  if [ "$n" = "done" ]; then msg="<emote:Cheering><expr:happy> Alex, time is up for TBL 10 part 2! Great work. Time for dinner, then the CIS review."
  else msg="<emote:Waving><expr:happy> Hey Alex, time is up for that chunk. Wrap up and move on to chunk $n, page $pg."; fi
  curl -s -m 10 -X POST localhost:8100/say -H "Content-Type: application/json" -d "{\"text\": \"$msg\"}" >/dev/null
  curl -s -m 5 -X POST localhost:8100/thinking_off >/dev/null
  echo "$(date +%H:%M) announced $n" >> /d/Projects/study-pad/data/chunk_timer.log
done
