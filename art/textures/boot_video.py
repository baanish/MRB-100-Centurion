"""The MRB-100 Centurion's own boot video and boot page for the cockpit tac screen, drawn from the blockout's lines.

The game's BootHandler plays one clip per cockpit on the tac screen's MainPanel page while the BootSequence types its
check lines over it (BootHandler.cs: ShowBootSequenceInner). The clip renders into a 1024 x 512 texture (BootVideo,
aspect mode FitInside) that the page shows 583 px wide under its 25 px title bar, and BootHandler tints the clip's
RawImage with the theme's AllClear colour, so the clip is drawn white on black and every shade in it becomes a shade
of that green, drawn additive so black is clear. The game stretches the clip to last min(bootVideoTime,
bootSequenceTime), 5 s by default, so the clip is the stock clips' shape (1024 x 512, 60 fps, 4 s, VP8 .webm) holding a
5 s story squeezed into 4 s: in the cockpit it plays at 0.8x and every beat lands at its story time. It ends on the
title card, which stays on the page while the check lines finish, so the lower band of every frame is left dark for
those lines.

Beats (story seconds): 0.0 wake (hairline and frame), 0.5 the BDF insignia, 1.2 plan view drawn nose to tail,
2.2 the wing telescopes out with its span read off, 3.0 the airframe turns into a three-quarter view as the wing
retracts, 3.9 systems light in turn, 4.5 title card, held.

  python art/textures/boot_video.py [--edges NPZ] [--game-export DIR] [--out DIR] [--clip]

--edges is art/blender/boot_edges.py's output (default .cache/art/boot/centurion_edges.npz). The insignia is traced from
the game's own BDF_roundel.png in the builder's asset export (--game-export, or 'game_export' in tools/local-paths.json,
as faction_marks.py reads it), so the repository never holds it; the clip does. Writes to --out
(default .cache/art/boot/out): storyboard.png (the key frames as the page shows them), frame_<n>_<beat>.png (each key
frame at 1024 x 512 in the game's tint) and boot_page_final.png (the page after the last check line, at its 583 x 343
canvas pixels); with --clip also the clip itself, white on black, into the mod as CLIP (CenturionAuthor.Boot.cs
builds it into the tac screen), and centurion_boot_preview.mp4 (tinted on the page in story time with the check lines typing, at twice the page's pixels).
"""
import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I leaves the script's folder off the path
import faction_marks  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CLIP = ROOT / "unity/Assets/Blueprinter/Mods/centurion/Boot/Centurion_BootVideo.webm"
W, H = 1024, 512  # the BootVideo render texture
CLIP_FPS, CLIP_SECONDS = 60, 4.0  # the stock clips' frame rate and length
STORY_SECONDS = 5.0  # BootHandler.bootVideoTime: what the game stretches the clip to
SEQUENCE_SECONDS = 7.0  # BootHandler.bootSequenceTime: the check lines finish after the clip
PREVIEW_FPS = 30
SS = 2  # lines are drawn at twice the size and filtered down
TINT = np.array((.36, 1.0, .45))  # AllClear as the boot video shows it, read off a 0.35 capture: an approximation
PAGE = (583, 343)  # MainPanel in tac screen canvas px; the clip fits inside it under the title bar
TITLE_BAR = 25
TEXT_BAND = .56  # below this fraction of H the frame is kept dark for the check lines
SPAN_M = (43.6, 87.1)
KEY_FRAMES = (("wake", .35), ("insignia", .95), ("plan", 1.85), ("span", 2.85), ("turn", 3.6), ("systems", 4.3),
              ("title", STORY_SECONDS - .02))
SYSTEMS = (("ENG 1 2", ("nacelle", "nozzle", "fan", "pylon")), ("BAY F A", ("baydoor",)),
           ("SPAN", ("wing_tele",)), ("LASER", ("laser",)), ("RADAR", ("radar",)))
SYSTEM_STEP = .11
BASE_LEVEL, GHOST = .9, .3  # the airframe's lines, and its hidden lines as a share of them
# Line weight in clip px: the page shows the clip at 583 px across, about a fifth of a screen, so a line under 3 px
# thins to nothing in the cockpit.
LINE_PX = 3.5
FONT = Path("C:/Windows/Fonts/consola.ttf")  # page mock-up only, standing in for the game's own text

# The page's check lines: what the Centurion's BootSequence asset would hold. Tokens are BootHandler's; "OK" turns
# into the theme's bold green. Blank lines first, so the lines start under the clip's drawing band.
BOOT_TITLE = "CENTURION/OS 1.0 // MRB_100_CENTURION"
BOOT_LINES = ("",) * 11 + (
              "> Flight deck power up, crew of 2",
              "{new_line}",
              "SPAN DRIVE  OK     BAYS F/A   OK",
              "ENG 1/2     OK     NOSE RADAR OK",
              "LASER       OK     ECM        OK",
              "{new_line}",
              "> {faction} // {map_name} // HUD up")

# A stroke font on a 4 x 6 grid, y down: each glyph is a list of polylines. Drawn for this clip.
GLYPHS = {
    "A": [[(0, 6), (0, 2), (2, 0), (4, 2), (4, 6)], [(0, 3.5), (4, 3.5)]],
    "B": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(0, 0), (3, 0), (4, 1), (4, 2), (3, 3)]],
    "C": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5)]],
    "D": [[(0, 0), (0, 6), (2.5, 6), (4, 4.5), (4, 1.5), (2.5, 0), (0, 0)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    "G": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 3.5), (2.5, 3.5)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 0), (3, 0)], [(2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0, 3.5)], [(1.4, 2.7), (4, 6)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]],
    "P": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)]],
    "R": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)], [(2, 3), (4, 6)]],
    "S": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3), (4, 4), (4, 5), (3, 6), (1, 6), (0, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "W": [[(0, 0), (1, 6), (2, 3), (3, 6), (4, 0)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "Y": [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    "0": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)], [(3.5, 1), (.5, 5)]],
    "1": [[(1, 1), (2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "2": [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (0, 6), (4, 6)]],
    "3": [[(0, 0), (4, 0), (2, 2.5), (3, 2.5), (4, 3.5), (4, 5), (3, 6), (1, 6), (0, 5)]],
    "4": [[(3, 6), (3, 0), (0, 4), (4, 4)]],
    "5": [[(4, 0), (0, 0), (0, 2.5), (3, 2.5), (4, 3.5), (4, 5), (3, 6), (0, 6)]],
    "6": [[(3.5, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]],
    "7": [[(0, 0), (4, 0), (1.5, 6)]],
    "8": [[(1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (1, 3), (0, 4), (0, 5), (1, 6), (3, 6),
           (4, 5), (4, 4), (3, 3)]],
    "9": [[(4, 3), (1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (.5, 6)]],
    "-": [[(1, 3), (3, 3)]],
    ".": [[(1.8, 5.6), (2.2, 5.6), (2.2, 6), (1.8, 6), (1.8, 5.6)]],
    "/": [[(0, 6), (4, 0)]],
    "%": [[(0, 6), (4, 0)], [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)], [(3, 5), (4, 5), (4, 6), (3, 6), (3, 5)]],
    " ": [],
}


def ease(t):
    t = min(max(t, 0.), 1.)
    return t * t * (3 - 2 * t)


def phase(t, start, end):
    return ease((t - start) / (end - start))


class Airframe:
    """The blockout's parts: local vertices, triangles, feature edges, the edges two triangles share (for silhouettes)
    and one world matrix per wing state."""

    def __init__(self, path):
        d = np.load(path)
        self.parts = []
        for j, name in enumerate(d["names"]):
            tris = d[f"t{j}"]
            pairs = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
            owner = np.tile(np.arange(len(tris)), 3)
            order = np.lexsort((pairs[:, 1], pairs[:, 0]))
            pairs, owner = pairs[order], owner[order]
            same = np.all(pairs[1:] == pairs[:-1], 1)
            self.parts.append({"name": str(name), "v": d[f"v{j}"], "t": tris, "e": d[f"e{j}"],
                               "shared": (pairs[:-1][same], owner[:-1][same], owner[1:][same]), "m": d[f"m{j}"]})

    def world(self, span):
        """Each part's world vertices with the wing 'span' of the way from retracted to extended."""
        out = []
        for p in self.parts:
            m = p["m"][0] * (1 - span) + p["m"][1] * span
            out.append(p["v"] @ m[:3, :3].T + m[:3, 3])
        return out


def camera(turn):
    """View basis (right, up, toward the viewer) from straight above with the nose up, turning into a three-quarter
    view from ahead, right and above. Blender frame: x left, y aft, z up."""
    above, quarter = np.array((0., 0., 1.)), np.array((-.55, -.62, .56))
    toward = above * (1 - turn) + quarter * turn
    toward /= np.linalg.norm(toward)
    up_hint = np.array((0., -1., 0.)) * (1 - turn) + np.array((0., 0., 1.)) * turn
    right = np.cross(up_hint, toward)
    right /= np.linalg.norm(right)
    return right, np.cross(toward, right), toward


def project(verts, view, fit):
    right, up, toward = view
    scale, cx, cy = fit
    return np.stack([verts @ right * scale + cx, -(verts @ up) * scale + cy, verts @ toward], -1)


def fit_box(verts, view, box):
    right, up, _ = view
    xs, ys = verts @ right, -(verts @ up)
    scale = min((box[2] - box[0]) / np.ptp(xs), (box[3] - box[1]) / np.ptp(ys))
    return (scale, (box[0] + box[2]) / 2 - (xs.min() + xs.max()) / 2 * scale,
            (box[1] + box[3]) / 2 - (ys.min() + ys.max()) / 2 * scale)


def draw_airframe(img, af, verts, view, fit, reveal, weight):
    """Hidden-line drawing: visible feature and silhouette edges at the part's weight, hidden ones at GHOST of it.
    'reveal(points)' gives 0..1 per screen point (the drawing sweep)."""
    size = img.size
    proj = [project(v, view, fit) for v in verts]
    tri = np.concatenate([pv[p["t"]] for p, pv in zip(af.parts, proj)])
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    n = np.cross(b - a, c - a)
    ok = np.abs(n[:, 2]) > 1e-9
    nz = np.where(ok, n[:, 2], 1)
    gx, gy = -n[:, 0] / nz, -n[:, 1] / nz
    g0 = a[:, 2] - gx * a[:, 0] - gy * a[:, 1]
    # Triangle ids, nearest drawn last; each triangle's plane then gives the true depth under any pixel.
    ids = Image.new("I", size, -1)
    pen = ImageDraw.Draw(ids)
    for k in np.argsort(tri[:, :, 2].mean(1)):
        if ok[k]:
            pen.polygon([tuple(tri[k, 0, :2]), tuple(tri[k, 1, :2]), tuple(tri[k, 2, :2])], fill=int(k))
    under_ids = np.asarray(ids)
    facing = n[:, 2] > 0
    base = np.cumsum([0] + [len(p["t"]) for p in af.parts])
    line = ImageDraw.Draw(img)
    tol = .12 * fit[0]
    width = round(LINE_PX * SS)
    for j, (p, pv) in enumerate(zip(af.parts, proj)):
        pairs, t0, t1 = p["shared"]
        edges = np.concatenate([p["e"], pairs[facing[base[j] + t0] != facing[base[j] + t1]]])
        w = weight(p["name"])
        if not len(edges) or w <= 0:
            continue
        p0, p1 = pv[edges[:, 0]], pv[edges[:, 1]]
        steps = np.maximum(2, np.ceil(np.linalg.norm(p1[:, :2] - p0[:, :2], axis=1) / (1.5 * SS))).astype(int)
        for e in range(len(edges)):
            s = np.linspace(0, 1, steps[e] + 1)[:, None]
            pts = p0[e] * (1 - s) + p1[e] * s
            xi = np.clip(pts[:, 0].astype(int), 0, size[0] - 1)
            yi = np.clip(pts[:, 1].astype(int), 0, size[1] - 1)
            under = under_ids[yi, xi]
            surf = np.where(under >= 0, g0[under] + gx[under] * pts[:, 0] + gy[under] * pts[:, 1], -1e9)
            seen = np.where(pts[:, 2] >= surf - tol, 1., GHOST)
            level = np.minimum(seen[:-1], seen[1:]) * w
            if reveal is not None:
                r = reveal(pts)
                level *= np.minimum(r[:-1], r[1:])
            q = np.round(level * 32)  # runs of one level draw as one line
            cut = np.flatnonzero(np.diff(q)) + 1
            for lo, hi in zip(np.r_[0, cut], np.r_[cut, len(q)]):
                if q[lo] > 0:
                    line.line([tuple(xy) for xy in pts[lo:hi + 1, :2]], fill=int(255 * min(q[lo] / 32, 1)), width=width)


def stroke_text(pen, text, x, y, height, level=1., spacing=1.5, anchor="left", width=None):
    """'text' in the stroke font, 'height' px tall, its top at y and its left, centre or right at x. Returns its width."""
    unit = height / 6
    advance = (4 + spacing) * unit
    total = advance * len(text) - spacing * unit
    x -= {"left": 0, "centre": total / 2, "right": total}[anchor]
    for i, ch in enumerate(text.upper()):
        for poly in GLYPHS[ch]:
            pen.line([(x + i * advance + gx * unit, y + gy * unit) for gx, gy in poly], fill=int(255 * level),
                     width=width or max(round(LINE_PX * SS), round(height / 5)), joint="curve")
    return total


INSIGNIA_INK = {"white": ((232, 232, 232), .5), "green": ((60, 110, 10), .24), "blue": ((10, 60, 130), .13),
                "black": ((0, 0, 0), 0.)}  # the roundel's four inks and the fill each keeps under its outlines


def traced_insignia(path, height):
    """The game's BDF roundel as line art for the tinted clip: a white outline round every patch of ink and a faint fill
    in each ink's own brightness, so its shape reads in one colour."""
    rgba = faction_marks.faction_roundel(path)
    ink = rgba[..., :3] / np.maximum(rgba[..., 3:], 1e-6) * 255
    cols = np.array([c for c, _ in INSIGNIA_INK.values()], np.float32)
    label = np.argmin(np.linalg.norm(ink[..., None, :] - cols, axis=-1), -1)
    label[(rgba[..., 3] < .5) | (label == list(INSIGNIA_INK).index("black"))] = len(cols)  # its black border is the screen
    scale = 4 * height / label.shape[0]
    big = np.asarray(Image.fromarray(label.astype(np.uint8)).resize(
        (round(label.shape[1] * scale), round(label.shape[0] * scale)), Image.NEAREST))
    fill = np.r_[[f for _, f in INSIGNIA_INK.values()], 0.][big]
    edge = np.zeros(big.shape, bool)
    edge[1:] |= big[1:] != big[:-1]
    edge[:, 1:] |= big[:, 1:] != big[:, :-1]
    edge &= big != len(cols)
    edge |= np.pad(edge, 1)[2:, 1:-1] | np.pad(edge, 1)[1:-1, 2:]
    edge = np.asarray(Image.fromarray(np.uint8(edge * 255)).filter(ImageFilter.MaxFilter(13)), np.float32) / 255
    img = Image.fromarray(np.uint8(np.maximum(fill, edge) * 255 + .5), "L")
    return img.resize((round(img.size[0] / 4), round(img.size[1] / 4)), Image.BOX)


def paste_light(img, mark, x, y, level, rows=None):
    """Lighten 'img' with 'mark' at (x, y); only its first 'rows' rows when given."""
    arr = np.asarray(img, np.float32).copy()
    m = np.asarray(mark, np.float32) * level
    if rows is not None:
        m[rows:] = 0
    h, w = m.shape
    x, y = int(round(x)), int(round(y))
    arr[y:y + h, x:x + w] = np.maximum(arr[y:y + h, x:x + w], m)
    img.paste(Image.fromarray(np.uint8(np.clip(arr, 0, 255))))


def render_frame(t, af, roundel):
    """The clip's frame at t seconds: white lines on black, W x H, floats 0..1."""
    img = Image.new("L", (W * SS, H * SS), 0)
    pen = ImageDraw.Draw(img)
    band = TEXT_BAND * H * SS
    lw = round(LINE_PX * SS)
    mid_y = band * .5
    # Wake: a hairline opens across the drawing band, the corner frame snaps in, the type number top right.
    if t < 1.2:
        half = phase(t, 0., .4) * W * SS * .46
        level = (1 - .7 * phase(t, .45, .7)) * (1 - phase(t, .9, 1.2))
        pen.line([(W * SS / 2 - half, mid_y), (W * SS / 2 + half, mid_y)], fill=int(255 * level), width=lw)
    inset, arm = 10 * SS, 34 * SS
    for cx, cy, dx, dy in ((inset, inset, 1, 1), (W * SS - inset, inset, -1, 1), (inset, H * SS - inset, 1, -1),
                           (W * SS - inset, H * SS - inset, -1, -1)):
        pen.line([(cx + dx * arm, cy), (cx, cy), (cx, cy + dy * arm)], fill=int(140 * phase(t, .2, .45)), width=lw)
    stroke_text(pen, "MRB-100", W * SS - 26 * SS, 22 * SS, 11 * SS, .7 * phase(t, .25, .5), anchor="right")
    # Insignia: the BDF roundel, drawn down by a scanline, then docked small in the top left corner.
    if t >= .5:
        grow, dock = phase(t, .5, .95), phase(t, 1.05, 1.4)
        big, small = band * .52, 26 * SS
        hgt = round(big + (small - big) * dock)
        mark = traced_insignia(roundel, hgt)
        x_big, y_big = W * SS / 2 - mark.size[0] / 2, mid_y - hgt / 2
        x, y = x_big + (26 * SS - x_big) * dock, y_big + (20 * SS - y_big) * dock
        paste_light(img, mark, x, y, 1 - .15 * dock, round(grow * mark.size[1]) if dock == 0 else None)
        if dock == 0 and grow < 1:
            sweep_y = y_big + grow * hgt
            pen.line([(W * SS * .22, sweep_y), (W * SS * .78, sweep_y)], fill=200, width=lw)
    if t < 1.2:
        return finish(img)
    # The airframe: plan view drawn nose to tail, the wing telescopes out, then the turn as it retracts.
    span = phase(t, 2.2, 2.95) - phase(t, 3.05, 3.8)
    turn = phase(t, 3.0, 3.85)
    verts = af.world(span)
    view = camera(turn)
    box = (110 * SS + 150 * SS * turn, 46 * SS, (W - 110) * SS, band - 8 * SS)
    fit = fit_box(np.concatenate(verts + (af.world(1.) if t < 3. else [])), view, box)
    fade = 1 - .7 * phase(t, 4.5, 4.75)
    lit = [phase(t, 3.9 + i * SYSTEM_STEP, 3.97 + i * SYSTEM_STEP) * (1 - phase(t, 4.45, 4.6))
           for i in range(len(SYSTEMS))]
    flash = [phase(t, 3.9 + i * SYSTEM_STEP, 3.97 + i * SYSTEM_STEP) - phase(t, 4.02 + i * SYSTEM_STEP, 4.2 + i * SYSTEM_STEP)
             for i in range(len(SYSTEMS))]

    def weight(part):
        for i, (_, keys) in enumerate(SYSTEMS):
            if part.startswith(keys):
                return (BASE_LEVEL + .2 * lit[i] + .3 * flash[i]) * fade
        return BASE_LEVEL * (1 - .25 * max(lit)) * fade

    ys = np.concatenate([project(v, view, fit)[:, 1] for v in verts])
    draw = phase(t, 1.2, 2.1)
    sweep = ys.min() + (ys.max() - ys.min()) * 1.06 * draw
    reveal = (lambda pts: np.clip((sweep - pts[:, 1]) / (6 * SS), 0, 1)) if draw < 1 else None
    draw_airframe(img, af, verts, view, fit, reveal, weight)
    if draw < 1:
        pen.line([(W * SS * .12, sweep), (W * SS * .88, sweep)], fill=150, width=lw)
    # Span readout under the plan, with ticks at the wing tips.
    if 2.1 <= t < 3.4:
        level = phase(t, 2.1, 2.3) * (1 - phase(t, 3.1, 3.4))
        xs = np.concatenate(verts) @ view[0] * fit[0] + fit[1]
        y = band - 2 * SS
        pen.line([(xs.min(), y), (xs.max(), y)], fill=int(170 * level), width=lw)
        for xx in (xs.min(), xs.max()):
            pen.line([(xx, y - 8 * SS), (xx, y + 8 * SS)], fill=int(230 * level), width=lw)
        metres = SPAN_M[0] + (SPAN_M[1] - SPAN_M[0]) * span
        stroke_text(pen, f"SPAN {metres:4.1f} M  {round(100 * span):3d}%", W * SS / 2, 22 * SS, 12 * SS, level,
                    anchor="centre")
    # System labels down the right as each lights.
    for i, (label, _) in enumerate(SYSTEMS):
        if lit[i] > 0:
            y = 56 * SS + i * 22 * SS
            stroke_text(pen, label, W * SS - 200 * SS, y, 12 * SS, lit[i] * (.6 + .4 * flash[i]))
            stroke_text(pen, "OK", W * SS - 40 * SS, y, 12 * SS, lit[i] * .8, anchor="right")
    # Title card over the dimmed airframe.
    if t >= 4.5:
        k = phase(t, 4.5, 4.8)
        cy = band * .42
        wide = stroke_text(pen, "CENTURION", W * SS / 2, cy - 30 * SS, 60 * SS, k, spacing=1.8, anchor="centre",
                           width=round(3 * SS))
        bar = wide * phase(t, 4.6, 4.9) / 2
        pen.line([(W * SS / 2 - bar, cy + 44 * SS), (W * SS / 2 + bar, cy + 44 * SS)], fill=int(255 * k), width=2 * SS)
        for side in (-1, 1):
            pen.line([(W * SS / 2 + side * bar, cy + 37 * SS), (W * SS / 2 + side * bar, cy + 51 * SS)],
                     fill=int(255 * k), width=2 * SS)
        stroke_text(pen, "MRB-100  HEAVY BOMBER / AWACS", W * SS / 2, cy + 60 * SS, 13 * SS, .8 * k, anchor="centre")
    return finish(img)


def finish(img):
    small = img.resize((W, H), Image.BOX)
    glow = np.asarray(small.filter(ImageFilter.GaussianBlur(3)), np.float32)
    return np.clip((np.asarray(small, np.float32) + .8 * glow) / 255, 0, 1)


def tinted(frame):
    return Image.fromarray(np.uint8(np.clip(frame[..., None] * TINT, 0, 1) * 255 + .5), "RGB")


def boot_page(frame, lines_shown):
    """The MainPanel page as the game lays it out during the boot: title bar, the clip fitted inside, the check lines.
    The text is a stand-in font; the game sets it in its own."""
    pw, ph = PAGE
    img = Image.new("RGB", PAGE, (0, 0, 0))
    clip_h = pw * H / W
    img.paste(tinted(frame).resize((pw, round(clip_h)), Image.LANCZOS), (0, round((ph - clip_h) / 2)))
    pen = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(FONT), 11)
    bold = ImageFont.truetype(str(FONT.with_name("consolab.ttf")), 11)
    green = tuple(int(255 * c) for c in TINT)
    pen.rectangle([2, 2, 440, TITLE_BAR - 4], outline=(230, 230, 230))
    pen.text((8, 5), BOOT_TITLE, font=font, fill=(235, 235, 235))
    y = 26
    for line in BOOT_LINES[:lines_shown]:
        if line == "{new_line}":
            pen.line([(6, y + 6), (pw - 6, y + 6)], fill=(220, 220, 220))
        else:
            x = 6
            pieces = line.replace("{faction}", "BDF").replace("{map_name}", "HEARTLAND").split("OK")
            for k, piece in enumerate(pieces):
                pen.text((x, y), piece, font=font, fill=(225, 225, 225))
                x += pen.textlength(piece, font=font)
                if k < len(pieces) - 1:
                    pen.text((x, y), "OK", font=bold, fill=green)
                    x += pen.textlength("OK", font=bold)
        y += 12.5
    return img


def storyboard(keys, out):
    cols, pad, cap, head = 2, 16, 30, 44
    rows = math.ceil(len(keys) / cols)
    sheet = Image.new("RGB", (cols * W + (cols + 1) * pad, head + rows * (H + cap + pad) + pad), (22, 22, 24))
    pen = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(str(FONT), 20)
    pen.text((pad, 12), "MRB-100 Centurion boot video: key frames at 1024 x 512 in the boot screen's tint. "
                        "Below the blue line stays dark for the check lines.", font=font, fill=(230, 230, 230))
    for i, (name, t, fr) in enumerate(keys):
        x = pad + (i % cols) * (W + pad)
        y = head + pad + (i // cols) * (H + cap + pad)
        pen.text((x, y), f"{i + 1}  {t:.2f} s  {name}", font=font, fill=(200, 200, 200))
        sheet.paste(tinted(fr), (x, y + cap))
        pen.rectangle([x - 1, y + cap - 1, x + W, y + cap + H], outline=(70, 70, 70))
        pen.line([(x, y + cap + TEXT_BAND * H), (x + W, y + cap + TEXT_BAND * H)], fill=(60, 60, 140))
    if len(keys) % cols:
        x, y = pad + W + pad, head + pad + (rows - 1) * (H + cap + pad)
        pen.text((x, y), "the page after the last check line (583 x 343, canvas px)", font=font, fill=(200, 200, 200))
        sheet.paste(boot_page(keys[-1][2], len(BOOT_LINES)), (x, y + cap))
    sheet.save(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--edges", type=Path, default=ROOT / ".cache/art/boot/centurion_edges.npz")
    ap.add_argument("--game-export", type=Path, help="the asset export's Texture2D folder")
    ap.add_argument("--out", type=Path, default=ROOT / ".cache/art/boot/out")
    ap.add_argument("--clip", action="store_true")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    af = Airframe(a.edges)
    export = faction_marks.game_export(a.game_export)
    roundel = export / "BDF_roundel.png" if export else None
    keys = []
    for i, (name, t) in enumerate(KEY_FRAMES):
        fr = render_frame(t, af, roundel)
        tinted(fr).save(a.out / f"frame_{i + 1}_{name}.png")
        keys.append((name, t, fr))
        print("BOOT FRAME", i + 1, name, t)
    storyboard(keys, a.out / "storyboard.png")
    boot_page(keys[-1][2], len(BOOT_LINES)).save(a.out / "boot_page_final.png")
    print("BOOT STORYBOARD", a.out / "storyboard.png")
    if not a.clip:
        return
    CLIP.parent.mkdir(exist_ok=True)
    frames = a.out / "frames"
    shutil.rmtree(frames, ignore_errors=True)
    (frames / "white").mkdir(parents=True)
    (frames / "page").mkdir()
    clip = {}
    for f in range(round(CLIP_FPS * CLIP_SECONDS)):
        story_t = f / (CLIP_FPS * CLIP_SECONDS) * STORY_SECONDS
        clip[f] = render_frame(story_t, af, roundel)
        Image.fromarray(np.uint8(clip[f] * 255 + .5), "L").save(frames / "white" / f"{f:04d}.png")
    for f in range(round(PREVIEW_FPS * SEQUENCE_SECONDS)):
        t = f / PREVIEW_FPS
        fr = clip[min(len(clip) - 1, round(t / STORY_SECONDS * CLIP_SECONDS * CLIP_FPS))]
        typed = len(BOOT_LINES) - BOOT_LINES.count("")  # the blank lines come at once, as one instantaneous element
        shown = len(BOOT_LINES) - typed + min(typed, int(typed * t / SEQUENCE_SECONDS) + 1)
        boot_page(fr, shown).resize((PAGE[0] * 2, PAGE[1] * 2), Image.NEAREST).save(frames / "page" / f"{f:04d}.png")
    ffmpeg = ["ffmpeg", "-y", "-loglevel", "error"]
    subprocess.run(ffmpeg + ["-framerate", str(CLIP_FPS), "-i", str(frames / "white" / "%04d.png"), "-c:v", "libvpx",
                             "-b:v", "2M", "-crf", "8", "-pix_fmt", "yuv420p", "-an", str(CLIP)],
                   check=True)
    subprocess.run(ffmpeg + ["-framerate", str(PREVIEW_FPS), "-i", str(frames / "page" / "%04d.png"), "-vf",
                             "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
                             str(a.out / "centurion_boot_preview.mp4")], check=True)
    print("BOOT CLIP", CLIP, a.out / "centurion_boot_preview.mp4")


if __name__ == "__main__":
    main()
