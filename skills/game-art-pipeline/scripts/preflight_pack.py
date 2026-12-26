#!/usr/bin/env python3
"""Zero-cost Stage 0 preflight checker, full-body outfit master validator, compact hard-contract loader, and 16:9 canvas prep tool (v2.3)."""
import argparse
import json
import os
import sys
from pathlib import Path
from PIL import Image


def resolve_path(root: Path, rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (root / p)


def cmd_preflight(args):
    pack = json.loads(Path(args.pack).read_text(encoding="utf-8"))
    root = Path(pack["project_root"])
    chars = [c.strip() for c in args.chars.split(",") if c.strip()] if args.chars else list(pack["characters"].keys())
    outfits = [o.strip() for o in args.outfit.split(",") if o.strip()] if args.outfit else []
    scene_key = args.scene

    missing = []
    verified = {}

    def check_asset(label, rel_path):
        p = resolve_path(root, rel_path)
        if not p.exists():
            missing.append((label, str(p)))
            return None
        sz = p.stat().st_size
        dims = None
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            try:
                with Image.open(p) as im:
                    dims = f"{im.width}x{im.height}"
            except Exception:
                dims = "err"
        verified[label] = {"path": str(p), "bytes": sz, "dims": dims}
        return p

    check_asset("style_master", pack["style_master"]["master_image"])
    check_asset("style_runtime", pack["style_master"]["runtime_image"])
    if scene_key:
        sref = pack["world_contract"]["scene_refs"].get(scene_key)
        if not sref:
            print(f"ERROR: unknown scene key '{scene_key}'. Available: {list(pack['world_contract']['scene_refs'].keys())}", file=sys.stderr)
            sys.exit(2)
        check_asset(f"scene:{scene_key}", sref)

    for c in chars:
        cd = pack["characters"].get(c)
        if not cd:
            print(f"ERROR: unknown char '{c}'. Available: {list(pack['characters'].keys())}", file=sys.stderr)
            sys.exit(2)
        check_asset(f"{c}:hd_face_master", cd["hd_face_master"])
        check_asset(f"{c}:shipped_cg", cd["shipped_cg_benchmark"])
        if "shipped_cg_benchmark_alt" in cd:
            check_asset(f"{c}:shipped_cg_alt", cd["shipped_cg_benchmark_alt"])
        if "earring_ref" in cd:
            check_asset(f"{c}:earring_ref", cd["earring_ref"])

    # v2.3: Mandatory Full-Body Outfit Master validation (never guess occluded lower halves from partial CG01!)
    outfit_reg = pack.get("outfit_masters", {})
    for ok in outfits:
        od = outfit_reg.get(ok)
        if not od:
            print(f"ERROR: unknown outfit key '{ok}'. Available: {list(outfit_reg.keys())}", file=sys.stderr)
            sys.exit(2)
        for field in ("design_master", "fullbody_standing", "bodysuit_ref"):
            if field in od:
                check_asset(f"outfit:{ok}:{field}", od[field])

    print(f"=== PROJECT ART PACK PREFLIGHT ({pack.get('schema', 'v2.3')}): {pack['project_name']} ===")
    for k, v in verified.items():
        mb = v["bytes"] / (1024 * 1024)
        print(f"  [OK] {k:34s} | {v['dims'] or '-':10s} | {mb:5.2f} MB | {v['path']}")
    if missing:
        for k, p in missing:
            print(f"  [MISSING] {k}: {p}", file=sys.stderr)
        sys.exit(1)

    if outfit_reg and not outfits:
        print(f"\n  [WARN] --outfit not provided! NEVER guess an outfit's lower half from a cropped/duvet-covered CG01.")
        print(f"         Available full-body outfit_masters: {', '.join(outfit_reg.keys())}")

    if args.check_refs:
        total = 0
        print("\n=== PAYLOAD CHECK (Target <= 16 MB, Hard Cap 20 MB) ===")
        for r in args.check_refs:
            rp = Path(r)
            if not rp.exists():
                print(f"  [MISSING REF] {rp}", file=sys.stderr)
                sys.exit(1)
            sz = rp.stat().st_size
            total += sz
            with Image.open(rp) as im:
                print(f"  REF {rp.name:44s} | {im.width}x{im.height} | {sz/(1024*1024):.2f} MB")
        est_b64 = total * 1.37
        limit = pack["provider_policy"]["max_post_bytes"]
        status = "OK" if est_b64 <= limit else "OVER_TARGET"
        print(f"  RAW={total/(1024*1024):.2f} MB | EST_POST_B64={est_b64/(1024*1024):.2f} MB | [{status}]")
        if est_b64 > 19_500_000:
            sys.exit(2)

    print("\n=== COMPACT HARD CONTRACT BRIEF ===")
    print(f"Style rule: {pack['style_master']['line_rule']}")
    for r in pack["world_contract"]["hard_rules"]:
        print(f"World rule: {r}")
    for c in chars:
        cd = pack["characters"][c]
        print(f"\n[{cd['display_name']}]")
        if "body_spec" in cd:
            print(f"  Body: {cd['body_spec']}")
        print(f"  Face: {cd['face']}")
        print(f"  Hair: {cd['hair']}")
        if "accessories" in cd:
            print(f"  Accessories: {cd['accessories']}")
    for ok in outfits:
        od = outfit_reg[ok]
        print(f"\n[OUTFIT MASTER: {od.get('display_name', ok)}]")
        for field in ("design_master", "fullbody_standing", "bodysuit_ref"):
            if field in od:
                print(f"  {field}: {resolve_path(root, od[field])}")
        print(f"  Contract: {od['contract']}")
    if len(chars) >= 2:
        for k, v in pack.get("dual_rules", {}).items():
            print(f"Dual rule ({k}): {v}")


def cmd_prep16x9(args):
    src = Image.open(args.input).convert("RGB")
    tw, th = args.size[0], args.size[1]
    if args.crop_norm:
        l, t, r, b = args.crop_norm
        box = (round(l * src.width), round(t * src.height), round(r * src.width), round(b * src.height))
        cropped = src.crop(box)
        out = cropped.resize((tw, th), Image.Resampling.LANCZOS)
        out.save(args.out)
        print(f"Saved 16:9 crop {args.out} ({tw}x{th}) from box={box}")
    else:
        scale = th / src.height
        nw = min(tw, round(src.width * scale))
        fitted = src.resize((nw, th), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (tw, th), tuple(args.pad_color))
        x0 = (tw - nw) // 2
        canvas.paste(fitted, (x0, 0))
        canvas.save(args.out)
        print(f"Saved centered 16:9 outpaint board {args.out} ({tw}x{th}, center x={x0}..{x0+nw})")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("check", help="Validate project art pack, full-body outfit masters, refs payload, and print compact hard contract")
    p1.add_argument("--pack", required=True)
    p1.add_argument("--chars", default="")
    p1.add_argument("--outfit", default="", help="Comma-separated outfit_masters keys (MANDATORY for CG production)")
    p1.add_argument("--scene", default="")
    p1.add_argument("--check-refs", nargs="*", default=[])
    p1.set_defaults(func=cmd_preflight)

    p2 = sub.add_parser("prep-16x9", help="Create 16:9 crop or centered 16:9 outpaint board at 0 API cost")
    p2.add_argument("--input", required=True)
    p2.add_argument("--out", required=True)
    p2.add_argument("--size", nargs=2, type=int, default=[1536, 864])
    p2.add_argument("--crop-norm", nargs=4, type=float, default=None, help="Normalized l t r b")
    p2.add_argument("--pad-color", nargs=3, type=int, default=[24, 28, 36])
    p2.set_defaults(func=cmd_prep16x9)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
