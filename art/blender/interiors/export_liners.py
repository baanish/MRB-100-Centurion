"""Apply the liner sheet to a fresh exterior export, keeping its split normals and damage meshes.

Run with Python, NumPy and Blender's scripts/addons_core/io_scene_fbx on PYTHONPATH.
"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import importlib
import json
from pathlib import Path
import sys

import encode_bin
import fbx2json
import numpy as np

import liner_uv

ART = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ART / "panel_plan"))
import fbx

LINER = "Centurion_liner"


def node(parent, key):
    return next(e for e in parent.elems if e.id == key)


def encode(element):
    result = encode_bin.FBXElem(element.id)
    types = {"S": "string", "R": "bytes", "I": "int32", "L": "int64", "D": "float64",
             "F": "float32", "C": "char", "B": "bool", "i": "int32_array", "d": "float64_array",
             "f": "float32_array", "b": "bool_array"}
    for kind, value in zip(element.props_type.decode(), element.props):
        getattr(result, "add_" + types[kind])(np.asarray(value) if kind.islower() else value)
    result.elems.extend(map(encode, element.elems))
    return result


def positions(part, vertices):
    axes = part["axes_unity"]
    rotation = np.array([axes[k] for k in ("right", "up", "forward")])
    world = (vertices * [-1, 1, 1]) @ rotation + part["pivot_unity"]
    return world[:, [0, 2, 1]] * [-1, -1, 1] + [0, 22.475, 0]


def close_roof(mesh, points):
    """Join the rim on both sides of bay_F's damage cut, including the mid-edge vertex."""
    def rim(x, station):
        delta = abs(points - [x, station, 4.4])
        matches = np.flatnonzero(delta.max(axis=1) < .00001)
        if len(matches) != 2:
            raise ValueError(f"Unexpected forward roof rim at {x}, {station}")
        return matches

    left, right = rim(-.20702, 7.4), rim(.20702, 7.4)
    port, mid, starboard = rim(-.21437, 8), rim(0, 8), rim(.21437, 8)
    faces = np.array([[left, port, mid], [left, mid, right], [right, mid, starboard]])
    fill = np.vstack((faces[:, :, 0], faces[:, ::-1, 1]))
    indices = node(mesh, b"PolygonVertexIndex").props[0]
    start = len(indices)
    for a, b, c in fill:
        indices.extend([int(a), int(b), ~int(c)])
    node(mesh, b"Edges").props[0].extend(start + i for i in (2, 4, 5, 11, 12, 14))
    node(node(mesh, b"LayerElementSmoothing"), b"Smoothing").props[0].extend([0]*6)
    layer = node(mesh, b"LayerElementNormal")
    normals = np.asarray(node(layer, b"Normals").props[0]).reshape(-1, 3)
    for sign in (-1, 1):
        index = np.flatnonzero((normals == [0, sign, 0]).all(1))[0]
        node(layer, b"NormalsIndex").props[0].extend([int(index)]*9)
    return fill


def clear_forward_walls(mesh, points, triangles, slots):
    """Keep the lattice behind both sidewalls between the last frame and the bulkhead."""
    x, station, height = points[triangles].transpose(2, 0, 1)
    wall = liner_uv.width(16.6)
    lattice = (slots == "Centurion_trim_cut") & (np.ptp(station, axis=1) > .01) & (abs(x).max(1) > wall+.001)
    inside = (station > 15.8) & (station < 16.6) & (height < 4.4) & (abs(x) < wall)
    tips = np.unique(triangles[lattice[:, None] & inside])
    if len(tips) != 4:
        raise ValueError("Unexpected forward bay lattice")
    vertices = np.asarray(node(mesh, b"Vertices").props[0]).reshape(-1, 3)
    vertices[tips, 0] = np.sign(points[tips, 0]) * (wall + .001)


def turn_rack_outward(mesh, triangles, uv, keys):
    """Both halves of the forward beam face inward, exposing their backs against the roof."""
    beam = (keys == "rack") | (keys == "edge")
    if beam.sum() != 26:
        raise ValueError("Unexpected forward beam")
    triangles[beam] = triangles[beam][:, [0, 2, 1]]
    uv[beam] = uv[beam][:, [0, 2, 1]]
    polygons = triangles.copy()
    polygons[:, 2] = ~polygons[:, 2]
    node(mesh, b"PolygonVertexIndex").props[0] = polygons.astype(np.int32).ravel()
    edges = np.asarray(node(mesh, b"Edges").props[0])
    reverse = beam[edges//3]
    edges[reverse] += 2 - 2*(edges[reverse] % 3)
    layer = node(mesh, b"LayerElementNormal")
    normals = np.asarray(node(layer, b"Normals").props[0]).reshape(-1, 3)
    index = np.asarray(node(layer, b"NormalsIndex").props[0]).reshape(-1, 3)
    flipped, inverse = np.unique(-normals[index[beam][:, [0, 2, 1]]].reshape(-1, 3), axis=0, return_inverse=True)
    index[beam] = len(normals) + inverse.reshape(-1, 3)
    node(layer, b"Normals").props[0] = np.vstack((normals, flipped)).ravel()


def project(source, target, name, part):
    verts, triangles, _, atlas, slots = fbx.meshes(source)[name]
    if LINER in slots:
        raise ValueError("Start from the exterior export, not a lined mesh")
    root, version = importlib.reload(fbx2json).parse(source)
    objects = node(root, b"Objects")
    connections = node(root, b"Connections").elems
    definitions = node(root, b"Definitions")
    model = node(objects, b"Model")
    mesh = node(objects, b"Geometry")
    assert model.props[1] == name.encode() + b"\x00\x01Model"
    assert len(node(mesh, b"PolygonVertexIndex").props[0]) == 3*len(triangles)
    points = positions(part, verts)
    if name == "bay_F":
        clear_forward_walls(mesh, points, triangles, slots)
        triangles = np.vstack((triangles, close_roof(mesh, points)))
        slots = np.append(slots, ["Centurion_skin"]*6)
        atlas = np.pad(atlas, ((0, 6), (0, 0), (0, 0)))
    keys, uv = liner_uv.assign(name, points[triangles], slots)
    if name == "bay_F":
        turn_rack_outward(mesh, triangles, uv, keys)
    mapped = keys != ""
    if not mapped.any():
        return

    def add(item, label):
        copy = deepcopy(item)
        copy.props[:2] = [max(e.props[0] for e in objects.elems)+1, label.encode()+b"\x00\x01"+item.id]
        objects.elems.append(copy)
        group = next(e for e in definitions.elems if e.props[0] == item.id)
        for entry in (group, definitions):
            node(entry, b"Count").props[0] += 1
        return copy

    def connect(child, parent):
        connections.append(fbx2json.FBXElem(b"C", [b"OO", child, parent], b"SLL", []))

    materials = {e.props[0]: e.props[1].split(b"\x00")[0].decode() for e in objects.elems if e.id == b"Material"}
    ids = [c.props[1] for c in connections if c.props[2] == model.props[0] and c.props[1] in materials]
    if name in ("gear_LM", "gear_RM"):
        # The released Praetor references the original main legs by bundle ID and material order.
        model = add(model, name+"_lined")
        mesh = add(mesh, name+"_lined")
        connect(model.props[0], 0)
        connect(mesh.props[0], model.props[0])
        for material in ids:
            connect(material, model.props[0])

    slots = np.where(mapped, LINER, slots)
    for material in ids:
        if materials[material] not in slots:
            connections.remove(next(c for c in connections if c.props == [b"OO", material, model.props[0]]))
    liner = add(node(objects, b"Material"), LINER)
    connect(liner.props[0], model.props[0])
    names = [materials[i] for i in ids if materials[i] in slots] + [LINER]
    atlas[mapped] = uv[mapped]
    layer = node(mesh, b"LayerElementUV")
    unique, index = np.unique(atlas.reshape(-1, 2), axis=0, return_inverse=True)
    node(layer, b"UV").props[0] = unique.ravel()
    node(layer, b"UVIndex").props[0] = index.astype(np.int32).ravel()
    layer = node(mesh, b"LayerElementMaterial")
    node(layer, b"Materials").props[0] = np.array([names.index(k) for k in slots], dtype=np.int32)
    encode_bin.write(str(target), encode(root), version)
    part["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
    part["tris"] = len(slots)
    counts = Counter(slots)
    part["materials"] = [[k, counts[k]] for k in names if counts[k]]
    print(name, counts[LINER])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="unlined art/export folder")
    args = parser.parse_args()
    out = ART / "export"
    data = json.loads((args.source / "blockout.json").read_text())
    for name, part in data["parts"].items():
        if part["fbx"] and name.startswith(("bay", "gear", "sponson", "cockpit", "Centurion", "fuselage", "tailcone")):
            project(args.source / part["fbx"], out / part["fbx"], name, part)
    for channel in "bmn":
        path = out / "textures" / f"liner_{channel}.png"
        data["textures"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    (out / "blockout.json").write_text(json.dumps(data, indent=1)+"\n")


if __name__ == "__main__":
    main()
