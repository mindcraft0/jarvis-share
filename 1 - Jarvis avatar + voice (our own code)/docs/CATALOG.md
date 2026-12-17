# Yuzuki official outfits: catalog for Jarvis (11/11)

These are 7 official outfit versions of the same model, all ユズキ by Tovie, from VRoid Hub.
- **Licence** (from each file's VRM meta): allowed for Everyone; licenseName Other, which links to VRoid Hub's own licence page. The meta fields themselves don't spell out modification/redistribution. That permission comes from the coordinator's note, not from a check of the linked page.
- **Originals** are still in `C:\Users\YOU\Downloads\`. The copies here are renamed by what's in them.
- **Sheet:** `CATALOG.png`. Each picture is also saved on its own (400×600) in `catalog_shots/` as `<file>__<view or part>.png`, plus `TRANSPLANT__*.png`.
- **Test page:** `client/outfit_lab.html?vrm=<path>`. It's standalone: no mic, no server, not her live page. From the console: `lab.load()`, `lab.view(rotY, y, dist)`, `lab.only(/mat/)`, `lab.transplant(srcUrl, /mat/)`.

## File → outfit

| Copy (outfits_src/) | Original in Downloads | Outfit |
|---|---|---|
| `casual_crop_denim.vrm` | 13910313200838877.vrm | blonde; striped crop tee, denim shorts, white high-tops, **heart sunglasses** (on her head), black wrist strap |
| `office_suit_blazer.vrm` | 2290888234298164700.vrm | black **blazer** over a lace blouse, pencil skirt, loafers |
| `training_wear.vrm` | 3332800028718099231.vrm | **sports bra / halter zip training top**, gym shorts, black/white trainers, wrist strap, hair ribbon |
| `bunny_costume.vrm` | 3506148173468481508.vrm | blonde; bunny costume with **white wrist cuffs**, bow tie, platform heels, ears |
| `striped_sundress.vrm` | 4792544619609166476.vrm | striped halter **sundress** + petticoat, white wedge sandals, bracelet |
| `qipao_dress.vrm` | 5541865590287132115.vrm | blonde; floral **qipao** with sheer sleeves, arm wraps, red ankle-strap heels, flower clip |
| `office_blouse_current.vrm` | 9126915455262832345.vrm | **Jarvis's current clothes**: byte-identical to `models/Yuzuki_original.vrm` |

`training_wear_bustfit.vrm` is derived from `training_wear.vrm`: I ran `models/shrink_bust_v2.py` on it with Jarvis's numbers (0.82 0.85 0.65), so its top fits her smaller chest.

## Alex's picks: where each one is
| # | Piece | File | Part (material) | Notes |
|---|---|---|---|---|
| 1 | Nice shoes | candidates: `casual_crop_denim.vrm` white high-tops `N00_006_01_Shoes_01_CLOTH` (**tested on Jarvis: fits**); `training_wear.vrm` trainers `N00_004_01_Shoes_01_CLOTH`; `striped_sundress.vrm` wedge sandals; `qipao_dress.vrm` red heels; `bunny_costume.vrm` platform heels | | **Ask Alex which.** The heels come from files whose body is lifted 1–2 cm (bunny +2.1, qipao +1.1), so on Jarvis they'd sink about that much into the floor unless she is raised too. |
| 2 | Nice dress | `striped_sundress.vrm` (or `qipao_dress.vrm`) | sundress `N00_002_01_Tops_01_CLOTH_01` + petticoat `_02`; qipao `N00_002_04_Tops_01_CLOTH` | Has skirt/sleeve spring bones that Jarvis doesn't have (see below). |
| 3 | Sports bra / training top | `training_wear.vrm` | `N00_010_01_Onepiece_00_CLOTH_01` | Athletic wear. Per the modest rule, pair it with an over-layer. **No file has a training jacket.** The only over-layers are the **blazer** (`office_suit_blazer.vrm`, `N00_007_02_Tops_01_CLOTH`) and the **striped crop tee** (`casual_crop_denim.vrm`, `N00_003_01_Tops_01_CLOTH`). The crop tee is the sportier one to wear over it. |
| 4 | Wristbands / sweatbands | `bunny_costume.vrm` | `N00_010_01_Onepiece_00_CLOTH_05` (white cuffs, both wrists) | Most likely "the sweat things": white terry-looking cuffs. **Tested on Jarvis: fits.** Also: a thin black strap on the right wrist (`casual_crop_denim` `Onepiece_00_CLOTH_02`, `training_wear` `Onepiece_00_CLOTH_03`), white arm wraps (`qipao_dress` `Onepiece_00_CLOTH`), a bracelet (`striped_sundress` `Onepiece_00_CLOTH`). |
| 5 | Cool tank top | probably `training_wear.vrm` | same halter zip top as #3 | It's the only sleeveless top. If Alex means a different one, the striped crop tee is the other casual top. **Ask Alex.** |
| 6 | Sunglasses | `casual_crop_denim.vrm` | `Accessory_GlassesLowFrame_01_MATCAP` + `Accessory_GlassesLowLens_01_MATCAP` | Heart-shaped, worn pushed up on the head. Bound to an extra bone `J_Opt_C_Glasses_01` (under the head). **Tested on Jarvis: fits.** |

## Parts per file
All clothes and accessories are SkinnedMeshes inside the "Body (merged)" mesh, bound to the standard VRoid skeleton (J_Bip_* + J_Sec_*). Hair accessories sit in the "Hair" mesh as extra `Hair_00_HAIR_0x` materials. Triangle counts are in brackets.

- **casual_crop_denim**:
  - Tops_01 striped crop tee [626]; Onepiece_00_CLOTH_01 denim shorts [464]; Shoes_01 white high-tops [724]
  - Accessory_GlassesLowFrame [220] + Lens [78] (heart sunglasses, bone J_Opt_C_Glasses_01); Onepiece_00_CLOTH_02 black wrist strap [58]
  - HAIR_03 earrings, HAIR_04 scrunchie. Blonde hair.
- **office_suit_blazer**: Tops_01 blazer [2616], Onepiece_00_CLOTH_02 lace blouse [3052], Bottoms_01 pencil skirt + belt [534], Shoes_01 loafers [540]. Coat-tail spring bones (same names as Jarvis's).
- **training_wear**:
  - Onepiece_00_CLOTH_01 sports bra / halter zip top [984], _02 gym shorts [662], _03 wrist strap [58], Shoes_01 trainers [712]
  - HAIR_03 white ribbon (on extra hair-chain bones J_Sec_Hair*_13–18)
  - Body skin has no holes.
- **bunny_costume**:
  - Onepiece_00_CLOTH_01 bodysuit [986], _02 lapels [202], _03 white ruffle [243], _04 tail-coat back [232], _05 **white wrist cuffs** [316]
  - Accessory_Tie bow tie [214], Tops_01 white collar [334], Shoes_01 platform heels [646]
  - HAIR_04 ring, _05 bunny-ear headband, _06 ear lining, _07 earrings
  - Heels lift the body +2.1 cm.
- **striped_sundress**:
  - Tops_01_CLOTH_01 sundress [1096], _02 petticoat [518], Shoes_01 wedge sandals [334], Onepiece_00_CLOTH bracelet [64]
  - HAIR_03 ribbon, HAIR_04 earrings
  - Skirt + sleeve spring bones (88 bones Jarvis doesn't have).
  - Full body skin.
- **qipao_dress**:
  - Tops_01 qipao [1721], Onepiece_00_CLOTH arm wraps [607], Shoes_01 red heels [672]
  - HAIR_04 ring, _05 earrings, _06 red flower clip, _07 tuft
  - Sleeve spring bones. Heels +1.1 cm. Full body skin.
- **office_blouse_current**: Jarvis's own clothes. Onepiece_00_CLOTH_03 blouse, Tops_01 collar, Bottoms_01 skirt, Shoes_01 loafers.

### Needs special handling
- **Extra bones:** pieces bound to bones Jarvis doesn't have: `J_Opt_C_Glasses_01`, sleeve/skirt spring chains, extra hair chains.
  - `outfit_lab.html` `lab.transplant()` creates a copy of each missing bone at the same rest offset under its parent, so the piece sits right. It is **rigid**, though: spring settings aren't copied yet.
  - Dress hems and sleeves would need their `secondaryAnimation` groups ported to swing.
- **Hair-slot accessories** (ribbons, clips, ears) use J_Sec_Hair chain names that mean **different strands in each file**. A J_Sec_Hair1_xx name that also exists in Jarvis could attach to the wrong strand of her hair. Map these by position, not by name, or move them to the head bone.
- **Bust:** every top was made for the original (bigger) bust. Jarvis's chest was shrunk with `shrink_bust_v2.py`; see the transplant test below.
- **Heels:** heeled files have their body lifted (bunny +2.1 cm, qipao +1.1 cm). The face is 2 cm higher there too.
- **Holes under clothes:** each file deletes the skin under its own clothes, so Jarvis's body (8636 triangles, holes under the blouse) shows holes and painted lingerie when a different-cut top is worn. See the base-model section.

## Transplant test onto Jarvis (models/Yuzuki.vrm), outfit_lab.html
**Method:**
- Load Jarvis, then load the source VRM. For each matching SkinnedMesh, build a new `THREE.Skeleton` from **Jarvis's bones looked up by name**, keeping the source's inverse bind matrices, and `bind()` it next to her body mesh.
- Same skeleton proportions (checked: every J_Bip bone offset from the hips matches to 0.0 mm). So pieces land exactly and follow her pose: the arms were posed down for the test.

| Piece | Result |
|---|---|
| Heart sunglasses (casual) | ✅ Sits on her head like in the source file, follows the head. Only 1 new bone (`J_Opt_C_Glasses_01`). Moving that bone would put them on her eyes. |
| White wrist cuffs (bunny) | ✅ Fit both wrists. Hidden under her long blouse sleeves, so only visible with short or no sleeves. |
| Black wrist strap (training) | ✅ Fits, shows over her sleeve cuff. |
| White high-tops (casual), her loafers hidden | ✅ Fit perfectly, flat on the floor, no clipping. |
| Training top + shorts | ⚠️ Works, but needs two fixes. |

**Training top as-is:**
- No skin pokes through anywhere. Her shrunk chest is *inside* the top.
- But the top keeps the original fuller shape, standing about **19 mm** in front of her chest (top front z −0.134 vs her skin −0.115 at bust height). So she looks bigger-chested in it.

**After `shrink_bust_v2.py` on the outfit file** (`training_wear_bustfit.vrm`):
- The top's front is at −0.116, 1.6 mm outside her skin: a snug fit, still **no clipping**. This is the fix for any top: run the same script with the same numbers on the outfit file first.

**Still broken:**
- Her painted red lace underlayer shows between the top and the shorts (midriff).
- Small holes in her skin show at the shoulders/armpits, because skin was deleted under the blouse.
- Both come from her body mesh, not the transplant: a full-skin base fixes them (next section).

## Choosing a better base body (most skin)
**Body_00_SKIN per file:**
- Open edges = hole borders in the welded mesh. ~60 of them are the neck seam where the head joins.
- Torso = triangles at y 0.85–1.35, |x|<0.2.

| File | Skin triangles | Skin vertices | Torso triangles | Open edges (body below neck) |
|---|---|---|---|---|
| **striped_sundress.vrm** | **10934** | **6578** | 2786 | **28** |
| qipao_dress.vrm | 10934 | 6578 | 2800 | 20 |
| training_wear.vrm | 10022 | 5870 | 2776 | 30 |
| bunny_costume.vrm | 9898 | 5934 | 2806 | 72 |
| casual_crop_denim.vrm | 9103 | 5459 | 1865 | 159 |
| office_suit_blazer.vrm | 8636 | 5199 | 2017 | 214 |
| office_blouse_current = Yuzuki_original = **Jarvis now** | 8636 | 5199 | 2033 | 212 |

The sundress and qipao bodies are the complete VRoid body: about 2300 more triangles than Jarvis's, and no holes.

### Recommendation: `striped_sundress.vrm` as the base
1. **Skeleton:** identical to Yuzuki_original.
   - Same J_Bip names and humanoid map.
   - Every bone offset from the hips is identical (0.0 mm).
   - Hips 1 mm lower (no heels).
   - Same first-person/look-at settings.
2. **Face:** identical.
   - The face mesh is the same shape (nearest-point difference 0.00 mm; only the vertex order differs).
   - The same 57 morph targets with the same names, and the same VRM blend-shape groups.
   - Face, eye, brow, lash and eyeline textures are byte-identical to Jarvis's.
   - The qipao file has *different* brow/lash/eyeline textures, which is why the sundress wins.
3. **Pipeline:** BUILD.txt (`shrink_bust_v2 → tune_expressions → bake_mouth`) works by bone and morph **names**, not vertex indices, so it can be re-run on this file. Not run yet.
4. **Differences to handle:**
   - **Body texture:** a teal swimsuit is painted on (instead of red lace lingerie), and the legs are bare (Jarvis's painted tights are gone).
   - **Hair:** a different hair mesh (HAIR_03/04 and a different HAIR_02). Keep Jarvis's own hair by copying the "Hair" mesh from Yuzuki_original; same skeleton, so easy.
   - **Extra bones:** skirt + sleeve spring bones (88) for the dress.
   - **seasonal_hat.js** paints into the body texture by UV region (pants, underlayer, feet panel). The UV layout is VRoid's standard one, but **re-check every outfit** after a base swap.
5. ⚠️ **Never show this base on its own** (swimwear only). Any base we adopt always gets a full outfit transplanted on top before it's ever shown. Nothing here is live.
