"""Slice a hero sprite sheet into animation frames for the game.

The sheet must have a transparent background, one animation per row.
Frames are aligned on a shared canvas (feet on the bottom edge, body
centred) so animations don't jitter, and written as
assets/heroes/<hero>/<anim>_<nn>.png plus sprites.json.

Usage (from the repo root, on a computer with Pillow, numpy and scipy):

    python tools/slice_sprites.py SHEET.png HERO SPEC.json

SPEC.json is either
  - a list of rows, one animation per row: [{"name": "idle", "frames": 11}, ...]
    (frames are body-centred; good for sheets whose rows are uneven), or
  - an even grid read left to right, top to bottom:
    {"grid": [cols, rows], "anims": [{"name": "idle", "frames": 24}]}
    Frames keep their position inside their cell, so a smooth sway drawn by
    the artist stays smooth; only the feet are pinned to one baseline.
    An anim may set "mode": "pingpong" to play forward then backward, for
    sheets whose last frame doesn't flow back into the first.
    Optional "clear_below": [low, high] removes a faint background haze:
    alpha under low becomes transparent, low..high fades in, above stays.
See tools/sprite_specs/ for examples.
"""
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image

ALPHA_MIN = 40      # pixels more transparent than this count as background
SPECK_SHARE = 0.01  # detached bits smaller than this share of a frame are dropped
TOP_BAND = 0.2      # ...and so are pieces up to TOP_SHARE that sit entirely
TOP_SHARE = 0.08    # in the top TOP_BAND of the frame (feet from the row above)


def row_bounds(alpha, n_rows):
    """Split the sheet into n_rows bands at the quietest horizontal lines."""
    prof = alpha.sum(1).astype(float)
    sm = np.convolve(prof, np.ones(5) / 5, 'same')
    h = len(prof)
    nz = np.nonzero(prof > 0)[0]
    top, bottom = nz[0], nz[-1] + 1
    pitch = (bottom - top) / n_rows
    cuts = [top]
    # Rows need not be the same height: search for each boundary in a
    # window after the previous one.
    for k in range(1, n_rows):
        lo = int(cuts[-1] + pitch * 0.72)
        hi = int(min(bottom - pitch * 0.5, cuts[-1] + pitch * 1.2))
        cuts.append(lo + int(np.argmin(sm[lo:max(hi, lo + 1)])))
    cuts.append(min(h, bottom))
    return cuts


def frame_boxes(alpha, y0, y1, n):
    """Split one row into n frames at the quietest vertical lines."""
    prof = alpha[y0:y1].sum(0).astype(float)
    sm = np.convolve(prof, np.ones(5) / 5, 'same')
    nz = np.nonzero(prof > 0)[0]
    x0, x1 = nz[0], nz[-1] + 1
    pitch = (x1 - x0) / n
    cuts = [x0]
    for k in range(1, n):
        guess = int(x0 + k * pitch)
        lo, hi = int(guess - pitch * 0.35), int(guess + pitch * 0.35)
        cuts.append(lo + int(np.argmin(sm[lo:hi])))
    cuts.append(x1)
    boxes = []
    for k in range(n):
        sub = alpha[y0:y1, cuts[k]:cuts[k + 1]]
        ys = np.nonzero(sub.any(1))[0]
        xs = np.nonzero(sub.any(0))[0]
        boxes.append((cuts[k] + xs[0], y0 + ys[0],
                      cuts[k] + xs[-1] + 1, y0 + ys[-1] + 1))
    return boxes


def drop_specks(crop):
    """Remove small detached fragments (bits of the neighbouring row)."""
    from scipy import ndimage
    a = np.array(crop)
    mask = a[..., 3] > ALPHA_MIN
    labels, n = ndimage.label(mask, structure=np.ones((3, 3)))
    if n <= 1:
        return crop
    sizes = ndimage.sum(mask, labels, range(1, n + 1))
    total = mask.sum()
    h = mask.shape[0]
    keep = np.zeros(n + 1, bool)
    for i, sl in enumerate(ndimage.find_objects(labels), start=1):
        share = sizes[i - 1] / total
        # Bits of the row above sit along the top edge.
        on_top = sl[0].stop <= h * TOP_BAND
        keep[i] = share >= SPECK_SHARE and not (on_top and share < TOP_SHARE)
    # Faint glow pixels below ALPHA_MIN stay only near kept parts.
    near = ndimage.binary_dilation(keep[labels], iterations=6)
    a[..., 3] = np.where(near, a[..., 3], 0)
    return Image.fromarray(a)


def body_centre(alpha_crop):
    """Horizontal centre of mass: stable even when a sword sticks out."""
    cols = alpha_crop.sum(0).astype(float)
    return float((cols * np.arange(len(cols))).sum() / max(1.0, cols.sum()))


def _centres(profile, n):
    """Centres of the n widest runs of non-empty columns (or rows)."""
    on = profile > profile.max() * 0.02
    runs, start = [], None
    for i, v in enumerate(on):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(on)))
    runs = sorted(sorted(runs, key=lambda r: r[1] - r[0])[-n:])
    return [(a + b) / 2.0 for a, b in runs]


def fit_grid(im, cols, rows):
    """Measure where the columns and rows really are. Generated sheets are
    often not evenly spaced, which makes the character drift across a row
    and snap back at the next. Returns (x0, pitch_x, y0, pitch_y)."""
    mask = np.asarray(im)[..., 3] > ALPHA_MIN
    cx = _centres(mask.sum(0).astype(float), cols)
    cy = _centres(mask.sum(1).astype(float), rows)
    if len(cx) != cols or len(cy) != rows:
        return (im.width / (2.0 * cols), im.width / float(cols),
                im.height / (2.0 * rows), im.height / float(rows))
    px = np.polyfit(range(cols), cx, 1)
    py = np.polyfit(range(rows), cy, 1)
    return px[1], px[0], py[1], py[0]


def cell_figure(a, cx, cy, cw, ch):
    """The figure whose body sits in the cell centred at (cx, cy).

    Looks in a window twice the cell's width so a sword or slash that
    reaches past the cell edge is kept whole, and keeps only the pieces
    whose centre lies inside the cell (the neighbours' bits are dropped).
    Returns (RGBA crop, left, top) in sheet coordinates, or None.
    """
    from scipy import ndimage
    h, w = a.shape[:2]
    x0, x1 = int(max(0, cx - cw)), int(min(w, cx + cw))
    y0, y1 = int(max(0, cy - ch / 2)), int(min(h, cy + ch / 2))
    win = a[y0:y1, x0:x1].copy()
    mask = win[..., 3] > ALPHA_MIN
    labels, n = ndimage.label(mask, structure=np.ones((3, 3)))
    if n == 0:
        return None
    idx = range(1, n + 1)
    cents = ndimage.center_of_mass(mask, labels, idx)
    sizes = ndimage.sum(mask, labels, idx)
    total = float(sum(sizes))
    keep = np.zeros(n + 1, bool)
    for i, (yy, xx) in enumerate(cents, start=1):
        keep[i] = (abs(xx + x0 - cx) <= cw / 2
                   and sizes[i - 1] >= SPECK_SHARE * total)
    if not keep.any():
        return None
    near = ndimage.binary_dilation(keep[labels], iterations=6)
    win[..., 3] = np.where(near, win[..., 3], 0)
    m = win[..., 3] > ALPHA_MIN
    ys = np.nonzero(m.any(1))[0]
    xs = np.nonzero(m.any(0))[0]
    crop = Image.fromarray(win[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1])
    return crop, x0 + xs[0], y0 + ys[0]


def feet_x(alpha):
    """Horizontal centre of the lowest few rows (where the feet are)."""
    ys = np.nonzero(alpha.any(1))[0]
    low = alpha[max(0, ys[-1] - 6):ys[-1] + 1]
    return float(np.nonzero(low.any(0))[0].mean())


def grid_frames(im, spec):
    """Grid sheets. Returns ({anim: [frames]}, {anim: (w, h)}, {anim: hit}).

    Frames keep their position relative to their (measured) cell, so the
    artist's sway and bounce stay smooth, and each canvas is centred on the
    body so switching animations doesn't shift the hero sideways.
    Options: "keep_y" (feet leave the ground: keep the bounce),
    "pin_feet_x" (planted feet: remove any sideways drift of the feet).
    An anim with "hit": "auto" records the frame where the weapon first
    reaches near its furthest point (when damage should appear).
    """
    cols, rows = spec['grid']
    x_mid, cw, y_mid, ch = fit_grid(im, cols, rows)
    a = np.asarray(im)
    keep_y = spec.get('keep_y', False)
    pin_x = spec.get('pin_feet_x', False)
    cells = []
    for r in range(rows):
        for c in range(cols):
            cx, cy = x_mid + c * cw, y_mid + r * ch
            fig = cell_figure(a, cx, cy, cw, ch)
            if fig is None:
                continue
            crop, left, top = fig
            al = np.asarray(crop)[..., 3] > ALPHA_MIN
            cols_ = al.sum(0).astype(float)
            centre = float((cols_ * np.arange(len(cols_))).sum() / cols_.sum())
            cells.append({'img': crop,
                          'x': left - (cx - cw / 2),    # left edge in cell
                          'y': top - (cy - ch / 2),     # top edge in cell
                          'w': crop.width, 'h': crop.height,
                          'centre': centre, 'feet': feet_x(al)})

    frames, sizes, hits, i = {}, {}, {}, 0
    for anim in spec['anims']:
        group = cells[i:i + anim['frames']]
        i += anim['frames']
        if pin_x:            # every frame's feet where the first frame's are
            ref = group[0]['x'] + group[0]['feet']
            for g in group:
                g['x'] = ref - g['feet']
        # Centre: the first frame's body (pinned) or the average body.
        if pin_x:
            mid = group[0]['x'] + group[0]['centre']
        else:
            mid = sum(g['x'] + g['centre'] for g in group) / len(group)
        half = max(max(mid - g['x'], g['x'] + g['w'] - mid) for g in group)
        width = int(np.ceil(half * 2)) + 4
        if keep_y:
            top = min(g['y'] for g in group)
            height = int(max(g['y'] + g['h'] for g in group) - top) + 2
        else:
            height = max(g['h'] for g in group) + 2
        out = []
        for g in group:
            canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
            px = int(round(width / 2.0 + g['x'] - mid))
            py = int(round(g['y'] - top + 1)) if keep_y else height - g['h']
            canvas.paste(g['img'], (px, py), g['img'])
            out.append(canvas)
        frames[anim['name']] = out
        sizes[anim['name']] = (width, height)
        if anim.get('hit') == 'auto':
            reach = [g['x'] + g['w'] for g in group]
            far = max(reach)
            hits[anim['name']] = next(k for k, v in enumerate(reach)
                                      if v >= group[0]['x'] + group[0]['w']
                                      + 0.9 * (far - group[0]['x']
                                               - group[0]['w']))
        elif isinstance(anim.get('hit'), int):
            hits[anim['name']] = anim['hit'] - 1          # 1-based in specs
    return frames, sizes, hits


def write_set(hero, frames, sizes, out_root, tag='', modes=None, add=False,
              hits=None):
    """Write frames and sprites.json. tag (from the sheet's contents) goes in
    every file name, so a new sheet never reuses an old file name that
    Pythonista may have cached. add=True keeps the hero's other animations.
    """
    out_dir = os.path.join(out_root, hero)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, 'sprites.json')
    manifest = {'anims': {}}
    if add and os.path.exists(path):
        with open(path) as fh:
            manifest = json.load(fh)
    if add:
        # Remove only the old frames of the animations being replaced.
        for name in frames:
            old = manifest['anims'].get(name)
            if old:
                pat = old.get('file', name + '_{:02d}.png')
                for i in range(old['frames']):
                    f = os.path.join(out_dir, pat.format(i))
                    if os.path.exists(f):
                        os.remove(f)
    else:
        for old in os.listdir(out_dir):
            if old.endswith('.png'):
                os.remove(os.path.join(out_dir, old))
    for name, imgs in frames.items():
        pattern = '{}_{}_{{:02d}}.png'.format(name, tag) if tag else \
            name + '_{:02d}.png'
        for i, img in enumerate(imgs):
            img.save(os.path.join(out_dir, pattern.format(i)))
        w, h = int(sizes[name][0]), int(sizes[name][1])
        entry = {'frames': len(imgs), 'file': pattern, 'size': [w, h]}
        if modes and modes.get(name):
            entry['mode'] = modes[name]
        if hits and name in hits:
            entry['hit'] = int(hits[name])      # 0-based frame index
        manifest['anims'][name] = entry
    # The idle canvas sets the hero's on-screen scale for every animation.
    ref = manifest['anims'].get('idle') or next(iter(manifest['anims'].values()))
    manifest['frame_size'] = ref['size']
    with open(path, 'w') as fh:
        json.dump(manifest, fh, indent=2)
    print('{}: {} animations ({})'.format(hero, len(manifest['anims']), ', '.join(
        '{} {} frames {}x{}'.format(k, v['frames'], *v['size'])
        for k, v in manifest['anims'].items())))


def main(sheet_path, hero, spec_path, out_root='assets/heroes'):
    spec = json.load(open(spec_path))
    im = Image.open(sheet_path).convert('RGBA')
    with open(sheet_path, 'rb') as fh:
        tag = hashlib.sha1(fh.read()).hexdigest()[:6]
    if isinstance(spec, dict) and spec.get('clear_below'):
        low, high = spec['clear_below']
        arr = np.array(im).astype(float)
        al = arr[..., 3]
        # Below low: gone. Between low and high: faded in proportion.
        # Above high: unchanged. (Never makes a pixel more opaque.)
        arr[..., 3] = al * np.clip((al - low) / float(high - low), 0, 1)
        im = Image.fromarray(arr.astype(np.uint8))
    if isinstance(spec, dict) and 'grid' in spec:
        frames, sizes, hits = grid_frames(im, spec)
        modes = {a['name']: a.get('mode') for a in spec['anims']}
        write_set(hero, frames, sizes, out_root, tag, modes,
                  add=spec.get('add', False), hits=hits)
        return
    a = np.asarray(im)
    alpha = a[..., 3] > ALPHA_MIN
    bounds = row_bounds(alpha, len(spec))

    frames = {}          # anim -> list of (crop image, centre x)
    for r, row in enumerate(spec):
        boxes = frame_boxes(alpha, bounds[r], bounds[r + 1], row['frames'])
        if row.get('skip'):
            continue
        for (x0, y0, x1, y1) in boxes:
            crop = drop_specks(im.crop((x0, y0, x1, y1)))
            ca = np.asarray(crop)[..., 3] > ALPHA_MIN
            ys = np.nonzero(ca.any(1))[0]
            xs = np.nonzero(ca.any(0))[0]
            crop = crop.crop((xs[0], ys[0], xs[-1] + 1, ys[-1] + 1))
            frames.setdefault(row['name'], []).append(
                (crop, body_centre(np.asarray(crop)[..., 3] > ALPHA_MIN)))

    # One canvas size for every frame: tallest frame, widest half-width.
    half = max(max(c, f.width - c) for fs in frames.values() for f, c in fs)
    w = int(np.ceil(half * 2)) + 4
    h = max(f.height for fs in frames.values() for f, c in fs) + 2

    out_dir = os.path.join(out_root, hero)
    os.makedirs(out_dir, exist_ok=True)
    for old in os.listdir(out_dir):
        if old.endswith('.png'):
            os.remove(os.path.join(out_dir, old))
    manifest = {'frame_size': [w, h], 'anims': {}}
    for r, row in enumerate(spec):
        name = row['name']
        if row.get('skip') or name not in frames or name in manifest['anims']:
            continue
        for i, (f, c) in enumerate(frames[name]):
            canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            canvas.paste(f, (int(round(w / 2 - c)), h - f.height), f)
            canvas.save(os.path.join(out_dir, '{}_{:02d}.png'.format(name, i)))
        manifest['anims'][name] = {'frames': len(frames[name])}
    with open(os.path.join(out_dir, 'sprites.json'), 'w') as fh:
        json.dump(manifest, fh, indent=2)
    print('{}: {} animations, {} frames, canvas {}x{}'.format(
        hero, len(manifest['anims']),
        sum(v['frames'] for v in manifest['anims'].values()), w, h))


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3])
