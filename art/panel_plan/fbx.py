"""The meshes of a binary FBX file as numpy arrays, without Blender: vertices, triangles, corner normals and UVs, materials."""
import struct
import zlib
import numpy as np

ARRAYS = {"f": ("<f4", 4), "d": ("<f8", 8), "l": ("<i8", 8), "i": ("<i4", 4), "b": ("<u1", 1), "c": ("<u1", 1)}
SCALARS = {"Y": "<h", "C": "<?", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}


class Node:
    def __init__(self, name, props, children):
        self.name, self.props, self.children = name, props, children

    def all(self, name):
        return [c for c in self.children if c.name == name]

    def get(self, name):
        found = self.all(name)
        return found[0] if found else None

    def value(self, name):
        node = self.get(name)
        return node.props[0] if node and node.props else None


def _prop(data, at):
    kind = chr(data[at]); at += 1
    if kind in SCALARS:
        size = struct.calcsize(SCALARS[kind])
        return struct.unpack_from(SCALARS[kind], data, at)[0], at + size
    if kind in "SR":
        n = struct.unpack_from("<I", data, at)[0]
        return data[at + 4:at + 4 + n], at + 4 + n
    count, packed, n = struct.unpack_from("<III", data, at)
    raw = data[at + 12:at + 12 + n] if packed else data[at + 12:at + 12 + count * ARRAYS[kind][1]]
    end = at + 12 + (n if packed else count * ARRAYS[kind][1])
    return np.frombuffer(zlib.decompress(raw) if packed else raw, ARRAYS[kind][0], count), end


def _node(data, at, wide):
    head = "<QQQ" if wide else "<III"
    size = struct.calcsize(head)
    end, count, _ = struct.unpack_from(head, data, at)
    if end == 0:
        return None, at + size + 1
    n = data[at + size]; at += size + 1
    name = data[at:at + n].decode(); at += n
    props, children = [], []
    for _ in range(count):
        p, at = _prop(data, at)
        props.append(p)
    while at < end:
        child, at = _node(data, at, wide)
        if child is None:
            break
        children.append(child)
    return Node(name, props, children), end


def read(path):
    data = open(path, "rb").read()
    wide = struct.unpack_from("<I", data, 23)[0] >= 7500
    at, nodes = 27, []
    while at < len(data):
        node, at = _node(data, at, wide)
        if node is None:
            break
        nodes.append(node)
    return Node("", [], nodes)


def _layer(geo, kind, values, index, width, loops, poly_of):
    el = geo.get(kind)
    if el is None:
        return None
    v = el.value(values).reshape(-1, width)
    ref, how = el.value("ReferenceInformationType"), el.value("MappingInformationType")
    if ref == b"IndexToDirect" and el.get(index) is not None:
        v = v[el.value(index)]
    if how in (b"ByVertice", b"ByVertex"):
        v = v[loops]
    if how == b"ByPolygon":
        v = v[poly_of]
    return v


def meshes(path):
    """{mesh name: vertices (n, 3), tris (t, 3) into vertices, corner normals (t, 3, 3), corner UVs (t, 3, 2), material name of each triangle}."""
    root = read(path)
    objs = root.get("Objects")
    label = lambda n: n.props[1].split(b"\x00")[0].decode()
    models = {n.props[0]: label(n) for n in objs.all("Model")}
    mats = {n.props[0]: label(n) for n in objs.all("Material")}
    links = [c.props for c in root.get("Connections").all("C")]
    out = {}
    for geo in objs.all("Geometry"):
        owner = next(b for k, a, b, *_ in links if a == geo.props[0] and b in models)
        slots = [mats[a] for k, a, b, *_ in links if b == owner and a in mats]
        verts = geo.value("Vertices").reshape(-1, 3)
        raw = geo.value("PolygonVertexIndex")
        last = np.flatnonzero(raw < 0)
        loops = np.where(raw < 0, ~raw, raw)
        first = np.r_[0, last[:-1] + 1]
        sizes = last - first + 1
        poly_of = np.repeat(np.arange(len(first)), sizes)
        fans = [np.stack([first[sizes > k + 1], first[sizes > k + 1] + k, first[sizes > k + 1] + k + 1], 1) for k in range(1, sizes.max() - 1)]
        corner = np.concatenate(fans)
        which = poly_of[corner[:, 0]]
        nrm = _layer(geo, "LayerElementNormal", "Normals", "NormalsIndex", 3, loops, poly_of)
        uv = _layer(geo, "LayerElementUV", "UV", "UVIndex", 2, loops, poly_of)
        mat = geo.get("LayerElementMaterial")
        ids = np.zeros(len(first), int)
        if mat is not None:
            m = mat.value("Materials")
            ids = np.full(len(first), m[0]) if len(m) == 1 else m
        out[models[owner]] = (verts, loops[corner], None if nrm is None else nrm[corner], None if uv is None else uv[corner],
                              np.array(slots or [""])[ids[which]])
    return out
