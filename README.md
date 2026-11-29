# Minirack: a 10" 8U homelab rack

The case is laser-cut from 6 mm plywood and the small parts are 3D-printed in PLA/PETG. Two Adam Hall 61535B8 rails at the front carry the equipment. There are no rails at the back.

The default build is **8U**, and the numbers below are for that. The generator can also make the same rack in **4, 6, 8, 10 or 12U** (even heights only); see §7.

[![License: CC BY-NC 4.0](https://img.shields.io/badge/License-CC%20BY--NC%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc/4.0/)

![Assembled rack](docs/img/render_iso.png)

| | |
|---|---|
| Outer size (W × D × H) | **288.5 × 250 × 376 mm** (369 mm without feet) |
| Rack height | 8U (355.6 mm) of rail |
| Equipment panel width | 10" (254 mm), hole spacing 236.5 mm |
| Clear opening between rails | 220.5 mm (widest device body that fits) |
| Usable depth behind the rail face | 236 mm (242 mm with the rear panel off) |
| Plywood needed | 3 sheets of 600 × 400 × 6 mm |
| Largest print | 254 × 203 mm (1U shelf) |

Both of your limits are met: height ≤ 380 mm and depth ≤ 250 mm. With 1 mm anti-slip pads under the feet the rack is 377 mm tall.

---

## 1. Before you cut: measure these four things

The design is parametric. Every number comes from [generator/minirack.py](generator/minirack.py). Adam Hall does not publish a full drawing of the 61535 profile. Its spec sheet gives width 20 mm, depth 30 mm, 2 mm steel and 9.5 mm square holes (3 per U, IEC 60297). The rail values below were measured on a delivered 61535B8 (November 2026). Check them again if you buy rails from another batch or supplier:

| What to measure | Default | Generator flag |
|---|---|---|
| Plywood thickness (calipers, several spots) | 6.0 mm (measured) | `--thickness` |
| Rail length | 355.6 mm (8 × 44.45, measured; always units × 44.45 unless you set it) | `--rail-len` |
| Rail profile: an **L-angle** with a 20 mm front face (square holes) and a 30 mm side flange | yes, measured | `--rail-face`, `--rail-flange` |
| Flange slots: 6.3 × 9.5 mm with rounded ends, every half U, centred 15 mm behind the rail front | measured | `--rail-slot-y`, `--rail-slot-w`, `--rail-slot-h` |
| Distance from the square-hole centre to the **outside** of the side flange | 12.0 mm, measured (8 mm to the free edge of the face, so the hole is **not** centred) | `--rail-hole-to-flange` |

Also check that the first square hole's centre is about 6.35 mm from the bottom end of the rail, which means the rail is cut on a U boundary.

If anything is different, regenerate (see §7). The rail-to-flange distance matters most. It sets the distance between the side panels, which must put the rail holes exactly 236.5 mm apart.

## 2. How it is built

![Open view](docs/img/render_iso_open.png)

- **Box:** two side panels, a top and a bottom panel. The side panels have tabs that go through mortises in the top and bottom panels, which overhang 8 mm on each side. 16 M3 bolts with captive nuts in T-slots clamp everything together. There is no glue, so the rack comes apart flat.
- **Front rails:** the L-shaped rails sit with the side flange against the inside of each side panel and the front face recessed 8 mm. Each rail is held by M4 bolts at the middle of U1, U3, U6 and U8 on an 8U rack. Other heights get their own set, listed in `dimensions.md`. The bolts go through the slots that are already in the rail flange, so the rails need no drilling.
- **Rear panel (removable):** it sits between the side panels and is screwed to 4 printed clips. At the bottom is a 150 × 55 mm cable notch that is **open to the bottom edge**, so the panel can come off while cables stay plugged in (see §6, step 5). It also has a grip hole at the top and a field of hex vents. You can leave it off, but it makes the box much stiffer.
- **Rear support grid:** each side panel has a grid of M4 holes, 6 columns (Y = 95…220 mm) by 8 rows (one per U, at mid-U). Printed **rear support brackets** bolt into it and carry the back of long or heavy devices, or the 1U shelf.
- **Ventilation:** the same 10 mm hex vents in the top, bottom and rear panels, and the feet lift the rack 7 mm so air can enter from below.
- **Carry handles** are cut into both side panels.

![Section through the left side](docs/img/render_section_left.png)

## 3. Files

```
minirack/
├── README.md                    this file
├── AGENTS.md                    design rules for anyone (or any AI agent) changing the design
├── LICENSE                      CC BY-NC 4.0 (see §9)
├── laser/                       cut files (SVG + DXF, mm, kerf already compensated)
│   ├── sheet_6mm_1..3.*         600×400 sheets of 6 mm ply, nested automatically
│   │                            (8U: sides | rear + top | bottom; dimensions.md lists them)
│   ├── sheet_4mm_1.*            4 solid + 4 vented flat 1U panels (4 mm ply, uses ~600×200)
│   ├── part_*.*                 each part on its own
│   └── test_fit_coupon.*        cut this first, from an offcut
├── print/                       STL, already in print orientation
├── assembly/
│   ├── viewer.html              interactive 3D view (open in a browser): exploded view and a
│   │                            4/6/8/10/12U height switch (open with #u6 etc. to start at a height)
│   ├── minirack_assembly.stl    whole rack in one STL
│   ├── asm_*.stl                each assembled part in position
│   └── dimensions.md            all computed dimensions + fit checks
├── docs/img/                    renders
└── generator/
    ├── minirack.py              the parametric generator (all geometry lives here)
    ├── viewer_template.html
    ├── render_png.py            renders the PNGs in docs/img
    └── requirements.txt
```

The SVGs use red 0.1 mm hairlines for cuts. The blue rectangle is the sheet outline: **do not cut it** (delete it, or put it on a non-output layer). The DXFs put everything on layer `CUT`. Both are 1:1 in millimetres.

## 4. Bill of materials

### Plywood
- 3 × 600 × 400 × 6 mm laser plywood (birch or poplar), plus an offcut for the test coupon.
- Optional, for flat 1U blank panels: a 600 × 200 piece of 4 mm plywood.

### Laser-cut 1U panels (`laser/part_blank_1u_*`, `laser/sheet_4mm_1.*`)
| Version | File | Notes |
|---|---|---|
| Solid | `part_blank_1u_solid.*` | plain cover for an empty U |
| Vented | `part_blank_1u_vent.*` | 3 rows of 7 mm hex vents, only between the rails |

- Both are flat 254 × 43.66 mm panels with 10 × 6.6 mm mounting slots at mid-U, using 1 M6 cage nut and screw per side.
- Cut them from **4 mm plywood**. The panel's front face sits 4 mm behind the front edge of the cabinet, so the M6 screw heads stay inside the cabinet outline.
- The 2D shape doesn't depend on thickness. If your 4 mm sheet measures differently (e.g. 3.6 mm), pass it as `--panel-thickness` so the 3D model and `dimensions.md` match. The cut files stay the same.

The 3D model shows a flat solid blank in U6 and a flat vented one in U7.

### Bought parts
| Qty | Part | Used for |
|---|---|---|
| 2 | Adam Hall 61535B8 rack rail 8U | front rails (you have these) |
| 16 | M3 × 16 bolt (button or socket head) + M3 nut | box T-slots |
| 4 (6 from 10U) | M3 × 16 bolt + M3 nut | rear clips → side panels |
| 4 (6 from 10U) | M3 × 16 bolt + M3 nut + washer | rear panel → clips |
| 4 | M3 × 12 bolt + M3 nut + washer | feet |
| 8 (10 from 10U) | M4 × 16 button head + M4 nyloc nut + 2 washers | rails → side panels |
| 4 per bracket pair | M4 × 12 button head + M4 nut | rear support brackets |
| ~20 | M6 cage nut for 2 mm rail (Adam Hall 5653) + M6 × 16 screws with plastic washers | mounting equipment |
| 4 | 20 mm round anti-slip pads, ≤ 1 mm (optional) | under the feet |

### Printed parts (`print/`)
| Qty | File | Material | Notes |
|---|---|---|---|
| 4 | `foot.stl` | PETG | 3 walls, 40 % infill; the nut trap faces the bed |
| 2 (3 from 10U) | `rear_panel_clip.stl` | PETG or PLA | 4 walls, 40 % infill |
| 2 (3 from 10U) | `rear_panel_clip_mirrored.stl` | PETG or PLA | the mirror image; the clip isn't symmetric, see §6 step 2 |
| 2+ | `rear_support_bracket.stl` | **PETG** | prints lying on its back; 4 walls, 50 % infill; one pair per supported device |
| as needed | `blank_panel_1u.stl`, `vent_panel_1u.stl` | PLA/PETG | face down on the bed |
| as needed | `shelf_1u.stl` | **PETG** | floor on the bed, no supports; 3 walls, 25 % gyroid |

Use PETG for anything that sits near warm equipment. PLA softens at about 55 °C.

![Printed parts](docs/img/printed_parts.png)

### Cost (indication)

An empty 8U rack costs about **€40** in parts, or about **€56** if you buy a whole 1 kg spool of PETG. The prices are estimates from Dutch and EU web shops in November 2026, incl. 21 % VAT, rounded to whole euros.

| Part | EUR |
|---|---|
| 2 × Adam Hall 61535B8 rail | 9 |
| 3 × 6 mm poplar plywood, 600 × 400 | 15 |
| M3 bolts, nuts and washers (A2) | 6 |
| M4 bolts, nyloc nuts and washers | 5 |
| Anti-slip pads (optional) | 3 |
| PETG for feet, clips and brackets (about 100 g; a 1 kg spool is about 18) | 2 |
| **Empty rack** | **40** |

To fit it out, add about €20:

| Part | EUR |
|---|---|
| Adam Hall 5653 cage nuts M6, pack of 20 | 6 |
| 20 × M6 × 16 rack screws with plastic washers | 6 |
| 4 mm poplar plywood, 600 × 400, for the flat 1U panels | 4 |
| PETG for the 1U shelf and printed panels (about 200 g) | 4 |

Not included: shipping, laser and printer time, and tools.

## 5. Laser cutting

1. **Test coupon first.** Cut `test_fit_coupon.svg` from an offcut of the *same* sheet. The tab of the larger piece must push into the slot of the narrow piece with light hand pressure. Then put an M3 nut in the T-slot and bolt the two together through the hole.
   - Too loose: your beam is wider than assumed. Raise `--kerf` (e.g. 0.20) and/or lower `--slot-clear`.
   - Too tight: lower `--kerf` (e.g. 0.10), raise `--slot-clear`, or measure the plywood again and set `--thickness`.
   Regenerate, then recut the coupon.
2. Cut the `sheet_6mm_*` files from 6 mm plywood. Cut `sheet_4mm_1` (1U panels) from 4 mm plywood. The bottom 200 mm of a sheet is enough. 4 mm needs its own speed and power, so do a test cut first. As a rough starting point on a 60 W CO₂ laser for 6 mm birch ply: 8–15 mm/s at 70–90 % power, with air assist. Confirm it on your test coupon. Cut the inner features before the outlines (LightBurn: *Optimization → Cut inner shapes first*).
3. Leave the protective tape on or sand off the scorch marks. A coat of hard-wax oil makes the plywood more stable against humidity.

The two side panels are mirror images. Each SVG is drawn as seen **from the outside**, so the good face of each sheet should face up when you cut. Left and right differ only in which edge is the front. The front edge is the one with the column of four 4.5 mm rail-bolt holes 23 mm in from it.

## 6. Assembly

1. **Bolt the rails to the side panels.** The flange has a 6.3 × 9.5 mm slot every half U. The bolts use the slots at mid-U (level with the middle square hole) of U1, U3, U6 and U8 on an 8U rack (see *Rail bolts* in `dimensions.md` for other heights). The slots on the U boundaries stay empty. Put the flange against the inner face of the side panel with the square-hole face pointing towards the centre and set back 8 mm from the front edge. The flange must **not** sit between the rail face and the side panel. Use M4 × 16 with a washer outside and a nyloc nut with washer on the flange.
2. **Clips.** Push M3 nuts into both pockets of each clip. Bolt one clip to the top and one to the bottom clip hole near the rear of each side panel (M3 × 16 from the outside). On every clip, the face with the deep nut pocket faces the front and the other pocket faces into the rack. The top clips go in upside down, so their rear-panel hole is the one nearer the middle.

   The clip isn't symmetric, so it comes in two mirror-image versions:

   | Position | File |
   |---|---|
   | bottom left, top right (and middle left from 10U) | `rear_panel_clip.stl` |
   | bottom right, top left (and middle right from 10U) | `rear_panel_clip_mirrored.stl` |

   If you only have the normal version, it still works in the mirrored positions: turn it so the deep nut pocket faces the rear panel, and tape the nut in until the panel is on.
3. **Box.** Drop M3 nuts into the T-slots of the side panels (masking tape holds them). Stand both side panels in the bottom panel's mortises, fit the top panel, and fit the 16 M3 × 16 bolts from above and below. Tighten them in a cross pattern on a flat surface, and check that the diagonals match.
4. **Feet.** Push an M3 nut into each foot, then bolt the foot to the bottom panel from the inside with M3 × 12. The wide face goes down. Add pads if you like.
5. **Rear panel.** Screw it to the four clips with M3 × 16 and washers. Route every cable that leaves the back through the bottom notch.
   - *To remove it with the cables still connected:* undo the 4 screws, pull the panel straight back about 1 cm, then lift it by the grip hole. The cables slide out through the open bottom of the notch.
   - *To refit it:* lower the panel over the cables, push it in against the clips, and fit the screws.
   - Don't route cables through the top grip hole or the hex vents, or they will stop the panel coming off. A strip of brush or foam across the notch keeps the dust out.
6. **Equipment.** Clip M6 cage nuts into the rail holes and mount devices from the front. For anything longer than ~150 mm or heavier than ~2 kg, bolt a pair of rear support brackets at that U's row, close to the device's back end. The ledge top lines up with the bottom of the U.

Fit check: equipment bodies up to **220.5 mm** wide pass between the rails. Most 10" gear (switches, patch panels, Pi and mini-PC mounts) is about 200–220 mm wide behind its ears, so check your widest device.

### Notes on the rear support brackets and the shelf
- The brackets reach 30 mm in from the side panel, so they overlap a device body by about 10 mm. The 3 mm ledge sits in the top 3 mm of the U **below**. Use them where the device below is shorter in depth, narrower than 196 mm, or where that U is empty.
- The 1U shelf (214 mm wide, 200 mm deep) carries small devices. Its back end can rest on a pair of rear brackets in grid column 4 (Y = 170 mm). The 3D model shows this in U3.

## 7. Changing the design

```bash
cd minirack/generator
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python minirack.py --thickness 5.8 --kerf 0.18 --rail-hole-to-flange 9.5
```

All files in `laser/`, `print/` and `assembly/` are rewritten. `assembly/dimensions.md` is updated too, and it reports any part that no longer fits a 600 × 400 sheet or the 300 × 300 print bed, and any parts that overlap in the assembly. Run `python minirack.py --help` for every parameter. To redo the PNG renders, run `.venv/bin/python render_png.py ../assembly ../docs/img`.

Height budget for reference (8U): rail 355.6 + 1.4 play + 2 × plywood + feet 7 mm. Plywood thicker than about 7.5 mm, or taller feet, pushes the rack over 380 mm.

### Other rack heights (4, 6, 8, 10 or 12U)

```bash
.venv/bin/python minirack.py --units 6
```

Everything follows the number of rack units: rail length, panel heights, the bracket hole grid, rail bolt positions, rear panel vents, clips, the 3D model and `dimensions.md`.

To just *look* at other heights you don't need to run anything. `assembly/viewer.html` always contains all five heights, so pick one with the **Rack height** buttons. It opens on the height you generated, and heights over `--max-height` are marked in red. Cut and print files are only written for the height you generate.

- **Rails:** buy the matching Adam Hall rail, e.g. `61535B6` for 6U. The rail length defaults to units × 44.45 mm; use `--rail-len` if yours measures differently.
- **Height:** total height is units × 44.45 + 1.4 + 2 × plywood + 7 mm (4U: 198 mm, 12U: 554 mm).
- **Laser sheets:** parts are nested onto 600 × 400 sheets automatically. Parts are turned 90° where needed, and sheet files are renumbered on every run, so always cut what `laser/` contains after your last run.
  - 4U: 2 sheets of 6 mm.
  - 8U: 3 sheets.
  - 12U: 4 sheets, because each side panel and the rear panel needs its own sheet.
- **Rail bolts:** 4 per rail: U1, U2, U3, U4 at 4U; U1, U3, U(n-2), Un from 6U. From 10U there's one more at mid-height (U6 at 10U, U7 at 12U).
- **Rear-panel clips:** 4, or 6 from 10U.
- **Example fit-outs:** the 3D model shows a shelf, a printed vent panel and blank, and flat 1U panels where they fit. `dimensions.md` lists which U each one is in.
- **Limits:**
  - Only **4, 6, 8, 10 and 12U** are accepted; any other value is refused with an error. 4U is the smallest size where the handle, clips and rear panel fit, and 12U is the most the laser bed allows (the side panel is 547 mm long, cut turned on the 600 mm side).
  - A part that doesn't fit the laser or the printer is still reported as `FAIL`, with exit code 1. That can only happen if you change other parameters.
  - Your 380 mm height and 250 mm depth limits are now `--max-height` / `--max-depth`. A taller rack is generated, but the *Checks* section of `dimensions.md` shows a `WARNING`.

## 8. Design decisions in brief

- **Tabs through mortises instead of finger joints.** The bolt holes stay in solid plywood, 8 mm from the edge, and the overhang costs width, which you didn't limit, instead of height, which is tight.
- **Bolted, not glued.** The rack can be taken apart flat, and you can recut and swap any single panel.
- **Rails recessed 8 mm** so equipment front panels and ears sit inside the cabinet outline.
- **No rear rails, as you asked.** The rear support grid plus printed brackets give back-end support where it's needed, without a fixed rail pattern.

## 9. License

Copyright © 2026 Ernest Neijenhuis.

This project is licensed under the [Creative Commons Attribution-NonCommercial 4.0 International License](https://creativecommons.org/licenses/by-nc/4.0/) (CC BY-NC 4.0). The full legal text is in [LICENSE](LICENSE). The license covers everything in this repository: the design, the generator code, the cut and print files, the 3D models, the renders and the documentation.

In short, you may:
- **share** it: copy and redistribute it in any medium or format;
- **adapt** it: remix, change and build on it, for example build your own rack or change the generator.

As long as you:
- **give credit:** name the author, link to this repository and the license, and say if you made changes;
- **don't use it commercially:** no selling the design, the files, kits or finished racks, and no use that is mainly aimed at commercial advantage.

This summary is not a substitute for the [license itself](LICENSE). If you want to use the design commercially, open an issue to ask.

The 3D viewer loads [three.js](https://threejs.org/) from a CDN at runtime; three.js is MIT-licensed and is not part of this repository. The generator's Python dependencies (`manifold3d`, `numpy`, `ezdxf`) are installed separately and keep their own licenses.
