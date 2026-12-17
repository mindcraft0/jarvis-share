"""Save many note edits in ONE AnkiConnect request, so Anki redraws once instead of once per card.

Alex (2026-10-18): card-by-card saves refreshed Anki every second while he studied. Every Say It /
bulk-edit script should make all its audio first, collect the edits, then call apply() once.

    from anki_batch import apply
    apply([(note_info, {"Extra": new_html}), ...])   # verifies scheduling is unchanged for every card
"""
import json
import urllib.request

SCHED = ["due", "interval", "factor", "reps", "lapses", "queue", "type"]


def ac(action, **params):
    req = urllib.request.Request("http://127.0.0.1:8765", json.dumps(
        {"action": action, "version": 6, "params": params}).encode())
    out = json.load(urllib.request.urlopen(req, timeout=300))
    if out.get("error"):
        raise RuntimeError(f"{action}: {out['error']}")
    return out["result"]


def apply(updates, chunk=400):
    """updates: list of (note dict from notesInfo, {field: value}). Returns how many notes were saved."""
    if not updates:
        return 0
    cids = [c for n, _ in updates for c in n["cards"]]
    before = {c["cardId"]: [c[k] for k in SCHED] for c in ac("cardsInfo", cards=cids)}
    for i in range(0, len(updates), chunk):
        part = updates[i:i + chunk]
        res = ac("multi", actions=[{"action": "updateNoteFields",
                                    "params": {"note": {"id": n["noteId"], "fields": f}}} for n, f in part])
        bad = [r for r in res if isinstance(r, dict) and r.get("error")]
        if bad:
            raise RuntimeError(f"{len(bad)} edits failed, first: {bad[0]['error']}")
    after = {c["cardId"]: [c[k] for k in SCHED] for c in ac("cardsInfo", cards=cids)}
    changed = [cid for cid in cids if before[cid] != after[cid]]
    assert not changed, f"scheduling changed on {len(changed)} cards!"
    return len(updates)
