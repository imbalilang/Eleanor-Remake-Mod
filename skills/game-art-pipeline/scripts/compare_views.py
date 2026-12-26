"""Side-by-side visual inspection for same-frame or centered side extensions."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs=3, type=Path, metavar="IMAGE")
    parser.add_argument("--region", nargs=4, type=float, default=(0, 0, 1, 1))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    l, t, r, b = args.region
    if not (0 <= l < r <= 1 and 0 <= t < b <= 1):
        parser.error("Use normalized left top right bottom within 0..1")
    if args.out.suffix.lower() not in (".jpg", ".jpeg"):
        parser.error("Choose a new review .jpg")
    with Image.open(args.images[0]) as src:
        first = ImageOps.exif_transpose(src)
        aspect = first.width / first.height
    ratio = aspect * (r - l) / (b - t)
    width = max(1, round(min(600, 900 * ratio)))
    height = max(1, round(min(900, 600 / ratio)))
    if min(width, height) < 32:
        parser.error("Region too thin for comparison")
    sheet = Image.new("RGB", (3 * (width + 8), height + 32), "#25262a")
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(args.images):
        with Image.open(path) as src:
            im = ImageOps.exif_transpose(src).convert("RGBA")
        span = aspect * im.height
        if span > im.width + max(2, span * 0.005):
            parser.error(f"{path}: narrower than source, align manually")
        span = min(span, im.width)
        x = (im.width - span) / 2
        box = (x + l * span, t * im.height, x + r * span, b * im.height)
        if min(box[2] - box[0], box[3] - box[1]) < 1:
            parser.error("Region below one source pixel")
        tile = im.resize((width, height), Image.Resampling.NEAREST, box=box)
        left = i * (width + 8) + 4
        sheet.paste(tile, (left, 28), tile)
        draw.text((left, 7), ("1 ORIGINAL", "2 APPROVED", "3 CANDIDATE")[i], fill="white")
    with args.out.open("xb") as dest:
        sheet.save(dest, "JPEG", quality=96, subsampling=0)


if __name__ == "__main__":
    main()
