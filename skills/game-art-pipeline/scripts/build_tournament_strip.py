#!/usr/bin/env python3
"""v2.9.2 Fast Upstream Pre-Filter, Step-1 Pairwise Tournament Strip & 4x Tile Inspector.

Subcommands:
  1. stage0-check : Zero-cost Stage-0 Image-1 pre-filter (face_h/H, BG_HORIZON tilt, anti-old-CG-anchor guard)
  2. tournament   : Build 1 clean side-by-side Pairwise Aesthetic & Upgrade Tournament strip (<1.5s)
  3. zoom-tile    : Render crisp 4x nearest-neighbor hand/face inspection board before compositing
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from PIL import Image, ImageDraw

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from perspective_probe import probe_perspective, format_probe_badge
from pose_diff_audit import extract_skeleton, compute_kinematic_metrics
from shot_guard import same_frame, check_people
from PIL import ImageOps


def _measure_quick(path: Path):
    with Image.open(path) as src:
        im = ImageOps.exif_transpose(src).convert("RGB")
    im960 = ImageOps.contain(im, (960, 540), Image.Resampling.LANCZOS)
    sk = extract_skeleton(im960)
    metrics = [compute_kinematic_metrics(p, *im960.size) for p in sk.get("all_points", []) if p]
    heights = [m.get("face_h_over_img_h") for m in metrics]
    valid = [h for h in heights if h]
    return im960, dict(file=str(path), orig_size=list(im.size), people=sk.get("num_people", 0),
                       heights=heights, face_h_H=min(valid, default=None),
                       perspective=probe_perspective(im960))


def cmd_stage0_check(args):
    report = []
    expected = args.people or (2 if args.shot_type == "dual" else 1)
    for rp in args.refs:
        _, info = _measure_quick(Path(rp))
        alerts = check_people(args.shot_type, info["people"], info["heights"], expected)
        w, h = info["orig_size"]
        if w * 9 != h * 16:
            alerts.append("Pre-crop Image 1 to 16:9 without stretching")
        if args.orig_cg and same_frame(rp, args.orig_cg):
            alerts.append("HARD_BAN_OLD_CG_ANCHOR: identical decoded pixels")
        roll = info["perspective"].get("bg_roll_deg")
        if not args.allow_tilt and roll is not None and abs(roll) > 4.5:
            alerts.append(f"STAGE0_TILTED_BG: {roll:+.1f}deg")
        info.update(alerts=alerts, verdict="FAIL" if alerts else "PASS")
        report.append(info)
        if not args.json:
            print(info["verdict"], rp, info["heights"], format_probe_badge(info["perspective"]), alerts)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if any(r["alerts"] for r in report) else 0


def anonymous_strip(paths, boxes, out):
    """Paths are shuffled by the caller. Do not expose score, role or source."""
    rows = len(boxes[0]) if boxes else 0
    width = 640
    sheet = Image.new("RGB", (width * len(paths), 390 + 220*rows), "#17171b")
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(paths):
        x = i*width
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
        draw.text((x+8,6), f"VIEW {i+1}", fill="white")
        sheet.paste(ImageOps.pad(im,(width,360)), (x,30))
        for line, rect in enumerate(boxes[i] if boxes else []):
            face = im.crop(tuple(round(v*n) for v,n in zip(rect,im.size*2)))
            tile = ImageOps.pad(face,(width,220),method=Image.Resampling.NEAREST,color="#17171b")
            sheet.paste(tile,(x,390+line*220))
    sheet.save(out)


def cmd_tournament(args):
    import secrets
    paths = args.candidates + ([args.orig_cg] if args.orig_cg else [])
    order = list(range(len(paths)))
    secrets.SystemRandom().shuffle(order)
    boxes = json.loads(args.boxes) if args.boxes else []
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.with_suffix(".private.json").open("x",encoding="utf8") as key:
        json.dump([paths[i] for i in order], key)
    anonymous_strip([paths[i] for i in order], [boxes[i] for i in order] if boxes else [], out)
    print(out)
    return 0


def cmd_zoom_tile(args) -> int:
    im = Image.open(args.tile).convert("RGB")
    w, h = im.size
    # If boxes provided, render each at 4x nearest; else render full tile + 4 quadrants at crisp nearest-neighbor
    boxes = []
    if args.boxes:
        for item in args.boxes.split(";"):
            item = item.strip()
            if not item:
                continue
            lbl, coords = item.split(":")
            boxes.append((lbl.strip(), [float(x) for x in coords.split(",")]))
    else:
        boxes = [("FULL_TILE", [0.,0.,1.,1.])]
        for row in range(3):
            for col in range(3):
                cx,cy = (col+1)*w//4, (row+1)*h//4
                boxes.append((f"DETAIL {row+1}.{col+1}",
                              [max(0,cx-64)/w,max(0,cy-64)/h,min(w,cx+64)/w,min(h,cy+64)/h]))
    tw, th, hdr = 512, 512, 28
    cols = 2
    rows = (len(boxes) + 1) // 2
    sheet = Image.new("RGB", (cols * tw, rows * (th + hdr)), (18, 20, 24))
    dr = ImageDraw.Draw(sheet)
    for i, (lbl, (l, t, r, b)) in enumerate(boxes):
        ri, ci = divmod(i, cols)
        x0, y0 = ci * tw, ri * (th + hdr)
        crop = im.crop((int(l * w), int(t * h), int(r * w), int(b * h)))
        cw, ch = crop.size
        scale = min(tw / max(1, cw), th / max(1, ch))
        nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
        zoomed = crop.resize((nw, nh), Image.Resampling.NEAREST)
        dr.rectangle([x0, y0, x0 + tw - 1, y0 + hdr - 1], fill=(12, 12, 16))
        dr.text((x0 + 8, y0 + 7), f"{scale:.2f}x VIEW: {lbl}", fill=(120, 245, 255))
        sheet.paste(zoomed, (x0 + (tw - nw) // 2, y0 + hdr + (th - nh) // 2))
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_p, format="PNG")
    print(f"ZOOM INSPECT READY: {out_p}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="v2.9.2 Stage-0 Pre-Filter, Tournament Strip & 4x Tile Zoom")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p0 = sub.add_parser("stage0-check")
    p0.add_argument("--refs", nargs="+", required=True)
    p0.add_argument("--orig-cg", default="")
    p0.add_argument("--shot-type", choices=["intimate", "dual", "fullbody", "wide", "pov_headless"], default="intimate")
    p0.add_argument("--allow-tilt", action="store_true")
    p0.add_argument("--people", type=int, choices=[1, 2])
    p0.add_argument("--json", action="store_true")

    pt = sub.add_parser("tournament")
    pt.add_argument("--candidates", nargs="+", required=True)
    pt.add_argument("--boxes", help="JSON face boxes for each candidate then incumbent")
    pt.add_argument("--orig-cg", default="")
    pt.add_argument("--out", required=True)

    pz = sub.add_parser("zoom-tile")
    pz.add_argument("--tile", required=True)
    pz.add_argument("--boxes", default="")
    pz.add_argument("--out", required=True)

    args = ap.parse_args()
    if args.cmd == "stage0-check":
        return cmd_stage0_check(args)
    if args.cmd == "tournament":
        return cmd_tournament(args)
    return cmd_zoom_tile(args)


if __name__ == "__main__":
    raise SystemExit(main())
