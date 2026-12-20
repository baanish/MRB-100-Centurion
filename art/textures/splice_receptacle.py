"""Apply the forward receptacle to the pinned art/export, preserving the rest of the airframe.

Run the exterior pass with -From s4_uv -Force after the recut, PASS_UV_REPACK=fuselage_F,cockpit
and PASS_UV_PIN pointing at the accepted uv_layout.npz beside its s3_twins.blend. Then run
python art/textures/splice_receptacle.py and verify the new pins with tools/export_manifest.py.
"""
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import airframe

ROOT = Path(__file__).resolve().parents[2]
EXPORT = ROOT / "art/export"
BAKE = ROOT / ".cache/art/exterior_pass/export"
NOSE = {"cockpit", "fuselage_F"}


def footprint(folder, parts, names, size):
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    for name in names:
        part = parts[name]
        if not part["fbx"]:
            continue
        for model in ([name, name + "_lod1"] if part["lod1"] else [name]):
            _, uv, slots = airframe.fbx_triangles(folder / part["fbx"], model)
            points = uv[slots == airframe.SKIN] * (size[0], -size[1]) + (0, size[1])
            for triangle in points.astype(int).reshape(-1, 6).tolist():
                draw.polygon(triangle, fill=255)
    return mask


def main():
    manifest = ROOT / "art/export-manifest.json"
    pins = json.loads(manifest.read_text())
    for path, digest in pins.items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Not the pinned export: {path}")
    blockout = EXPORT / "blockout.json"
    base = json.loads(blockout.read_text())
    parts = base["parts"]
    fresh = json.loads((BAKE / "blockout.json").read_text())["parts"]
    size = Image.open(EXPORT / "textures/centurion_b.png").size
    kept = footprint(EXPORT, parts, parts.keys() - NOSE, size)
    old = footprint(EXPORT, parts, NOSE, size)
    new = footprint(BAKE, fresh, NOSE, size)
    if np.any(np.asarray(new) & np.asarray(kept) & ~np.asarray(old)):
        raise SystemExit("Repacked nose overlaps another part")
    # Split the six-pixel gutter. Doors already share some nose UVs, which must stay untouched.
    write = np.asarray(new.filter(ImageFilter.MaxFilter(7))) & ~np.asarray(kept.filter(ImageFilter.MaxFilter(7)))
    marks = ROOT / "art/textures/faction_marks.json"
    record = marks.read_text()
    for name in NOSE:
        entry = fresh[name]
        entry["props"] = parts[name]["props"]
        parts[name] = entry
        shutil.copyfile(BAKE / entry["fbx"], EXPORT / entry["fbx"])
    for name, digest in base["textures"].items():
        if not name.startswith("centurion_"):
            continue
        path = EXPORT / "textures" / name
        before, after = Image.open(path), Image.open(BAKE / "textures" / name)
        if before.size != size or after.size != size or before.mode != after.mode:
            raise SystemExit(f"Unexpected atlas format: {name}")
        changed = (write != 0) & np.any(np.asarray(before) != np.asarray(after), axis=2)
        print(name, np.count_nonzero(changed), "texels")
        if changed.any():
            before.paste(after, mask=Image.fromarray(changed))
            before.save(path)
            base["textures"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
            record = record.replace(digest, base["textures"][name])
    blockout.write_text(json.dumps(base, indent=1), encoding="utf-8")
    marks.write_text(record)
    for path in pins:
        if path.startswith("art/export/"):
            pins[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
    manifest.write_text(json.dumps(pins, indent=2) + "\n")


if __name__ == "__main__":
    main()
