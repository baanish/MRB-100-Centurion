"""Takes away the deck faces the pilot cannot see, so the flight deck stays under the 65,000 triangle cap: from his
eye (only the player's view at the normal eye counts), a face is seen when it faces the eye and the sightline to
its middle or to one of six points near its corners and edges meets it first. By default only the faces turned away
from every position go (the game culls them from every seat); with --hidden, the ones no sightline meets too. The
build step after flightdeck_cut.py and flightdeck_seeinto.py, saved into the export.
blender -b --factory-startup --python flightdeck_cull.py -- <export.blend> <blockout.blend>"""
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, __file__.replace("\\", "/").rsplit("/", 1)[0])
import flightdeck_seeinto as seeinto  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=argv[0])
with bpy.data.libraries.load(argv[1]) as (src, dst):
    dst.objects = [n for n in src.objects if n.startswith("stock_seat") or n.startswith("stockref_Multirole1_joystick")
                   or n.startswith("stockref_Multirole1_throttle")]
stock = [o for o in dst.objects if o is not None]
for o in stock:
    bpy.context.scene.collection.objects.link(o)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
tree, owner, ref = seeinto.build(meshes)
deck = bpy.data.objects["flightdeck_int"]
base = next(i for i, r in enumerate(ref) if r[0] == deck.name)  # the deck's faces in the tree, in order
EYE_P = Vector((0.55, 6.55 - 22.475, 5.0))
eyes = [EYE_P]
mw = deck.matrix_world
n3 = mw.to_3x3()
GLASS = seeinto.GLASS


def seen(fi, p):
    c = mw @ p.center
    n = (n3 @ p.normal).normalized()
    vs = [mw @ deck.data.vertices[i].co for i in p.vertices]
    pts = [c] + [c.lerp(v, 0.8) for v in vs] + [c.lerp((vs[k] + vs[(k + 1) % len(vs)]) / 2, 0.8) for k in range(len(vs))]
    for e in eyes:
        if n.dot(e - c) <= 0:
            continue
        for q in pts:
            d = q - e
            L = d.length
            d.normalize()
            o, t = e, 0.0
            while True:  # glass and faces seen from behind let the sightline through
                h = tree.ray_cast(o, d, L - t + 0.002)
                if h[0] is None:
                    break
                if h[2] == base + fi:
                    return True
                if owner[h[2]] not in GLASS and h[1].dot(d) < 0:
                    break
                t += h[3] + 0.0002
                o = h[0] + d * 0.0002
    return False


def facing_any(p):
    c = mw @ p.center
    n = (n3 @ p.normal).normalized()
    return any(n.dot(e - c) > 0 for e in eyes)


# faces turned away from every head position (the box's corners among them, so from anywhere in it): the game culls
# them from every seat; the sightline test (seen) also takes faces seen only through a gap, which its seven points
# miss, and opens holes: --hidden adds it, off by default
gone = [p.index for p in deck.data.polygons if not facing_any(p) or ("--hidden" in argv and not seen(p.index, p))]


# and the lining's slivers: a face under 6 mm across and over 20 cm long, with any speck under 1 cm2 joined to it, seen
# edge-on as a hairline (build 15 and 16 in game: a strip of the left lining at station 6.72, 4 mm by half a metre,
# its end lit as a bright point); what lies behind it closes the view
def thin(p):
    vs = [mw @ deck.data.vertices[i].co for i in p.vertices]
    longest = max((vs[k] - vs[k - 1]).length for k in range(len(vs)))
    area = sum((vs[k] - vs[0]).cross(vs[k + 1] - vs[0]).length / 2 for k in range(1, len(vs) - 1))
    return longest > 0.20 and 2 * area / longest < 0.006


shell_slots = {k for k, sl in enumerate(deck.material_slots) if sl.material and sl.material.name.startswith("Centurion_cockpit_shell")}
strips = {p.index for p in deck.data.polygons if p.material_index in shell_slots and thin(p)}  # the lining's: the deck's
# own 4 mm seams and lips are drawn that thin on purpose
edge_faces = {}
for p in deck.data.polygons:
    for ek in p.edge_keys:
        edge_faces.setdefault(ek, []).append(p.index)
specks = {j for i in strips for ek in deck.data.polygons[i].edge_keys for j in edge_faces[ek]
          if deck.data.polygons[j].area < 1e-4}
gone = sorted(set(gone) | strips | specks)
print("CULL slivers", len(strips), "strips and", len(specks - strips), "specks joined to them")
bm = bmesh.new()
bm.from_mesh(deck.data)
bm.faces.ensure_lookup_table()
n_tris = sum(len(bm.faces[i].verts) - 2 for i in gone)
bmesh.ops.delete(bm, geom=[bm.faces[i] for i in gone], context="FACES")


def finish_windscreen():
    """Trim the old coaming and the nose left beyond the screen cut. Land the centre post on the bezel
    along the pilot's sightlines, so the frame keeps its outline at the design eye. Taper the backing
    to the centre stack and meet the screen's foot with the skirt at the pilot's outboard corner.
    Lap the inner skin under the bevel at the foot of the post. Keep its original shading: fitting it
    to the bezel turns the inner faces towards the sun. Close the side window's jamb just inside the
    corner cut, lapping the glass. Bring the backstop over the pilot's displays below the raised view."""
    discard = []
    for f in bm.faces:
        p = mw @ f.calc_center_median()
        material = deck.material_slots[f.material_index].name
        if material == "Centurion_cockpit_panel" and p.y < -17 and p.z > 4.8:
            discard.append(f)
        elif p.z < 4.8 and any((mw @ v.co).y < -17.8 for v in f.verts):
            discard.append(f)
        elif material == "Matte_black" and abs(p.x) < 0.06 and p.y < -17.7 and p.z > 4.84:
            discard.append(f)
    bmesh.ops.delete(bm, geom=discard, context="FACES")
    inv = mw.inverted()
    jamb = bm.faces.new([bm.verts.new(inv @ Vector((1.071 + 1.125 * d, -16.646 - d, z)))
                         for d, z in [(0.045, 4.595), (0.045, 4.94), (0.315, 4.92), (0.315, 4.67), (0.22, 4.595)]])
    jamb.material_index = deck.material_slots.find("Matte_black")
    bm.faces.index_update()
    post_normals = {}
    for v in bm.verts:
        p = mw @ v.co
        if abs(p.x) < 0.06 and p.y < -17.7 and p.z > 4.84:
            d = p - EYE_P
            t = 1.30 / max(1.30, -d.y - 10 * d.z)
            if t < 1:
                for f in v.link_faces:
                    post_normals[f.index] = f.normal.copy()
                    f.smooth = True
            fitted = EYE_P.lerp(p, 0.99 * t + 0.01)
            if 0.037 < p.x < 0.039 and -18.34 < p.y < -18.05:
                fitted.x += 0.001
            v.co = inv @ fitted
        if abs(p.y + 17.1) < 0.0001 and 4.65 < p.z <= 4.701 and abs(p.x) <= 1.001:
            v.co = inv @ Vector((0.175 + 0.275 * p.x, -16.9, 4.74))
        if 0.84 < p.x < 0.94 and 4.797 < p.z < 4.8 and abs((p.xy - Vector((0, -12.275))).length - 4.505) < 0.0001:
            v.co = inv @ Vector((p.x, p.y + 0.0051, 4.8))
        if 0.40 < p.x < 0.90 and 4.735 < p.z < 4.78 and abs((p.xy - Vector((0, -12.275))).length - 4.58) < 0.0001:
            v.co = inv @ Vector((p.x, p.y + 0.045, p.z))
    return post_normals


def join_panes():
    """Continue the inner glass across the slot vacated by the foot of the centre post."""
    glass = bpy.data.objects["glass_int"]
    panes = bmesh.new()
    panes.from_mesh(glass.data)
    seam = {v for v in panes.verts if abs((glass.matrix_world @ v.co).x) < 0.06 and (glass.matrix_world @ v.co).y < -17.66}
    lips = [f for f in panes.faces if all(v in seam for v in f.verts)]
    bmesh.ops.delete(panes, geom=lips, context="FACES")
    edges = [e for e in panes.edges if e.is_boundary and e.calc_length() > 0.1 and all(v in seam for v in e.verts)]
    for f in bmesh.ops.bridge_loops(panes, edges=edges)["faces"]:
        f.smooth = True
    panes.to_mesh(glass.data)
    panes.free()


join_panes()
post_normals = finish_windscreen()
bm.to_mesh(deck.data)
bm.free()
normals = [(0, 0, 0)] * len(deck.data.loops)
for index, normal in post_normals.items():
    for loop in deck.data.polygons[index].loop_indices:
        normals[loop] = normal
deck.data.normals_split_custom_set(normals)
for o in stock:
    bpy.data.objects.remove(o)
bpy.ops.wm.save_mainfile(filepath=argv[0])
print("CULL head positions", len(eyes), "faces turned from every seat" + (" or hidden" if "--hidden" in argv else ""), len(gone), "triangles", n_tris, "deck now", len(deck.data.polygons))
