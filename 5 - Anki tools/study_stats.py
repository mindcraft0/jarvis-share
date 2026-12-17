"""Anki pace tracker: how fast Alex gets through cards, split by first look vs coming back.

Reads a copy of Anki's own review history (revlog), so it works even while Anki is open,
and covers every review back to 2023. Each review is put in one bucket:
  first   = the first time that card was ever shown (a truly new card)
  learn   = a learning step on a card already seen (coming back the same day or next)
  review  = a graduated card coming back on schedule
  relearn = a graduated card that was forgotten (lapse) and is being relearned
Strategies: log a change in strategies.json ({"2026-10-18": "Alexa reactions + puzzles"}); the
report compares per-new-card cost before and after each date. Baseline = everything before the first entry.

Usage: python study_stats.py [deck prefix, default HDM] [--days 14]
Writes study_stats.md next to this file (and prints it).
"""
import datetime as dt
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
COL = Path(os.environ["APPDATA"]) / "Anki2" / "User 1" / "collection.anki2"
PREFIX = next((a for a in sys.argv[1:] if not a.startswith("--") and not a.isdigit()), "HDM")
DAYS = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 14
CAP_MS = 60_000   # Anki already caps answer time; also ignore walk-away outliers
KINDS = ["first", "learn", "review", "relearn"]


def open_copy():
    tmp = Path(tempfile.mkdtemp())
    for f in COL.parent.glob(COL.name + "*"):          # .anki2 + -wal so recent reviews are included
        shutil.copy2(f, tmp / f.name)
    return sqlite3.connect(tmp / COL.name)


def auto_again_loops(revs, min_run=20):
    """Anki left open on auto-advance keeps pressing Again on the same few cards (overnight 10-16:
    400+ fake misses). A run of 20+ straight Agains cycling through <=4 cards is a ghost, not studying."""
    ghost, run = set(), []
    for r in revs:
        if r[2] == 1 and len({x[1] for x in (run + [r])[-12:]}) <= 4:
            run.append(r)
            continue
        if len(run) >= min_run:
            ghost.update(x[0] for x in run)
        run = [r] if r[2] == 1 else []
    if len(run) >= min_run:
        ghost.update(x[0] for x in run)
    return ghost


def main():
    db = open_copy()
    decks = {}
    for did, name in db.execute("select id, name from decks"):
        decks[did] = name.replace("\x1f", "::")
    mine = {d for d, n in decks.items() if n == PREFIX or n.startswith(PREFIX + "::")}
    # cards in a filtered deck (Custom Study Session) still belong to their home deck (odid)
    cards = {cid: (queue, ctype) for cid, did, odid, queue, ctype in db.execute("select id, did, odid, queue, type from cards")
             if did in mine or odid in mine}
    seen = set()
    per_day = defaultdict(lambda: {k: [0, 0] for k in KINDS})   # day -> kind -> [count, ms]
    firsts_by_day = defaultdict(set)
    revs = db.execute("select id, cid, ease, type, time from revlog where type < 4 order by id").fetchall()
    ghost = auto_again_loops(revs)
    for rid, cid, ease, rtype, ms in revs:
        if cid not in cards or ease == 0 or rid in ghost:
            continue
        day = dt.datetime.fromtimestamp(rid / 1000).date()
        if cid not in seen:
            kind = "first"; seen.add(cid); firsts_by_day[day].add(cid)
        else:
            kind = {0: "learn", 1: "review", 2: "relearn"}.get(rtype, "learn")
        b = per_day[day][kind]; b[0] += 1; b[1] += min(ms, CAP_MS)

    new_left = sum(1 for q, t in cards.values() if t == 0 and q != -1)
    suspended_new = sum(1 for q, t in cards.values() if t == 0 and q == -1)
    learning = sum(1 for q, t in cards.values() if t in (1, 3))
    total = len(cards)

    days = sorted(d for d in per_day if d >= dt.date.today() - dt.timedelta(days=DAYS - 1))
    out = [f"# Study pace: {PREFIX} decks", f"_Updated {dt.datetime.now():%Y-%m-%d %H:%M}. Times are answer time on cards (breaks not counted). {len(ghost)} auto-advance Again-loop reps ignored._", "",
           f"**Cards:** {total} total · **{new_left} new left** (+{suspended_new} suspended) · {learning} in learning steps · {total - new_left - suspended_new} seen at least once", "",
           "| Day | New cards seen | First look (avg s) | Coming back: learn / review / relearn | Card min | Min per new card |",
           "|---|---|---|---|---|---|"]
    tot = {k: [0, 0] for k in KINDS}; tot_new = 0
    for d in days:
        r = per_day[d]
        for k in KINDS:
            tot[k][0] += r[k][0]; tot[k][1] += r[k][1]
        n_new = r["first"][0]; tot_new += n_new
        mins = sum(v[1] for v in r.values()) / 60000
        avg = f"{r['first'][1] / r['first'][0] / 1000:.0f}" if r["first"][0] else "–"
        per_new = f"{mins / n_new:.1f}" if n_new else "–"
        out.append(f"| {d:%a %m-%d} | {n_new} | {avg} | {r['learn'][0]} / {r['review'][0]} / {r['relearn'][0]} | {mins:.0f} | {per_new} |")

    all_min = sum(v[1] for v in tot.values()) / 60000
    out += ["", "## What the numbers say"]
    if tot_new:
        cost = all_min / tot_new
        back = sum(tot[k][0] for k in KINDS[1:]) / tot_new
        out += [f"- Last {DAYS} days: **{tot_new} new cards** in **{all_min / 60:.1f} h** of answer time → **{cost:.1f} min per new card**, all-in "
                f"(its first look plus everything else done that period; about {back:.1f} return visits per new card).",
                f"- Avg seconds: first look {tot['first'][1] / max(tot['first'][0], 1) / 1000:.0f}, learning steps {tot['learn'][1] / max(tot['learn'][0], 1) / 1000:.0f}, "
                f"reviews {tot['review'][1] / max(tot['review'][0], 1) / 1000:.0f}, relearns {tot['relearn'][1] / max(tot['relearn'][0], 1) / 1000:.0f}.",
                f"- **Estimate to finish the {new_left} new cards:** about **{new_left * cost / 60:.0f} h** of card time at this pace "
                f"(≈ {new_left * cost / 60 / 3:.0f} days at 3 h/day). Reviews of those cards keep coming after, so treat it as a floor."]
    # strategy comparison
    strat_file = HERE / "strategies.json"
    strats = json.loads(strat_file.read_text(encoding="utf-8")) if strat_file.exists() else {}
    if strats:
        out += ["", "## Strategy comparison (min per new card, all-in)"]
        edges = sorted((dt.date.fromisoformat(k), v) for k, v in strats.items())
        spans = [(dt.date.min, edges[0][0], "Baseline")] + [(d, edges[i + 1][0] if i + 1 < len(edges) else dt.date.max, v) for i, (d, v) in enumerate(edges)]
        for a, b, label in spans:
            ds = [d for d in per_day if a <= d < b and d >= dt.date.today() - dt.timedelta(days=60)]
            n = sum(per_day[d]["first"][0] for d in ds); m = sum(sum(v[1] for v in per_day[d].values()) for d in ds) / 60000
            first_avg = sum(per_day[d]["first"][1] for d in ds) / max(n, 1) / 1000
            out.append(f"- **{label}** ({len(ds)} study days): {n} new cards, " + (f"{m / n:.1f} min each, first look {first_avg:.0f} s" if n else "no new cards yet"))
    text = "\n".join(out) + "\n"
    (HERE / "study_stats.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
