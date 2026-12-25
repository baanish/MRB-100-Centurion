"""The panel lines, rivet rows, hatches and shades of the whole skin, as numbers and as what they draw. The paint scripts paint them on the atlas
(Skin) and art/panel_plan draws the same calls on the exported model (its View), so a line that runs from one part onto the next is one line.

Stations are metres from the nose, angles degrees round the body from the crown, wing places (metres out from the centreline, fraction of the chord).
A line is where a coordinate of the skin takes one value, so it runs across every part it meets and stops only where this file says."""
from collections import namedtuple

import numpy as host

from . import paint

Kind = namedtuple("Kind", "width dark depth")  # metres, the share of the paint's sRGB brightness taken away, metres sunk
SEAM = Kind(0.027, 0.45, 0.006)  # between two sheets of skin
JOINT = Kind(0.038, 0.45, 0.006)  # where the aircraft comes apart
GAP = Kind(0.027, 0.72, 0.006)  # round what moves, and where another material starts
HATCH = Kind(0.021, 0.45, 0.006)
RIVET = Kind(0.0225, 0.16, 0.0015)  # a row of rivets as one faint line: no single rivet shows
TANK = Kind(0.021, 0.24, 0.0025)  # a fuel tank's door, flush and fainter than a hatch
DULL = 0.18  # smoothness a line of full darkness would lose: 0.08 at a joint
ROUND = 0.2  # an opening's corner radius over its shorter side: square corners crack
# each shade as a share of the hull's grey
TONES = {"skin": 1.00, "moving": 0.96, "slide": 0.96, "bare": 1.14, "rim": 1.25, "hot": 0.72, "radome": 0.85}
SATIN = {"rgb": (0.53, 0.54, 0.55), "smooth": 0.50, "metal": 0.30}  # "bare" on the skin: the aircraft's one satin metal
RIM = {"rgb": (0.76, 0.77, 0.78), "smooth": 0.78, "metal": 0.95}  # the engine inlets' lips, in every livery: bare metal short of a mirror
METALS = {"bare": SATIN, "rim": RIM}

# ---------- the body ----------
# rings sit where the exported body really comes apart, and in the middle of each long bay
RINGS = {3.625: "radome", 7.40: "flight deck to front bay", 12.00: "middle of the front bay", 16.60: "front bay to wing box", 21.70: "wing box to aft body",
         27.15: "middle of the aft bay", 32.60: "aft bay to tail cone", 38.30: "tail cone to tail end", 43.53: "laser lens"}
MATERIAL_RINGS = (3.625, 43.53)  # drawn as strong as a moving part's gap: another material starts there
LONG = ((60.0, 7.40, 16.60), (60.0, 27.15, 43.53), (112.5, 7.40, 21.70), (112.5, 32.60, 38.30))  # angle, from and to station, each a ring
FLARES = ((9.95, 10.85, 121.0, 135.0), (31.55, 32.45, 80.0, 94.0))  # each dispenser's plate: station from, to, angle from, to
BODY_HATCHES = (  # station from, to, angle from, to, side (0 both, +1 left, -1 right), letter
    (3.90, 4.90, 118.0, 150.0, 0, "A"), (15.90, 16.45, 96.0, 108.0, -1, "C"), *((*f, 0, "D") for f in FLARES),
    (36.9, 37.8, 152.0, 172.0, 0, "G"), (42.0, 42.9, 120.0, 136.0, 0, "H"))
RADAR_COVER = (40.9, 43.5, 146.5)  # the tail radar's, on the model's edge: station from, to, and the angle of its sides
POD_HATCH = (26.2, 2.57, 0.30, 0.22, "F")  # on the wheel pod: station, height, half sizes
POD_LAP = 125.0  # the wheel pod's one long line, degrees round it from its bottom

# ---------- the wing ----------
ROOT = 3.41  # the body joint
WING_RIBS = (4.75, 6.10, 8.40, 9.85, 11.30, 12.60, 14.30, 16.00, 17.70)
MID_SPAN = (0.28, 0.48)  # the long lines between the spars, which leave the body on its rings
TANKS = ((4.75, 6.10), (8.40, 9.85), (9.85, 11.30))  # rib bays with a tank door in the middle of the lower skin
FRONT_JOINTS = (4.75, 9.85)  # across the leading edge, either side of the engine
FILLER = (10.0, 0.33)
STAGE_SPAN = (0.15, 0.40, 0.65)
STAGE_RIB = 2.2  # metres between a stage's rivet rows
PYLON_FILLET = (6.67, 7.83, 21.3)  # x from, to and the last station of the pylon's fillets on the lower skin, left plain

# ---------- where the wing meets the body ----------
# The wing's skin runs on over the body and no seam shows at the body's side. What shows is the edge of the fairing on the crown and, behind it, the line
# where the crown comes up through the wing. The straight seams stop there; only the front one, a real joint, crosses.
FAIRING_LOWER = (15.13, 15.5, 15.8, 16.1, 16.4, 16.7, 17.0, 17.6, 18.8, 19.7, 20.3, 20.9, 21.5, 22.1, 22.7, 23.25), (
    5.83, 5.49, 5.37, 5.28, 5.22, 5.18, 5.15, 5.12, 5.11, 5.13, 5.16, 5.18, 5.22, 5.26, 5.29, 5.32)  # its edge on the body's side: station, height
TRAILING = 24.47  # the station where the wing's top skin ends
FAIRING_ROUND = 0.6

# ---------- the tail ----------
TAIL_SPAN = (0.16, 0.34, 0.509)
TAIL_ROOT = 2.05  # the outer edge of the fillet onto the body
TAIL_RIBS = (3.6, 4.9, 6.2)
TAIL_CAP = 7.35

# ---------- engine, pylon, strut ----------
COWL_RINGS = {0.60: "inlet lip", 1.55: "fan doors", 3.60: "aft cowl"}
COWL_SPLITS = (17.0, 180.0)
COWL_HATCHES = ((2.05, 2.55, 70.0, 88.0, "K"), (1.95, 2.40, -86.0, -68.0, "L"))
STRUT_SPAN = (0.15, 0.62)
STRUT_RIBS = (9.3, 11.0, 12.7, 14.4, 16.1)
STRUT_JOINTS = (1.05, 17.5)  # metres out along it: the fairings at the body and at the wing start there


class Drawing:
    """What the plan is drawn on: pos and nrm of each point, line() and shade()."""

    def mark(self, letter, inside, both=True):
        pass

    def box(self, u, v, hu, hv, on, letter=None, kind=HATCH, rounding=ROUND):
        np = paint.np
        sdf = paint.rrect_sdf(u, v, -hu, hu, -hv, hv, 2 * rounding * min(hu, hv))
        self.line(sdf, on & (np.abs(sdf) < 0.35), kind)
        self.mark(letter, on & (sdf < 0))


class Skin(Drawing):
    """The plan on a paint canvas. A line is as wide on the aircraft as its kind says, however its coordinate runs over the skin there: its distance
    is measured in texels, by how fast the coordinate changes from one to the next, and a texel by its own size. Where two lines meet the darker shows."""

    def __init__(self, cv):
        self.cv, self.bl, self.coords, self.pos, self.nrm = cv, cv.coords.bl, cv.coords, cv.pos.astype(float), cv.nrm.astype(float)
        np = cv.xp
        self.ink, self.sunk = np.zeros(cv.n), np.zeros(cv.n)
        self.solid = cv.b["island"] if "island" in cv.b else np.ones(cv.n, bool)
        for nb in cv.neighbours():  # a texel on the rim holds the place of the island's edge, not its own: taken as margin
            self.solid = self.solid & (nb >= 0) & cv.b.get("island", self.solid)[np.maximum(nb, 0)]
        self.edge, self.margin = self.rings()
        across, down = self.steps(np.arange(cv.n), lambda j, i: np.linalg.norm(self.pos[j] - self.pos[i], axis=1), self.solid)
        size = np.sqrt(across * down)
        self.texel = np.where(size > 0, size, cv.px)[self.edge]  # metres

    def rings(self):
        """Each texel's own index, and for one in the margin the bake spreads round an island that of the island's texel nearest it; and the margin
        ring by ring, outward: its texels, the one each lies beside, and the next one inward (or the same one again where there is none)."""
        np, beside = self.cv.xp, self.cv.neighbours()
        edge, rings = np.where(self.solid, np.arange(self.cv.n), -1), []
        left = np.nonzero(edge < 0)[0]
        while True:
            near, inward = np.full(len(left), -1), np.full(len(left), -1)
            for nb in beside:
                j = nb[left]
                known = (j >= 0) & (edge[np.maximum(j, 0)] >= 0)
                past = np.where(known, nb[np.maximum(j, 0)], -1)
                past = np.where((past >= 0) & (edge[np.maximum(past, 0)] >= 0), past, -1)
                take = known & ((near < 0) | ((inward < 0) & (past >= 0)))
                near, inward = np.where(take, j, near), np.where(take, past, inward)
            found = near >= 0
            if not found.any():
                return np.where(edge < 0, np.arange(self.cv.n), edge), rings
            ring, near, inward, left = left[found], near[found], inward[found], left[~found]
            rings.append((ring, near, np.where(inward >= 0, inward, near)))
            edge[ring] = edge[near]

    def steps(self, i, change, on):
        """change(j, i) from each texel i to the one beside it, across and down the atlas: the smaller of the two sides, 0 where neither is there."""
        np, beside = self.cv.xp, self.cv.neighbours()
        out = []
        for pair in (beside[:2], beside[2:]):
            sides = []
            for nb in pair:
                j = np.maximum(nb[i], 0)
                sides.append(np.where((nb[i] >= 0) & on[j], change(j, i), np.nan))
            out.append(np.nan_to_num(np.fmin(*sides)))
        return out

    def line(self, f, on, kind):
        cv, np = self.cv, self.cv.xp
        on, f = on[self.edge], f.astype(float)
        for ring, near, inward in self.margin:  # the skin runs on past its island's edge, or a line along the edge breaks into dashes
            f[ring] = 2 * f[near] - f[inward]
        i = np.nonzero(on)[0]
        if "lines" in cv.skip or not len(i):
            return
        away = np.abs(f[i]) / np.maximum(np.hypot(*self.steps(i, lambda j, k: np.abs(f[j] - f[k]), on)), 1e-9)  # texels
        cover = np.clip(kind.width / 2 / self.texel[i] - away + 0.5, 0, 1)
        i, cover = i[cover > 0], cover[cover > 0]
        ink, sunk = np.maximum(self.ink[i], cover * kind.dark), np.maximum(self.sunk[i], cover * kind.depth)
        cv.albedo[i] *= ((1 - ink) / (1 - self.ink[i]))[:, None]
        cv.smooth[i] -= DULL * (ink - self.ink[i])
        cv.height[i] -= sunk - self.sunk[i]
        self.ink[i], self.sunk[i] = ink, sunk

    def shade(self, on, tone):
        on = on.astype(float)
        if tone in METALS:
            self.cv.paint(on, **METALS[tone])
        else:
            self.cv.paint(on, rgb=tuple(c * TONES[tone] for c in paint.PAINT[paint.HULL]))

    def dirt(self, share):
        self.cv.albedo *= (1 - share)[:, None]


_LAYOUTS = {}


class Layout:
    """The plan's places that follow the model's own shapes, measured once per blockout."""

    def __init__(self, bl):
        from . import fuselage_aft, tail, wing
        self.wing, self.tail = wing.families(bl), tail.coords(bl)
        self.mouth = bl.X_ROOT_TIP - wing.END_COLLAR  # where the slide starts
        root = self.wing["root"]
        chord_at = lambda s: (s - bl.Y0 - host.interp(ROOT, root.xs, root.le[:, 1])) / (host.interp(ROOT, root.xs, root.c) * root.cdir[1])
        self.front, self.rear = float(chord_at(16.60)), float(chord_at(21.70))
        fairing = fuselage_aft.Fairing(bl)
        self.nose_end, self.tail_end = fairing.lap
        c = fuselage_aft.FairingCoords(fairing)
        # half the fairing's width by station: where it lands on the body, ahead of the wing, and where the wing's top skin comes through it
        through = host.array([host.interp(w, a, x) if w < 99 else host.nan for x, a, w in zip(c.x, c.arc, c.wing)])
        k = (c.s > 15.8) & (c.s < 22.4) & host.isfinite(through)
        smooth = host.convolve(host.pad(through[k], 6, "edge"), host.ones(13) / 13, "valid")
        self.land = c.s, host.array([x[-1] for x in c.x])
        self.edge = host.concatenate([[15.15, 15.45], c.s[k], [self.tail_end]]), host.concatenate([[1.27, 1.40], smooth, [0.45]])
        x, st = host.linspace(0.05, 3.0, 296), host.arange(21.5, TRAILING + 0.01, 0.05)
        proud = [host.flatnonzero(fairing.body_z(s, x) > host.array([fairing.wing_top(q, s) for q in x.tolist()])) for s in st.tolist()]
        self.crown = st, host.array([x[k[-1]] if len(k) else 0.0 for k in proud])
        x = host.linspace(0, ROOT, 12)
        self.leading = x, host.array([bl.wing_le(1, q)[0].y + bl.Y0 for q in x.tolist()])  # the leading edge over the body: metres out, station


def layout(bl):
    if id(bl) not in _LAYOUTS:
        _LAYOUTS[id(bl)] = Layout(bl)
    return _LAYOUTS[id(bl)]


def on_left(v):
    """Position and normal of every point, the right side's read on the left."""
    np = paint.np
    side = np.where(v.pos[:, :1] < 0, -1.0, 1.0)
    turn = np.concatenate([side, np.ones_like(side), np.ones_like(side)], axis=1)
    return v.pos * turn, v.nrm * turn


def body(v, hull=None, wing=None, pod=None, fillet=None):
    """Rings, long lines and hatches of the body, on the parts it is made of (hull, the fairing on its crown included) and where they run on: over
    the wing's skin above the body (wing), the wheel pods and the tail's root fillet. Returns the fields of the fairing's edges."""
    np, L = paint.np, layout(v.bl)
    none = np.zeros(len(v.pos), bool)
    hull, wing, pod, fillet = (none if m is None else m for m in (hull, wing, pod, fillet))
    pos, nrm = v.pos, v.nrm
    s, deg, _ = v.coords.locate(pos)
    ad, ax = np.abs(deg), np.abs(pos[:, 0])
    skin = hull | pod | fillet
    top = (nrm[:, 2] > 0.3) & (pos[:, 2] > 6.0)
    sheet = top & (ax < ROOT + 0.04) & (s > np.interp(ax, *L.leading)) & (s < TRAILING)  # the wing's skin over the body
    half = np.where(sheet, np.interp(s, *L.edge), np.interp(s, *L.land))
    crown = ax - np.where(s > L.crown[0][0], np.interp(s, *L.crown), 0)
    out = np.minimum(np.where(s < L.tail_end, ax - half, ax), crown)  # past the fairing and the crown
    low_end = FAIRING_LOWER[0][-1]
    lower = pos[:, 2] - np.interp(s, *FAIRING_LOWER)
    side_on = hull & ~sheet & (s > FAIRING_LOWER[0][0]) & (pos[:, 2] < 6.15) & (s < 23.6)
    inside = side_on & (lower > 0) & (s < low_end)
    v.line(lower, side_on & (np.abs(lower) < 0.3) & (s < low_end), JOINT)
    v.line(s - low_end, side_on & (lower > 0) & (np.abs(s - low_end) < 0.3), JOINT)
    for at in RINGS:
        v.line(s - at, skin & (np.abs(s - at) < 0.4) & ~(((sheet & (out < 0)) | inside) & (at > 16.60)), GAP if at in MATERIAL_RINGS else JOINT)
    over = (hull | wing) & sheet
    for u in MID_SPAN:
        at = 16.60 + (u - L.front) / (L.rear - L.front) * (21.70 - 16.60)
        v.line(s - at, over & (out > 0) & (np.abs(s - at) < 0.3), SEAM)
    for at in (16.60, 21.70):
        v.line(s - at, over & ~hull & (np.abs(s - at) < 0.3), JOINT)
    b = np.maximum(L.nose_end - s, s - L.tail_end)
    r = np.where(s < 16.60, FAIRING_ROUND, 0.2)
    p, q = ax - half + r, b + r
    lap = np.hypot(np.maximum(p, 0), np.maximum(q, 0)) + np.minimum(np.maximum(p, q), 0) - r
    ahead = hull & (nrm[:, 2] > 0) & (pos[:, 2] > 5.0) & ~sheet & (s < FAIRING_LOWER[0][0])
    for on in (ahead, over):
        v.line(lap, on & (np.abs(lap) < 0.3), JOINT)
    v.line(crown, over & (lap > 0) & (s > L.crown[0][0]) & (np.abs(crown) < 0.3), JOINT)
    for a, s0, s1 in LONG:
        v.line(ad - a, (hull | fillet) & (np.abs(ad - a) < 9) & (s > s0) & (s < s1) & ~sheet & ~inside, SEAM)
    if hull.any():
        side = np.sign(pos[:, 0])
        k = lambda sm, am: float(v.coords.arc_at(sm, am + 0.5) - v.coords.arc_at(sm, am - 0.5))  # metres round the body a degree
        for s0, s1, a0, a1, sd, letter in BODY_HATCHES:
            sm, am = (s0 + s1) / 2, (a0 + a1) / 2
            near = hull & (np.abs(s - sm) < 1.2) & (np.abs(ad - am) < 40) & ((side == sd) | (sd == 0))
            v.box(s - sm, (ad - am) * k(sm, am), (s1 - s0) / 2, (a1 - a0) / 2 * k(sm, am), near, letter)
        s0, s1, a0 = RADAR_COVER
        sm = (s0 + s1) / 2
        hv = (180.0 - a0) * k(sm, (a0 + 180.0) / 2)
        cone = hull & (s > s0 - 0.4) & (ad > 125) & (s < s1 + 0.4)
        v.box(s - sm, (180.0 - ad) / (180.0 - a0) * hv, (s1 - s0) / 2, hv, cone, kind=JOINT, rounding=0)
    return {"side_on": side_on, "lower": lower, "top": top, "lap": lap}


def wheel_pod(v, pod):
    np = paint.np
    if not pod.any():
        return
    from . import struts
    body(v, pod=pod)
    left, nl = on_left(v)
    s = left[:, 1] + v.bl.Y0
    psi = np.zeros(len(s))
    psi[pod] = struts.sponson_coords(v.bl, *struts.sponson_frame_table(v.bl), left[pod])[1]
    v.line(psi - POD_LAP, pod & (np.abs(psi - POD_LAP) < 12) & (s > 21.70) & (s < 27.15), SEAM)
    at, z, hu, hv, letter = POD_HATCH
    v.box(s - at, left[:, 2] - z, hu, hv, pod & (nl[:, 0] > 0.3) & (np.abs(s - at) < 0.8) & (np.abs(left[:, 2] - z) < 0.8), letter)


def wing(v, fixed, movers, dirty):
    """The wing's fixed skin and its moving surfaces, with the wing's stages in. dirty: where the streaks run."""
    np, bl, L = paint.np, v.bl, layout(v.bl)
    left, nl = on_left(v)
    s, ax = left[:, 1] + bl.Y0, left[:, 0]
    X, U, C, up = paint.locate_section(L.wing["root"], left, nl)
    x0, x1, last = PYLON_FILLET
    clear = ~((~up) & (X > x0) & (X < x1) & (s < last))
    main = fixed & clear & (ax > ROOT) & (X < L.mouth)
    v.shade(movers, "moving")
    v.shade(fixed & (X > L.mouth), "bare")
    for u in (L.front, *MID_SPAN, L.rear):
        v.line((U - u) * C, main & (np.abs(U - u) * C < 0.3), SEAM if u in MID_SPAN else JOINT)
    for x in WING_RIBS:
        v.line(X - x, main & (np.abs(X - x) < 0.3) & (U > L.front) & (U < L.rear), RIVET)
    top = (nl[:, 2] > 0.3) & (left[:, 2] > 6.0)
    v.line(X - ROOT, fixed & (np.abs(X - ROOT) < 0.25) & (U > -0.01) & (U < 1.01) & (left[:, 2] > 5.0) & ~up & ~top, JOINT)
    v.line(X - L.mouth, fixed & (np.abs(X - L.mouth) < 0.25), GAP)
    v.box(X - FILLER[0], (U - FILLER[1]) * C, 0.16, 0.16, main & up & (np.abs(X - FILLER[0]) < 0.6), "J", rounding=0.5)
    for a, b in TANKS:
        v.box(X - (a + b) / 2, (U - 0.38) * C, 0.30, 0.20, main & ~up & (np.abs(X - (a + b) / 2) < 0.7), "M", TANK, 0.5)
    for x in FRONT_JOINTS:
        v.line(X - x, main & (np.abs(X - x) < 0.3) & (U < L.front), SEAM)
    # light dirt running back over the flaps, a little more under the wing behind the engine
    n = np.stack([X, np.zeros_like(X), np.where(up, 0.0, 40.0)], axis=1)
    n = 0.6 * paint.value_noise(n, 0.55, 5) + 0.4 * paint.value_noise(n, 0.16, 6)
    run = np.clip((U - 0.55) / 0.45, 0, 1) * np.clip((n - 0.42) / 0.35, 0, 1)
    behind = np.where(up, 0.0, np.exp(-((X - 7.25) / 1.3) ** 2) * np.clip((U - 0.35) / 0.4, 0, 1))
    v.dirt(np.where(dirty, 0.07 * run + 0.08 * behind * (0.5 + n), 0))


def stage(v, k, on, tip=None):
    """A sliding stage (k 0 or 1) in its place with the wing in; tip: the wing tip's points, which the second stage carries."""
    from . import wing as shapes
    np, bl, L = paint.np, v.bl, layout(v.bl)
    left, nl = on_left(v)
    x, u, c, _ = paint.locate_section(L.wing[("t1", "t2")[k]], left, nl)
    end = (bl.XI_ROOT_TIP - bl.TELE[k][3]) / bl.XI_PER_X
    start, collar = end - bl.TRAVEL / bl.XI_PER_X, end - shapes.END_COLLAR
    v.shade(on & (x <= collar) if k == 0 else on, "slide")
    whole = on if tip is None else on | tip
    span = whole & (x < collar)
    for q in STAGE_SPAN:
        v.line((u - q) * c, span & (np.abs(u - q) * c < 0.3), SEAM)
    for at in host.arange(end - STAGE_RIB, start, -STAGE_RIB):
        v.line(x - at, span & (np.abs(x - at) < 0.3) & (u > STAGE_SPAN[0]) & (u < STAGE_SPAN[-1]), RIVET)
    if k == 0:
        v.shade(on & (x > collar), "bare")
        v.line(x - collar, on & (np.abs(x - collar) < 0.2), GAP)
        return
    x, u, c, _ = paint.locate_section(L.wing["tip"], left, nl)
    x0, x1 = L.wing["tip"].xs[0], L.wing["tip"].xs[-1]
    cap = x0 + shapes.TIP_CAP_F * (x1 - x0)
    for q in (STAGE_SPAN[0], STAGE_SPAN[-1]):
        v.line((u - q) * c, tip & (x < cap) & (np.abs(u - q) * c < 0.3), SEAM)
    v.line(x - cap, tip & (np.abs(x - cap) < 0.3), JOINT)
    v.line(x - x0, whole & (np.abs(x - x0) < 0.3), JOINT)


def tail(v, fixed, movers):
    np, L = paint.np, layout(v.bl)
    left, nl = on_left(v)
    d, u, c, _ = paint.locate_section(L.tail, left, nl)
    v.shade(movers, "moving")
    body(v, fillet=fixed & (d < TAIL_ROOT))  # the body's lines run on over the root fillet
    panel = fixed & (d > TAIL_ROOT) & (d < TAIL_CAP)
    for q in TAIL_SPAN:
        v.line((u - q) * c, panel & (np.abs(u - q) * c < 0.3), SEAM)
    for x in TAIL_RIBS:
        v.line(d - x, panel & (np.abs(d - x) < 0.3) & (u > TAIL_SPAN[0]) & (u < TAIL_SPAN[-1]), RIVET)
    for x in (TAIL_ROOT, TAIL_CAP):
        v.line(d - x, fixed & (np.abs(d - x) < 0.3), JOINT)


def engine(v, cowl, nozzle, pylon):
    from . import engines
    np = paint.np
    a, th, r = engines.EngineCoords(v.bl).locate(on_left(v)[0])
    v.shade(cowl & (a < 0.60), "rim")
    v.shade(nozzle, "hot")
    outer = cowl & (r > np.interp(a, engines.OUTER_A, engines.OUTER_R) - 0.12)
    for at in COWL_RINGS:
        v.line(a - at, outer & (np.abs(a - at) < 0.3), JOINT)
    for t in COWL_SPLITS:
        f = (np.abs(th) - t) if t < 180 else ((th % 360.0) - 180.0)
        v.line(np.radians(f) * r, outer & (np.abs(f) < 12) & (a > 1.55) & (a < engines.FAN_NOZZLE_TE), JOINT)
    for a0, a1, t0, t1, letter in COWL_HATCHES:
        am, tm = (a0 + a1) / 2, (t0 + t1) / 2
        v.box(a - am, np.radians(th - tm) * 2.15, (a1 - a0) / 2, float(host.radians(t1 - t0)) / 2 * 2.15, outer & (np.abs(a - am) < 0.7) & (np.abs(th - tm) < 25), letter)
    v.line(a - 3.60, pylon & (np.abs(a - 3.60) < 0.3), JOINT)


def strut(v, on):
    from . import struts
    np = paint.np
    if not on.any():
        return
    S = struts.Strut(v.bl, 1)
    vec = lambda q: np.array(tuple(q))
    rel = on_left(v)[0] - vec(S.root)
    d, c = rel @ vec(S.ax), rel @ vec(S.cd)
    u = (c + 0.4 * S.ch) / S.ch
    d0, d1 = STRUT_JOINTS
    for q in STRUT_SPAN:
        v.line((u - q) * S.ch, on & (d > d0) & (d < d1) & (np.abs(u - q) * S.ch < 0.3), SEAM)
    for x in STRUT_JOINTS:
        v.line(d - x, on & (np.abs(d - x) < 0.3), JOINT)
    for x in STRUT_RIBS:
        v.line(d - x, on & (np.abs(d - x) < 0.3) & (u > STRUT_SPAN[0]) & (u < STRUT_SPAN[1]), RIVET)
