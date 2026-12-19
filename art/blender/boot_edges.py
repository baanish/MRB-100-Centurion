"""The Centurion's line geometry for its boot video: every visible mesh of the blockout, its triangles and its feature
edges, in each wing state, for art/textures/boot_video.py to draw.

blender --background --factory-startup --python art/blender/boot_edges.py -- --blend RETRACTED.blend --blend EXTENDED.blend
    --out .cache/art/boot/centurion_edges.npz

Each --blend is one wing state of the step 6.1 blockout (.cache/art/blockout_s61/centurion_s61_<state>.blend), in order.
The parts keep their own vertices and one world matrix per state, so the video slides the wing stages between the states
as the HUD's span gauge does. Frame: Blender's, x left, y aft, z up, in metres."""

import math
import sys
from pathlib import Path

import bpy
import numpy as np

FEATURE_DEG = 28.0  # an edge whose faces turn more than this reads as a line on the drawing; smoother ones are skin


def args():
    argv = sys.argv[sys.argv.index("--") + 1:]
    blends, out = [], None
    for flag, value in zip(argv[::2], argv[1::2]):
        if flag == "--blend":
            blends.append(Path(value))
        elif flag == "--out":
            out = Path(value)
    if not blends or out is None:
        raise SystemExit("BOOT EDGES FAIL: pass --blend at least once and --out")
    return blends, out


def visible_meshes():
    return sorted((o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render and o.visible_get()),
                  key=lambda o: o.name)


def mesh_lines(obj):
    """Local vertices, triangles and feature edges (sharp or open) of the evaluated mesh."""
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = obj.evaluated_get(deps).to_mesh()
    mesh.calc_loop_triangles()
    verts = np.array([v.co[:] for v in mesh.vertices], np.float32).reshape(-1, 3)
    tris = np.array([t.vertices[:] for t in mesh.loop_triangles], np.int32).reshape(-1, 3)
    faces = {}
    for poly in mesh.polygons:
        for key in poly.edge_keys:
            faces.setdefault(tuple(sorted(key)), []).append(poly.normal.copy())
    cos_limit = math.cos(math.radians(FEATURE_DEG))
    edges = [k for k, n in faces.items() if len(n) != 2 or n[0].dot(n[1]) < cos_limit]
    obj.evaluated_get(deps).to_mesh_clear()
    return verts, tris, np.array(edges, np.int32).reshape(-1, 2)


def main():
    blends, out = args()
    parts, matrices = {}, []
    for i, blend in enumerate(blends):
        bpy.ops.wm.open_mainfile(filepath=str(blend))
        state = {}
        for obj in visible_meshes():
            if i == 0:
                parts[obj.name] = mesh_lines(obj)
            state[obj.name] = np.array(obj.matrix_world, np.float32)
        missing = set(parts) - set(state)
        if missing:
            raise SystemExit(f"BOOT EDGES FAIL: {blend.name} lacks {sorted(missing)}")
        matrices.append(state)
    names = sorted(parts)
    data = {"names": np.array(names), "states": np.array([b.stem for b in blends])}
    for j, name in enumerate(names):
        verts, tris, edges = parts[name]
        data[f"v{j}"], data[f"t{j}"], data[f"e{j}"] = verts, tris, edges
        data[f"m{j}"] = np.stack([m[name] for m in matrices])
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, **data)
    print("BOOT EDGES", out, len(names), "parts", sum(len(parts[n][2]) for n in names), "edges",
          sum(len(parts[n][1]) for n in names), "triangles")


main()
