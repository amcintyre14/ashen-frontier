"""Turn a short animation video into a transparent 6x5 sprite sheet.

Usage (from the repo root, on a computer with ffmpeg, Pillow, numpy and
OpenCV):

    python tools/video_to_sheet.py VIDEO.mp4 OUT_SHEET.png [--frames 30]
        [--figure-height 280] [--protect]

The video should show one character on a flat background (white, green,
magenta...) with a still camera. The background colour is read from the
image border. Frames are taken evenly across the whole video, so a video
whose last frame leads back into its first gives a seamless loop.

The background is removed by flood-filling from the image border, so
light parts of the character (highlights, white cloth) are kept as long as
they are not connected to the background. Edges are softened and the
background colour is taken out of edge pixels so no halo is left.

With a green (or magenta) screen, background-coloured specks inside the
character are painted over from the surrounding colours, and any colour
spill left on the edges is removed. Use green only for characters with no
green in their design, magenta for those that wear green. If a character
that wears the screen colour was filmed on it anyway, pass --protect: then
only specks close to the bright screen colour are painted over and spill
is removed from the outline only, so their own green (or magenta) stays.

The sheet then goes through tools/slice_sprites.py like any other sheet.
"""
import argparse
import glob
import os
import shutil
import subprocess
import tempfile

import cv2
import numpy as np
from PIL import Image

NEAR_BG = 24          # max channel difference that still counts as background
EDGE_FADE = (12, 90)  # edge pixels fade from transparent to solid over this
EDGE_BAND = 3         # pixels next to the background that get soft edges
HOLE_MIN = 600        # enclosed background-coloured gaps bigger than this
HOLE_FLAT = 10        #   and this close to the background are cut out too
CELL_PAD = 0.12       # empty space around the figure, share of the cell
GRID = (6, 5)
SPILL = 18            # a screen colour this far above the other channels is
                      # a speck of background, painted over from around it
PROTECT_NEAR = 90     # with --protect, a speck must also be this close to
                      # the screen colour (dark or muted greens are kept)


def extract_frames(video, count, workdir):
    subprocess.run(['ffmpeg', '-v', 'error', '-i', video,
                    os.path.join(workdir, 'f_%04d.png')], check=True)
    files = sorted(glob.glob(os.path.join(workdir, 'f_*.png')))
    picks = [files[int(i * len(files) / count)] for i in range(count)]
    return [np.asarray(Image.open(f).convert('RGB')) for f in picks]


def background_colour(frames):
    f = frames[0]
    border = np.concatenate([f[0], f[-1], f[:, 0], f[:, -1]])
    return np.median(border, axis=0)


def screen_channels(bg):
    """Which channels make up a coloured screen: [1] for green, [0, 2] for
    magenta; None for white, grey or other unsaturated backgrounds."""
    if bg.max() - bg.min() < 80:
        return None
    hi = [c for c in range(3) if bg[c] > bg.min() + 80]
    return hi if len(hi) in (1, 2) else None


def screen_spill(img, bg):
    """How strongly each pixel leans toward the screen colour."""
    hi = screen_channels(bg)
    if hi is None:
        return None
    lo = [c for c in range(3) if c not in hi]
    return img[..., hi].min(axis=2) - img[..., lo].max(axis=2)


def despill(img, bg):
    hi = screen_channels(bg)
    lo = [c for c in range(3) if c not in hi]
    cap = img[..., lo].max(axis=2)
    out = img.copy()
    for c in hi:
        out[..., c] = np.minimum(out[..., c], cap)
    return out


def key_out(rgb, bg, protect=False):
    """Return an RGBA image with the background removed."""
    img = rgb.astype(np.float32)
    dist = np.abs(img - bg).max(axis=2)
    near = (dist < NEAR_BG).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(near, 4)
    h, w = near.shape
    edge_labels = set(np.unique(np.concatenate(
        [labels[0], labels[-1], labels[:, 0], labels[:, -1]])))
    bg_mask = np.zeros_like(near, bool)
    for lab in range(1, n):
        comp = labels == lab
        if lab in edge_labels and near[comp].any():
            bg_mask |= comp
        elif (stats[lab, cv2.CC_STAT_AREA] >= HOLE_MIN
              and dist[comp].mean() < HOLE_FLAT):
            bg_mask |= comp            # gap enclosed by arms, legs, weapon
    spill = screen_spill(img, bg)
    if spill is not None:
        specks = (spill > SPILL) & ~bg_mask
        if protect:
            specks &= dist < PROTECT_NEAR
        specks = cv2.dilate(specks.astype(np.uint8), np.ones((3, 3), np.uint8))
        specks &= ~bg_mask
        img = cv2.inpaint(rgb, specks.astype(np.uint8), 3,
                          cv2.INPAINT_TELEA).astype(np.float32)
    alpha = np.where(bg_mask, 0.0, 1.0)
    band = cv2.dilate(bg_mask.astype(np.uint8),
                      np.ones((2 * EDGE_BAND + 1,) * 2, np.uint8)) > 0
    band &= ~bg_mask
    lo, hi = EDGE_FADE
    soft = np.clip((dist - lo) / float(hi - lo), 0, 1)
    alpha[band] = soft[band]
    # take the background colour out of semi-transparent edge pixels
    a = np.maximum(alpha, 1e-3)[..., None]
    fg = np.clip(bg + (img - bg) / a, 0, 255)
    if spill is not None:          # no screen colour left on the edges
        clean = despill(fg, bg)
        if protect:
            edge = (band | (alpha < 1))[..., None]
            fg = np.where(edge, clean, fg)
        else:
            fg = clean
    out = np.dstack([np.where(alpha[..., None] > 0, fg, 0),
                     alpha * 255]).astype(np.uint8)
    return out


def build_sheet(frames, figure_height, protect=False):
    bg = background_colour(frames)
    keyed = [key_out(f, bg, protect) for f in frames]
    # one crop box for every frame, so the character never shifts
    ys, xs = np.nonzero(np.max([k[..., 3] for k in keyed], axis=0) > 8)
    crop = [k[ys.min():ys.max() + 1, xs.min():xs.max() + 1] for k in keyed]
    ch, cw = crop[0].shape[:2]
    scale = figure_height / float(ch)
    fw, fh = int(round(cw * scale)), int(round(ch * scale))
    cell_h = int(fh / (1 - 2 * CELL_PAD))
    cell_w = int(max(fw / (1 - 2 * CELL_PAD), cell_h * 0.6))
    cols, rows = GRID
    sheet = Image.new('RGBA', (cols * cell_w, rows * cell_h), (0, 0, 0, 0))
    for i, c in enumerate(crop):
        im = Image.fromarray(c).resize((fw, fh), Image.LANCZOS)
        cx, cy = (i % cols) * cell_w, (i // cols) * cell_h
        sheet.paste(im, (cx + (cell_w - fw) // 2,
                         cy + cell_h - int(cell_h * CELL_PAD) - fh), im)
    return sheet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('out')
    ap.add_argument('--frames', type=int, default=30)
    ap.add_argument('--figure-height', type=int, default=280)
    ap.add_argument('--protect', action='store_true',
                    help='the character wears the screen colour')
    args = ap.parse_args()
    work = tempfile.mkdtemp()
    try:
        frames = extract_frames(args.video, args.frames, work)
    finally:
        shutil.rmtree(work)
    sheet = build_sheet(frames, args.figure_height, args.protect)
    sheet.save(args.out)
    print('{}: {} frames, sheet {}x{}'.format(args.out, len(frames),
                                              *sheet.size))


if __name__ == '__main__':
    main()
