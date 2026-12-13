"""Turn a short animation video into a transparent 6x5 sprite sheet.

Usage (from the repo root, on a computer with ffmpeg, Pillow, numpy and
OpenCV):

    python tools/video_to_sheet.py VIDEO.mp4 OUT_SHEET.png [--frames 30]
        [--figure-height 400]

The video should show one character on a flat background (white, green,
magenta...) with a still camera. The background colour is read from the
image border. Frames are taken evenly across the whole video, so a video
whose last frame leads back into its first gives a seamless loop.

The background is removed by flood-filling from the image border, so
light parts of the character (highlights, white cloth) are kept as long as
they are not connected to the background. Edges are softened and the
background colour is taken out of edge pixels so no halo is left.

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


def key_out(rgb, bg):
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
    out = np.dstack([np.where(alpha[..., None] > 0, fg, 0),
                     alpha * 255]).astype(np.uint8)
    return out


def build_sheet(frames, figure_height):
    keyed = [key_out(f, background_colour(frames)) for f in frames]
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
    args = ap.parse_args()
    work = tempfile.mkdtemp()
    try:
        frames = extract_frames(args.video, args.frames, work)
    finally:
        shutil.rmtree(work)
    sheet = build_sheet(frames, args.figure_height)
    sheet.save(args.out)
    print('{}: {} frames, sheet {}x{}'.format(args.out, len(frames),
                                              *sheet.size))


if __name__ == '__main__':
    main()
