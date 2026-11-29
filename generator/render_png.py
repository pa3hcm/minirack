# SPDX-FileCopyrightText: 2026 Ernest Neijenhuis
# SPDX-License-Identifier: CC-BY-NC-4.0
"""Tiny software renderer: orthographic z-buffer render of STLs to PNG."""
import struct, sys, zlib, math, os
import numpy as np

def load_stl(p):
    b = open(p, 'rb').read()
    n = struct.unpack('<I', b[80:84])[0]
    rec = np.frombuffer(b[84:84 + n * 50], dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    return rec['v'].astype(np.float64)

def hexrgb(h):
    h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], float)

def render(parts, view_dir, up, W=1000, H=1000, out='out.png', margin=0.06, clip=None):
    d = np.array(view_dir, float); d /= np.linalg.norm(d)
    r = np.cross(d, up); r /= np.linalg.norm(r)   # screen x
    u = np.cross(r, d)                            # screen y
    allv = np.concatenate([p[0].reshape(-1, 3) for p in parts])
    sx, sy = allv @ r, allv @ u
    x0, x1, y0, y1 = sx.min(), sx.max(), sy.min(), sy.max()
    s = min(W / (x1 - x0), H / (y1 - y0)) * (1 - 2 * margin)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    img = np.full((H, W, 3), 240.0); zb = np.full((H, W), np.inf)
    light = -np.array([-0.4, -0.7, -0.6]); light /= np.linalg.norm(light)
    for tris, col in parts:
        if clip is not None:
            c = tris.mean(axis=1)
            tris = tris[clip(c)]
        if len(tris) == 0: continue
        nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        ln = np.linalg.norm(nrm, axis=1); ok = ln > 1e-9
        tris, nrm = tris[ok], nrm[ok] / ln[ok, None]
        shade = 0.45 + 0.55 * np.abs(nrm @ light)
        P = np.stack([(tris @ r - cx) * s + W / 2, H / 2 - (tris @ u - cy) * s, tris @ d], axis=2)
        for t in range(len(P)):
            p = P[t]
            minx, maxx = int(max(0, math.floor(p[:, 0].min()))), int(min(W - 1, math.ceil(p[:, 0].max())))
            miny, maxy = int(max(0, math.floor(p[:, 1].min()))), int(min(H - 1, math.ceil(p[:, 1].max())))
            if minx > maxx or miny > maxy: continue
            (ax, ay, az), (bx, by, bz), (qx, qy, qz) = p
            den = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
            if abs(den) < 1e-12: continue
            xs, ys = np.meshgrid(np.arange(minx, maxx + 1) + 0.5, np.arange(miny, maxy + 1) + 0.5)
            w0 = ((by - qy) * (xs - qx) + (qx - bx) * (ys - qy)) / den
            w1 = ((qy - ay) * (xs - qx) + (ax - qx) * (ys - qy)) / den
            w2 = 1 - w0 - w1
            m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not m.any(): continue
            z = w0 * az + w1 * bz + w2 * qz
            sub = zb[miny:maxy + 1, minx:maxx + 1]
            m &= z < sub
            sub[m] = z[m]
            img[miny:maxy + 1, minx:maxx + 1][m] = col * shade[t]
    # edge darkening from depth discontinuities
    zf = np.where(np.isinf(zb), 1e6, zb)
    e = np.zeros_like(zf, bool)
    e[1:, :] |= np.abs(zf[1:, :] - zf[:-1, :]) > 3
    e[:, 1:] |= np.abs(zf[:, 1:] - zf[:, :-1]) > 3
    img[e] *= 0.45
    write_png(out, img.clip(0, 255).astype(np.uint8))

def write_png(path, a):
    h, w, _ = a.shape
    raw = b''.join(b'\x00' + a[i].tobytes() for i in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    open(path, 'wb').write(png)

if __name__ == '__main__':
    asm, outdir = sys.argv[1], sys.argv[2]
    cols = {'laser_blank_1u': '#c99a66', 'laser_vent_1u': '#c99a66', 'side_left': '#d8b48a', 'side_right': '#d8b48a', 'top': '#e2c29b', 'bottom': '#e2c29b', 'rear': '#cfa77a',
            'rail_left': '#3a3d40', 'rail_right': '#3a3d40', 'clips': '#3d7fb8', 'feet': '#3d7fb8', 'brackets': '#3d7fb8',
            'shelf_1u': '#7a9c5a', 'vent_1u': '#7a9c5a', 'blank_1u': '#7a9c5a'}
    parts = {k: (load_stl(os.path.join(asm, f'asm_{k}.stl')), hexrgb(v)) for k, v in cols.items()
             if os.path.exists(os.path.join(asm, f'asm_{k}.stl'))}  # small racks skip some fit-outs
    which = sys.argv[3] if len(sys.argv) > 3 else 'all'
    Z = (0, 0, 1)
    if which in ('all', 'iso'):
        render(list(parts.values()), (0.75, 1, -0.6), Z, out=os.path.join(outdir, 'render_iso.png'))
    if which in ('all', 'rear'):
        render(list(parts.values()), (-0.5, -1, -0.45), Z, out=os.path.join(outdir, 'render_rear_iso.png'))
    if which in ('all', 'front'):
        render(list(parts.values()), (0, 1, 0), Z, out=os.path.join(outdir, 'render_front.png'))
    if which in ('all', 'iso_notop'):
        ps = [v for k, v in parts.items() if k not in ('top', 'side_left')]
        render(ps, (0.75, 1, -0.6), Z, out=os.path.join(outdir, 'render_iso_open.png'))
    if which in ('all', 'section'):
        # section through the left rail bolts (cut away everything x > 60), seen from +x
        render(list(parts.values()), (-1, 0, 0), Z, out=os.path.join(outdir, 'render_section_left.png'),
               clip=lambda c: c[:, 0] < 60)
