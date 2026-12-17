# Jarvis outfits in VRoid: handoff (written 2026-11-05 ~1:45 AM)

**Goal (Alex):** real outfit changes for Jarvis (hoodie, scrubs, pajamas, etc.) that the AI can switch between automatically.

**Facts checked:**
- Her model is `client/characters/yuzuki/models/Yuzuki.vrm` under `D:\Projects\jarvis-avatar\helpers\`. It's "ユズキ" by Tovie, made in VRoid Studio and downloaded from VRoid Hub. The license allows modification, redistribution and commercial use.
- **VRoid Studio can't open a .vrm.** It only edits `.vroid` projects, and we don't have hers.
- Recolor outfits already work: `client/seasonal_hat.js` → `OUTFITS`. Parts are collar, blouse, skirt and shoes, plus `glasses: {frame, lens}` or `'off'`. Guide: `client/OUTFITS - how to dress Jarvis.md`.

**Plan Alex agreed to:**
1. Install VRoid Studio (free, Steam) on D:.
2. Alex turned on Computer use in Claude desktop on 11/5. Use it to drive VRoid Studio: ask access for VRoid Studio only, and screenshot often.
3. Rebuild a lookalike: black hair with long bangs/ponytail, blue eyes, pale skin. Her glasses are our own 3D add-on, so skip them in VRoid. Make 3–4 base outfits (current blouse+skirt look, scrubs, hoodie, pajamas) and export each as VRM 0.x into `client/characters/yuzuki/models/` (for example `Jarvis_scrubs.vrm`).
4. Add outfit switching to her page: `?model=`, voice ("Jarvis, wear the hoodie"), and a schedule. Keep recolors working on each model. The face/mouth fixes made to Yuzuki.vrm (see `Yuzuki_before_faces/mouth.vrm`) may need redoing on new models.
5. Later, optionally: a Blender script for push-button outfit swaps.

**Other loose ends in the old session:** the 3:00 AM alarm runs detached (`nap_alarm.ps1` → lights sunrise → disco → max flash), so it survives this session ending. The Alex message listener (`claude_listen.sh`) only runs inside a live Claude session, so a new session should re-arm it.
