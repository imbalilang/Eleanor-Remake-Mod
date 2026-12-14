"""Pack full HD portrait sources as base PNGs plus lossless expression crops."""
import argparse
import csv
import math
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops


SIZE = (1470, 1070)
EXPRESSION_PREFIX = "er_expr_"
PORTRAIT_KEY = re.compile(r"(?:cp_portrait_|er_portrait_|er_expr_)[a-z0-9_]+")
COLOR_METADATA = {"icc_profile", "gamma", "srgb", "chromaticity"}
BASES = {
    "eleanor1": "cp_portrait_eleanor1",
    "eleanor2": "cp_portrait_eleanor2",
    "eleanor3": "cp_portrait_eleanor3",
    "eleanor1_no_earrings": "er_portrait_eleanor_casual_no_earrings_female_beauty",
    "eleanor_gala": "er_portrait_eleanor_gala_female_beauty",
    "eleanor_maid": "er_portrait_eleanor_maid_female_beauty",
    "eleanor_rev": "cp_portrait_eleanor_rev",
    "eleanor_revolution_undersuit": "er_portrait_eleanor_revolution_undersuit_female_beauty",
    "eleanor_scav": "cp_portrait_eleanor_scav",
    "lydia_daily": "er_portrait_lydia_female_beauty",
    "lydia_date": "er_portrait_lydia_date_female_beauty",
    "sophia": "er_portrait_mother_female_beauty",
    "sophia_home": "er_portrait_mother_home_female_beauty",
}


def read_index(path):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        data = (line for line in file if line.strip() and not line.lstrip().startswith("#"))
        for fields in csv.reader(data):
            if len(fields) != 4 or not PORTRAIT_KEY.fullmatch(fields[0]):
                raise ValueError(f"Invalid source portrait index row: {fields}")
            key = fields[0]
            ppu, pivot_x, pivot_y = map(float, fields[1:])
            if (key in rows or not math.isfinite(ppu) or ppu <= 0
                    or not 0 <= pivot_x <= 1 or not 0 <= pivot_y <= 1):
                raise ValueError(f"Invalid or duplicate placement for {key}")
            rows[key] = fields
    if not rows:
        raise ValueError(f"Empty portrait index: {path}")
    return rows


def load_png(path):
    with Image.open(path) as image:
        if image.format != "PNG" or image.mode != "RGBA" or image.size != SIZE:
            raise ValueError(f"Expected a {SIZE[0]}×{SIZE[1]} RGBA PNG: {path}")
        return image.copy()


def write_patch(path, base, expression):
    # RGB differences count even when both images have the same alpha.
    bounds = ImageChops.difference(base, expression).getbbox(alpha_only=False)
    left, top, right, bottom = bounds or (0, 0, 1, 1)
    width, height = right - left, bottom - top
    expression.crop((left, top, right, bottom)).save(path, optimize=True)

    # Test the written PNG and the bottom-origin coordinate recorded for Unity.
    y = SIZE[1] - bottom
    restored = base.copy()
    with Image.open(path) as patch:
        restored.paste(patch, (left, SIZE[1] - y - height))
    if restored.tobytes() != expression.tobytes():
        raise ValueError(f"Expression patch failed lossless reconstruction: {path.name}")
    return left, y, width, height


def pack(source, destination):
    source = source.resolve(strict=True)
    destination = destination.resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("Portrait sources and package output must be in separate directories.")
    if destination.exists():
        raise FileExistsError(destination)

    rows = read_index(source / "index.csv")
    destination.parent.mkdir(parents=True, exist_ok=True)
    patches = 0
    base_images = {}
    with TemporaryDirectory(prefix=".hd-portraits-", dir=destination.parent) as temporary:
        staging = Path(temporary) / destination.name
        staging.mkdir()
        with (staging / "index.csv").open("w", encoding="utf-8", newline="") as file:
            file.write("# key,pixelsPerUnit,pivotX,pivotY[,baseKey,x,y,width,height]\n")
            file.write("# Patch x and y are Unity texture coordinates from the bottom left.\n")
            writer = csv.writer(file, lineterminator="\n")
            for key, fields in rows.items():
                name = key + ".png"
                image = load_png(source / name)
                parent = None
                if key.startswith(EXPRESSION_PREFIX):
                    family = key[len(EXPRESSION_PREFIX):].rsplit("_", 1)[0]
                    parent = BASES.get(family)
                if parent in rows:
                    if parent not in base_images:
                        base_images[parent] = load_png(source / (parent + ".png"))
                    base = base_images[parent]
                    if COLOR_METADATA.isdisjoint(image.info) and COLOR_METADATA.isdisjoint(base.info):
                        placement = write_patch(staging / name, base, image)
                        writer.writerow((*fields, parent, *placement))
                        patches += 1
                        continue
                shutil.copyfile(source / name, staging / name)
                writer.writerow(fields)
        staging.rename(destination)
    print(f"Packed {len(rows)} HD portraits: {len(rows) - patches} full PNGs and {patches} lossless patches.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Full-size PortraitsHD sources")
    parser.add_argument("destination", type=Path, help="New PortraitsHD directory in the package")
    args = parser.parse_args()
    pack(args.source, args.destination)


if __name__ == "__main__":
    main()

