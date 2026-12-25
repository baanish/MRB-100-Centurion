"""Take a bake's paint into the pinned art/export and keep every mesh there, for a change of paint alone.

A rebuild cuts a few parts' triangles a little differently each time, so its meshes would change the aircraft's files for nothing. Stage 4 pins the
texture layout the exported meshes use (exterior_pass/baselines/uv_layout_pin.npz), so the bake's textures fit those meshes, all but a few
faces the rebuild cut differently and packed elsewhere. Their texels keep the paint they have. The ambient occlusion and the damage mask do not
follow the paint and stay as they are.

Run the exterior pass with -From s4_uv -Force, then
python -I art/blender/exterior_pass/livery_layers.py .cache/art/exterior_pass/textures .cache/art/exterior_pass/s4_uv.json .cache/art/exterior_pass/livery_layers,
python art/textures/repaint_export.py, python art/textures/faction_marks.py place and python tools/export_manifest.py --write."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.spatial import cKDTree

import airframe

ROOT = Path(__file__).resolve().parents[2]
EXPORT = ROOT / "art/export"
LAYERS = ROOT / "art/livery_layers"
PASS = ROOT / ".cache/art/exterior_pass"
PAINT = ("b", "m", "n", "dmg_n")
SAME_SPOT, SAME_PAINT, SAME_PLACE = 0.06, 14, 4  # metres between two points of the skin, steps of 255 between two colours, texels on the atlas
KEEP_ROUND = 3  # texels kept round a face, for filtering
# Two triangles on top of each inner wing have all their corners on one point of the atlas, in the empty space between islands, and take one colour whole. The
# camouflage there was the pale tone, a pointed notch in the brown: they take the colour of the point beside them, which the brown skin next to them uses.
ONE_POINT, BESIDE = ((804, 2304), (1943, 2330)), (1979, 2365)  # column, row


def spots(folder, entry, model, per_m2, rng):
    """Points spread over a model's skin: the triangle each is on, its place with the side it faces, and its UV; and the triangles' UVs."""
    corners, uv, slots = airframe.fbx_triangles(folder / entry["fbx"], model)
    corners, uv = corners[slots == airframe.SKIN].astype(float), uv[slots == airframe.SKIN].astype(float)
    if not len(corners):
        return None
    across = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    size = np.linalg.norm(across, axis=1)
    count = np.maximum(3, np.ceil(size / 2 * per_m2)).astype(int)
    tri = np.repeat(np.arange(len(corners)), count)
    w = rng.dirichlet((1, 1, 1), len(tri))
    side = across / np.maximum(size, 1e-12)[:, None] * SAME_SPOT
    return tri, np.c_[np.einsum("ij,ijk->ik", w, corners[tri]), side[tri]], np.einsum("ij,ijk->ik", w, uv[tri]), uv


def misplaced(base, fresh, bake, sheets):
    """UV triangles of the exported skin that would show another spot's paint, and those of the full models that show their own: the bake's line-free
    sheets read at the face's own place on the atlas against the place the rebuild gives the same spot of the aircraft."""
    rng, wrong, right = np.random.default_rng(0), [], []

    def colours(uv):
        n = len(sheets[0])
        x, y = np.clip((uv[:, 0] * n).astype(int), 0, n - 1), np.clip(((1 - uv[:, 1]) * n).astype(int), 0, n - 1)
        return np.concatenate([s[y, x] for s in sheets], axis=1)

    for name, entry in base.items():
        if not entry["fbx"]:
            continue
        for model in ([name, name + "_lod1"] if entry["lod1"] else [name]):
            ours = spots(EXPORT, entry, model, 400, rng)
            theirs = spots(bake, fresh[name], model, 2500, rng)
            if ours is None or theirs is None:
                continue
            tri, at, uv, corners = ours
            near, k = cKDTree(theirs[1]).query(at)
            moved = np.abs(uv - theirs[2][k]).max(1) * len(sheets[0]) > SAME_PLACE
            off = (near < SAME_SPOT) & moved & (np.abs(colours(uv) - colours(theirs[2][k])).max(1) > SAME_PAINT)
            off = np.bincount(tri, off, len(corners)) > 0.6 * np.bincount(tri, minlength=len(corners))
            wrong.append(corners[off])
            if model == name:
                right.append(corners[~off])
    return np.concatenate(wrong), np.concatenate(right)


def main():
    pins = json.loads((ROOT / "art/export-manifest.json").read_text())
    for path, digest in pins.items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Not the pinned export: {path}")
    record = EXPORT / "blockout.json"
    base = json.loads(record.read_text())
    fresh = json.loads((PASS / "export/blockout.json").read_text())
    size = Image.open(EXPORT / "textures/centurion_b.png").size
    sheets = [np.asarray(Image.open(PASS / f"textures/livery_layer_sources/{key}_clean.png").convert("RGB"), np.int16)
              for key in ("bdf_matte_gray", "pala_desert_camo")]
    keep = Image.new("L", size)
    draw = ImageDraw.Draw(keep)
    faces, right = ((f * (size[0], -size[1]) + (0, size[1])).reshape(-1, 6).tolist()
                    for f in misplaced(base["parts"], fresh["parts"], PASS / "export", sheets))
    for face in faces:
        draw.polygon(face, fill=255, outline=255)
    keep.paste(keep.filter(ImageFilter.MaxFilter(2 * KEEP_ROUND + 1)))
    for face in right:  # a texel another face shows rightly takes the new paint
        draw.polygon(face, fill=0, outline=0)
    print(len(faces), "faces keep the paint they have,", np.count_nonzero(keep), "texels")

    def repaint(path, baked):
        before, after = Image.open(path), Image.open(baked)
        if before.size != after.size or before.mode != after.mode:
            raise SystemExit(f"Unexpected atlas format: {path.name}")
        after.paste(before, mask=keep)
        if "livery" in str(path.relative_to(ROOT)):
            for x, y in ONE_POINT:
                after.paste(after.getpixel(BESIDE), (x - 4, y - 4, x + 5, y + 5))
        after.save(path)

    for name in base["textures"]:
        kind = name.removeprefix("centurion_").removesuffix(".png")
        if not name.startswith("centurion_") or not (kind in PAINT or kind.startswith("livery_")):
            continue
        path = EXPORT / "textures" / name
        repaint(path, PASS / "textures" / name)
        base["textures"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
    record.write_text(json.dumps(base, indent=1), encoding="utf-8", newline="\r\n")
    for path in LAYERS.glob("*.png"):
        repaint(path, PASS / "livery_layers" / path.name)
    (LAYERS / "layers.json").write_bytes((PASS / "livery_layers/layers.json").read_bytes().replace(b"\r\n", b"\n"))


if __name__ == "__main__":
    main()
