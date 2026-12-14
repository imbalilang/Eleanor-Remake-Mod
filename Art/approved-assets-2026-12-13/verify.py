"""Check the accepted artwork against the 1.61 snapshot. Optionally verify a packaged copy."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from pack_hd_portraits import BASES, read_index

SD, HD = "Textures/Items", "PortraitsHD"


def check(ok, name):
    if not ok:
        raise ValueError(name)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(package):
    snapshot = HERE.parent / "runtime-audit-1.61-2026-12-12" / "inventory.json"
    previous = json.loads(snapshot.read_text(encoding="utf8"))
    hashes = {r["file"]: r["sha256"] for r in previous["files"]}
    record = json.loads((HERE / "approved.json").read_text(encoding="utf8"))
    approved = record["files"]
    names = {r["file"] for r in approved}
    check(len(names) == len(approved) == 38, "Expected 2 CGs and 18 pairs")
    check({Path(k).stem for k in names if "/er_event_" in k} ==
          {"er_event_maid_encore_cg", "er_event_love_heart_kiss_cg"}, "Unexpected scene")
    check(sum(r["before"] is None for r in approved) == 16, "Expected 8 new pairs")
    paired = {p.split("/")[-1] for p in names if "/er_expr_" in p}
    check(len(paired) == 18 and all(t + "/" + k in names for t in (SD, HD) for k in paired), "Unpaired")
    for change in approved:
        name = change["file"]
        check(hashes.get(name) == change["before"] != change["sha256"], name)
        hashes[name] = change["sha256"]
    current = {p.relative_to(ROOT).as_posix() for d in (SD, HD) for p in (ROOT/d).glob("*.png")}
    check(current | {"preview.png"} == set(hashes), "Extra or missing PNGs")
    for name, expected in hashes.items():
        check(sha(ROOT/name) == expected, name)
    print("38 accepted PNGs matched, all other PNGs match 1.61.")

    index = read_index(ROOT / HD / "index.csv")
    hd_keys = {Path(k).stem for k in current if k.startswith(HD + "/")}
    check(len(index) == 81 and set(index) == hd_keys, "HD index")
    for key in sorted(index):
        for folder, size in [(SD, (288, 212)), (HD, (1470, 1070))]:
            with Image.open(ROOT / folder / (key + ".png")) as art:
                check(art.mode == "RGBA" and art.size == size, key)
                if not key.startswith("er_expr_"):
                    continue
                base = BASES[key[8:].rsplit("_", 1)[0]]
                check(index[key][1:] == index[base][1:], key + " placement")
                with Image.open(ROOT / folder / (base + ".png")) as neutral:
                    delta = ImageChops.difference(art, neutral)
                    check(not delta.getchannel("A").getbbox(), key + " alpha")
                    check(delta.getbbox(alpha_only=False), key + " identical to neutral")
    print("81 matched SD/HD keys, anchors and alpha verified.")
    if not package:
        return

    check({p.relative_to(package).as_posix() for p in package.rglob("*.png")} == set(hashes),
          "Package PNG set")
    with (package / HD / "index.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if r and not r[0].startswith("#")]
    packed = {r[0]: r for r in rows}
    check(len(rows) == len(index) and set(packed) == set(index), "Packed index")
    count = 0
    for name, expected in hashes.items():
        target = package / name
        if not name.startswith(HD + "/"):
            check(sha(target) == expected, name)
            continue
        key = target.stem
        row = packed[key]
        check(row[:4] == index[key], key + " packed anchor")
        if not key.startswith("er_expr_"):
            check(len(row) == 4 and sha(target) == expected, name)
            continue
        check(len(row) == 9 and row[4] == BASES[key[8:].rsplit("_", 1)[0]], key + " packed base")
        x, y, w, h = map(int, row[5:])
        with Image.open(package / HD / (row[4] + ".png")) as base, Image.open(target) as patch, \
             Image.open(ROOT / name) as expr:
            bounds = (x, expr.height-y-h, x+w, expr.height-y)
            check(patch.size == (w, h) and patch.mode == "RGBA", name)
            check(ImageChops.difference(base, expr).getbbox(alpha_only=False) == bounds, name)
            check(expr.crop(bounds).tobytes() == patch.tobytes(), name)
        count += 1
    check(count == 60, "HD patch count")
    print("All 60 packed expressions match source pixels, offsets and base keys.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--packed", type=Path, help="Root of the built mod")
    main(cli.parse_args().packed)
