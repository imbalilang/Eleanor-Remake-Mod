#!/usr/bin/env python3
"""Compare CG exports with current events or diagnose against the archived v1 profile."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from PIL import Image, ImageFilter
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILE = ROOT / "docs" / "archive" / "art" / "PIXEL_STYLE_PROFILE_2026-11-20.json"
METRICS = ("hf_ratio", "flat_ratio", "palette_5bit", "edge_density", "smooth_fraction")

def measure(path: Path, *, runtime: bool = False) -> dict:
    with Image.open(path) as source:
        if runtime:
            if source.size != (960, 540) or source.format != "PNG":
                raise ValueError(f"Expected a 960x540 runtime PNG, got {path} {source.size} {source.format}")
            if "A" in source.getbands() or "transparency" in source.info:
                if source.convert("RGBA").getchannel("A").getextrema()[0] < 255:
                    raise ValueError(f"Expected an opaque CG: {path}")
        im = source.convert("RGB")
    w, h = im.size
    if w != 960:
        im = im.resize((960, round(h * 960 / w)), Image.Resampling.LANCZOS)
    a = np.asarray(im, dtype=np.int16)
    g = np.asarray(im.convert("L"), dtype=np.float32)
    eq = (a[:, 1:, :] == a[:, :-1, :]).all(axis=2)
    flat_ratio = float(eq.mean())
    blurred = np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32)
    hf = g - blurred
    hf_ratio = float(hf.var() / (g.var() + 1e-6))
    q = (a >> 3)
    palette_5bit = int(len(np.unique(q.reshape(-1, 3), axis=0)))
    gx = np.abs(np.diff(g, axis=1))[:-1, :]
    gy = np.abs(np.diff(g, axis=0))[:, :-1]
    mag = gx + gy
    edge_density = float((mag > 18).mean())
    smooth_fraction = float((mag <= 3).mean())
    return {
        "file": str(path),
        "original_size": [w, h],
        "hf_ratio": round(hf_ratio, 4),
        "flat_ratio": round(flat_ratio, 3),
        "palette_5bit": palette_5bit,
        "edge_density": round(edge_density, 4),
        "smooth_fraction": round(smooth_fraction, 3),
    }

def check(path: Path, profile_path: Path = DEFAULT_PROFILE) -> dict:
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    m = measure(path)
    rows = {}
    ok = True
    for name, spec in profile["metrics"].items():
        value = m[name]
        inside = spec["min"] <= value <= spec["max"]
        rows[name] = {"value": value, "min": spec["min"], "max": spec["max"], "pass": inside}
        ok = ok and inside
    return {
        "profile": profile["name"],
        "canonical_id": profile["canonical_id"],
        "metrics": rows,
        "verdict": "PASS_STYLE" if ok else "FAIL_STYLE",
        "measured": m,
        "manual_checks": ["no uniform checkerboard dithering", "no smooth anime rendering"],
    }

def current_events(root: Path) -> list[Path]:
    """Use placement in the active slate. A story event can have an er_ending_ file key."""
    plan = (root / "docs" / "CG_CURRENT_PLAN.md").read_text(encoding="utf-8-sig")
    paths = []
    for line in plan.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5 or not cells[0].isdigit() or "结局页" in cells[3]:
            continue
        match = re.fullmatch(r"`(er_\w+\.png)`", cells[4])
        if not match:
            raise ValueError(f"Unrecognized CG resource in the current slate: {line}")
        paths.append(root / "Textures" / "Items" / match[1])
    if not paths:
        raise ValueError("No event CGs found in docs/CG_CURRENT_PLAN.md")
    return list(dict.fromkeys(paths))


def compare_current(paths: list[Path], root: Path = ROOT) -> dict:
    """Describe the shipped distribution without scoring artistic quality."""
    references = current_events(root)
    rows = [measure(path, runtime=True) for path in paths]
    measures = [measure(p, runtime=True) for p in references]
    ranges = {}
    for key in METRICS:
        values = [m[key] for m in measures]
        ranges[key] = dict(min=min(values), median=round(float(np.median(values)), 5), max=max(values))
    candidates = []
    for row in rows:
        outside = [k for k, r in ranges.items() if not r["min"] <= row[k] <= r["max"]]
        candidates.append({"measured": row, "outside_observed_range": outside})
    return {"reference_count": len(references), "references": [p.name for p in references],
            "ranges": ranges, "candidates": candidates}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="+")
    profiles = ap.add_mutually_exclusive_group()
    profiles.add_argument("--profile", default=str(DEFAULT_PROFILE))
    profiles.add_argument("--compare-current", action="store_true",
                          help="Compare runtime PNGs to current non-ending events without a pass/fail score")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.compare_current:
        try:
            report = compare_current([Path(x) for x in args.images])
        except (ValueError, OSError) as exc:
            ap.error(str(exc))
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"Current event CGs: {report['reference_count']} (min / median / max, diagnostics only)")
            for key, stats in report["ranges"].items():
                print(f"  {key}: {stats['min']} / {stats['median']} / {stats['max']}")
            for result in report["candidates"]:
                row = result["measured"]
                print(row["file"])
                for key in METRICS:
                    note = " (outside observed range)" if key in result["outside_observed_range"] else ""
                    print(f"  {key}: {row[key]}{note}")
        return 0
    results = [check(Path(x), Path(args.profile)) for x in args.images]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"{r['measured']['file']}: {r['verdict']}")
            for k, v in r["metrics"].items():
                print(f"  {k}: {v['value']} (allowed {v['min']}..{v['max']}) {'PASS' if v['pass'] else 'FAIL'}")
    return 0 if all(r["verdict"] == "PASS_STYLE" for r in results) else 1

if __name__ == "__main__":
    raise SystemExit(main())
