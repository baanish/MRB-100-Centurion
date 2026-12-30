"""Map only recessed faces in the Centurion LOD0 exports, before swinging the doors."""
import numpy as np

from liner_sheet import uv


def width(station):
    return np.interp(station, (7.4, 8, 8.5, 9, 10, 11, 12, 13),
                     (1.4491, 1.5006, 1.5398, 1.5758, 1.6381, 1.6868, 1.72, 1.7306))


def assign(name, points, materials):
    coords = np.zeros(points.shape[:2]+(2,))
    keys = np.full(len(points), "", dtype="U16")
    skin = materials == "Centurion_skin"
    trim = materials == "Centurion_trim_cut"
    x, y, z = points.transpose(2, 0, 1)
    a = abs(x)
    ax, s, h = (v.mean(1) for v in (a, y, z))
    dx, dy, dz = np.ptp(points, axis=1).T

    def put(mask, key, u=.5, v=.5):
        keys[mask] = key
        for k, q in enumerate(uv(key, np.clip(u, 0, 1), np.clip(v, 0, 1))):
            coords[mask, :, k] = q[mask] if np.ndim(q) else q

    if name in ("bay_F", "bay_A", "cockpit", "Centurion", "tailcone", "fuselage_F", "fuselage_R"):
        hp, half = (12, 4.6) if name in ("bay_F", "cockpit", "fuselage_F") else (28.1, 4.5)
        u = (y-hp+4.6)/9.2
        wide = width(y)
        inside = ((abs(y-hp) < half+.002) & (a < wide+.009) & (z < 4.402)).all(1)
        roof = inside & skin & (abs(z-4.4) < .001).all(1)
        returns = trim & ((abs(y-hp) < half+.01) & (a < wide+.003) & (z > 4.34)).all(1) & (z.min(1) < 4.401)
        ends = inside & skin & (abs(abs(y-hp)-half) < .001).all(1) & (dy < .001)
        wall = inside & skin & (abs(a-wide) < .002).all(1)
        put(roof | returns, "roof", u, .5-x/wide/2)
        put(wall, "wall", u, (4.4-z)/2.72)
        put(ends, "end", .5+x/3.48, (4.4-z)/3.24)
        closure = trim & inside & (abs(abs(s-hp)-half) < .013) & (dy < .001)
        if name in ("bay_F", "bay_A"):
            closure |= trim & (abs(y-(hp+half-.01)) < .001).all(1) & (a.min(1) < 1.731) & (z.min(1) < 4.4)
        put(closure, "end", .5+x/3.48, (4.4-z)/3.24)
        put(trim & (abs(s-32.47) < .001) & (ax < 1.73) & (h > 4.2) & (z.min(1) < 4.4), "rib")
        ribs = inside & skin & ~roof & ~ends & ~wall & name.startswith("bay_")
        post = ribs & (dy > .079) & (dy < .082) & (dx < .002) & (dz > .08)
        crown = ribs & (dy > .079) & (dy < .082) & (abs(h-4.26) < .001) & (dx > .08)
        center = hp + .2 + 1.2*np.round((s-hp-.2)/1.2)
        across = (y-center[:, None])/.08+.5
        feet = trim & inside & (abs(dx-.07) < .001) & (abs(dy-.08) < .001) & (dz < .001) & (h < 2.1)
        put(ribs | feet, "rib")
        put(post, "frame", across, (4.4-z)/3.1)
        put(crown, "frame", across, x/3.46+.5)
        tubes = ribs & (dy > .1) & (ax > 1.3)
        put(tubes & (h > 4), "steel")
        put(tubes & (abs(h-2.55) < .04), "rim")
        rack = inside & trim & (a.max(1) < .102) & (h > 4.22) & (abs(s-hp) < 2.402)
        put(rack, "edge")
        put(rack & (h < 4.231), "rack", (y-hp+2.4)/4.8, .5-x/.2)
        shoe = ribs & (a.max(1) < .182) & (z.min(1) > 4.23) & (abs(s-hp) < 2.06)
        put(shoe, "steel")
        put(shoe & (dz < .001), "shoe", .5+x/.36, (y-hp-np.round((s-hp)[:, None], 1))/.1+.5)
        put(shoe & (dy < .001), "shoe", .5+x/.36, (4.395-z)/.16)
        jacks = (9.4, 14.8) if name == "bay_F" else (25.6, 30.8)
        ram = trim & inside & (ax > 1.4) & (h < 2.4) & (np.minimum(abs(s-jacks[0]), abs(s-jacks[1])) < .05)
        put(ram, "steel")
        put(ram & (h < 2.04), "silver")
    if name.startswith("baydoor_"):
        hp = 12 if name.startswith("baydoor_F") else 28.1
        put(trim, "rib")
        put(trim & (dy > .18) & (dx > .018), "door", (y-hp+4.6)/9.2, a/width(y))
    if name == "cockpit":
        pocket = ((a < .721) & (abs(y-5.4) < 1.451) & (z < 2.721)).all(1)
        side = pocket & skin & (abs(a-.72) < .001).all(1)
        ends = pocket & skin & (abs(abs(s-5.4)-1.45) < .001) & (dy < .001)
        roof = pocket & skin & (z.min(1) > 2.599)
        put(pocket & skin & (z.min(1) > 1.415), "rib")
        put(pocket & trim & (ax > .66) & (abs(h-2.225) < .05), "green")
        put(roof, "nose roof", (y-3.95)/2.9, .5-x/1.44)
        put(side, "nose wall", (y-3.95)/2.9, (2.68-z)/1.49)
        put(ends, "nose end", .5+x/1.44, (2.6-z)/1.43)
    if name in ("Centurion", "bay_A", "sponson_L", "sponson_R"):
        well = skin & ((a > 2.044) & (a < 3.431) & (abs(y-25.5) < 2.401) & (z < 2.956)).all(1)
        ends = well & (abs(abs(s-25.5)-2.4) < .001) & (dy < .001)
        u = (y-23.1)/4.8
        put(ends & (s < 25.5), "main end", (a-2.05)/1.39, (2.95-z)/1.83)
        put(ends & (s > 25.5), "main aft", (a-2.05)/1.39, (2.95-z)/1.83)
        outer = well & ~ends & (a.min(1) > 3.29) & (a.max(1) > 3.38) & (z.max(1) > 2.30)
        inner = well & ~ends & (abs(a-2.05) < .001).all(1)
        put(outer, "main wall", u, (2.95-z)/1.36)
        wall_trim = trim & (a.min(1) > 3.29) & (a.max(1) < 3.46) & (abs(s-24.286) < .043)
        put(wall_trim, "main wall", u, (2.95-z)/1.36)
        put(inner, "inner wall", u, (2.04-z)/.64)
        slope = (a.max(1) < 2.64) & (z.min(1) > 2.032) & (dx > .002)
        roof = well & ~ends & ~outer & (slope | (z.min(1) > 2.948))
        arc = np.where(a < 2.632, np.hypot(a-2.05, z-2.037), 1.083+a-2.632)
        put(roof, "main roof", u, arc/1.75)
        frames = well & (a.min(1) > 2.67) & (a.max(1) < 3.281) & (z.min(1) > 2.66)
        rail = well & (a.max(1) < 2.21) & (a.min(1) > 2.06) & (z.max(1) < 2.08)
        hinge = well & (ax < 2.15) & (h < 1.527) & (z.min(1) > 1.404) & (a.max(1) > 2.14)
        put(hinge, "steel")
        put((frames | rail) & ~roof & ~ends, "rib")
        put(rail & (s > 24.24) & (s < 24.77) & (a.max(1) > 2.174), "steel")
        put(frames & (dy > 1) & (a.min(1) > 3.105) & (a.max(1) < 3.19) & (abs(h-2.86) < .016), "green")
        put(frames & (dy > 4.5) & (abs(h-2.835) < .001), "guard", (y-23.2)/4.6, (a-3.11)/.1)
        blocks = frames & (abs(h-2.67) < .001)
        put(blocks, "retainer", np.where(y < 25.5, (y-24.11)/.28, (y-26.53)/.24), (a-3.025)/.19)
    if name.startswith("geardoor_F"):
        put(trim, "rib")
        sill = 1.646-.114*(y-3.95)
        put(trim & (dy > .45), "nose door", (y-3.98)/2.84, (sill-z)/.716)
    if name.startswith(("geardoor_LM", "geardoor_RM")):
        put(trim, "rib")
        hinge_cap = trim & (abs(a-2.015) < .001).all(1) & (abs(dy-.16) < .001)
        put(hinge_cap, "inset")
        put(trim & (dy > .28) & (dz > .035), "well door", (y-23.13)/4.74, (1.385-z)/.614)
    if name in ("gear_LM", "gear_RM"):
        leaf = trim & (ax > 3.94)
        put(leaf, "rib")
        put(leaf & (dy > 4) & (dx > .043), "well door", (y-23.13)/4.74, (a-3.95)/.79)
    return keys, coords
