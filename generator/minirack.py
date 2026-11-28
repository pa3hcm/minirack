#!/usr/bin/env python3
"""
minirack - parametric 10" 8U homelab rack (laser-cut plywood + 3D-printed parts)

Generates:
  ../laser/*.svg, *.dxf      laser cut files (per part + nested 600x400 sheets)
  ../print/*.stl             3D printable parts
  ../assembly/*.stl          assembled model (one STL per part, plus combined)
  ../assembly/dimensions.md  key dimensions computed from the parameters

Requirements:  pip install manifold3d numpy ezdxf
Usage:         python3 minirack.py [--thickness 6.0] [--kerf 0.15] ...

Coordinate system (assembled rack):
  X = width (left -> right), Y = depth (front = 0 -> back), Z = height (floor = 0,
  feet extend below Z=0). All units mm.
"""
import argparse
import math
import os
import struct
import sys

import numpy as np
from manifold3d import CrossSection, Manifold, OpType, JoinType

U = 44.45                     # 1 rack unit (EIA-310)
U_HOLES = (6.35, 22.225, 38.1)  # hole centres inside one U, from U bottom
HOLE_SPACING_10IN = 236.5     # 10" rack: horizontal hole centre distance
PANEL_10IN = 254.0            # 10" front panel width
PANEL_H_1U = 43.66            # 1U front panel height (1U - 1/32")

# --------------------------------------------------------------------------- #
# Parameters
# --------------------------------------------------------------------------- #
ALLOWED_UNITS = (4, 6, 8, 10, 12)  # owner's choice: even heights only. 4U is the minimum
                                  # (handle, clips, rear panel), 12U the laser-bed maximum
MIN_UNITS = ALLOWED_UNITS[0]
SHEET_W, SHEET_H = 600.0, 400.0   # laser work area
SHEET_MARGIN, SHEET_GAP = 10.0, 6.0

DEFAULTS = dict(
    units=8,                  # rack height in U: 4, 6, 8, 10 or 12
    thickness=6.0,            # measured plywood thickness (6.0 measured, Nov 2026)
    kerf=0.15,                # laser kerf (beam width); outlines are compensated
    slot_clear=0.2,           # extra play in mortises (on top of thickness)
    depth=250.0,              # outer depth (max 250 per spec)
    overhang=8.0,             # top/bottom panel overhang past the side panels
    rail_len=None,            # rail length; default units x 44.45 (confirmed on 61535B8)
    rail_face=20.0,           # rail front face width (Adam Hall 61535: 20)
    rail_flange=30.0,         # rail side flange depth (Adam Hall 61535: 30)
    rail_t=2.0,               # rail steel thickness
    rail_hole_to_flange=12.0, # hole centre -> outer face of side flange (measured on 61535B8)
    rail_slot_y=15.0,         # flange slot centre behind the rail front face (measured on 61535B8: centred)
    rail_slot_w=6.3,          # flange slot width, along the depth (measured)
    rail_slot_h=9.5,          # flange slot height, rounded ends (measured); slots every half U
    rail_recess=8.0,          # front edge of cabinet -> front face of rail
    height_clear=1.4,         # vertical play between rail and top/bottom panel
    foot_h=7.0,               # printed foot height
    panel_thickness=4.0,      # measured thickness of the 4 mm ply for the 1U front panels
    max_height=380.0,         # your space: warn when the rack incl. feet is taller
    max_depth=250.0,          # your space: warn when the rack is deeper
)
PARAM_TYPES = {"rail_len": float}  # parameters whose default is None


class Cfg:
    def __init__(self, **kw):
        p = dict(DEFAULTS)
        p.update({k: v for k, v in kw.items() if v is not None})
        self.__dict__.update(p)
        self.args = dict(kw)                 # as given, for building other heights
        if self.units not in ALLOWED_UNITS:
            raise SystemExit(f"error: --units {self.units} is not allowed; use one of "
                             f"{', '.join(str(u) for u in ALLOWED_UNITS)}")
        if self.rail_len is None:
            self.rail_len = self.units * U
        T = self.thickness
        self.T = T
        self.H_IN = self.rail_len + self.height_clear           # between top & bottom panel
        self.W_IN = HOLE_SPACING_10IN + 2 * self.rail_hole_to_flange  # between side panels
        self.W_OUT = self.W_IN + 2 * T + 2 * self.overhang       # top/bottom panel width
        self.H_SIDE = self.H_IN + 2 * T                          # side panel height
        self.H_TOTAL = self.H_SIDE + self.foot_h
        self.D = self.depth
        self.XL = self.overhang + T                               # inner face of left side panel
        self.XR = self.W_OUT - self.overhang - T                  # inner face of right side panel
        self.rail_z0 = T + self.height_clear / 2                 # rail bottom
        self.rail_face_y = self.rail_recess                       # front surface of rail face
        # rail bolts go through the factory slots in the flange (no drilling)
        self.rail_bolt_y = self.rail_recess + self.rail_slot_y
        if not (self.rail_t + self.rail_slot_w / 2 <= self.rail_slot_y
                <= self.rail_flange - self.rail_slot_w / 2):
            raise SystemExit("error: --rail-slot-y puts the flange slot outside the flange")
        if self.rail_slot_w < 4.0 or self.rail_slot_h < 4.0:
            raise SystemExit("error: the flange slot is too small for an M4 bolt")
        # U-numbered (1-based) positions of the rail-to-side-panel bolts (mid-U)
        n = self.units
        if n >= 6:
            bolts = {1, 3, n - 2, n}
        else:                                   # 4U
            bolts = {1, 2, n - 1, n}
        if n >= 10:
            bolts.add(n // 2 + 1)
        self.rail_bolt_us = sorted(bolts)
        # joinery along the depth: 3 tabs, 4 T-bolts
        D = self.D
        self.tabs = [(28.0, 68.0), (D / 2 - 20, D / 2 + 20), (D - 68.0, D - 28.0)]
        self.tslots = [12.0, (68 + D / 2 - 20) / 2, (D / 2 + 20 + D - 68) / 2, D - 12.0]
        # rear-support bracket hole grid on the side panels
        self.grid_cols = [95.0 + 25 * i for i in range(6)]       # Y positions
        self.grid_rows = [self.rail_z0 + (k + 0.5) * U for k in range(n)]
        # rear panel and clips
        self.rp_gap = 0.25
        self.rp_y = D - T                                         # rear panel front face
        self.clip = dict(w=12.0, d=14.0, h=24.0, side_z=7.0, rear_z=17.0, rear_x=6.0)
        # clips as (bottom face z, flipped). Bottom clip upright, top clip upside down,
        # plus an upright middle clip from 10U so tall rear panels stay flat.
        h = self.clip["h"]
        self.clips = [(38.0, False), (self.H_SIDE - 38.0 - h, True)]
        if n >= 10:
            self.clips.append((self.H_SIDE / 2 - h / 2, False))
        # handle slot in side panels
        self.handle = dict(y=D / 2, z=self.H_SIDE - 40.0, l=100.0, w=26.0)
        # feet
        self.feet = [(x, y) for x in (22.0, self.W_OUT - 22.0) for y in (25.0, D - 25.0)]
        # example fit-outs shown in the 3D model: {key: U}
        self.fitouts = self._fitouts()

    def clip_side_z(self, z0, flipped):
        k = self.clip
        return z0 + k["h"] - k["side_z"] if flipped else z0 + k["side_z"]

    def clip_rear_z(self, z0, flipped):
        k = self.clip
        return z0 + k["h"] - k["rear_z"] if flipped else z0 + k["rear_z"]

    def _fitouts(self):
        """Shelf low (U3, or U2 on short racks: never U1, its brackets would hit the
        floor panel), printed blank at the top, the others below it; skip what
        doesn't fit."""
        n = self.units
        out = {"shelf_1u": 3 if n >= 6 else 2}
        wanted = [("blank_1u", n), ("laser_vent_1u", n - 1), ("laser_blank_1u", n - 2),
                  ("vent_1u", out["shelf_1u"] + 1)]
        for key, u in wanted:
            if 1 <= u <= n and u not in out.values():
                out[key] = u
        return out


# fasteners
M3_CLEAR, M4_CLEAR = 3.4, 4.5
M3_NUT_F, M3_NUT_T = 5.5, 2.4       # across flats, thickness
M4_NUT_F, M4_NUT_T = 7.0, 3.2
TSLOT_BOLT_LEN = 16.0               # M3x16 for the box T-slots
CABLE_NOTCH_W, CABLE_NOTCH_H = 150.0, 55.0   # rear panel cable notch (open to bottom edge)

# --------------------------------------------------------------------------- #
# 2D helpers (CrossSection)
# --------------------------------------------------------------------------- #

def union(items):
    items = [i for i in items if i is not None]
    if not items:
        return CrossSection()
    return CrossSection.batch_boolean(items, OpType.Add)


def rect(x0, y0, x1, y1):
    return CrossSection.square((x1 - x0, y1 - y0)).translate((x0, y0))


def circle(cx, cy, d, seg=None):
    seg = seg or max(24, int(d * 5))
    return CrossSection.circle(d / 2, seg).translate((cx, cy))


def stadium(cx, cy, length, width, angle=0.0):
    c = CrossSection.circle(width / 2, 24)
    off = (length - width) / 2
    s = CrossSection.batch_hull([c.translate((-off, 0)), c.translate((off, 0))])
    return s.rotate(angle).translate((cx, cy))


def rrect(cx, cy, w, h, r):
    c = CrossSection.circle(r, 32)
    dx, dy = w / 2 - r, h / 2 - r
    return CrossSection.batch_hull(
        [c.translate((sx * dx + cx, sy * dy + cy)) for sx in (-1, 1) for sy in (-1, 1)])


def hexagon(cx, cy, flats):
    return CrossSection.circle(flats / math.sqrt(3), 6).rotate(30).translate((cx, cy))


def honeycomb(x0, y0, x1, y1, flats=10.0, web=3.0):
    """Hex vent pattern (pointy-top hexes) filling the box, fully inside it."""
    pitch_x = flats + web
    pitch_y = pitch_x * math.sqrt(3) / 2
    r = flats / math.sqrt(3)
    holes, row, y = [], 0, y0 + r
    while y + r <= y1:
        x = x0 + flats / 2 + (pitch_x / 2 if row % 2 else 0)
        while x + flats / 2 <= x1:
            holes.append(hexagon(x, y, flats))
            x += pitch_x
        y += pitch_y
        row += 1
    # centre the pattern in the box
    u = union(holes)
    (bx0, by0, bx1, by1) = u.bounds()
    return u.translate(((x0 + x1 - bx0 - bx1) / 2, (y0 + y1 - by0 - by1) / 2))


# --------------------------------------------------------------------------- #
# Laser-cut parts
# --------------------------------------------------------------------------- #

def tslot(y, z_edge, direction, T):
    """T-slot cut into a panel edge at z_edge, going into the panel (direction +1/-1)."""
    blen = TSLOT_BOLT_LEN - T + 1.0          # bolt protrudes (len - T) into the edge
    nut0 = TSLOT_BOLT_LEN - T - M3_NUT_T - 1.2
    nut1 = nut0 + M3_NUT_T + 0.3
    def zr(a, b):
        za, zb = z_edge + direction * a, z_edge + direction * b
        return min(za, zb), max(za, zb)
    s0, s1 = zr(-0.5, blen)
    n0, n1 = zr(nut0, nut1)
    nut_w = M3_NUT_F / math.cos(math.radians(30)) + 0.15   # across corners + play
    return union([rect(y - 1.6, s0, y + 1.6, s1), rect(y - nut_w / 2, n0, y + nut_w / 2, n1)])


def side_panel(c: Cfg):
    """Side panel in local (y = depth from front, z = height). Same for left/right
    except mirrored; see side_panel_mirrored()."""
    T, D, H = c.T, c.D, c.H_SIDE
    body = rect(0, T, D, H - T)
    tabs = [rect(a, 0, b, T + 0.01) for a, b in c.tabs] + \
           [rect(a, H - T - 0.01, b, H) for a, b in c.tabs]
    shape = union([body] + tabs)
    cuts = []
    for y in c.tslots:
        cuts.append(tslot(y, T, +1, T))
        cuts.append(tslot(y, H - T, -1, T))
    # rail bolts
    for u in c.rail_bolt_us:
        cuts.append(circle(c.rail_bolt_y, c.rail_z0 + (u - 0.5) * U, M4_CLEAR))
    # carry handle
    h = c.handle
    handle = stadium(h["y"], h["z"], h["l"], h["w"])
    cuts.append(handle)
    keepout = stadium(h["y"], h["z"], h["l"] + 12, h["w"] + 12)
    # rear-support bracket grid (skip holes too close to the handle)
    for z in c.grid_rows:
        for y in c.grid_cols:
            hole = circle(y, z, M4_CLEAR)
            if not (keepout - (keepout - hole)).is_empty():   # intersects keep-out
                continue
            cuts.append(hole)
    # rear-panel clip bolts
    cy = c.rp_y - c.clip["d"] / 2
    for z0, flipped in c.clips:
        cuts.append(circle(cy, c.clip_side_z(z0, flipped), M3_CLEAR))
    return shape - union(cuts)


def top_bottom_panel(c: Cfg, bottom=False):
    """Top/bottom panel in local (x = width, y = depth from front)."""
    T, D, W = c.T, c.D, c.W_OUT
    s = rect(0, 0, W, D)
    cuts = []
    cl = c.slot_clear / 2
    for xm in (c.overhang, W - c.overhang - T):
        for a, b in c.tabs:
            cuts.append(rect(xm - cl, a - cl, xm + T + cl, b + cl))
        for y in c.tslots:
            cuts.append(circle(xm + T / 2, y, M3_CLEAR))
    # ventilation
    cuts.append(honeycomb(c.XL + 24, 50, c.XR - 24, D - 45, flats=10, web=3.5))
    if bottom:
        for x, y in c.feet:
            cuts.append(circle(x, y, M3_CLEAR))
    return s - union(cuts)


def flat_panel_1u(vent=False):
    """Laser-cut 1U front panel (blank), local (x = width, z = height), origin lower-left.
    Same 2D shape for any plywood thickness."""
    W, H = PANEL_10IN, PANEL_H_1U
    s = rrect(W / 2, H / 2, W, H, 2.0)
    hz = U / 2 - 0.4                         # mid-U hole height above the panel bottom
    cuts = [stadium(W / 2 + sx * HOLE_SPACING_10IN / 2, hz, 10.0, 6.6) for sx in (-1, 1)]
    if vent:
        # hex vents only inside the rail opening (|x| <= 98 from centre)
        cuts.append(honeycomb(W / 2 - 98, 6.5, W / 2 + 98, H - 6.5, flats=7.0, web=2.5))
    return s - union(cuts)


def rear_panel(c: Cfg):
    """Removable rear panel, local (x = width, z = height), origin lower-left corner."""
    w = c.W_IN - 2 * c.rp_gap
    h = c.H_IN - 2 * c.rp_gap
    ox, oz = c.XL + c.rp_gap, c.T + c.rp_gap        # global position of local origin
    s = rect(0, 0, w, h)
    cuts = []
    k = c.clip
    for gx in (c.XL + k["rear_x"], c.XR - k["rear_x"]):
        for z0, flipped in c.clips:
            cuts.append(circle(gx - ox, c.clip_rear_z(z0, flipped) - oz, M3_CLEAR))
    # cable notch, open at the bottom edge: pull the panel back 6 mm, lift it, and
    # the cables slide out of the notch -> panel comes off with cables connected
    nw, nh, nr, er = CABLE_NOTCH_W, CABLE_NOTCH_H, 12.0, 5.0
    x0, x1 = (w - nw) / 2, (w + nw) / 2
    cuts.append(rrect(w / 2, (nh - nr - 2) / 2, nw, nh + nr + 2, nr))   # extends below edge
    for xe, sgn in ((x0, -1), (x1, +1)):                                  # round the edge corners
        cuts.append(rect(min(xe, xe + sgn * er), -1, max(xe, xe + sgn * er), er)
                    - circle(xe + sgn * er, er, 2 * er, 48))
    # grip hole at the top, used to lift the panel out
    grip_z, grip_h = h - 26, 26
    cuts.append(rrect(w / 2, grip_z, 110, grip_h, 10))
    # vent slots: as many 58 mm rows as fit between the notch and the grip
    lo, hi = nh + 10, grip_z - grip_h / 2 - 10
    band, L, gap = hi - lo, 58.0, 12.0
    rows = int((band + gap) // (L + gap))
    if rows == 0 and band >= 24:
        rows, L = 1, band
    used = rows * L + (rows - 1) * gap
    for r in range(rows):
        z_c = lo + (band - used) / 2 + L / 2 + r * (L + gap)
        n, pitch = 15, 12.0
        x0 = w / 2 - (n - 1) * pitch / 2
        for i in range(n):
            cuts.append(stadium(x0 + i * pitch, z_c, L, 6, angle=90))
    return s - union(cuts), (ox, oz)


# --------------------------------------------------------------------------- #
# 3D helpers
# --------------------------------------------------------------------------- #

def box(x0, y0, z0, x1, y1, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def cyl(d, h, seg=None):
    return Manifold.cylinder(h, d / 2, d / 2, seg or max(24, int(d * 5)))


def cyl_x(d, x0, x1, y, z, seg=None):
    return cyl(d, x1 - x0, seg).rotate((0, 90, 0)).translate((x0, y, z))


def cyl_y(d, y0, y1, x, z, seg=None):
    return cyl(d, y1 - y0, seg).rotate((-90, 0, 0)).translate((x, y0, z))


def hex_prism(flats, h):
    """Hex prism along +Z (for nut traps), flats + printing play."""
    return Manifold.cylinder(h, (flats + 0.3) / math.sqrt(3), (flats + 0.3) / math.sqrt(3), 6)


def munion(items):
    return Manifold.batch_boolean([i for i in items if i is not None], OpType.Add)


def extrude_xz(cs, y0, y1):
    """Extrude a CrossSection drawn in (x, z) along Y from y0 to y1."""
    m = Manifold.extrude(cs, y1 - y0)          # (x, y_cs, e)
    # rotate +90 about X: (x, y, e) -> (x, -e, y); then shift
    return m.rotate((90, 0, 0)).translate((0, y1, 0))


def extrude_yz(cs, x0, x1):
    """Extrude a CrossSection drawn in (y, z) along X from x0 to x1."""
    m = Manifold.extrude(cs, x1 - x0)          # (y, z, e) -> want (e, y, z)
    M = [[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]]
    return m.transform(M)


def polygon(pts):
    return CrossSection([pts])


# --------------------------------------------------------------------------- #
# 3D printed parts (each modelled in print orientation, on the bed at z=0)
# --------------------------------------------------------------------------- #

def part_foot(c: Cfg):
    h = c.foot_h
    body = Manifold.cylinder(h, 14.0, 12.0, 96)                       # 28 -> 24 mm
    hole = cyl(M3_CLEAR, h + 2).translate((0, 0, -1))
    trap = hex_prism(M3_NUT_F, 3.6).translate((0, 0, -0.01))           # nut from below
    return body - hole - trap


def part_clip(c: Cfg):
    """Rear panel clip. Local: x from side-panel face, y from clip front, z up."""
    k = c.clip
    w, d, h = k["w"], k["d"], k["h"]
    body = box(0, 0, 0, w, d, h)
    cuts = [
        # side bolt along X, nut pocket open on the inner face (x = w)
        cyl_x(M3_CLEAR, -1, w + 1, d / 2, k["side_z"]),
        hex_prism(M3_NUT_F, 5.0).rotate((0, 90, 0)).rotate((90, 0, 0))
            .translate((w - 5.0 + 0.01, d / 2, k["side_z"])),
        # rear screw along Y, nut pocket open on the front face (y = 0), 9 deep
        cyl_y(M3_CLEAR, -1, d + 1, k["rear_x"], k["rear_z"]),
        hex_prism(M3_NUT_F, 9.0).rotate((-90, 0, 0)).translate((k["rear_x"], -0.01, k["rear_z"])),
    ]
    return body - munion(cuts)


BRACKET_REACH = 30.0
BRACKET_LEDGE_T = 3.0


def part_bracket(c: Cfg):
    """Rear support bracket. Local: x from side-panel face, y along depth
    (0 = 9 mm in front of the first hole), z = 0 at ledge top (= U boundary)."""
    L = 25.0 + 18.0
    hz = U / 2                                       # hole height above ledge top
    plate = box(0, 0, -BRACKET_LEDGE_T, 5.0, L, hz + 8.0)
    ledge = box(0, 0, -BRACKET_LEDGE_T, BRACKET_REACH, L, 0)
    fillet = extrude_xz(polygon([(4.9, -0.01), (12.0, -0.01), (4.9, 7.0)]), 0, L)
    body = munion([plate, ledge, fillet])
    cuts = []
    for y in (9.0, 34.0):
        cuts.append(cyl_x(M4_CLEAR, -1, 6, y, hz))
        cuts.append(hex_prism(M4_NUT_F, M4_NUT_T + 0.3).rotate((0, 90, 0)).rotate((90, 0, 0))
                    .translate((5.0 - M4_NUT_T - 0.3 + 0.01, y, hz)))
    m = body - munion(cuts)
    return m


def part_bracket_print(c: Cfg):
    # print standing on its long back face (x = 0 on the bed) - no supports
    m = part_bracket(c)
    return m.rotate((0, -90, 0)).translate((0, 0, 0))


def _panel_front(c: Cfg, vent=False):
    """1U front panel, print orientation: face on bed, x across, y = panel height."""
    W, H, t = PANEL_10IN, PANEL_H_1U, 3.0
    face = CrossSection.square((W, H)).translate((-W / 2, 0))
    cuts = [stadium(sx * HOLE_SPACING_10IN / 2, U / 2 - 0.4, 10.0, 6.6) for sx in (-1, 1)]
    if vent:
        for i in range(-11, 12):
            cuts.append(stadium(i * 8.5, H / 2, 26, 4.2, angle=90))
    face = face - union(cuts)
    return Manifold.extrude(face, t)


def part_blank(c: Cfg, vent=False):
    W, H, t = PANEL_10IN, PANEL_H_1U, 3.0
    m = _panel_front(c, vent)
    rib = 104.0
    ribs = [box(-rib, 0, t - 0.01, rib, 2.0, t + 10), box(-rib, H - 2.0, t - 0.01, rib, H, t + 10)]
    return munion([m] + ribs)


SHELF_W, SHELF_D = 214.0, 200.0


def part_shelf(c: Cfg):
    """1U cantilever shelf, print orientation: floor on the bed.
    x across (centred), y depth (0 = front of front plate), z up."""
    W, H, t = PANEL_10IN, PANEL_H_1U, 3.0
    # front plate standing up: draw in (x, z), extrude along y 0..t
    face = CrossSection.square((W, H)).translate((-W / 2, 0))
    cuts = [stadium(sx * HOLE_SPACING_10IN / 2, U / 2 - 0.4, 10.0, 6.6) for sx in (-1, 1)]
    for i in range(-10, 11):
        cuts.append(stadium(i * 8.5, H / 2 + 3, 22, 4.2, angle=90))
    plate = extrude_xz(face - union(cuts), 0, t)
    fw, fd, ft = SHELF_W / 2, SHELF_D, 2.5
    floor_cs = rect(-fw, t - 0.01, fw, t + fd)
    slots = []
    for row in range(4):
        yc = t + 30 + row * 45
        for i in range(-8, 9):
            slots.append(stadium(i * 11, yc, 36, 5, angle=90))
    floor = Manifold.extrude(floor_cs - union(slots), ft)
    walls = [box(-fw, t - 0.01, 0, -fw + 2.5, t + fd, 15), box(fw - 2.5, t - 0.01, 0, fw, t + fd, 15)]
    lip = box(-fw, t + fd - 2.5, 0, fw, t + fd, 8)
    gusset = extrude_yz(polygon([(t - 0.01, ft - 0.01), (t + 6, ft - 0.01), (t - 0.01, ft + 6)]), -fw, fw)
    return munion([plate, floor, lip, gusset] + walls)


# --------------------------------------------------------------------------- #
# Rail (for the assembly model only)
# --------------------------------------------------------------------------- #

def rail_model(c: Cfg):
    """Left rail in global coords. L-profile: face in XZ at y=recess, flange on the
    outer side along the side panel."""
    x0, y0, z0 = c.XL, c.rail_face_y, c.rail_z0
    face = box(x0, y0, z0, x0 + c.rail_face, y0 + c.rail_t, z0 + c.rail_len)
    flange = box(x0, y0, z0, x0 + c.rail_t, y0 + c.rail_flange, z0 + c.rail_len)
    holes = []
    for u in range(c.units):
        for hz in U_HOLES:
            z = z0 + u * U + hz
            holes.append(box(x0 + c.rail_hole_to_flange - 4.75, y0 - 1, z - 4.75,
                             x0 + c.rail_hole_to_flange + 4.75, y0 + c.rail_t + 1, z + 4.75))
    # factory slots in the flange: every half U (mid-U and the inner U boundaries)
    w, h = c.rail_slot_w, c.rail_slot_h
    for k in range(1, 2 * c.units):
        z = z0 + k * U / 2
        holes.append(box(x0 - 1, c.rail_bolt_y - w / 2, z - (h - w) / 2,
                         x0 + c.rail_t + 1, c.rail_bolt_y + w / 2, z + (h - w) / 2))
        for dz in (-(h - w) / 2, (h - w) / 2):
            holes.append(cyl_x(w, x0 - 1, x0 + c.rail_t + 1, c.rail_bolt_y, z + dz))
    return munion([face, flange]) - munion(holes)


# --------------------------------------------------------------------------- #
# Output writers
# --------------------------------------------------------------------------- #

def kerf_comp(cs, c: Cfg):
    return cs.offset(c.kerf / 2, JoinType.Miter, 2.0) if c.kerf > 0 else cs


def write_svg(path, placed, sheet_w, sheet_h, title=""):
    """placed: list of (CrossSection, dx, dy). y is flipped so +y is up in the drawing."""
    out = [f'<?xml version="1.0" encoding="UTF-8"?>',
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_w}mm" height="{sheet_h}mm" '
           f'viewBox="0 0 {sheet_w} {sheet_h}">',
           f'<title>{title}</title>',
           f'<rect x="0" y="0" width="{sheet_w}" height="{sheet_h}" fill="none" stroke="#0000ff" '
           f'stroke-width="0.1" id="sheet-outline-DO-NOT-CUT"/>',
           '<g id="cut" fill="none" stroke="#ff0000" stroke-width="0.1">']
    for cs, dx, dy in placed:
        d = []
        for poly in cs.translate((dx, dy)).to_polygons():
            pts = np.asarray(poly)
            d.append("M" + " L".join(f"{x:.3f},{sheet_h - y:.3f}" for x, y in pts) + " Z")
        out.append(f'<path d="{" ".join(d)}"/>')
    out.append("</g></svg>")
    with open(path, "w") as f:
        f.write("\n".join(out))


def write_dxf(path, placed):
    import ezdxf
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # mm
    doc.layers.add("CUT", color=1)
    msp = doc.modelspace()
    for cs, dx, dy in placed:
        for poly in cs.translate((dx, dy)).to_polygons():
            pts = [(float(x), float(y)) for x, y in np.asarray(poly)]
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "CUT"})
    doc.saveas(path)


def write_stl(path, m: Manifold):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(np.float32)
    t = np.asarray(mesh.tri_verts)
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.where(ln > 0, n / np.maximum(ln, 1e-12), 0).astype(np.float32)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as f:
        f.write(b"minirack".ljust(80, b" "))
        f.write(struct.pack("<I", len(t)))
        f.write(rec.tobytes())


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def mirror_x(cs, width):
    return cs.mirror((1, 0)).translate((width, 0))


def nest(items, sw=SHEET_W, sh=SHEET_H, margin=SHEET_MARGIN, gap=SHEET_GAP):
    """Simple shelf packing. items: [(name, CrossSection)], already kerf-compensated.
    Each part may be turned 90 degrees. Returns (sheets, misfits); a sheet is a list of
    (name, cs, dx, dy, turned) where cs.translate((dx, dy)) is its position."""
    def cands(cs):
        out = []
        for turned, c in ((False, cs), (True, cs.rotate(90))):
            x0, y0, x1, y1 = c.bounds()
            out.append((c, x1 - x0, y1 - y0, x0, y0, turned))
        return out

    def area(cs):
        x0, y0, x1, y1 = cs.bounds()
        return (x1 - x0) * (y1 - y0)

    sheets, misfits = [], []          # sheet: {"shelves": [[y, h, x]], "next_y": y, "parts": []}
    xmax, ymax = sw - margin, sh - margin
    for name, cs in sorted(items, key=lambda it: -area(it[1])):
        done = False
        for sheet in sheets:
            for shelf in sheet["shelves"]:              # 1) into an existing shelf
                for c, w, h, x0, y0, t in cands(cs):
                    if h <= shelf[1] and shelf[2] + w <= xmax:
                        sheet["parts"].append((name, c, shelf[2] - x0, shelf[0] - y0, t))
                        shelf[2] += w + gap
                        done = True
                        break
                if done:
                    break
            if done:
                break
            for c, w, h, x0, y0, t in cands(cs):        # 2) new shelf on this sheet
                y = sheet["next_y"]
                if y + h <= ymax and margin + w <= xmax:
                    sheet["shelves"].append([y, h, margin + w + gap])
                    sheet["next_y"] = y + h + gap
                    sheet["parts"].append((name, c, margin - x0, y - y0, t))
                    done = True
                    break
            if done:
                break
        if not done:                                    # 3) new sheet
            for c, w, h, x0, y0, t in cands(cs):
                if margin + h <= ymax and margin + w <= xmax:
                    sheets.append({"shelves": [[margin, h, margin + w + gap]],
                                   "next_y": margin + h + gap,
                                   "parts": [(name, c, margin - x0, margin - y0, t)]})
                    done = True
                    break
        if not done:
            misfits.append(name)
    return [s_["parts"] for s_ in sheets], misfits


def assemble(c: Cfg):
    """All parts in assembled position, as {key: Manifold}. Used for the STLs, the
    interference check and the viewer (which builds this for every height)."""
    side = side_panel(c)
    top = top_bottom_panel(c, bottom=False)
    bot = top_bottom_panel(c, bottom=True)
    rear, rear_origin = rear_panel(c)
    T = c.T
    A = {}
    A["side_left"] = extrude_yz(side, c.overhang, c.overhang + T)
    A["side_right"] = extrude_yz(side, c.XR, c.XR + T)
    A["bottom"] = Manifold.extrude(bot, T)
    A["top"] = Manifold.extrude(top, T).translate((0, 0, c.H_SIDE - T))
    A["rear"] = extrude_xz(rear, 0, T).translate((rear_origin[0], c.rp_y, rear_origin[1]))
    rl = rail_model(c)
    A["rail_left"] = rl
    A["rail_right"] = rl.mirror((1, 0, 0)).translate((c.W_OUT, 0, 0))
    foot = part_foot(c).mirror((0, 0, 1))      # nut-trap side down
    A["feet"] = munion([foot.translate((x, y, 0)) for x, y in c.feet])
    clip = part_clip(c)
    clips = []
    for z0, flipped in c.clips:
        cl = clip.mirror((0, 0, 1)).translate((0, 0, c.clip["h"])) if flipped else clip
        y0 = c.rp_y - c.clip["d"]
        clips.append(cl.translate((c.XL, y0, z0)))
        clips.append(cl.mirror((1, 0, 0)).translate((c.XR, y0, z0)))
    A["clips"] = munion(clips)
    # example fit-outs (positions from Cfg.fitouts); the shelf rests on 2 brackets
    fo = c.fitouts
    u_shelf = fo["shelf_1u"]
    zb = c.rail_z0 + (u_shelf - 1) * U
    br = part_bracket(c)
    col = c.grid_cols[3]
    A["brackets"] = munion([br.translate((c.XL, col - 9.0, zb)),
                            br.mirror((1, 0, 0)).translate((c.XR, col - 9.0, zb))])
    shelf = part_shelf(c).translate((c.W_OUT / 2, c.rail_face_y - 3.0, zb + 0.4))
    A["shelf_1u"] = shelf
    def panel_at(m, u):
        z = c.rail_z0 + (u - 1) * U + 0.4
        # print coords (x, y=height, z=thickness; front face at z=0) ->
        # (-x, z, y): front face 3 mm in front of the rail face, ribs pointing back
        M = [[-1, 0, 0, c.W_OUT / 2], [0, 0, 1, c.rail_face_y - 3.0], [0, 1, 0, z]]
        return m.transform(M)
    if "blank_1u" in fo:
        A["blank_1u"] = panel_at(part_blank(c), fo["blank_1u"])
    if "vent_1u" in fo:
        A["vent_1u"] = panel_at(part_blank(c, vent=True), fo["vent_1u"])
    def flat_at(cs, u):
        z = c.rail_z0 + (u - 1) * U + 0.4
        pt = c.panel_thickness
        return extrude_xz(cs, 0, pt).translate(((c.W_OUT - PANEL_10IN) / 2, c.rail_face_y - pt, z))
    if "laser_blank_1u" in fo:
        A["laser_blank_1u"] = flat_at(flat_panel_1u(vent=False), fo["laser_blank_1u"])
    if "laser_vent_1u" in fo:
        A["laser_vent_1u"] = flat_at(flat_panel_1u(vent=True), fo["laser_vent_1u"])
    return A


def build(c: Cfg, root):
    laser = os.path.join(root, "laser")
    printd = os.path.join(root, "print")
    asm = os.path.join(root, "assembly")
    for d in (laser, printd, asm):
        os.makedirs(d, exist_ok=True)
    # sheet files are numbered per run: remove stale ones from earlier runs
    for f in os.listdir(laser):
        if f.startswith("sheet_"):
            os.remove(os.path.join(laser, f))
    for f in os.listdir(asm):                 # fit-outs differ per rack height
        if f.startswith("asm_") and f.endswith(".stl"):
            os.remove(os.path.join(asm, f))
    problems, warnings = [], []

    # ---- laser parts (design geometry, no kerf) ----
    side = side_panel(c)                       # (y, z), front at y=0
    side_L = mirror_x(side, c.D)               # outside view of LEFT panel: front on the right
    side_R = side                              # outside view of RIGHT panel: front on the left
    top = top_bottom_panel(c, bottom=False)
    bot = top_bottom_panel(c, bottom=True)
    rear, rear_origin = rear_panel(c)

    parts2d = {
        "side_left": side_L, "side_right": side_R,
        "top": top, "bottom": bot, "rear": rear,
        "blank_1u_solid": flat_panel_1u(vent=False),
        "blank_1u_vent": flat_panel_1u(vent=True),
    }
    for name, cs in parts2d.items():
        k = kerf_comp(cs, c)
        x0, y0, x1, y1 = k.bounds()
        w, h = x1 - x0 + 10, y1 - y0 + 10
        placed = [(k, -x0 + 5, -y0 + 5)]
        write_svg(os.path.join(laser, f"part_{name}.svg"), placed, round(w, 2), round(h, 2), name)
        write_dxf(os.path.join(laser, f"part_{name}.dxf"), placed)

    # test-fit coupon: cut this first from an offcut to check tab/mortise/T-slot fit
    T = c.T
    cl = c.slot_clear / 2
    coupon_a = rect(0, 0, 30, 75) - union([
        rect(12 - cl, 8 - cl, 12 + T + cl, 48 + cl), circle(12 + T / 2, 62, M3_CLEAR)])
    coupon_b = union([rect(0, T, 75, T + 40), rect(8, 0, 48, T + 0.01)]) - tslot(62, T, +1, T)
    placed = [(kerf_comp(coupon_a, c), 5, 5), (kerf_comp(coupon_b, c), 45, 5)]
    write_svg(os.path.join(laser, "test_fit_coupon.svg"), placed, 130, 85, "test_fit_coupon")
    write_dxf(os.path.join(laser, "test_fit_coupon.dxf"), placed)

    # nested sheets (600 x 400), one set per material
    groups = {
        "6mm": [(n, parts2d[n]) for n in ("side_left", "side_right", "top", "bottom", "rear")],
        "4mm": [("blank_1u_solid", parts2d["blank_1u_solid"])] * 4 +
               [("blank_1u_vent", parts2d["blank_1u_vent"])] * 4,
    }
    sheet_report = []
    for mat, items in groups.items():
        sheets, misfits = nest([(n, kerf_comp(cs, c)) for n, cs in items])
        for i, parts in enumerate(sheets, 1):
            sname = f"sheet_{mat}_{i}"
            placed = [(cs, dx, dy) for _, cs, dx, dy, _ in parts]
            write_svg(os.path.join(laser, f"{sname}.svg"), placed, SHEET_W, SHEET_H, sname)
            write_dxf(os.path.join(laser, f"{sname}.dxf"), placed)
            names = ", ".join(n + (" (turned)" if t else "") for n, _, _, _, t in parts)
            sheet_report.append(f"{sname} ({mat} plywood): {names} -> OK")
        for n in misfits:
            sheet_report.append(f"{n}: DOES NOT FIT a {SHEET_W:g} x {SHEET_H:g} sheet")
            problems.append(f"laser part {n} does not fit the {SHEET_W:g} x {SHEET_H:g} mm laser")

    # ---- printed parts ----
    printed = {
        "foot": (part_foot(c), 4),
        # The clip is chiral (the deep rear-nut pocket opens on the front face only).
        # Per clip position: the left one is as modelled or upside down (= mirrored),
        # the right one is mirrored or upside down + mirrored (= as modelled). So every
        # position needs exactly one normal and one mirrored clip.
        "rear_panel_clip": (part_clip(c), len(c.clips)),
        "rear_panel_clip_mirrored": (part_clip(c).mirror((1, 0, 0)), len(c.clips)),
        "rear_support_bracket": (part_bracket_print(c), 2),
        "blank_panel_1u": (part_blank(c, vent=False), 1),
        "vent_panel_1u": (part_blank(c, vent=True), 1),
        "shelf_1u": (part_shelf(c), 1),
    }
    print_report = []
    for name, (m, qty) in printed.items():
        bb = m.bounding_box()
        m = m.translate((-bb[0], -bb[1], -bb[2]))
        bb = m.bounding_box()
        write_stl(os.path.join(printd, f"{name}.stl"), m)
        dims = (bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2])
        fits = sorted(dims[:2])[1] <= 300 and dims[2] <= 300
        print_report.append(f"{name}: {dims[0]:.1f} x {dims[1]:.1f} x {dims[2]:.1f} mm, qty {qty}"
                            f" -> {'fits 300x300' if fits else 'TOO BIG'}")
        if not fits:
            problems.append(f"printed part {name} does not fit the 300 x 300 bed")

    # ---- assembly ----
    A = assemble(c)
    allm = munion(list(A.values()))
    for name, m in A.items():
        write_stl(os.path.join(asm, f"asm_{name}.stl"), m)
    write_stl(os.path.join(asm, "minirack_assembly.stl"), allm)
    bb = allm.bounding_box()

    # ---- interference check of the structural parts ----
    pairs = []
    keys = list(A.keys())
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            v = Manifold.batch_boolean([A[keys[i]], A[keys[j]]], OpType.Intersect).volume()
            if v > 0.5:
                pairs.append(f"{keys[i]} x {keys[j]}: {v:.1f} mm3")
    problems += [f"parts overlap: {p}" for p in pairs]
    height, depth = bb[5] - bb[2], bb[4] - bb[1]
    if height > c.max_height + 1e-6:
        warnings.append(f"height incl. feet {height:.1f} mm exceeds --max-height {c.max_height:g} mm")
    if depth > c.max_depth + 1e-6:
        warnings.append(f"depth {depth:.1f} mm exceeds --max-depth {c.max_depth:g} mm")

    # ---- report ----
    rep = []
    rep.append(f"# minirack {c.units}U - computed dimensions\n")
    rep.append("Generated by `generator/minirack.py`. Re-run the generator after changing parameters.\n")
    rep.append("## Parameters\n")
    rep.append("| parameter | value |\n|---|---|")
    for k in DEFAULTS:
        rep.append(f"| `{k}` | {getattr(c, k)} |")
    rep.append("\n## Overall\n")
    rep.append("| | mm |\n|---|---|")
    rep.append(f"| Outer width (top/bottom panel) | {c.W_OUT:.1f} |")
    rep.append(f"| Outer depth | {c.D:.1f} |")
    rep.append(f"| Height without feet (side panel) | {c.H_SIDE:.1f} |")
    rep.append(f"| Height with feet | {c.H_TOTAL:.1f} |")
    rep.append(f"| Rail length (buy Adam Hall 61535B{c.units}) | {c.rail_len:.1f} |")
    rep.append(f"| Assembly bounding box | {bb[3]-bb[0]:.1f} x {bb[4]-bb[1]:.1f} x {bb[5]-bb[2]:.1f} |")
    rep.append(f"| Clear width between side panels | {c.W_IN:.1f} |")
    rep.append(f"| Clear width between rails (equipment body max) | "
               f"{HOLE_SPACING_10IN - 2 * (c.rail_face - c.rail_hole_to_flange):.1f} |")
    rep.append(f"| Clear height between top and bottom panel | {c.H_IN:.1f} |")
    rep.append(f"| Rail face (mounting plane) behind front edge | {c.rail_recess:.1f} |")
    rep.append(f"| Usable depth behind rail face (to rear panel) | {c.rp_y - c.rail_face_y:.1f} |")
    rep.append(f"| Usable depth with rear panel removed | {c.D - c.rail_face_y:.1f} |")
    rep.append(f"| Rail bottom above floor panel top | {c.rail_z0 - c.T:.2f} |")
    rep.append(f"| Laser 1U panel ({c.panel_thickness:g} mm) front face behind front edge | "
               f"{c.rail_face_y - c.panel_thickness:.1f} |")
    rep.append(f"| Rail bolts at mid-U of | {', '.join(f'U{u}' for u in c.rail_bolt_us)} |")
    rep.append(f"| Rear panel clips | {2 * len(c.clips)} |")
    rep.append("\n## Example fit-outs in the 3D model\n")
    rep += [f"- U{u}: {FITOUT_LABELS[k]}" for k, u in sorted(c.fitouts.items(), key=lambda kv: kv[1])]
    rep.append("\n## Laser sheets (600 x 400)\n")
    rep += [f"- {s}" for s in sheet_report]
    rep.append("\n## Printed parts\n")
    rep += [f"- {s}" for s in print_report]
    rep.append("\n## Interference check (assembly)\n")
    rep += ([f"- {p}" for p in pairs] or ["- no overlapping parts"])
    rep.append("\n## Checks\n")
    rep += [f"- FAIL: {p}" for p in problems]
    rep += [f"- WARNING: {w}" for w in warnings]
    if not problems and not warnings:
        rep.append(f"- PASS: everything fits; height {height:.1f} <= {c.max_height:g}, depth {depth:.1f} <= {c.max_depth:g}")
    with open(os.path.join(asm, "dimensions.md"), "w") as f:
        f.write("\n".join(rep) + "\n")
    print("\n".join(rep))

    # ---- interactive viewer (self-contained HTML) ----
    write_viewer(c, A, os.path.join(asm, "viewer.html"), bb)
    return problems


VIEW_PARTS = [  # key, label, colour, source, explode vector (mm), metallic
    ("side_left", "Side panel L", "#d8b48a", "laser", (-90, 0, 0), False),
    ("side_right", "Side panel R", "#d8b48a", "laser", (90, 0, 0), False),
    ("top", "Top panel", "#e2c29b", "laser", (0, 0, 120), False),
    ("bottom", "Bottom panel", "#e2c29b", "laser", (0, 0, -90), False),
    ("rear", "Rear panel", "#cfa77a", "laser", (0, 140, 0), False),
    ("rail_left", "Rail L (61535B{n})", "#2b2d2f", "buy", (-40, -60, 0), True),
    ("rail_right", "Rail R (61535B{n})", "#2b2d2f", "buy", (40, -60, 0), True),
    ("clips", "Rear panel clips", "#3d7fb8", "print", (0, 90, 0), False),
    ("feet", "Feet", "#3d7fb8", "print", (0, 0, -140), False),
    ("brackets", "Rear support brackets", "#3d7fb8", "print", (0, 40, 30), False),
    ("shelf_1u", "{label} (U{u})", "#7a9c5a", "print", (0, -220, 0), False),
    ("vent_1u", "{label} (U{u})", "#7a9c5a", "print", (0, -170, 0), False),
    ("blank_1u", "{label} (U{u})", "#7a9c5a", "print", (0, -170, 0), False),
    ("laser_blank_1u", "{label} (U{u})", "#c99a66", "laser", (0, -170, 0), False),
    ("laser_vent_1u", "{label} (U{u})", "#c99a66", "laser", (0, -170, 0), False),
]
FITOUT_LABELS = {
    "shelf_1u": "1U shelf (printed)", "vent_1u": "1U vent panel (printed)",
    "blank_1u": "1U blank (printed)", "laser_blank_1u": "1U flat blank (laser, 4 mm)",
    "laser_vent_1u": "1U flat vented (laser, 4 mm)",
}


VIEWER_UNITS = ALLOWED_UNITS          # heights selectable in the viewer


def _encode_geometry(m: Manifold):
    """Compact mesh for the viewer: vertices quantised to uint16 per axis over the
    part's bounding box (~0.01 mm), indices uint16/uint32. Returns (record, offset)."""
    import base64
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(np.float64)
    t = np.asarray(mesh.tri_verts).astype(np.uint32).ravel()
    lo = v.min(axis=0)
    ext = np.maximum(v.max(axis=0) - lo, 1e-6)
    q = np.round((v - lo) / ext * 65535).astype("<u2")
    idx = t.astype("<u2") if len(v) < 65536 else t.astype("<u4")
    rec = dict(s=[float(x) / 65535 for x in ext], n=int(len(v)), w=2 if idx.dtype.itemsize == 2 else 4,
               v=base64.b64encode(q.tobytes()).decode(), i=base64.b64encode(idx.tobytes()).decode())
    return rec, [float(x) for x in lo]


def _viewer_size(c: Cfg, A, geos):
    """One rack height for the viewer; geometry goes into the shared pool `geos`."""
    import hashlib
    parts = []
    for key, label, colour, src, ex, metal in VIEW_PARTS:
        if key not in A:
            continue
        rec, off = _encode_geometry(A[key])
        gid = hashlib.sha1((rec["v"] + rec["i"] + repr(rec["s"])).encode()).hexdigest()[:12]
        geos.setdefault(gid, rec)
        name = label.format(n=c.units, u=c.fitouts.get(key, ""),
                            label=FITOUT_LABELS.get(key, "").replace(" (printed)", "")
                            .replace(" (laser, 4 mm)", ""))
        parts.append(dict(key=key, name=name, color=colour, src=src, explode=ex, metal=metal,
                          g=gid, o=off))
    return dict(
        units=c.units,
        center=[c.W_OUT / 2, c.D / 2, c.H_SIDE / 2],
        over=c.H_TOTAL > c.max_height + 1e-6,
        dims=[["W", f"{c.W_OUT:.1f}"], ["D", f"{c.D:.1f}"], ["H", f"{c.H_TOTAL:.1f} mm"],
              ["opening", f"{HOLE_SPACING_10IN - 2 * (c.rail_face - c.rail_hole_to_flange):.1f}"],
              ["usable depth", f"{c.rp_y - c.rail_face_y:.0f}"], ["ply", f"{c.T:g} mm"]],
        parts=parts)


def write_viewer(c: Cfg, A, path, bb):
    """Self-contained viewer with every height from 4U to 12U; opens on c.units.
    Other heights use the same parameters except units (rail length derived)."""
    import json
    geos, sizes = {}, {}
    units = sorted(VIEWER_UNITS)
    for u in units:
        if u == c.units:
            cu, Au = c, A
        else:
            args = dict(c.args, units=u, rail_len=None)
            cu = Cfg(**args)
            Au = assemble(cu)
        sizes[str(u)] = _viewer_size(cu, Au, geos)
    data = dict(default=c.units, max_height=c.max_height, sizes=sizes, geos=geos)
    tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer_template.html")
    with open(tpl_path) as f:
        tpl = f.read()
    body = tpl.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    with open(path, "w") as f:
        f.write('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
                '</head><body>\n' + body + "\n</body></html>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k, v in DEFAULTS.items():
        ap.add_argument("--" + k.replace("_", "-"), type=PARAM_TYPES.get(k, type(v)), default=None)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    a = vars(ap.parse_args())
    out = a.pop("out")
    c = Cfg(**a)
    problems = build(c, os.path.abspath(out))
    if problems:
        print("\nFAILED checks:\n  " + "\n  ".join(problems), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
