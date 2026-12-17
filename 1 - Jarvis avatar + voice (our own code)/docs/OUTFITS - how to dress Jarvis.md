# 👗🎩 How to dress Jarvis: hats, outfits, backgrounds

Written 2026-10-30 for Alex ("so in the future it'd be easy and we could just make outfits really quick").
Everything lives in `client/`. Her page loads it automatically. A page reload shows the change (on the pad: tap ↻).

| What | File | Picked by |
|---|---|---|
| 🌙 Background (sky, moon, bats, snow…) | `seasonal.js` | the date (season) |
| 🎩 Hat | `seasonal_hat.js` → `HATS` | the same season |
| 👗 Clothes colors | `seasonal_hat.js` → `OUTFITS` + `OUTFIT_DAYS` | a date, or `?outfit=` |

## Test anything without waiting for the date (add to her page address)
- `?season=christmas` (or halloween / thanksgiving / newyear / off / auto): background **and** hat
- `?outfit=witchFull` tries an outfit, `?outfit=off` shows her normal clothes
- `?hat=off` / `?hat=on`; nudge the hat with `?hatY=0.155&hatZ=-0.005&hatS=1`
- `?nomic=1` opens a test copy that doesn't take over the real mic (use this when testing on the PC)

**Always check with a real screenshot of her page before saying it's done** (Alex's rule). The Claude browser pane: resize to 600×900, open `http://127.0.0.1:5173/?nomic=1&outfit=NAME`, wait ~8 s, zoom on her.


## ⭐ LESSONS LEARNED: read this first (Alex + Claude, night of 2026-11-05, building the pajamas)

**How Alex wants outfits tested** ("look at it from a good few angles, make it look cute"):
1. Check the **front first**; that's the view he sees all day. Then check the 3/4 views, side and back (`currentVrm.scene.rotation.y = base + angle`).
2. Take a real screenshot after **every** change. He spots stretched buttons, color mismatches and hair clipping instantly.
3. If the Claude browser pane says "WebGL context could not be created", it has blocked 3D after a heavy page. Use **headless Chrome with SwiftShader** (command in section 10) and read the PNG.

**What her model is made of** (Yuzuki.vrm, VRoid):
- The clothes are flat painted images (textures) wrapped on the body. Each part has its own image and its own stretch:
  - blouse 2048² at ~1900 px per meter of body
  - skirt 1024² at ~1200
  - legs (painted inside the BODY skin texture) at 1640×1320 px/m
- Every image is laid out **left | right around u = 0.5**. Front centers: blouse x 0.5 (neck V y 0.12 → hem y 0.37), skirt x 0.5 (waist y 0 → hem y 0.5).
- The body skin texture also holds her **stockings** (outer strips = legs), her **feet** (the middle panel u 0.24–0.76, v 0.59–0.78; NOT the thighs) and an **underlayer** that pokes through clothes at the chest.
- Find any region by extracting the texture from the VRM (Python: glTF JSON + bufferViews) and/or by checking which **vertex UVs** belong to a body height (e.g. y < 0.11 = feet). Don't guess from how the picture looks.

**Recipes that work:**
- Recolor:
  - **white** cloth: `{color, shade}` (multiplies)
  - **black** cloth: `{dark}` (repaints the dark pixels, keeps the folds)
  - the floral lace on the blouse: `plainCloth` (STYLE.lace=false)
- Hide a part: `{hide:true}` (collar, shoes). Switches for every device live in `STYLE` (lace / collar / buckle). Per-device toggles only affect that device.
- Patterns: `dots`, `placket` (seam + buttons; keep buttons away from stretched hems → `b1`; a single center seam looks best), `wool`.
- **Same size everywhere:** size patterns in METERS with the measured `PPM` per part. Better still for the knit: `worldWool` lays it out per triangle on the body (cylinders: torso, each leg, each arm; raglan diagonal at the shoulder).
- **Matching colors across parts:** set them, then **measure the rendered pixels** (median of a patch, skipping dots) and correct: hue via the target color, brightness via `boost` (material color ×). The same hex does NOT render the same on different textures.
- 3D add-ons (hat, glasses, slippers) are built from simple shapes and attached to a bone (head, foot). Fit them by changing numbers and **reloading**; re-attaching by hand in the console misplaces them.
- Fitting hats on this model: oval base (head is narrower side to side), fuller dome so hair doesn't poke out, sit low and tilted, and hide the ponytail (`setPonytail`) under hats.

**Mistakes not to repeat:**
- `ctx.filter = blur()` per shape on a 2048² texture **froze the PC**. Draw one small tile, blur it once, then `createPattern`.
- Using `Math.max(old, new)` on an expression (yawn `aa`) kept her mouth **stuck open**. SET values, and zero them at the end.
- A `// comment` pasted into the middle of a line silently commented out `world.add(...)`, so the Z's never appeared. Run `node --check` after every edit, and check that objects actually exist.
- Open cylinders tilted at joints leave **gaps**. Sweep one tube along a curve instead.
- Python `sed`/replace on code: always assert the match count is 1. Several edits tonight silently didn't apply.


### 🎩 Her head shape (for any hat), as measured on the nightcap
- The skull is **oval**: about 26% narrower side to side than front to back. Hats need an oval base (`OVAL = 0.26`, base radius ~0.11 m).
- Her **hair adds volume on top and at the front**. A thin cone lets tufts poke through, so use a full dome taper (`radius × (1−t)^0.6`).
- **Placement** relative to the head bone (world space, before attaching):
  - snug hat: up 0.108 m, forward −0.004 m, tilted back 0.16 rad
  - perched hats (witch/santa): up 0.155 m, tilted back 0.12 rad
  - Too high = floats like a halo; too low = the cuff sinks into her hair.
- The cuff should rest on her **forehead hairline**, with the bangs showing underneath.
- The **ponytail** (hair chains J_Sec_Hair1_10/11/12) sticks out of anything worn low. `setPonytail(vrm, false)` while the hat is on.
- Her base pose is a **T-pose** (arms straight out at y≈1.27), and her head bone is at y≈1.36 (model space). Shoulders are at |x|≈0.13.

### 🎨 Painting order on a texture (what runs first matters)
1. `plainCloth` (lace off) or `dark` recolor or `pants` repaint → sets the base color and keeps the folds.
2. `wool` (worldWool, laid out on the body) → texture on top of the color.
3. `dots` → sit on top of the knit.
4. `placket` (seam + buttons) → always last, so nothing covers the buttons.
5. Then the material `color` / `shade` / `boost` multiply the whole result. Use these to fine-tune brightness after measuring a render.
Everything paints with `source-atop`, so only existing cloth pixels change (see-through edges stay see-through).


### 🎛️ Every on/off toggle (cheat sheet)
| Part | For EVERY device (edit seasonal_hat.js) | One outfit only | One device / live test |
|---|---|---|---|
| Lace pattern on blouse | `STYLE.lace` (false = plain) | – | `?lace=on/off` · `jarvisLace(true/false)` (reloads) |
| Collar | `STYLE.collar` | `'Tops_01_CLOTH': { hide: true }` (pajamas) | `?collar=on/off` · `jarvisCollar(false)` |
| Belt buckle | `STYLE.buckle` (false = painted skirt color) | comes free with any `{ dark }` skirt recolor | – |
| Shoes | – | `'Shoes_01_CLOTH': { hide: true }` (+ `slippers: 0xHEX` for slippers) | – |
| Glasses | – | `glasses: 'off'` or `{ frame, lens, glow }` | `?glasses=off/on` (saved per device) |
| Ponytail | – | auto-off under the nightcap | `?ponytail=off/on` · `jarvisPonytail(false/true)` (live, no reload) |
| Hat | season picks it; nightcap at bedtime | – | `?hat=off/on` (saved per device) |
| Whole outfit | `OUTFIT_DAYS` / `OUTFIT_SEASONS` / `OUTFIT_MONTHS`; pajamas 10 PM–6 AM | – | `?outfit=NAME` / `?outfit=off` |
| Sleepy mode (yawns, Z's) | on at bedtime | – | `?sleepy=on` · `jarvisSleepy.off()` / `.yawn()` / `.bigYawn()` / `.z()` |
| 🌙 Night lighting (moonlit dim) | on with sleepy mode at bedtime | – | `jarvisSleepy.dim(0.85)` (0 = off, 1 = darkest) |

- **How hiding works:** a part is hidden by setting its material (and its "(Outline)" material) to `visible = false`. The ponytail is hidden by shrinking its 3 hair bone chains to 0.001. The buckle is hidden by repainting its light pixels in the skirt color.
- **Per-device settings** (`?x=` / `jarvisX()`) are saved in that browser's localStorage, so they DON'T carry to the iPad. To change it everywhere, edit `STYLE` or the outfit in seasonal_hat.js. Every page picks it up on its next reload.
- A new toggle = add a key to `STYLE` and a check in `dressOutfit()` (copy `collarOn()`), plus a `window.jarvis…` helper for live testing.

## 1. Add a hat
Hats are built from simple three.js shapes, so no downloads are needed. In `seasonal_hat.js`:
1. Write a function that returns a `THREE.Group`, like `witch()` or `santa()`. Units are meters: a hat is about 0.15 m wide.
   Shapes: `CylinderGeometry` (brim/crown), `ConeGeometry` (pointy top), `TorusGeometry` (fluffy rim), `SphereGeometry` (pom-pom), `BoxGeometry` (buckle).
   Colors: `mat(0xRRGGBB)`. Add `{ emissive: 0x... }` for a soft glow so it shows on dark backgrounds.
2. Add it to `HATS`, e.g. `{ halloween: witch, christmas: santa, ... }`. The key is the season name from `seasonal.js`.
3. It's attached to the **head bone**, so it follows every nod. The fit is set by `y` (height above the head bone, default 0.155).

## 2. Change clothes colors (an outfit)
Her clothes are separate **parts**, each with its own texture:

| Part (material name) | What it is |
|---|---|
| `Tops_01_CLOTH` | the collar |
| `Onepiece_00_CLOTH_0[13]` | the white blouse |
| `Bottoms_01_CLOTH` | the black skirt (and belt) |
| `Shoes_01_CLOTH` | the shoes |

Two ways to color a part:
- `{ color, shade }`: **multiplies** the texture. Great for WHITE cloth (white × purple = purple). It does nothing to black cloth.
  `shade` is the color of the shadowed side, so make it a darker version of `color`.
- `{ dark: 0xRRGGBB }`: **repaints the near-black pixels** of that part's texture (keeps the fold shading). Use it for the black skirt.

Add an outfit to `OUTFITS`:
```js
witchFull: { 'Tops_01_CLOTH': { color: 0xb07cf0, shade: 0x5b3399 },        // purple collar
             'Onepiece_00_CLOTH_0[13]': { color: 0x8a5cd0, shade: 0x3c1f66 }, // purple blouse
             'Bottoms_01_CLOTH': { dark: 0x5a2a99 } },                       // purple skirt
```
Choose when it's worn:
- **A whole season:** `OUTFIT_SEASONS = { halloween: 'halloweenWitch', christmas: 'santa' }` (same season dates as the hats/backgrounds).
- **One day only:** `OUTFIT_DAYS = { '12-25': 'santa' }` (MM-DD). It switches itself off the next day. Days beat seasons.

Saved presets:
- 🧙‍♀️ **`halloweenWitch`**: purple collar + blouse + skirt, with the purple witch hat. Worn all Halloween season (Alex: "very Halloween-y, keep it as long as you keep this costume on"). Checked by screenshot 10/30.
- `witch`: purple top, black skirt.
Idea list: `santa` (red blouse via color, keep the black skirt), `scrubs` (teal blouse + teal skirt via dark), `army` (olive blouse, dark green skirt).

## 3. Background per season
`seasonal.js` → `SEASONS`: each has a CSS `bg` gradient, emoji `bits` and a motion (`fall` / `float`). Dates are set in `pickSeason()`.

## How to find a new part's name (if her model changes)
In her page's console: `currentVrm.scene.traverse(o => o.isMesh && console.log(o.material.name))`.
Then color one part with a loud test color, reload, and screenshot to see which piece changed.

## 4. Glasses + shoes in an outfit (added 2026-11-05)
- **Glasses:** add `glasses: { frame: 0xRRGGBB, glow: 0xRRGGBB, lens: 0xRRGGBB }` to an outfit to recolor her rose-gold frames and lens tint, or `glasses: 'off'` to hide them for that outfit. Off everywhere on one device: `?glasses=off` (saved in that device's localStorage), back with `?glasses=on`.
- **Shoes:** `'Shoes_01_CLOTH': { dark: 0xRRGGBB }` repaints the black shoes (checked: the texture recolors; the default camera crops at the knees, so you can't see them in a normal screenshot).
- 🪩 **`disco`** (11/5): hot pink blouse, electric-cyan collar + glasses, violet skirt, hot pink shoes. It's worn on 11-05 through OUTFIT_DAYS, and checked by screenshot.

## 5. Patterns (polka dots), added 2026-11-05 for the pajamas
Any part can get **dots painted right onto its texture**:
```js
'Onepiece_00_CLOTH_0[13]': { color: 0xffffff, shade: 0x8090b0, dots: { base: '#9cc6ff', color: '#fffaf0', n: 900, r: 5 } }
```
- `base` tints the cloth *inside the texture*. Use it instead of `color`, and set `color: 0xffffff`; otherwise the color multiply also tints the dots and they vanish.
- `color` = dot color, `n` = how many dots, `r` = dot radius (pixels per 1024 px of texture). Small and many (n 900, r 5) looks like real fabric. Big ones (r 13) come out blotchy, because the texture is stretched unevenly over her body.
- The dots are seeded, so they stay in the same place on every reload.
- The same trick (draw on the texture canvas with `source-atop`) works for **stripes, stars, plaid** etc. Add a painter next to `paintDots()` in `seasonal_hat.js`.

## 6. Time-of-day outfits
`dressOutfit()` picks **`pajamas` from 10 PM to 6 AM** (before day/season outfits). The 🌙 pajamas outfit is a sky-blue top with cream polka dots, a cream collar, navy bottoms, lavender slippers and **no glasses**. Checked by screenshot 11/5. The outfit is picked when her page loads, so a reload switches it.
- 😴 **Nightcap** (11/5): `nightcap()` in seasonal_hat.js. It's a floppy sky-blue cap with cream dots, a fluffy cuff and a pom-pom drooping to her left, one seamless tapered tube swept along a Bezier curve (separate tilted pieces left gaps). It sits snug: scale 0.88, y 0.14 (other hats: 1, 0.155). It **replaces the seasonal hat at bedtime** (10 PM–6 AM, or `?outfit=pajamas`), so it always goes with the pajamas. Checked by screenshot.

### Nightcap fit + ponytail (final, 11/5, checked from front / 3/4 / side / back)
- **Shape:** one swept tube. The base is an **oval** (`OVAL = 0.26`: narrower side to side, like her head), radius `r0 = 0.11` with a full dome taper `pow(1-t, 0.6)` so it covers her hair. The tip flops to her left/back with a pom-pom.
- **Fit:** scale 1.0, y 0.108, z -0.004, tilt (-0.16, 0, 0.06). The cuff sits on her forehead hairline and the bangs show under it.
- **Ponytail:** `setPonytail(vrm, on)` shrinks hair chains J_Sec_Hair1_10/11/12 (the ponytail). It's **auto-off while the nightcap is on**, because it poked through the cap. Live: `jarvisPonytail(false)`. URL: `?ponytail=off` / `on`.
- **How to test a hat properly** (Alex: "look at it from a good few angles"): in the test page, `currentVrm.scene.position.y = -0.1` brings the hat into frame, then set `currentVrm.scene.rotation.y = base + angle` (0, ±0.7, ±1.4, π) and take a full screenshot at each. The front matters most; it's the side Alex sees. Change numbers in code and reload; live re-attaching the hat by hand misplaces it.

## 7. Style switches: lace, collar, buckle (11/5)
`export const STYLE = { lace: false, collar: true, buckle: false }` in seasonal_hat.js = **the default for every device** (edit it here; per-device localStorage only stays on that one device, e.g. the iPad).
- **lace:false**: `plainCloth()` paints the blouse one flat color (the floral lace base pattern is gone), so outfit colors and dots look clean. Per device: `?lace=on/off` or `jarvisLace(true/false)`.
- **collar**: hides the collar part (`Tops_01_CLOTH` → material.visible=false). The blouse becomes a neat high-neck top with a small ruffle. Per device: `?collar=off/on`, `jarvisCollar(false)`.
- **buckle:false**: `recolorDark(m, hex, false)` repaints the light (silver) buckle pixels in the skirt color too, so belt and buckle blend in. It works on outfit skirts and on her plain black skirt.
All three were checked by screenshot (pajamas + normal outfit).
- **Per-outfit hide:** `'Tops_01_CLOTH': { hide: true }` in an outfit means that part (and its outline) isn't worn. The pajamas use it: no collar (Alex 11/5).
- 🔘 **Button placket** (11/5, for the nightgown): `placket: { x, y0, y1, n }` paints a seam line, edges and n round cream buttons down texture column x from row y0 to y1 (`paintPlacket()`). Texture maps, checked by extracting them from Yuzuki.vrm:
  - Blouse (2048²): the front center is **x 0.5**, from the neck V (y≈0.12) to the hem (y≈0.37).
  - Skirt (1024²): the front center is **x 0.5**, from the waistband (y 0) to the hem (y≈0.5); the belt is at y≈0.08.
- 🌙 **Nightgown:** the pajamas skirt = `dark: 0xa4cdff` (same blue, keeps the folds) + dots `r 6.5` (the skirt texture is half the resolution, so its dots need a bigger r) + a placket. Top and bottom read as one gown. Checked by screenshot.
- 🧶 **Wool / knit texture** (11/5): add `wool: true` to any part. `woolOn(ctx, W, H, k)` paints rows of tiny knit "V" stitches and soft fuzz over the cloth. It runs after the dark/plain recolor and before dots, so the dots sit on top. The nightcap canvas uses it too (`woolOn(x, 128, 128, 0.35)`).
- **Cap color = gown color:** the cap's CanvasTexture must be `colorSpace = SRGBColorSpace` with no emissive. Otherwise it renders a different shade of blue.
- **Placket `b1`:** the buttons stop at b1 while the seam runs to y1. The nightgown skirt seam goes to the hem (0.53) with 3 buttons above 0.36, because a button near the hem gets stretched.
Other patterns (stripes, plaid, stars) = write a painter like woolOn/paintDots and call it from the part loop in dressOutfit().

## 8. 😴 Sleepy mode (11/5), on at bedtime with the pajamas, or `?sleepy=on`
`startSleepy(vrm)` in seasonal_hat.js. app.js calls `window.__preVrmUpdate(dt)` right after animationMgr.update (before vrm.update), so sleepy mode gets the last word on face and neck.
- Droopy eyes: her own tuned **`sleepy`** expression at ~0.8 (0.3 while talking).
- Yawns every 25–45 s, alternating:
  - (a) the **real Yawn.fbx move**: the same one as the "take a break" yawn, triggered via `window.__avatarMsg` with the sleepy face, then the yawn face at 3.6 s. Sleepy mode stays hands-off for 8 s.
  - (b) a quick face-only yawn: `aa` + head tipped back.
  - Lesson: SET `aa` (never Math.max with its own old value) and zero it at the end. Otherwise her mouth stays open.
- 💤 Z z z sprites every 7–11 s, starting by the left side of her head and drifting up.
- Live test: `jarvisSleepy.yawn()`, `.bigYawn()`, `.z()`, `.off()`.
- Placket side lines are now optional (`edges: true`). The pajamas use a single center seam, because the skirt stretch made 3 lines look weird.

## 9. Pants + slippers (11/5)
- **Stockings → pants:** her tights are painted INTO the body skin texture (`Body_00_SKIN`, 2048²). The legs are the outer strips u<0.245 / u>0.755 at v>0.54, plus the thigh panel 0.24–0.76 at v 0.56–0.8. `pants: { color, wool, dots }` on `Body_00_SKIN` repaints only the darker stocking pixels (skin stays skin). Dots and knit are masked to the pants only.
- **Underlayer:** the body texture also has an underlayer (chest v 0.2–0.36, hips v 0.44–0.62) that pokes through clothes at the chest. `pants` repaints its red/dark pixels in flat gown color, so the clipping blends in.
- **Slippers:** `slippers: 0xHEX` in an outfit plus `'Shoes_01_CLOTH': { hide: true }` gives fuzzy slippers from `addSlippers()`: a puffy body, a cream sole, a fluffy ankle cuff and a pom-pom, aimed foot→toes bone and attached to the foot bone.
- **To see her feet in a test:** `currentVrm.scene.position.y = 1.15` (the camera frames her upper body).

- ⚠️ Body texture: the middle panel u 0.24–0.76, v 0.59–0.78 is her **FEET** (checked by vertex UVs, y<0.11), not thighs. `pants` paints the feet her own skin tone (sampled from the belly) = barefoot in slippers; `bareFeet:false` to skip.
- 🧶 woolOn v2 (11/5, from Alex's reference photo of soft cream knit): chunky rounded stitch loops with light/shadow + slight blur + fine fuzzy fibers, instead of thin V lines.
- ⚠️ **Performance lesson (11/5):** never use `ctx.filter = blur()` per shape on 2048² textures. It froze the page and maxed out the PC. Draw ONE small tile (blurred once) and fill with `createPattern(tile, 'repeat')`, like `woolTile()` does.
- **Testing when the Claude browser pane blocks WebGL** (after a page crash it refuses "WebGL context"): use headless Chrome with software GL:
  `chrome --headless=new --enable-unsafe-swiftshader --use-angle=swiftshader --user-data-dir=<scratch> --window-size=600,900 --force-device-scale-factor=3 --virtual-time-budget=40000 --screenshot=out.png "http://127.0.0.1:5173/?nomic=1&outfit=pajamas"`

## 10. 📏 Same pattern size everywhere (11/5)
Each clothing texture covers her body at a different density, so a pattern sized in pixels comes out bigger or smaller per part.
- **Fix:** `PPM` in seasonal_hat.js = texture pixels per METER [along u, along v] for each part:
  - blouse (Onepiece_03): 1896 / 1877
  - cuffs (Onepiece_01): 908
  - skirt: 1192 / 1177
  - legs on Body_SKIN: 1642 / 1316
  - These were measured from the VRM: per-triangle dPos/dUV, area-weighted. Re-measure for a new model (Python snippet in this session's history).
- Patterns are sized in meters: knit stitch `STITCH_M` = 11 mm (the tile pattern is scaled via `pattern.setTransform`), dots `DOT_R_M` = 3.6 mm radius drawn as ellipses (undoing the stretch), density `DOTS_PER_M2` = 850.
- `woolOn(..., ppm)` and `dotsOn()` use this automatically for any part listed in PPM.
- 🪞 **Symmetric patterns (11/5):** all her clothing textures are laid out left|right around u = 0.5. `dotsOn()` places each dot on the left half and mirrors a twin at 1−u. The knit tile has no jitter and mirrored fuzz, and its middle is aligned to u = 0.5, so the knit mirrors too.
- 🧶 **Knit laid out on the BODY (11/5, final):** `worldWool(ctx, W, H, mesh, material, keep, strength, legs)` maps every triangle's texture pixels to body coordinates and fills it with the knit tile at a fixed real size, so curves (chest!) don't squeeze the stitches.
  - Torso/skirt use one cylinder around the body (arc length, height). Legs use one per leg. Sleeves and shoulders (T-pose: |x|>0.125, y>1.18) use a cylinder around each arm, so the rows wrap the sleeve.
  - It's called from `woolCloth(m, o)` and from `legsToPants` (keep = leg UV strips). It falls back to the flat-texture `woolOn()` if the mesh is missing.
  - Takes ~1–2 s at page load. Checked with headless Chrome.
- Dots are back to **random** (Alex liked them random); only the knit is uniform.
- 👕 **Raglan shoulders (11/5):** the sleeve knit starts along a DIAGONAL seam from the collar (|x| 0.055, y 1.40) to the armpit (|x| 0.135, y 1.17), judged per triangle centre, like a real raglan sweater. Rows follow the arm outside the line and go around the body inside it.

- 🌙 **Night lighting (11/5):** a `#nightDim` CSS layer (multiply blend, moonlit-blue radial gradient, z 849 = under the buttons) is added by sleepy mode. It's CSS, not the three.js lights, because `overlay/stageLights.js` restores the lights' saved intensities after every reaction effect. Checked by headless screenshot.

## 11. 🔋 Low-power mode when the PC is idle (11/5)
- The server (`server/routes/puppet.py`, `_low_power_loop`) reads Windows' last-input time (GetLastInputInfo) every 5 s. After **5 min** with no mouse/keyboard it broadcasts `{type:'low_power', on:true}`, and `on:false` the moment the PC is touched again (it also re-sends every 60 s for newly opened pages).
- The PC's own avatar page (127.0.0.1 only; the iPad ignores it) then renders at **~12 fps and 55% sharpness** (`window.setLowPower`). This cuts graphics-card work a lot. A minimized or hidden window already costs ~0, because Chrome pauses it.
- Check it: `GET http://127.0.0.1:8100/pc_idle` → `{idle_s, low_power, after_s}`. Test the look: `?lowpower=1`. Change the delay with `PC_IDLE_LOW_S`.

## 12. 🏋️ Gym outfit (11/11)
Alex: "take the shorts you had for the opp lab thing but make the top part of the shorts blend in so it looks nicer, then make her like a sports bra so we can do like exercise". Worn **only with `?outfit=gym`** (not in OUTFIT_DAYS / seasons / months; the default and pajama times are unchanged).
- **Top = her blouse, restyled** (not removed: the skin under it has holes and painted lingerie). `sport: { base, accent, band, hem, cuff }` on `Onepiece_00_CLOTH_0[13]` → `sportTop()` paints it flat charcoal `#3a3d46`, then teal `#2fd0c0` trim:
  - underbust band = body height y 1.105–1.13 m, cuffs = |x| 0.47–0.52 m. These are laid out on the BODY by `worldBand()`: each triangle's UV triangle is clipped to the band (linear per triangle), so the bands stay level all the way round.
  - hem piping (`hem: 0.006` of the texture height) traced along the blouse's real bottom edge.
  - Collar hidden (`Tops_01_CLOTH: {hide:true}`); lace already off (STYLE.lace=false).
- ⚠️ **The blouse is longer in 3D than it looks.** Its UVs run past v 0.37, but the texture is see-through there (it was tucked into the skirt). So the visible hem is the alpha edge at the waist (y≈1.05 front). The see-through part also has **stray buttons** painted on it, and they showed as dots on the shorts. `sportTop` erases everything under the traced hem (median-smoothed per column).
- **Shorts = `addGymShorts(vrm, color, opt)`**, ported from motion_lab.html `addShorts()`, but **only the skinned "paint" layer**: a copy of her own skin triangles (bind-space y from hem−6 cm up to chest+2 cm, |x|<0.2), pushed out along the normal.
  - The lab's rigid **leg tubes are gone**. Their open top rims stuck out at the hip as the hard edge, and they don't bend with the hip in squats.
  - Push 2.5 mm at the waist (hugs, sits under the blouse hem), growing to +6 mm at the hem (slight flare, `opt.flare`).
  - The hem is cut in the fragment shader (`discard` below bind-space y), so it's a clean line, not triangle steps. It sits 0.215 m below the hip joint (`opt.inseam`), curving up 3 cm on the outer thigh (`opt.slit`).
  - DoubleSide, so the leg opening isn't see-through. The lab's gluteal-cleft fill (`aPush`) is kept.
  - Teal side stripe down the outer seam (`opt.stripe`, `null` = off). It's a shader mix on bind-space z/x, so it's 3D-correct.
- **Blend at the top:** the shorts' top edge is never seen. It runs up under the top, and the top's hem piping sits on the shorts like a real shirt hem. No step, no seam.
- `'Body_00_SKIN': { under: hex }` → `bodyUnder()` paints the red underlayer at the chest (it pokes through clothes) in the top color. `'Bottoms_01_CLOTH': {hide:true}` = no skirt. Shoes `{dark: 0xf2f2f2}` = white (they're still her heeled shoes, recolored, not sneakers).
- Console: `jarvisShorts` (the mesh). Re-measure numbers if her model changes.

**Lessons (11/11):**
- **Shorter shorts show her stockings' lace tops.** The thigh-high lace band is painted in the skin texture just above mid-thigh. An inseam of 0.16 showed it, so stay ≥ 0.21.
- **Painted black (0x141418) rendered #0f0f12**, darker than the background (#151621), so the shorts read as a flat silhouette. With 0x2a2c33 they render ~#212329 (measured) and show their shape.
- **Hairline cracks (light dashes) on a pushed skin copy** come from UV-seam vertices: same position, different normals, so they push apart. Fix: weld normals per position before pushing (done in addGymShorts).
- **Avoid Python text-mode writes on CRLF files.** They turn CRLF into LF. Write with `newline='\r\n'` (seasonal_hat.js is CRLF).
- **Headless test with rotation:** headless Chrome + `--remote-debugging-port`, then over CDP: `Runtime.evaluate` to set `currentVrm.scene.rotation.y` / `position.y`, then `Page.captureScreenshot` (with `clip` for zooms).
  - Mute the test page first (`localStorage jarvis.muted=1` via `Page.addScriptToEvaluateOnNewDocument`) so it never posts subtitles to the pad.
  - Script: Claude scratchpad `shoot.mjs`. Her idle animation keeps playing, so arm poses differ shot to shot (a free check that the shorts follow the hips).
- Screenshots: `client/gym_outfit_shots/` (front, 3/4, side, back 3/4, back, full-length front/3/4/back, zooms on waistband front/side/back and the top).

## 🦃 Pilgrim hat (11/15)
`pilgrim()` in seasonal_hat.js, worn 11/15–11/30 (`thanksgiving` season in seasonal.js → `HATS.thanksgiving`). Rebuilt with the nightcap lessons:
- **Shape:** espresso-brown felt (soft painted gradient + speckle texture, not flat brown). Crown = one `LatheGeometry` (tall, tapered, nearly flat top with a rounded edge), **oval** (`OVAL = 0.26`, base r 0.122 front-to-back). Brim = a closed profile spun round (real thickness + slightly upturned edge), r 0.167, a bit rounder than the crown (`1 − OVAL×0.6`).
- **Trim:** burgundy band (her autumn blouse color), mustard-gold buckle that's a real frame with a hole + prong (ExtrudeGeometry), and a 🍁 sprig of 3 leaves (orange / mustard / burgundy) tucked in the band ~40° to her left so it shows from the front.
- **Anime outline:** thin dark shells made by pushing the lathe *profile* out along its 2D normal (`offset()`), so there's no seam crack. ⚠️ The brim profile winds the other way, so its shell needs `FrontSide` (with BackSide it drew a thick black rim).
- **Per-hat fit:** a hat can now set `g.userData.fit = { s, y, z, rot, ponytail }` and `addSeasonHat()` uses it (other hats keep the old 0.155 fit). Pilgrim: y 0.105, z −0.006, rot (−0.2, 0, 0.07), `ponytail: false` → ponytail tucked away (`?ponytail=on` keeps it).
- **Hair check, not guesswork:** `client/pilgrim_hat_shots/hair_poke_probe.js` (paste into the test page over CDP) runs in the test page: it skins every HAIR vertex (`getVertexPosition`), moves it into the hat's space and counts any outside the crown (`hat.userData.crownR(y)`). v1 (r 0.114, tilt −0.14) had 108 strands poking through the brim at the front; the final fit has 0.
- **Buckle:** the camera is below the hat, so the upturned front brim hides the bottom of the band. Keep the band at y 0.014–0.05 and the buckle a little above its middle.
- The daytime model right now is the **gym VRM** (`MODEL_DEFAULT`), so the hat was checked on both: gym (default) and `?model=current&outfit=autumn`. Screenshots: `client/pilgrim_hat_shots/` (gym_* and autumn_*: front, q34, q34r, side, back34, back, zooms, sheet; plus before_gym_front).
- Note: seasonal_hat.js is actually **LF** now (checked 11/15: 0 CRLF in the file and in its backups), not CRLF. Keep whatever it has; write in binary mode.

## 🍂 Autumn dress v2 (11/15): the striped sundress, in fall colours
Alex: "back in her dress, more fall colours" (= the striped halter **sundress**, his pick #2 on 11/11), then "a bit too revealing on top" → a shirt underneath.
- **It's a model, not an outfit:** `characters/yuzuki/models/Yuzuki_v2_sundress.vrm`, built by `build_v2_base.py v2_3_mouth.vrm Yuzuki.vrm Yuzuki_v2_sundress.vrm --sundress --fall` (see BUILD.txt step 6). `config.js`: `MODELS.sundress`, **`MODEL_DEFAULT = 'sundress'`** (was 'gym'). 10 PM-6 AM it switches to `current` for the pajamas, like the gym model did. Undo: `MODEL_DEFAULT = 'gym'` or `'current'`, or one device with `?model=current` (saved per device in `jarvis.model`).
- Same face, mouth, moods and hair as now (v2 pipeline: sundress body → shrink_bust_v2 → tune_expressions → bake_mouth, Jarvis's hair copied in). The pilgrim hat fits unchanged.
- **Palette** (baked into the textures): stripes rust `#c9582a`, mustard `#dca33a`, chocolate `#3b2216` on cream `#f3e2c0`; petticoat cream `#f6ead2`; sandal straps brown `#6b3f22` (cork wedge kept); under-top mustard `#d9a03a` (renders ~#d6983a, same as the hat buckle); tights chocolate `#4a2c1e`. Hat unchanged (espresso felt, burgundy band, mustard buckle).
- **Dress parts are renamed `Part_sundress_*`** (Dress / Petticoat / Sandals / Bracelet). Her blouse regexes (`Tops_01_CLOTH` = the collar!) would otherwise hit the dress: `?collar=off` would hide it and `OUTFITS.autumn` would tint it. `dressOutfit()` sees `Part_sundress` and skips date/season outfits (returns 'sundress'); `?outfit=NAME` still forces one.
**Lessons:**
- **The under-top is painted on the body skin, not a transplanted blouse.** The dress was made on this exact body, so painting the skin can't poke through anything. Each texture pixel gets its bind-pose 3D position (rasterise every skin triangle with barycentrics) → top = everything below the mock neck (y < 1.338) except the hands (|x| > 0.503 in T-pose), tights = y < 0.90 (hidden under the dress). Ribbed cuffs + neck band = slightly darker with fine lines.
- **Paint it FLAT.** Multiplying by the skin's own shading kept the painted chest/abs detail (it looked like a body suit with anatomy). Flat colour + flattened normal map under the painted area; toon shading does the rest.
- **Colour pick, measured on her real orange sky:** cream read like skin; rust blended into the background; chocolate was heavy next to the brown hat; **mustard pops** and matches the buckle. Variants: `client/sundress_shots/undertop_color_variants.png`, `alt_rust_top_front.png`.
- **Skirt springs flung the skirt up** (it showed her underwear) after the test's instant 1.4 rad turns and a 10 cm position jump. Skirt stiffness 0.5→1.6, drag 0.05→0.45 (sleeves 1.2 / 0.35): it now stays down even 0.4 s after an instant turn (`fling_test.png`). Wait ≥2.5 s after each rotation before a test screenshot.
- `build_v2_base.py`'s "paint skin that pokes through the blouse" step is OFF for the sundress: near the halter edges it painted visible patches.
- The headless shots hide all page UI, which also hides the season sky. Take one shot with the UI shown (`live_bg_front.png`) to judge colours against the real background.
- Screenshots: `client/sundress_shots/` (front, q34, q34r, side, back34, back, hat_*, full_*, feet, zoom_neck_*, live_bg_*, CONTACT_SHEET_autumn_sundress.png).

## 🧭 Process lessons from 11/15 (read before ANY outfit request)
- **Check the wardrobe first.** Before saying "she doesn't have that", look in `characters/yuzuki/outfits_src/CATALOG.md` + `CATALOG.png`: 7 official outfits (striped sundress, qipao dress, office blazer, training wear, casual crop + denim, bunny, her current blouse). On 11/15 Claude said "she has no real dress" and was wrong: the sundress (Alex's pick #2) was right there.
- **"Her dress" = the striped sundress**, not the blouse + skirt `current` model. Ask yourself which MODEL a request needs (`config.js` MODELS: current / v2 / gym / sundress) before tweaking colours on the wrong one.
- **Modest by default, and check the TOP too.** Alex said the halter sundress alone was "a bit too revealing on top". Every new look needs shoulders, chest and back covered (an under-top or sleeves) and a skirt that can't fling up. Check front, 3/4, side and back, plus a neck/shoulder zoom, before showing him.
- **New look = new model file** when the clothes are real meshes from another VRM. Recolouring via `OUTFITS` only works for parts she already wears. Rename transplanted parts (`Part_<outfit>_*`) so the old material regexes can't grab them.
- **Judge colours on her real background** (the season sky), not the dark test backdrop, and compare 2-3 variants side by side.
- **One contact sheet → Claude looks at it → then Alex.** Never tell him "done" from an agent's report alone (see the Claude memory "Test UI before handoff").
- **Per-device override:** `?model=` saves `jarvis.model` in that browser and beats `MODEL_DEFAULT`. When a default changes, tell him which device may need `?model=<name>` once.

## 💼 Office blazer (11/19, Alex: "put jarvis in a professional attire", OPP final day)
- **Model:** `characters/yuzuki/models/Yuzuki_office.vrm` = her live `Yuzuki.vrm` (white blouse + collar + black skirt + tights + loafers) + the official black blazer, transplanted:
  `python shrink_bust_v2.py ../outfits_src/office_suit_blazer.vrm ../outfits_src/office_suit_blazer_bustfit.vrm 0.82 0.85 0.65` then
  `python add_parts.py Yuzuki.vrm Yuzuki_office.vrm "../outfits_src/office_suit_blazer_bustfit.vrm::N00_007_02_Tops_01_CLOTH"` (renamed `Part_office_suit_blazer_bustfit_*`).
- `config.js`: `MODELS.office`, `MODEL_DEFAULT = 'office'` (was 'gym'); 10 PM-6 AM → `current` for pajamas. Undo: `MODEL_DEFAULT = 'gym'` (backup `config.js.bak-1119pro`).
- `seasonal_hat.js`: `Part_office` → outfit `office` (no date/season recolour) and **no seasonal hat**. `OUTFITS.office` paints her blouse dark (`band` y 0.3–1.17) because it poked through the blazer at the waist as white jagged patches. Backup `seasonal_hat.js.bak-1119pro`.
- **Back fix (11/19, Alex's back screenshot):** the blouse also poked through mid-back + by the armpits. `OUTFITS.office` now uses `officeBlouse()`: the whole blouse is painted dark, then white again only in the front V (Y>1.17, front = -Z, |X| < 0.075 widening upward), around the neck under the collar (Y>1.29, |X|<0.12, Z<0.02) and the cuffs (bind-pose |X|>0.47). Backup `seasonal_hat.js.bak-1119back`.
- **Lesson:** check the BACK + both sides before calling an outfit done (the front-only check missed the back poke-through).
- Screenshots: `client/office_shots/` final_front, final_back, final_back34_left/right, final_side, final_idle_front34 (+ front/front2 = early front-only).
