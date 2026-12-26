#!/usr/bin/env python3
"""Fast deterministic background architectural perspective probe (v2.9, pure NumPy + PIL).

Measures dominant background horizontal architectural tilt (window sills, headboards,
shelves, table edges) and vertical architectural tilt (window mullions, wall seams,
cabinets, lamp stems) in ~0.08s with zero cv2 dependency.

Sign convention (both metrics share identical camera-roll sign):
  0.0 deg  = strictly level / upright
  +theta   = clockwise roll (horizontals slope down-right; verticals lean right at top)
  -theta   = counter-clockwise roll (horizontals slope up-right; verticals lean left at top)
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter


def _smooth_1d(arr: np.ndarray, sigma_bins: float = 2.0) -> np.ndarray:
    radius = max(1, int(round(sigma_bins * 3)))
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    k = np.exp(-0.5 * (x / sigma_bins) ** 2)
    k /= k.sum()
    return np.convolve(arr, k, mode="same")


def _sobel_xy(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    g = np.pad(gray, 1, mode="edge")
    gx = (
        -g[:-2, :-2] + g[:-2, 2:]
        - 2.0 * g[1:-1, :-2] + 2.0 * g[1:-1, 2:]
        - g[2:, :-2] + g[2:, 2:]
    )
    gy = (
        -g[:-2, :-2] - 2.0 * g[:-2, 1:-1] - g[:-2, 2:]
        + g[2:, :-2] + 2.0 * g[2:, 1:-1] + g[2:, 2:]
    )
    return gx, gy


def probe_perspective(im: Image.Image, exclude_box_norm: tuple[float, float, float, float] | None = None) -> dict:
    """Estimate dominant background horizon & vertical architectural roll angles."""
    # Gaussian pre-smoothing converts pixel-art staircase steps into continuous true line angles!
    work = im.convert("L").resize((640, 360), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=2.2))
    gray = np.asarray(work, dtype=np.float32)
    h, w = gray.shape

    gx, gy = _sobel_xy(gray)
    mag = np.hypot(gx, gy)

    # Focus on architectural regions: upper 60% OR outer 20% left/right strips,
    # excluding 8px border artifacts.
    mask = np.zeros((h, w), dtype=bool)
    mask[8:int(h * 0.62), 8:w - 8] = True
    mask[8:h - 8, 8:int(w * 0.22)] = True
    mask[8:h - 8, int(w * 0.78):w - 8] = True

    if exclude_box_norm is not None:
        l, t, r, b = exclude_box_norm
        mask[max(0, int(t * h)):min(h, int(b * h)), max(0, int(l * w)):min(w, int(r * w))] = False

    # Keep only strong structural edges (top 14% of gradients in region, floor >= 22 after blur)
    region_mags = mag[mask]
    thresh = max(22.0, float(np.percentile(region_mags, 86))) if region_mags.size else 22.0
    strong = mask & (mag >= thresh)

    if int(strong.sum()) < 150:
        return {
            "bg_horizon_deg": None,
            "horizon_conf": 0.0,
            "bg_vert_tilt_deg": None,
            "vert_conf": 0.0,
            "bg_roll_deg": None,
            "tilt_flag": "NO_ARCHITECTURAL_LINES",
        }

    # Edge tangent angle in (-90, +90]: 0 = horizontal, +10 = CW down-right, -10 = CCW up-right
    grad_deg = np.degrees(np.arctan2(gy[strong], gx[strong]))
    tang = (grad_deg - 90.0) % 180.0
    tang = np.where(tang > 90.0, tang - 180.0, tang)
    wts = mag[strong]

    # 1. Near-horizontal band [-30, +30] deg at 0.5 deg resolution
    h_sel = (tang >= -30.0) & (tang <= 30.0)
    h_deg, h_conf, h_snr = None, 0.0, 0.0
    if int(h_sel.sum()) >= 80:
        bins = np.linspace(-30.0, 30.0, 121)
        hist, _ = np.histogram(tang[h_sel], bins=bins, weights=wts[h_sel])
        sm = _smooth_1d(hist.astype(np.float32), sigma_bins=1.8)
        pk = int(np.argmax(sm))
        lo, hi = max(0, pk - 5), min(len(hist), pk + 6)
        h_conf = float(hist[lo:hi].sum() / (hist.sum() + 1e-6))
        h_snr = float(sm[pk] / (np.median(sm) + 1e-6))
        c_lo, c_hi = max(0, pk - 4), min(len(hist), pk + 5)
        centers = 0.5 * (bins[:-1] + bins[1:])
        seg_w = hist[c_lo:c_hi]
        h_deg = float(np.sum(centers[c_lo:c_hi] * seg_w) / (np.sum(seg_w) + 1e-6)) if seg_w.sum() > 0 else float(centers[pk])

    # 2. Near-vertical band (deviation from vertical in [-30, +30] deg; +theta = CW roll)
    v_dev = np.where(tang >= 0.0, tang - 90.0, tang + 90.0)
    v_sel = (v_dev >= -30.0) & (v_dev <= 30.0)
    v_deg, v_conf, v_snr = None, 0.0, 0.0
    if int(v_sel.sum()) >= 80:
        bins = np.linspace(-30.0, 30.0, 121)
        hist, _ = np.histogram(v_dev[v_sel], bins=bins, weights=wts[v_sel])
        sm = _smooth_1d(hist.astype(np.float32), sigma_bins=1.8)
        pk = int(np.argmax(sm))
        lo, hi = max(0, pk - 5), min(len(hist), pk + 6)
        v_conf = float(hist[lo:hi].sum() / (hist.sum() + 1e-6))
        v_snr = float(sm[pk] / (np.median(sm) + 1e-6))
        c_lo, c_hi = max(0, pk - 4), min(len(hist), pk + 5)
        centers = 0.5 * (bins[:-1] + bins[1:])
        seg_w = hist[c_lo:c_hi]
        v_deg = float(np.sum(centers[c_lo:c_hi] * seg_w) / (np.sum(seg_w) + 1e-6)) if seg_w.sum() > 0 else float(centers[pk])

    # Filter low-confidence organic curves using BOTH band share AND peak-to-median SNR
    valid_h = h_deg if (h_conf >= 0.16 and h_snr >= 2.2) else None
    valid_v = v_deg if (v_conf >= 0.16 and v_snr >= 2.2) else None

    roll = None
    if valid_h is not None and valid_v is not None:
        # Both agree -> confidence-weighted mean; if they disagree (e.g. diagonal floor vs vertical wall), report horizon
        if abs(valid_h - valid_v) <= 6.0:
            roll = (valid_h * h_conf + valid_v * v_conf) / (h_conf + v_conf)
        else:
            roll = valid_h if h_conf >= v_conf else valid_v
    elif valid_h is not None:
        roll = valid_h
    elif valid_v is not None:
        roll = valid_v

    if roll is None:
        flag = "ORGANIC_OR_NO_ARCH"
    elif abs(roll) <= 3.0:
        flag = "LEVEL_0DEG"
    elif abs(roll) <= 6.5:
        flag = "SLIGHT_TILT"
    else:
        flag = "STRONG_TILT_CHECK_GRAVITY_SYNC"

    return {
        "bg_horizon_deg": round(valid_h, 2) if valid_h is not None else None,
        "horizon_conf": round(h_conf, 3),
        "bg_vert_tilt_deg": round(valid_v, 2) if valid_v is not None else None,
        "vert_conf": round(v_conf, 3),
        "bg_roll_deg": round(roll, 2) if roll is not None else None,
        "tilt_flag": flag,
    }


def format_probe_badge(res: dict) -> str:
    h = f"{res['bg_horizon_deg']:+.1f}deg" if res.get("bg_horizon_deg") is not None else "N/A"
    v = f"{res['bg_vert_tilt_deg']:+.1f}deg" if res.get("bg_vert_tilt_deg") is not None else "N/A"
    return f"BG_HORIZON={h} | BG_VERT={v} [{res.get('tilt_flag', '?')}]"


def main() -> int:
    ap = argparse.ArgumentParser(description="Fast deterministic background architectural perspective probe")
    ap.add_argument("images", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    out = []
    for p in args.images:
        im = Image.open(p).convert("RGB")
        r = probe_perspective(im)
        r["file"] = p
        out.append(r)
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in out:
            print(f"{Path(r['file']).name:42s} -> {format_probe_badge(r)} (hc={r['horizon_conf']}, vc={r['vert_conf']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
