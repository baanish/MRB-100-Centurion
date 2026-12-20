"""MRB-100 Centurion wing jamming pod: the pod's mesh, collider, texture maps and the hardpoint it hangs from, built
in Blender from Python so the shape is reproducible and original.

The pod hangs under the outer wing near the tip, at 19.3 m semi-span just ahead of where the outer strut's foot
blends into the lower skin (art/export: strut_outer_L on wing_outer_L). The outer wing is the fixed piece the telescoping stages
slide out of, and the node is where WingFlex clamps its bend, so the pod sits still at every extension and load. An
8.6 m, 1.26 m diameter body shaped like the stock Tusko-B missile without its fins (its character, not its
proportions): a full, convex dielectric nose radome to a point, a straight equipment section whose lower half carries
recessed AESA arrays (flush glass over an even grid of radiating tiles with gold-tinted elements, drawn into
the maps), and a gentle taper into a short boat-tail that ends in a flat, cut-off aft radome, with blade antennas, on a
clean round section. It has no fins and no turbine, and is carried on
two swept pylons that come with the pod, their tops following the wing's lower skin, pressed 4 mm in, clear below the
telescoping stages. Panel lines are in the normal and occlusion maps. The pod's
frame is the hardpoint's: the origin is HARDPOINT_L, 0.28 m under the lower skin on the pylon's centreline, +X out of
the left wing, -Y forward, +Z up. The design is symmetric about its vertical plane, so the right wing carries the
same mesh.

The pod is checked against the airframe's own export (art/export: wing_outer_L, strut_outer_L and the aileron's
lower half with their pivots in blockout.json), not a blend, and the hardpoint is stored on the pod as hardpoint_unity (the left
wing's, in the aircraft's Unity frame; the right wing mirrors it). CenturionAuthor places both hardpoints from it. The
script checks that the body clears the wing and the strut, that the aileron's lower half clears it at full deflection
plus full split, and both pylons land on the wing's lower skin.

  blender --background --factory-startup --python art/blender/wing_pod.py -- [--out DIR] [--no-render]

--out defaults to <repo>/.cache/art/wing_pod. DIR gets wing_pod.blend, which tools/export_blockout.py exports for
Unity (--blend DIR/wing_pod.blend --out art/export_wing_pod), textures/wing_pod_{b,m,n,ao,paint}.png,
metrics_wing_pod.json and, unless --no-render, two Workbench review renders.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import convex  # noqa: E402
from m4 import texture  # noqa: E402

SKIN = "Centurion_skin"  # build_centurion.py's slot name; CenturionAuthor binds it to the pod's paint
COL_INSET = 0.028  # build_centurion.py's: every hull face 2.8 cm inside the skin
AILERON_DOWN_DEG = 25.0 + 50.0  # the aileron's lower half at full roll travel plus its full clamshell split (CenturionAuthor Surface("aileron_L", ... 25, ... 50))
CLEARANCE_MIN = 0.05  # the aileron's lower half to the pod at that travel, metres
STRUT_CLEARANCE_MIN = 0.15  # the pod's body to the outer strut, metres

# The pod, in the hardpoint's frame (metres). Stations s run aft from the nose radome's tip.
R = 0.63  # body radius
PYLON_H = 0.42  # pylon height between the fairing and the body's crown
AXIS_Z = -(PYLON_H + R)  # body axis
LENGTH = 8.6
PYLON_FRONT, PYLON_BACK = -0.30, 0.50  # pylon chord along y at its top: it ends ahead of where the blended outer strut meets the skin (station 22.24 at 19.16 m)
# The left hardpoint (Blender world, metres): fixed rather than read off the strut, whose foot blends into the skin
# aft of the pylon. 0.28 m under the lower skin and 0.28 m behind the leading edge at 19.29 m semi-span.
HARDPOINT_L = (19.2864, 0.0762, 5.0679)
PYLON_SWEEP = 0.35  # the pylon's root on the body sits this much further forward than its top
PYLON_T = 0.26  # pylon thickness
PYLON_SKIN_INSET = 0.004  # the pylon's top follows the wing's lower skin, pressed this far in (the stages pass 7 mm over it)
NOSE_Y = 0.76 - 0.45 * LENGTH  # the body's 45% station sits 0.76 m aft of the hardpoint
NOSE_L, TAIL_START = 2.5, 6.15  # the nose reaches full radius at s 2.5; the aft taper starts at s 6.15
TIP_R = 0.008  # the nose point's end radius, a hair over zero so the end ring stays valid faces
TAIL_R = 0.76 * R  # the flat aft radome's end radius
NOSE_RADOME, TAIL_RADOME = 1.75, 7.55  # dielectric from the tip to s 1.75, and from s 7.55 to the end
RING = 48  # points round a body section
STATIONS = (0.0, 0.04, 0.12, 0.25, 0.45, 0.7, 1.0, 1.35, 1.75, 2.1, 2.5, 3.0, 4.0, 4.15, 4.5, 5.0, 6.0, 6.15, 6.6, 7.1,
            7.55, 7.8, 8.0, 8.2, 8.4, 8.5, 8.6)
BLADES = [{"s": 1.95, "chord": 0.42, "tip_chord": 0.2, "height": 0.28, "sweep": 0.2, "t": 0.035},
          {"s": 6.35, "chord": 0.36, "tip_chord": 0.18, "height": 0.22, "sweep": 0.18, "t": 0.035}]
PANEL_SEAMS_S = (1.75, 2.1, 4.325, 6.5, 7.55)  # circumferential panel lines
AESA_SPANS = ((2.5, 4.15), (4.5, 6.15))
AESA_INSET = 0.045
AESA_COLS, AESA_ROWS, AESA_CELL_PX = 6, 12, 32
AESA_GAP_PX, AESA_ELEMENT_PX = 3, 13
AESA_SRGB, AESA_GAP_SRGB, AESA_ELEMENT_SRGB = (0.22, 0.23, 0.24), (0.08, 0.085, 0.09), (0.62, 0.52, 0.31)
AESA_ELEMENT_METALLIC, AESA_ELEMENT_SMOOTH = 0.6, 0.55
EMITTERS = {"wing_pod_emitter": NOSE_Y + 0.9}
MASS_KG = 650

# The maps: four regions on one canvas. BODY is the livery-painted skin with the panel lines drawn into its normal and
# occlusion maps (UV u round the body, v along it); DARK the dielectric radomes and blades; PLAIN the painted
# pylons without lines; AESA the windows' tile grid, at whole pixels so every cell is the same. PAINT_BASE and the mask follow
# art/blender/awacs_mount_detail.py: near-white under the mask so the livery colour reads at its own value.
ATLAS = 1024
BODY, DARK, PLAIN, AESA = 0, 1, 2, 3
PAINT_BASE, DARK_SRGB = (0.86, 0.865, 0.87), (0.16, 0.165, 0.17)
SMOOTH = {BODY: 0.30, DARK: 0.45, PLAIN: 0.30, AESA: 0.45}
AESA_PX0 = 576  # the AESA region's first pixel, on both axes
REGION = {BODY: (0.02, 0.48, 0.02, 0.98), DARK: (0.52, 0.98, 0.02, 0.48), PLAIN: (0.80, 0.98, 0.52, 0.98),
          AESA: (AESA_PX0 / ATLAS, (AESA_PX0 + AESA_COLS * AESA_CELL_PX) / ATLAS,
                 AESA_PX0 / ATLAS, (AESA_PX0 + AESA_ROWS * AESA_CELL_PX) / ATLAS)}
SEAM_PX, SEAM_AO, SEAM_DEPTH = 2, 0.55, 2.5


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = {"out": REPO / ".cache" / "art" / "wing_pod", "render": True}
    it = iter(argv)
    for flag in it:
        if flag == "--no-render":
            args["render"] = False
        elif flag == "--out":
            args["out"] = Path(next(it))
        else:
            raise SystemExit(f"unknown argument {flag}")
    if not args["out"].is_absolute():
        raise SystemExit("Pass an absolute --out: Blender resolves relative paths against its own cwd.")
    return args


def from_unity(v):
    return Vector((-v[0], -v[2], v[1]))


def to_unity(v):
    return [round(-v[0], 4), round(v[2], 4), round(-v[1], 4)]


def part_matrix(entry):
    """A part's world matrix from blockout.json: its pivot and its axes (export_blockout.axes_unity inverted)."""
    a = entry["axes_unity"]
    x, y, z = -from_unity(a["right"]), -from_unity(a["forward"]), from_unity(a["up"])
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(entry["pivot_blender"])
    return m


def import_part(name, parts, export):
    """The part's render mesh from its export FBX, in its own frame, checked against blockout.json's bounds."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(export / parts[name]["fbx"]), axis_forward="-Z", axis_up="Y", bake_space_transform=True)
    new = [o for o in bpy.data.objects if o not in before]
    obj = next(o for o in new if o.name == name)
    for o in new:
        if o is not obj:
            bpy.data.objects.remove(o)
    obj.parent = None
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
    want = parts[name]["bounds_blender"]
    if max(abs(a - b) for a, b in zip(lo + hi, want[0] + want[1])) > 0.01:
        raise SystemExit(f"{name}: imported bounds {lo} {hi} differ from blockout.json's {want}")
    obj.matrix_world = part_matrix(parts[name])
    return obj


def world_verts(obj):
    m = obj.matrix_world
    return np.array([(m @ v.co)[:] for v in obj.data.vertices])


def measure_hardpoint(export):
    """The left wing's hardpoint (world, Blender frame), the airframe pieces the checks need, and the wing's lower skin
    over the pylon's footprint."""
    parts = json.loads((export / "blockout.json").read_text(encoding="utf-8"))["parts"]
    wing = import_part("wing_outer_L", parts, export)
    strut = import_part("strut_outer_L", parts, export)
    half = import_part("aileron_L_visible_lower", parts, export)
    hinge = part_matrix(parts["aileron_L"])
    axis = Vector(parts["aileron_L"]["props"]["hinge_axis"]).normalized()
    H = Vector(HARDPOINT_L)
    node_x = H.x
    tree, skin = bvh(wing), []
    for dx in (-PYLON_T / 2, 0.0, PYLON_T / 2):
        for k in range(9):
            y = H.y + PYLON_FRONT + (PYLON_BACK - PYLON_FRONT) * k / 8
            hit = tree.ray_cast(Vector((node_x + dx, y, H.z - 1.0)), Vector((0.0, 0.0, 1.0)))[0]
            if hit is not None:
                skin.append(hit.z - H.z)
    wing_lower = (min(skin), max(skin)) if skin else None
    stages = {}
    for name in ("wing_tele1_L", "wing_tele2_L"):
        v = world_verts(import_part(name, parts, export))
        near = v[np.abs(v[:, 0] - node_x) < 0.6]
        stages[name] = round(float(near[:, 2].min() - H.z), 3) if len(near) else None
        bpy.data.objects.remove(bpy.data.objects[name])
    return H, wing, strut, half, hinge, axis, wing_lower, stages


def profile(s):
    """Body radius at station s: a full, convex nose from the point to full radius at NOSE_L, a straight equipment
    section, then a gentle taper that steepens into a short boat-tail and ends flat at TAIL_R (a cut-off window)."""
    if s <= NOSE_L:
        return max(R * (1 - (1 - s / NOSE_L) ** 2) ** 0.55, TIP_R)
    if s <= TAIL_START:
        return R
    v = (s - TAIL_START) / (LENGTH - TAIL_START)
    return R - 0.09 * R * v * v - 0.15 * R * v ** 8


def ring_at(s, r, cz=AXIS_Z, n=RING):
    return [Vector((r * math.cos(2 * math.pi * k / n), NOSE_Y + s, cz + r * math.sin(2 * math.pi * k / n))) for k in range(n)]


def body_rings():
    rings = [(s, ring_at(s, profile(s))) for s in STATIONS]
    for ds, f in ((0.03, 0.85), (0.06, 0.55)):
        rings.append((LENGTH + ds, ring_at(LENGTH + ds, TAIL_R * f)))
    return rings


def lens(chord, thick, n=14):
    """A symmetric streamlined section, chord along y from 0, as (dy, half-thickness) round it, leading edge first."""
    tc, top = thick / chord, []
    for k in range(n):
        t = 0.5 * (1 - math.cos(math.pi * k / (n - 1)))
        top.append((t * chord, 5 * tc * chord * (0.2969 * math.sqrt(t) - 0.126 * t - 0.3516 * t ** 2 + 0.2843 * t ** 3 - 0.1036 * t ** 4)))
    return [(y, x) for y, x in top] + [(y, -x) for y, x in reversed(top[1:-1])]


def pylon_rings(top_z, front, back, sweep, thickness, root_extension=0.0):
    """The pylon: its root on the body's crown, its top on the wing's lower skin, top_z(x, y) in the hardpoint's frame."""
    sec = lens(back - front, thickness)
    root = [y - sweep - NOSE_Y for y in (front - root_extension, back)]
    bottom = AXIS_Z + min(profile(root[0]), profile(root[1])) - 0.05
    return [[Vector((x, front + y - sweep - root_extension, bottom)) for y, x in lens(back - front + root_extension, thickness)],
            [Vector((x, front + y, top_z(x, front + y))) for y, x in sec]]


def blade_rings(b):
    base_z = AXIS_Z - profile(b["s"]) + 0.05
    rings = []
    for h, chord, dy in ((0.0, b["chord"], 0.0), (b["height"], b["tip_chord"], b["sweep"])):
        sec = lens(chord, b["t"], n=8)
        rings.append([Vector((x, NOSE_Y + b["s"] + dy + y - chord / 2, base_z - h)) for y, x in sec])
    return rings


def add_loft(bm, uv, rings, cls_of, uv_of, cap_start=True, cap_end=True, cap_cls=None):
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    faces = []
    for i, (a, b) in enumerate(zip(vs, vs[1:])):
        for k in range(n):
            faces.append((bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])), cls_of(i)))
    if cap_start:
        faces.append((bm.faces.new(vs[0][::-1]), cls_of(0) if cap_cls is None else cap_cls))
    if cap_end:
        faces.append((bm.faces.new(vs[-1]), cls_of(len(rings) - 2) if cap_cls is None else cap_cls))
    for f, cls in faces:
        u0, u1, v0, v1 = REGION[cls]
        coords = [uv_of(l.vert.co) for l in f.loops]
        us = np.unwrap([c[0] * 2 * math.pi for c in coords]) / (2 * math.pi)
        us -= math.floor(us.min())
        for l, u, (_, v) in zip(f.loops, us, coords):
            l[uv].uv = (u0 + (u1 - u0) * min(max(u, 0.0), 1.0), v0 + (v1 - v0) * min(max(v, 0.0), 1.0))
        f.material_index = 0
        f[bm.faces.layers.int["cls"]] = cls
    return [f for f, _ in faces]


def body_uv(co):
    return (math.atan2(co.z - AXIS_Z, co.x) / (2 * math.pi), (co.y - NOSE_Y) / LENGTH)


def chord_uv(co):
    return (((co.y - NOSE_Y) / LENGTH) % 1.0, 0.5 + 0.5 * math.tanh(co.z - AXIS_Z))


def aesa_windows(bm, faces, uv):
    """Keep the covers flush and recess the tiles radially, with a dark reveal around each window."""
    u0, u1, v0, v1 = REGION[AESA]
    windows = []
    for f in faces:
        c = f.calc_center_median()
        s = c.y - NOSE_Y
        span = next(((sa, sb) for sa, sb in AESA_SPANS if sa < s < sb), None)
        if span is None or c.z > AXIS_Z:
            continue
        windows.append(f)
        for l in f.loops:
            across = math.atan2(abs(l.vert.co.x), AXIS_Z - l.vert.co.z) / (math.pi / 2)
            along = (l.vert.co.y - NOSE_Y - span[0]) / (span[1] - span[0])
            l[uv].uv = (u0 + (u1 - u0) * across, v0 + (v1 - v0) * along)
        f[bm.faces.layers.int["cls"]] = AESA
    covers = bmesh.ops.duplicate(bm, geom=windows)["geom"]
    for f in covers:
        if isinstance(f, bmesh.types.BMFace):
            f.material_index = 1
    edges = list(dict.fromkeys(e for f in windows for e in f.edges))
    inset = bmesh.ops.extrude_face_region(bm, geom=windows + edges)["geom"]
    for v in inset:
        if isinstance(v, bmesh.types.BMVert):
            v.co -= Vector((v.co.x, 0, v.co.z - AXIS_Z)).normalized() * AESA_INSET
    for f in {f for v in inset if isinstance(v, bmesh.types.BMVert) for f in v.link_faces}:
        if f not in inset:
            f[bm.faces.layers.int["cls"]] = DARK
            for l in f.loops:
                l[uv].uv = (0.75, 0.25)


def build_pod(coll, colliders, mat, pylons):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    bm.faces.layers.int.new("cls")
    rings = body_rings()
    stations = [s for s, _ in rings]

    def body_cls(i):
        mid = (stations[i] + stations[i + 1]) / 2
        return DARK if mid < NOSE_RADOME or mid > TAIL_RADOME else BODY

    body_faces = add_loft(bm, uv, [r for _, r in rings], body_cls, body_uv)
    aesa_windows(bm, body_faces, uv)
    pieces = {"body": body_faces}
    for pylon in pylons:
        add_loft(bm, uv, pylon, lambda i: PLAIN, chord_uv)
    pieces["blades"] = []
    for b in BLADES:
        pieces["blades"] += add_loft(bm, uv, blade_rings(b), lambda i: DARK, chord_uv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cls = {f.index: f[bm.faces.layers.int["cls"]] for f in bm.faces}
    me = bpy.data.meshes.new("wing_pod")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    me.materials.append(bpy.data.materials.new("pod_glass"))
    if "cls" in me.attributes:
        me.attributes.remove(me.attributes["cls"])
    pod = bpy.data.objects.new("wing_pod", me)
    coll.objects.link(pod)
    pod["mass_kg"] = MASS_KG
    mod = pod.modifiers.new("sharp", "EDGE_SPLIT")
    mod.split_angle = math.radians(50)
    bpy.context.view_layer.objects.active = pod
    bpy.context.view_layer.update()

    body = np.array([p[:] for _, r in rings for p in r])
    for budget in (120, 90, 64, 48, 32):
        hull = convex.inset_hull(convex.simplify_hull(body, budget), COL_INSET, True)
        if hull is not None and len(hull[0]) < 255 and len(hull[1]) < 255:
            break
    else:
        raise SystemExit("no collider hull under 255 triangles")
    cme = bpy.data.meshes.new("wing_pod_colmesh")
    cme.from_pydata([tuple(v) for v in hull[0]], [], [tuple(int(i) for i in t) for t in hull[1]])
    cme.update()
    col = bpy.data.objects.new("wing_pod_colmesh", cme)
    colliders.objects.link(col)
    col.parent = pod
    col.hide_render = True
    col.display_type = "WIRE"
    for name, y in EMITTERS.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_type, e.empty_display_size = "ARROWS", 0.3
        coll.objects.link(e)
        e.parent = pod
        e.location = (0.0, y, AXIS_Z)
    return pod, cls


def write_maps(folder):
    """The pod's five maps: flat values per region, with the body's panel lines as grooves in the normal map and
    darkening in the occlusion map, and the AESA grid: unpainted dark tiles, each with a raised gold-tinted metallic
    element."""
    H = W = ATLAS
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    U, V = np.meshgrid(u, v)
    region = np.full((H, W), BODY)
    region[(U >= 0.5) & (V < 0.5)] = DARK
    region[(U >= 0.5) & (V >= 0.5)] = PLAIN
    b = np.where((region == DARK)[..., None], np.array(DARK_SRGB), np.array(PAINT_BASE))
    paint = np.where(region == DARK, 0.0, 1.0)[..., None].repeat(3, 2)
    m = np.zeros((H, W, 4))
    m[..., 0:3] = 0.03
    m[..., 3] = np.vectorize(SMOOTH.get)(region)

    u0, u1, v0, v1 = REGION[BODY]
    bu, bv = (U - u0) / (u1 - u0), (V - v0) / (v1 - v0)  # body coordinates: round the axis, along it
    inside = (region == BODY) & (bu >= 0) & (bu <= 1) & (bv >= 0) & (bv <= 1)
    px_u, px_v = 1.0 / ((u1 - u0) * W), 1.0 / ((v1 - v0) * H)
    groove = np.zeros((H, W), bool)
    for s in PANEL_SEAMS_S:
        groove |= np.abs(bv - s / LENGTH) < SEAM_PX * px_v / 2
    for a in (0.25, 0.75):  # along the crown and keel
        groove |= (np.abs(bu - a) < SEAM_PX * px_u / 2) & (bv > NOSE_RADOME / LENGTH) & (bv < TAIL_RADOME / LENGTH)

    groove &= inside

    # The AESA grid, in whole pixels: a gap line on each cell's top and left, the window's closing line on the last
    # right and bottom, a gold-tinted element in each cell's middle, and a band of gap colour round the region so its
    # mip levels stay dark at the window's edges.
    py, px = np.mgrid[0:H, 0:W]
    ix, iy = px - AESA_PX0, py - AESA_PX0
    w_px, h_px = AESA_COLS * AESA_CELL_PX, AESA_ROWS * AESA_CELL_PX
    grid = (ix >= 0) & (ix < w_px) & (iy >= 0) & (iy < h_px)

    band = (ix >= -8) & (ix < w_px + 8) & (iy >= -8) & (iy < h_px + 8) & ~grid
    cx, cy = ix % AESA_CELL_PX, iy % AESA_CELL_PX
    gap = band | (grid & ((cx < AESA_GAP_PX) | (cy < AESA_GAP_PX) | (ix >= w_px - AESA_GAP_PX) | (iy >= h_px - AESA_GAP_PX)))
    lo = (AESA_CELL_PX + AESA_GAP_PX - AESA_ELEMENT_PX) // 2
    element = grid & (cx >= lo) & (cx < lo + AESA_ELEMENT_PX) & (cy >= lo) & (cy < lo + AESA_ELEMENT_PX)
    tiles = grid | band
    b = np.where(tiles[..., None], np.array(AESA_SRGB), b)
    b = np.where(element[..., None], np.array(AESA_ELEMENT_SRGB), b)
    b = np.where(gap[..., None], np.array(AESA_GAP_SRGB), b)
    paint = np.where(tiles[..., None], 0.0, paint)
    m[..., 3] = np.where(tiles, SMOOTH[AESA], m[..., 3])
    m[..., 0:3] = np.where(element[..., None], AESA_ELEMENT_METALLIC, m[..., 0:3])
    m[..., 3] = np.where(element, AESA_ELEMENT_SMOOTH, m[..., 3])
    height = np.where(groove | gap, -1.0, np.where(element, 0.6, 0.0))
    gy, gx = np.gradient(height)
    n = np.dstack((-gx * SEAM_DEPTH, -gy * SEAM_DEPTH, np.ones((H, W))))
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    n = n * 0.5 + 0.5
    ao = np.where(groove | gap, SEAM_AO, 1.0)[..., None].repeat(3, 2)
    folder.mkdir(parents=True, exist_ok=True)
    return [texture.save_image(arr, folder / f"wing_pod_{key}.png", srgb=key == "b").name
            for key, arr in (("b", b), ("paint", paint), ("m", m), ("ao", ao), ("n", n))]


def bvh(obj, matrix=None):
    m = matrix if matrix is not None else obj.matrix_world
    return BVHTree.FromPolygons([(m @ v.co)[:] for v in obj.data.vertices], [p.vertices[:] for p in obj.data.polygons])


def body_tree():
    """The body without the pylon, for the checks against the airframe."""
    rings = [r for _, r in body_rings()]
    n = len(rings[0])
    vs = [p[:] for r in rings for p in r]
    fs = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)
          for i in range(len(rings) - 1) for k in range(n)]
    return BVHTree.FromPolygons(vs, fs), np.array(vs)


def gap(tree, obj, matrix=None):
    m = matrix if matrix is not None else obj.matrix_world
    if tree.overlap(bvh(obj, m)):
        return -1.0
    return round(min(tree.find_nearest(m @ v.co)[3] for v in obj.data.vertices), 3)


def aileron_clearance(tree, half, hinge, axis):
    """Least gap from the aileron's lower half to the pod as it turns down about its hinge line to full roll travel
    plus full split (a negative gap is an overlap)."""
    tail = max(half.data.vertices, key=lambda v: (half.matrix_world @ v.co).y).co
    pivot = hinge.translation
    def turn(deg):
        return Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-pivot)
    sign = 1.0 if (turn(10) @ half.matrix_world @ tail).z < (half.matrix_world @ tail).z else -1.0
    return {round(sign * f * AILERON_DOWN_DEG, 1): gap(tree, half, turn(sign * f * AILERON_DOWN_DEG) @ half.matrix_world)
            for f in (0.0, 0.25, 0.5, 0.75, 1.0)}


def render(out):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 40
    files = []
    target = Vector((0.0, NOSE_Y + LENGTH / 2, AXIS_Z))
    for name, offset in (("side", Vector((16.0, 0.0, -2.5))), ("front34", Vector((9.0, -12.0, -5.0)))):
        cam.location = target + offset
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        path = out / f"wing_pod_{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        files.append(path.name)
    return files


def main():
    args = parse_args()
    out = args["out"]
    out.mkdir(parents=True, exist_ok=True)
    export = REPO / "art" / "export"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0

    mat = bpy.data.materials.new(SKIN)  # before the airframe's imports, whose skin material would take the name
    mat.diffuse_color = (0.62, 0.62, 0.62, 1.0)
    H, wing, strut, half, hinge, axis, wing_lower, stages = measure_hardpoint(export)
    # Work in the hardpoint's frame: the airframe pieces move by -H.
    shift = Matrix.Translation(-H)
    for o in (wing, strut, half):
        o.matrix_world = shift @ o.matrix_world
    hinge = shift @ hinge
    if wing_lower is None:
        raise SystemExit("no wing lower skin found over the pylon's footprint")
    wing_tree = bvh(wing)

    def pylon_top(x, y):
        hit = wing_tree.ray_cast(Vector((x, y, -2.0)), Vector((0.0, 0.0, 1.0)))[0]
        if hit is None:
            raise SystemExit(f"no wing lower skin over the pylon's top at x {x:.3f}, y {y:.3f}")
        return hit.z + PYLON_SKIN_INSET

    coll = bpy.data.collections.new("Centurion")
    bpy.context.scene.collection.children.link(coll)
    colliders = bpy.data.collections.new("Colliders")
    coll.children.link(colliders)
    coll.children.link(bpy.data.collections.new("LOD1"))  # empty: like the stock pod, it draws at one detail level
    pylons = [pylon_rings(pylon_top, PYLON_FRONT, PYLON_BACK, PYLON_SWEEP, PYLON_T),
              pylon_rings(pylon_top, 1.96, 2.21, -0.32, 0.12, root_extension=0.20)]
    pod, cls = build_pod(coll, colliders, mat, pylons)
    pod["hardpoint_unity"] = to_unity(H)
    bpy.context.view_layer.update()

    tree, verts = body_tree()
    report = {
        "hardpoint_left": {"blender": [round(c, 4) for c in H], "unity": to_unity(H)},
        "wing_lower_skin_over_pylon_m": [round(v, 3) for v in wing_lower],
        "pylon_top_m": [[round(min(v.z for v in top), 3), round(max(v.z for v in top), 3)] for _, top in pylons],
        "stage_lowest_near_pylon_m": stages,
        "body_to_wing_m": gap(tree, wing), "body_to_strut_m": gap(tree, strut),
        "aileron_lower_half_clearance_m": {str(k): v for k, v in aileron_clearance(bvh(pod), half, hinge, axis).items()},
        "length_m": round(float(verts[:, 1].max() - verts[:, 1].min()), 3), "diameter_m": 2 * R,
        "below_fairing_m": round(-(AXIS_Z - R), 3), "bottom_above_ground_m": round(H.z + AXIS_Z - R, 3),
        "tris": sum(len(p.vertices) - 2 for p in pod.data.polygons), "mass_kg": MASS_KG,
        "dark_faces": sum(1 for c in cls.values() if c == DARK),
    }
    report["maps"] = write_maps(out / "textures")
    bpy.context.scene["m4_textures"] = report["maps"]
    if report["body_to_wing_m"] < 0.05:
        raise SystemExit("the pod's body runs into the wing: " + json.dumps(report))
    if report["body_to_strut_m"] < STRUT_CLEARANCE_MIN:
        raise SystemExit("the pod's body comes within " + str(report["body_to_strut_m"]) + " m of the outer strut")
    if min(report["aileron_lower_half_clearance_m"].values()) < CLEARANCE_MIN:
        raise SystemExit("the aileron's lower half comes within " + json.dumps(report["aileron_lower_half_clearance_m"]) + " m of the pod")
    if args["render"]:
        wing.color, strut.color, half.color, pod.color = (0.55, 0.57, 0.6, 1), (0.5, 0.52, 0.55, 1), (0.45, 0.5, 0.6, 1), (0.85, 0.6, 0.3, 1)
        report["renders"] = render(out)
    for o in (wing, strut, half):
        bpy.data.objects.remove(o)
    blend = out / "wing_pod.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), check_existing=False)
    report["blend"] = str(blend)
    (out / "metrics_wing_pod.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("WING POD: " + json.dumps(report))


main()
