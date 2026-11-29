# AGENTS.md: minirack design rules

Instructions for anyone (human or AI agent) changing this design. Read this before touching anything. [README.md](README.md) is the builder's guide. This file records every design decision, so it is also the brief for rebuilding the design from scratch.

**What this is:** a 10" homelab rack to build yourself: a laser-cut plywood box with two front rails, plus printed parts. The tools it is designed for:
- a 60 W CO₂ laser cutter with a 600 × 400 mm work area, cutting 6 mm plywood (case) and 4 mm plywood (1U panels)
- a 3D printer with a 300 × 300 mm bed, printing PLA and PETG

One parametric Python generator produces every output from one parameter set (§11 lists them). Running it reproduces this repository exactly:
```bash
cd generator && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python minirack.py
```

## 1. Workflow rules

1. **The generator is the only source of truth.** All geometry lives in [generator/minirack.py](generator/minirack.py). The viewer page lives in [generator/viewer_template.html](generator/viewer_template.html).
2. **Never hand-edit generated files.** Generated files are everything in `laser/`, `print/` and `assembly/`, including `dimensions.md` and `viewer.html`. Change the generator and regenerate:
   ```bash
   cd generator && .venv/bin/python minirack.py
   ```
   Re-render the README images when the geometry changes visibly:
   ```bash
   .venv/bin/python render_png.py ../assembly ../docs/img
   ```
3. **A change is only done after verification** (§9 has the checklist).
4. **Every dimension that is a builder's measurement or preference goes in `DEFAULTS`** with a matching CLI flag. Derived values are computed in `Cfg`, never hard-coded twice.
5. **Keep README.md and this file in sync** when a design decision changes. Record every new decision here, with its reason when it isn't obvious.
6. Don't add dependencies beyond `manifold3d`, `numpy` and `ezdxf` (plus the standard library). The viewer may only load three.js r128 from cdnjs and OrbitControls 0.128.0 from jsDelivr.
7. **License:** the whole repository is CC BY-NC 4.0 (owner's decision). `LICENSE` holds the official legal code exactly as Creative Commons publishes it; don't edit it, and put the copyright line in README §9 instead. GitHub shows this license as "Other" because it doesn't auto-detect CC BY-NC; that is expected, so don't try to fix it by changing `LICENSE`. Hand-written source files start with `SPDX-FileCopyrightText` and `SPDX-License-Identifier: CC-BY-NC-4.0` comments. Don't copy third-party files into the repository unless their license allows it under these terms, and name them in README §9.

## 2. Hard constraints (never violate)

| Constraint | Limit | Current |
|---|---|---|
| Rack height | `units` ∈ **{4, 6, 8, 10, 12}** (`ALLOWED_UNITS`; owner's decision: even only, 4U minimum; 12U is also the laser-bed maximum). Default 8U. Other values are rejected | 8U, 355.6 mm rail |
| Outer height incl. feet | ≤ `max_height` (380 mm, ≤ 379 mm leaves room for a 1 mm pad). For 8U this must pass; other heights may exceed it with a WARNING | 376 mm at 8U |
| Outer depth (everything, incl. front panels of equipment parts) | ≤ `max_depth` (250 mm) | 250 mm |
| Outer width | unconstrained | 288.5 mm |
| Laser parts | must fit 600 × 400 mm; case in 6 mm plywood, laser-cut 1U panels **only in 4 mm** plywood | 3 case sheets + 1 panel sheet |
| Printed parts | must fit 300 × 300 mm bed, PLA/PETG, **no supports** | largest 254 × 203 mm |
| Rails | 2 × Adam Hall 61535B*n* (n = units), front only, **no rear rails** | — |
| Standard | 10": 254 mm panels, 236.5 mm hole spacing, holes at 6.35 / 22.225 / 38.1 mm in each U | — |

Height budget: `rail_len + height_clear + 2·thickness + foot_h ≤ max_height`. At 8U, any change that adds height must take it from somewhere else.

**Everything must work for every allowed `units` value (4, 6, 8, 10, 12).** Nothing may be hard-coded to 8U:
- Positions along the height come from `units`, `H_SIDE`/`H_IN` or the U grid.
- Features that need a minimum height adapt or drop out:
  - the rear hex vent field fills whatever band is left between the notch and the grip
  - fit-outs that don't fit are skipped
- Test changes at 4U, 8U and 12U, and check that an odd value is rejected.

## 3. Coordinate system and conventions

- Assembly: **X** is width (left to right), **Y** is depth (front = 0, back = `depth`), **Z** is height (Z = 0 is the underside of the bottom panel; the feet sit below 0). Units are mm.
- U numbering starts at 1 at the bottom. U *n* runs from `rail_z0 + (n-1)·U` to `rail_z0 + n·U`, where `rail_z0` is the bottom end of the rail.
- 2D laser parts are drawn in panel-local coordinates:
  - side panel: (Y, Z)
  - top/bottom panel: (X, Y)
  - rear panel: (X, Z) from its own lower-left corner
- Printed parts are modelled in **print orientation**, on the bed at z = 0. Each part also has an assembly-orientation function where needed (e.g. `part_bracket` vs `part_bracket_print`).

## 4. Structure rules

- **Box joinery:** side panels are full height. The top and bottom panels overhang the side panels by `overhang` (8 mm) and take the side panels' tabs through mortises.
  - Each side panel has 3 tabs of 40 mm at the top and 3 at the bottom.
  - Each of the 4 joint edges is locked by 4 M3 × 16 T-slot bolts (16 in total). The bolt goes vertically through the top or bottom panel into a T-slot with a captive nut in the side panel's edge.
  - Tabs are exactly `thickness` long, so they finish flush.
  - Mortises are `thickness + slot_clear` wide.
  - Tab and T-slot positions are shared lists (`Cfg.tabs`, `Cfg.tslots`). Change them in one place only.
  - Every T-slot needs ≥ 8 mm of material between it and the panel's front/back edge, and must not overlap a tab.
- **Fasteners in plywood** sit in solid material: a hole edge must be ≥ 4 mm from any panel edge or cut-out. Never put a bolt hole in a 6 mm-wide finger. That is why tabs + mortises are used instead of finger joints.
- **No glue anywhere.** The rack must come apart flat.
- **Rails:**
  - L-profile. The flange is bolted to the inside face of the side panel and the hole face points inwards.
  - The front face sits `rail_recess` behind the front edge.
  - Clear width between side panels = `236.5 + 2·rail_hole_to_flange`.
  - Rail bolts (M4) go at mid-U of U1, U3, U(n-2) and Un from 6U (U1–U4 at 4U), plus U(n//2+1) from 10U. The pattern stays roughly symmetric top/bottom (`Cfg.rail_bolt_us`).
  - The flange has factory slots (`rail_slot_w` × `rail_slot_h`, rounded ends) every half U, centred `rail_slot_y` behind the rail front. Rail bolts go through the mid-U slots, so the side-panel holes sit at `rail_recess + rail_slot_y` from the front edge. The rails are never drilled; don't reintroduce a drill jig.
  - Rail bolts must stay clear of the cage-nut zone: the rail face plus ~6 mm behind it.
- **Usable space for equipment:**
  - Nothing structural may enter the zone between the rails' inner edges (clear width `236.5 − 2·(rail_face − rail_hole_to_flange)` = 220.5 mm) over the full inner height. The exception is accessories that are explicitly mounted in a U (shelf, brackets, panels).
  - Usable depth behind the rail face is `depth − thickness − rail_recess` (236 mm).
- **Rear panel:**
  - It must stay **removable while cables are connected**. Cables pass only through the bottom notch, which is **open to the bottom edge** (`CABLE_NOTCH_W` × `CABLE_NOTCH_H`).
  - Removal sequence: undo 4 screws, pull back about 1 cm, lift. Don't add anything behind the rear panel or above the notch that blocks this movement.
  - The cable notch is 150 × 55 mm with rounded corners where it meets the bottom edge.
  - The top opening is a closed grip hole (110 × 26 mm) for lifting the panel, not a cable hole. Don't add closed cable holes.
  - The panel is held by printed clips (`Cfg.clips`): bottom (upright) + top (flipped), plus a middle pair from 10U. It has no tabs into other panels.
  - The clip is **chiral**: its deep rear-nut pocket opens on the front face only. Both versions are exported, `rear_panel_clip.stl` and `rear_panel_clip_mirrored.stl`, `len(Cfg.clips)` of each. Normal goes bottom-left, top-right and middle-left; mirrored goes bottom-right, top-left and middle-right. The 3D model places them the same way (`assemble()`). Any new asymmetric printed part that is used on both sides needs a mirrored export too.
  - Rear vents: the same honeycomb as the top and bottom panels (10 mm hexes, 3.5 mm web), filling the band between the notch + 10 mm and the grip − 10 mm, 180 mm wide (centred). It is skipped if the band is under 12 mm.
- **Side panels:** a carry-handle slot (100 × 26 mm, rounded) near the top, the rail-bolt holes, the rear-support grid and 2 M3 holes for the rear-panel clips.
- **Top and bottom panels:** honeycomb vents of 10 mm hexes. The bottom panel also has 4 M3 holes for the feet.
- **Rear support:** the side-panel hole grid has 6 columns (Y = 95…220, step 25) and one row per U at mid-U.
  - Grid holes inside the handle keep-out (handle + 6 mm) are skipped.
  - The grid must stay clear of the clips (Y ≥ 230) and the T-slots.
- **Rear support bracket:**
  - The ledge top lines up with the U boundary.
  - Reach 30 mm, ledge 3 mm, which sits in the top 3 mm of the U below. Document this whenever it changes.
  - Nothing may hang below the ledge, because that is the space of the device in the U below.
- **Ventilation:** keep vents in the top, the bottom and the rear, all as the same 10 mm hex honeycomb (`honeycomb()`). Don't introduce other vent shapes on the case (owner's decision). Feet keep the bottom raised (`foot_h`).

## 5. Fastener and clearance rules

| Item | Value |
|---|---|
| M3 clearance hole | 3.4 mm |
| M4 clearance hole | 4.5 mm |
| M3 nut | 5.5 mm A/F, 2.4 mm thick; printed traps +0.3 mm |
| M4 nut | 7.0 mm A/F, 3.2 mm thick; printed traps +0.3 mm |
| Box T-slot bolts | M3 × 16; slot 3.2 mm wide, nut slot sized across corners (+0.15) |
| Feet | M3 × 12 from inside, nut trapped in the foot |
| Clips | M3 × 16 (side), M3 × 16 (rear panel) |
| Rails | M4 × 16, nyloc |
| Brackets | M4 × 12, nut trapped in the bracket |
| Equipment | M6 cage nuts (2 mm rail) + M6 × 16 |
| Rear panel gap | 0.25 mm all round |
| Rail vertical play | `height_clear` = 1.4 mm total |
| Shelf to rail clearance | ≥ 1 mm per side (shelf 214 mm vs 220.5 mm opening) |
| Equipment vertical gap | 1U panel height 43.66 mm, mounted 0.4 mm above the U boundary |

When you change a bolt length, re-check that the nut sits fully on the thread. The T-slot and trap positions are computed from the bolt length; keep them computed.

## 6. Laser output rules

- Every part is exported both on its own (`part_*.svg/.dxf`) and nested on 600 × 400 sheets (`sheet_<material>_<n>.svg/.dxf`).
- Sheets are **auto-nested** (`nest()`: shelf packing, parts may turn 90°, ≥ 10 mm margin, 6 mm gap).
  - Never use fixed positions.
  - Each material gets its own sheets: 6 mm case and 4 mm panels.
  - Stale `sheet_*` and `asm_*.stl` files are deleted at the start of each run.
- A part that fits no sheet is reported `DOES NOT FIT` and fails the run (exit code 1).
- Apply kerf compensation once, at export: `offset(+kerf/2, Miter)`. The design geometry (used for the 3D assembly) stays nominal.
- SVG format:
  - mm units, 1 user unit = 1 mm
  - y flipped so drawings are upright
  - cuts as red `#ff0000` 0.1 mm hairlines
  - sheet outline in blue, marked do-not-cut
- DXF: R2010, `$INSUNITS = 4`, closed LWPOLYLINEs on layer `CUT`.
- Side panels are exported as left and right drawings, each **as seen from the outside**, so the good face is up when cutting.
- Always ship `test_fit_coupon.*` (mortise + tab + T-slot) built from the same functions and parameters as the real joints.
- **Laser-cut 1U front panels** (`flat_panel_1u`, solid and vented):
  - 254 × 43.66 mm, 2 mm corner radius, mounting slots 10 × 6.6 mm at ±118.25 mm and mid-U.
  - Vents must stay inside the rail opening (|x| ≤ 98 mm from centre) and ≥ 6.5 mm from the top and bottom edges.
  - Material is **4 mm plywood only** (a decision by the owner; don't offer other thicknesses). `panel_thickness` (default 4.0) is the *measured* thickness of that 4 mm sheet. It is used only for the 3D model and the depth report, and the 2D shape must not depend on it.
  - Panel thickness must stay ≤ `rail_recess` (8 mm) so the panel is behind the cabinet front edge.
  - They are nested on their own 4 mm sheet (`sheet_4mm_*`).

## 7. Print output rules

- Binary STL, translated so the part's minimum corner is at the origin. The generator reports dimensions and bed fit.
- **No supports:** design overhangs ≤ 45° or as short bridges. Nut traps open towards an accessible face. Choose the print orientation so the load-bearing layers aren't stressed in peel; e.g. the bracket prints lying on its back.
- PETG for anything load-bearing or near warm equipment (feet, brackets, shelf). PLA is fine for the blanks.
- Front panel parts: 254 mm wide, 43.66 mm per U, 3 mm face. Mounting slots are 10 × 6.6 mm at ±118.25 mm, at mid-U. Stiffening must stay inside the rail opening (±104 mm).

## 8. Viewer and docs rules

- `assembly/viewer.html` must be self-contained, with no fetches other than the three.js scripts.
- It embeds **every height in `VIEWER_UNITS` (= `ALLOWED_UNITS`)**, each built with `assemble()` using the same parameters except `units` (`rail_len` derived), and opens on the generated height.
- Geometry storage:
  - vertices are uint16-quantised over each part's bounding box (~0.01 mm)
  - indices are uint16/uint32, in base64
  - parts are de-duplicated in a shared pool (`geos`), each referenced with an offset
  - keep the file well under 16 MB (currently ~1.5 MB)
- The JS decodes each geometry once and renders it un-indexed for flat shading.
- Switching height keeps the camera direction, the explode amount and the hidden parts (by part key), and updates title, dimensions and the over-height note. `#u<n>` selects a height.
- Every assembled part gets an entry in `VIEW_PARTS` with a label, a colour, a source (laser / print / buy) and an explode vector.
- The template must fail gracefully: it shows a message when there is no model data or no WebGL.
- The viewer keeps light/dark theming through CSS tokens and a transparent canvas background.
- README images come from `render_png.py`, so they don't depend on WebGL.

## 9. Verification checklist (run after every change)

1. `python minirack.py` runs without errors, and so do `--units 4` and `--units 12` (use `--out` to a scratch folder so the shipped 8U files stay as they are).
2. The generator exits with code 0. In `assembly/dimensions.md`, *Checks* reads `PASS` for 8U. Other heights may only show a height `WARNING`; any `FAIL` is a bug or an out-of-range size.
3. Visually check the changed laser parts, and a render of the assembly and of any changed printed part. Use `render_png.py` or a headless browser.
4. If the viewer or template changed, screenshot `assembly/viewer.html` in a WebGL-capable headless browser:
   ```bash
   google-chrome --headless=new --use-angle=swiftshader --enable-unsafe-swiftshader --screenshot=… file://…/assembly/viewer.html
   ```
   Check the model renders, and check the exploded view.
5. Update README.md (BOM counts, cost, dimensions, instructions) and this file if a rule or decision changed.

## 10. Rail measurements

Adam Hall publishes no full profile drawing for the 61535 series. The owner measured a delivered 61535B8 (November 2026), and the defaults follow those measurements:
- the profile is an L-angle, 20 mm face × 30 mm flange × 2 mm (confirmed)
- the square-hole centre is **12 mm** from the outside of the flange and 8 mm from the free edge of the face (`rail_hole_to_flange` = 12.0; the original assumption was 10, hole centred)
- the rail is units × 44.45 mm long (355.6 mm for 8U), cut on U boundaries, with the first hole centre 6.35 mm from the end (confirmed)
- the flange has 6.3 × 9.5 mm slots with rounded ends every half U (mid-U and the inner U boundaries, 15 on an 8U rail), centred on the flange: 15 mm from its front and back (`rail_slot_y`, `rail_slot_w`, `rail_slot_h`)

The 6 mm plywood also measures 6.0 mm (`thickness`). The 4 mm panel ply (`panel_thickness`) has not been measured yet. If measurements differ, change the parameters. Don't hard-code new values.

## 11. What the generator produces

| Output | Contents |
|---|---|
| `laser/` | each laser part on its own (`part_*.svg/.dxf`, side panels as left and right), the nested sheets (`sheet_6mm_*`, `sheet_4mm_*`) and `test_fit_coupon.*` (§6) |
| `print/` | one binary STL per printed part, in print orientation (§7) |
| `assembly/asm_*.stl` | one STL per part in its assembled position |
| `assembly/minirack_assembly.stl` | the whole assembly in one STL |
| `assembly/dimensions.md` | parameters, computed dimensions, rail-bolt U's, sheet fit, print-bed fit, pairwise interference and the height/depth checks |
| `assembly/viewer.html` | the self-contained 3D viewer (§8) |
| `docs/img/*.png` | README renders from `render_png.py`, a small numpy z-buffer renderer, so the images don't need WebGL |

**Printed parts** (all supportless, already in print orientation):
- foot, 7 mm, with an M3 nut trap
- rear-panel clip, with two nut pockets, in a normal and a mirrored version (half of each)
- rear support bracket: L-shape, 30 mm reach, 3 mm ledge whose top lines up with the U boundary, M4 nut traps
- 1U blank panel and 1U vented panel: 3 mm face with stiffening ribs
- 1U cantilever shelf: 214 mm wide, 200 mm deep, side walls, slotted floor; fits between the rails

**Laser-cut 1U panels:** 4 solid and 4 vented (7 mm hexes) are nested on one 4 mm sheet.

**Example fit-outs in the 3D model** are placed by rule and skipped when they don't fit the chosen height. The 1U shelf is never in U1 (U3 from 6U, U2 at 4U). At 8U the model shows a flat solid blank in U6 and a flat vented one in U7.

**Viewer controls:**
- rack-height buttons (4, 6, 8, 10, 12; `#u<n>` in the URL), with heights over `max_height` marked in red
- view buttons, an exploded-view slider, and part toggles with colour swatches
- a transparent WebGL background and a fallback message when WebGL is missing
- opened directly without model data, the template says to open `assembly/viewer.html` instead

**README.md must contain:** an overview table, the measure-before-you-cut checklist, the design explanation, the file tree, the bill of materials (plywood, hardware with exact bolt lengths, printed parts with material and settings), the indicative cost, the laser procedure, the step-by-step assembly guide (including removing the rear panel over connected cables), how to regenerate, the design decisions, and the license (§9).
