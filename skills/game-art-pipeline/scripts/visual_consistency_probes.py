#!/usr/bin/env python3
"""Offline visual consistency probes for game-art-pipeline (pure PIL + NumPy, $0).

Migrated calibrated probes from novel-illustration-pipeline (SIAS-1.4):
  1. FRAME_LETTERBOX_BARS: deterministic uniform near-black/near-white border bar check + content box.
  2. Warm-lamp-aware skin Lab check (STYLE_ORANGE_MUD): detects yellow-skin cast while avoiding warm-lamp false alarms.
  3. Multi-character facial homogenization check (ID_FACE_CROSS_BLEED): pure-NumPy upper-face HOG cosine + CIE Lab delta.

Designed as zero-cost diagnostic telemetry (never an auto-approval score replacing blind review).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Pure-NumPy sRGB [0..255] -> CIE Lab (D65)."""
    x = np.clip(rgb.astype(np.float32) / 255.0, 0.0, 1.0)
    lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    X = lin[..., 0] * 0.4124564 + lin[..., 1] * 0.3575761 + lin[..., 2] * 0.1804375
    Y = lin[..., 0] * 0.2126729 + lin[..., 1] * 0.7151522 + lin[..., 2] * 0.0721750
    Z = lin[..., 0] * 0.0193339 + lin[..., 1] * 0.1191920 + lin[..., 2] * 0.9503041
    X /= 0.95047
    Z /= 1.08883
    eps = 0.008856
    kappa = 903.3
    fx = np.where(X > eps, np.cbrt(X), (kappa * X + 16.0) / 116.0)
    fy = np.where(Y > eps, np.cbrt(Y), (kappa * Y + 16.0) / 116.0)
    fz = np.where(Z > eps, np.cbrt(Z), (kappa * Z + 16.0) / 116.0)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    return np.stack([L, a, b], axis=-1)


def detect_letterbox_bars(im: Image.Image) -> dict[str, Any]:
    """Detect uniform near-black or near-white cinema letterbox/pillarbox borders on all 4 edges."""
    arr = np.asarray(im.convert("RGB"), dtype=np.float32)
    h, w = arr.shape[:2]

    def _scan(axis: int, from_end: bool) -> int:
        n = h if axis == 0 else w
        limit = int(n * 0.20)
        cnt = 0
        for i in range(limit):
            idx = (n - 1 - i) if from_end else i
            sl = arr[idx, :, :] if axis == 0 else arr[:, idx, :]
            if float(sl.std()) < 6.0 and (float(sl.mean()) < 16.0 or float(sl.mean()) > 242.0):
                cnt += 1
            else:
                break
        return cnt

    top_px = _scan(0, False)
    bot_px = _scan(0, True)
    left_px = _scan(1, False)
    right_px = _scan(1, True)
    top_f, bot_f = top_px / max(1, h), bot_px / max(1, h)
    left_f, right_f = left_px / max(1, w), right_px / max(1, w)
    has_bars = (
        (top_f >= 0.015 and bot_f >= 0.015)
        or (left_f >= 0.015 and right_f >= 0.015)
        or max(top_f, bot_f, left_f, right_f) >= 0.025
    )
    x0 = left_px if left_f >= 0.01 else 0
    y0 = top_px if top_f >= 0.01 else 0
    x1 = w - (right_px if right_f >= 0.01 else 0)
    y1 = h - (bot_px if bot_f >= 0.01 else 0)
    if x1 - x0 < 64 or y1 - y0 < 64:
        x0, y0, x1, y1 = 0, 0, w, h
    return dict(
        top=round(top_f, 3),
        bottom=round(bot_f, 3),
        left=round(left_f, 3),
        right=round(right_f, 3),
        has_bars=bool(has_bars),
        content_box=[int(x0), int(y0), int(x1), int(y1)],
    )


def _hog_descriptor(gray_64: np.ndarray) -> np.ndarray:
    """Pure-NumPy 4x4 cell x 8-bin unsigned HOG descriptor on a 64x64 grayscale patch."""
    gx = np.zeros_like(gray_64, dtype=np.float32)
    gy = np.zeros_like(gray_64, dtype=np.float32)
    gx[:, 1:-1] = gray_64[:, 2:] - gray_64[:, :-2]
    gy[1:-1, :] = gray_64[2:, :] - gray_64[:-2, :]
    mag = np.hypot(gx, gy)
    ang = (np.degrees(np.arctan2(gy, gx)) % 180.0)
    bins = np.clip((ang / 22.5).astype(np.int32), 0, 7)
    feats = []
    cell = 16
    for r in range(0, 64, cell):
        for c in range(0, 64, cell):
            m_c = mag[r : r + cell, c : c + cell].ravel()
            b_c = bins[r : r + cell, c : c + cell].ravel()
            hist = np.bincount(b_c, weights=m_c, minlength=8).astype(np.float32)
            feats.append(hist)
    vec = np.concatenate(feats)
    norm = float(np.linalg.norm(vec))
    return vec / (norm + 1e-6)


def probe_skin_tone_lab(
    im: Image.Image,
    face_boxes_norm: list[list[float]],
    char_keys: list[str],
    content_box: list[int] | None = None,
) -> dict[str, Any]:
    """Warm-lamp-aware skin CIE Lab telemetry on each declared face box."""
    rgb_im = im.convert("RGB")
    w, h = rgb_im.size
    arr = np.asarray(rgb_im, dtype=np.float32)
    # Ambient frame background Lab (exclude top/bottom border if letterboxed)
    cx0, cy0, cx1, cy1 = content_box if content_box else [0, 0, w, h]
    bg_small = np.asarray(rgb_im.crop((cx0, cy0, cx1, cy1)).resize((96, 54), Image.Resampling.BILINEAR), dtype=np.float32)
    bg_lab = rgb_to_lab(bg_small)
    bg_b_med = float(np.median(bg_lab[..., 2]))

    per_char: dict[str, Any] = {}
    advisories: list[str] = []
    for ck, box in zip(char_keys, face_boxes_norm):
        l, t, r, b = box
        # Sample central-lower face patch (cheeks/jaw) where skin pixels dominate
        x0 = max(0, min(w - 4, round((l + (r - l) * 0.20) * w)))
        x1 = max(x0 + 4, min(w, round((r - (r - l) * 0.20) * w)))
        y0 = max(0, min(h - 4, round((t + (b - t) * 0.35) * h)))
        y1 = max(y0 + 4, min(h, round((b - (b - t) * 0.12) * h)))
        patch = arr[y0:y1, x0:x1, :]
        lab = rgb_to_lab(patch)
        L, a_ch, b_ch = lab[..., 0], lab[..., 1], lab[..., 2]
        # Skin filter: mid-high lightness, positive red/yellow tint, exclude outlines & stark white
        mask = (L >= 48.0) & (L <= 92.0) & (a_ch >= 2.0) & (a_ch <= 34.0) & (b_ch >= 2.0) & (b_ch <= 42.0)
        if int(mask.sum()) < 24:
            per_char[ck] = dict(samples=int(mask.sum()), status="INSUFFICIENT_SKIN")
            continue
        med_L = round(float(np.median(L[mask])), 1)
        med_a = round(float(np.median(a_ch[mask])), 1)
        med_b = round(float(np.median(b_ch[mask])), 1)
        # Flag yellow/orange mud only when yellow axis clearly dominates AND ambient lighting isn't heavily warm-amber
        yellow_cast = (med_b >= 28.0) and ((med_b - med_a) >= 16.0) and (bg_b_med < 22.0)
        per_char[ck] = dict(
            samples=int(mask.sum()),
            L=med_L,
            a=med_a,
            b=med_b,
            bg_b=round(bg_b_med, 1),
            orange_mud=bool(yellow_cast),
        )
        if yellow_cast:
            advisories.append(
                f"[{ck}] STYLE_ORANGE_MUD: skin Lab=({med_L},{med_a},{med_b}) under neutral bg_b={bg_b_med:.1f} (verify cool/warm skin cast vs master)"
            )
    return dict(bg_b_median=round(bg_b_med, 1), characters=per_char, advisories=advisories)


def probe_dual_face_cross_bleed(
    im: Image.Image,
    face_boxes_norm: list[list[float]],
    char_keys: list[str],
) -> dict[str, Any]:
    """Check multi-character pairs for duplicate-box overlap or facial shape homogenization (ID_FACE_CROSS_BLEED)."""
    if len(face_boxes_norm) < 2 or len(char_keys) < 2:
        return dict(applicable=False, pairs=[], advisories=[])
    rgb_im = im.convert("RGB")
    w, h = rgb_im.size
    hogs: list[np.ndarray] = []
    labs: list[np.ndarray] = []
    for box in face_boxes_norm:
        l, t, r, b = box
        x0, y0 = max(0, round(l * w)), max(0, round(t * h))
        x1, y1 = min(w, max(x0 + 8, round(r * w))), min(h, max(y0 + 8, round(b * h)))
        crop_rgb = rgb_im.crop((x0, y0, x1, y1)).resize((64, 64), Image.Resampling.BILINEAR)
        gray = np.asarray(crop_rgb.convert("L"), dtype=np.float32)
        hogs.append(_hog_descriptor(gray))
        lab = rgb_to_lab(np.asarray(crop_rgb, dtype=np.float32))
        labs.append(np.array([float(np.median(lab[..., i])) for i in range(3)], dtype=np.float32))

    pairs = []
    advisories = []
    for i in range(len(char_keys)):
        for j in range(i + 1, len(char_keys)):
            b1, b2 = face_boxes_norm[i], face_boxes_norm[j]
            ix0, iy0 = max(b1[0], b2[0]), max(b1[1], b2[1])
            ix1, iy1 = min(b1[2], b2[2]), min(b1[3], b2[3])
            inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
            a1 = max(1e-6, (b1[2] - b1[0]) * (b1[3] - b1[1]))
            a2 = max(1e-6, (b2[2] - b2[0]) * (b2[3] - b2[1]))
            iou = inter / max(1e-6, a1 + a2 - inter)
            hog_sim = float(np.dot(hogs[i], hogs[j]))
            lab_de = float(np.linalg.norm(labs[i] - labs[j]))
            cross_bleed = (iou > 0.35) or (hog_sim >= 0.88 and lab_de < 10.0)
            pair_info = dict(
                pair=[char_keys[i], char_keys[j]],
                box_iou=round(iou, 3),
                hog_sim=round(hog_sim, 3),
                lab_delta_e=round(lab_de, 1),
                cross_bleed=bool(cross_bleed),
            )
            pairs.append(pair_info)
            if cross_bleed:
                advisories.append(
                    f"[{char_keys[i]}/{char_keys[j]}] ID_FACE_CROSS_BLEED: hog_sim={hog_sim:.3f}, lab_dE={lab_de:.1f}, iou={iou:.2f} (verify distinct facial identity & hair/eye separation)"
                )
    return dict(applicable=True, pairs=pairs, advisories=advisories)


def _rgb_to_hsv_np(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x = np.clip(rgb.astype(np.float32) / 255.0, 0.0, 1.0)
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    d = mx - mn
    h = np.zeros_like(mx)
    nz = d > 1e-6
    m = nz & (mx == r)
    h[m] = (60.0 * ((g[m] - b[m]) / d[m])) % 360.0
    m = nz & (mx == g) & (~(mx == r))
    h[m] = (60.0 * ((b[m] - r[m]) / d[m]) + 120.0) % 360.0
    m = nz & (mx == b) & (~(mx == r)) & (~(mx == g))
    h[m] = (60.0 * ((r[m] - g[m]) / d[m]) + 240.0) % 360.0
    s = np.where(mx > 1e-6, d / (mx + 1e-6), 0.0)
    return h, s, mx


def extract_char_hair_skin_lab(
    im: Image.Image,
    face_box_norm: list[float],
    char_key: str,
) -> dict[str, Any]:
    """Extract lit-median hair Lab & unblushed skin Lab around a normalized face box."""
    rgb_im = im.convert("RGB")
    W, H = rgb_im.size
    arr = np.asarray(rgb_im, dtype=np.float32)
    l, t, r, b = face_box_norm
    fw = max(16.0, (r - l) * W)
    fh = max(16.0, (b - t) * H)
    cx = ((l + r) / 2.0) * W
    cy = ((t + b) / 2.0) * H

    # 1. Skin: lower face / jaw + upper neck/chest strip, filtered to lit fair-anime skin
    sx0 = max(0, int(round(cx - 0.35 * fw)))
    sx1 = min(W, int(round(cx + 0.35 * fw)))
    sy0 = max(0, int(round(cy - 0.05 * fh)))
    sy1 = min(H, int(round(cy + 0.95 * fh)))
    skin_patch = arr[sy0:sy1, sx0:sx1, :]
    slab = rgb_to_lab(skin_patch)
    sL, sa, sb = slab[..., 0], slab[..., 1], slab[..., 2]
    sC = np.hypot(sa, sb)
    sh, ss, _ = _rgb_to_hsv_np(skin_patch)
    skin_mask = (
        (sL >= 62.0)
        & (sL <= 91.0)
        & (sa >= 4.0)
        & (sa <= 28.0)
        & (sb >= 6.0)
        & (sb <= 36.0)
        & (sC >= 12.0)
        & (sC <= 45.0)
        & ((sh <= 42.0) | (sh >= 348.0))
        & (ss >= 0.08)
        & (ss <= 0.55)
    )
    skin_rgb = None
    skin_lab = None
    if int(skin_mask.sum()) >= 24:
        lo_L, hi_L = np.percentile(sL[skin_mask], [40, 92])
        lit_m = skin_mask & (sL >= lo_L) & (sL <= hi_L)
        use_m = lit_m if int(lit_m.sum()) >= 16 else skin_mask
        skin_rgb = np.median(skin_patch[use_m], axis=0)
        skin_lab = rgb_to_lab(skin_rgb)

    # 2. Hair: crown/temple halo around head, excluding inner face oval & skin pixels
    hx0 = max(0, int(round(cx - 0.95 * fw)))
    hx1 = min(W, int(round(cx + 0.95 * fw)))
    hy0 = max(0, int(round(cy - 0.85 * fh)))
    hy1 = min(H, int(round(cy + 0.95 * fh)))
    hair_patch = arr[hy0:hy1, hx0:hx1, :]
    yy, xx = np.mgrid[hy0:hy1, hx0:hx1]
    in_face = (((xx - cx) / max(8.0, 0.36 * fw)) ** 2 + ((yy - cy) / max(8.0, 0.40 * fh)) ** 2) < 1.0
    hlab = rgb_to_lab(hair_patch)
    hL, ha, hb = hlab[..., 0], hlab[..., 1], hlab[..., 2]
    hC = np.hypot(ha, hb)
    hh, hs, hv = _rgb_to_hsv_np(hair_patch)
    if skin_lab is not None:
        not_skin = np.linalg.norm(hlab - skin_lab[None, None, :], axis=-1) > 11.5
    else:
        not_skin = np.ones_like(hL, dtype=bool)

    if char_key == "eleanor":
        hair_mask = (
            (~in_face)
            & not_skin
            & (hh >= 4.0)
            & (hh <= 38.0)
            & (hs >= 0.34)
            & (hv >= 0.24)
            & (hL >= 26.0)
            & (hL <= 78.0)
            & (ha >= 14.0)
            & (hb >= 14.0)
        )
    else:
        hair_mask = (
            (~in_face)
            & not_skin
            & (hh >= 6.0)
            & (hh <= 46.0)
            & (hs >= 0.14)
            & (hs <= 0.65)
            & (hL >= 26.0)
            & (hL <= 79.0)
            & (hC >= 10.0)
            & (hC <= 46.0)
            & (hb >= 8.0)
            & ((ha - hb) <= 10.0)
        )

    hair_rgb = None
    hair_lab = None
    if int(hair_mask.sum()) >= 30:
        lo_h, hi_h = np.percentile(hL[hair_mask], [35, 85])
        mid_m = hair_mask & (hL >= lo_h) & (hL <= hi_h)
        use_hm = mid_m if int(mid_m.sum()) >= 20 else hair_mask
        hair_rgb = np.median(hair_patch[use_hm], axis=0)
        hair_lab = rgb_to_lab(hair_rgb)

    def _pack_color(rgb_v, lab_v):
        if rgb_v is None or lab_v is None:
            return None
        ri = [int(np.clip(round(float(v)), 0, 255)) for v in rgb_v]
        return dict(
            rgb=ri,
            hex="#%02X%02X%02X" % tuple(ri),
            lab=[round(float(v), 1) for v in lab_v],
            b_minus_a=round(float(lab_v[2] - lab_v[1]), 1),
        )

    return dict(
        hair=_pack_color(hair_rgb, hair_lab),
        skin=_pack_color(skin_rgb, skin_lab),
        hair_px=int(hair_mask.sum()),
        skin_px=int(skin_mask.sum()),
    )


def _auto_detect_face_boxes(im: Image.Image) -> list[list[float]]:
    """Best-effort DWPose face box localization for same-chapter peer CGs."""
    try:
        script_dir = str(Path(__file__).resolve().parent)
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        import pose_diff_audit as pda

        w, h = im.size
        res = pda.inspect_candidate_skeleton(im)
        people = res.get("cand_all_points") or []
        if not people and res.get("cand_points"):
            people = [res["cand_points"]]
        boxes = []
        for pts_raw in people:
            pts = {int(k): v for k, v in pts_raw.items()}
            # pose_diff_audit maps: 0:nose, 1:leye, 2:reye, 3:lear, 4:rear, 17:chin
            head_pts = [pts[k] for k in (0, 1, 2, 3, 4, 17) if k in pts]
            if len(head_pts) >= 2:
                xs = [float(p[0]) for p in head_pts]
                ys = [float(p[1]) for p in head_pts]
                span_x = max(xs) - min(xs)
                span_y = max(ys) - min(ys)
                # Compute robust face size from eye span & eye-to-chin when available
                eye_span = (
                    float(math.hypot(pts[2][0] - pts[1][0], pts[2][1] - pts[1][1]))
                    if (1 in pts and 2 in pts)
                    else 0.0
                )
                eye_mid = (
                    ((pts[1][0] + pts[2][0]) / 2.0, (pts[1][1] + pts[2][1]) / 2.0)
                    if (1 in pts and 2 in pts)
                    else (tuple(pts[0][:2]) if 0 in pts else ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0))
                )
                eye_to_chin = (
                    float(math.hypot(pts[17][0] - eye_mid[0], pts[17][1] - eye_mid[1]))
                    if 17 in pts
                    else 0.0
                )
                base_h = max(span_y * 1.45, eye_to_chin * 2.15, eye_span * 2.35, 64.0)
                base_w = max(span_x * 1.45, eye_span * 2.55, base_h * 0.92, 64.0)
                cx = float(pts[0][0]) if 0 in pts else float(eye_mid[0])
                # Shift box center slightly above nose/eye_mid to include forehead + bangs + crown!
                cy = float(eye_mid[1]) + (eye_to_chin * 0.12 if eye_to_chin > 8 else 0.0)
                boxes.append([
                    max(0.0, (cx - base_w * 0.52) / w),
                    max(0.0, (cy - base_h * 0.58) / h),
                    min(1.0, (cx + base_w * 0.52) / w),
                    min(1.0, (cy + base_h * 0.48) / h),
                ])
        boxes.sort(key=lambda bx: (bx[0] + bx[2]) / 2.0)
        return boxes
    except Exception:
        return []


def probe_peer_color_alignment(
    cand_im: Image.Image,
    face_boxes_norm: list[list[float]],
    char_keys: list[str],
    *,
    peer_ims: list[Image.Image] | None = None,
    pack: dict[str, Any] | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    """Compare each character's hair & skin Lab against same-chapter peers (or HD portrait fallback)."""
    per_char: dict[str, Any] = {}
    advisories: list[str] = []
    peer_ims = peer_ims or []
    peer_boxes_list = [_auto_detect_face_boxes(pim) for pim in peer_ims]

    for idx, (ck, fbox) in enumerate(zip(char_keys, face_boxes_norm)):
        cand_col = extract_char_hair_skin_lab(cand_im, fbox, ck)
        ref_hairs, ref_skins = [], []
        ref_source = "none"

        # Prefer same-chapter kept peers (identical room & lighting!)
        for pim, pboxes in zip(peer_ims, peer_boxes_list):
            if not pboxes:
                continue
            pbox = pboxes[min(idx, len(pboxes) - 1)]
            pcol = extract_char_hair_skin_lab(pim, pbox, ck)
            if pcol["hair"]:
                ref_hairs.append(pcol["hair"])
            if pcol["skin"]:
                ref_skins.append(pcol["skin"])
        if ref_hairs or ref_skins:
            ref_source = f"chapter_peers({len(peer_ims)})"
        elif pack and root:
            cinfo = (pack.get("characters") or {}).get(ck) or {}
            mp = cinfo.get("hd_face_master")
            if mp and (root / mp).is_file():
                mim = Image.open(root / mp).convert("RGB")
                mcrop = cinfo.get("master_face_crop_norm") or [0.24, 0.02, 0.72, 0.62]
                mcol = extract_char_hair_skin_lab(mim, mcrop, ck)
                if mcol["hair"]:
                    ref_hairs.append(mcol["hair"])
                if mcol["skin"]:
                    ref_skins.append(mcol["skin"])
                ref_source = "hd_face_master"

        def _avg_ref(items):
            if not items:
                return None
            rgb_m = np.mean([it["rgb"] for it in items], axis=0)
            lab_m = np.mean([it["lab"] for it in items], axis=0)
            ri = [int(np.clip(round(float(v)), 0, 255)) for v in rgb_m]
            return dict(
                rgb=ri,
                hex="#%02X%02X%02X" % tuple(ri),
                lab=[round(float(v), 1) for v in lab_m],
                b_minus_a=round(float(lab_m[2] - lab_m[1]), 1),
            )

        ref_h = _avg_ref(ref_hairs)
        ref_s = _avg_ref(ref_skins)
        entry: dict[str, Any] = dict(
            ref_source=ref_source,
            cand_hair=cand_col["hair"],
            ref_hair=ref_h,
            cand_skin=cand_col["skin"],
            ref_skin=ref_s,
        )
        if cand_col["hair"] and ref_h:
            ch = np.array(cand_col["hair"]["lab"], dtype=np.float32)
            rh = np.array(ref_h["lab"], dtype=np.float32)
            hdE = round(float(np.linalg.norm(ch - rh)), 1)
            hdL = round(float(ch[0] - rh[0]), 1)
            entry.update(hair_dE=hdE, hair_dL=hdL)
            if abs(hdL) >= 7.5 or hdE >= 10.0:
                advisories.append(
                    f"[{ck}] PEER_HAIR_DRIFT_WARN: cand={cand_col['hair']['hex']} vs ref={ref_h['hex']} (dL={hdL:+.1f}, dE={hdE:.1f}; verify against same-chapter peers & zero-seam swatch)"
                )
        if cand_col["skin"] and ref_s:
            cs = np.array(cand_col["skin"]["lab"], dtype=np.float32)
            rs = np.array(ref_s["lab"], dtype=np.float32)
            sdE = round(float(np.linalg.norm(cs - rs)), 1)
            sdL = round(float(cs[0] - rs[0]), 1)
            sdb = round(float(cs[2] - rs[2]), 1)
            sba = round(float(cand_col["skin"]["b_minus_a"] - ref_s["b_minus_a"]), 1)
            entry.update(skin_dE=sdE, skin_dL=sdL, skin_db=sdb, skin_b_minus_a_delta=sba)
            if (sba >= 3.8 and sdb >= 3.0) or abs(sdL) >= 8.5:
                advisories.append(
                    f"[{ck}] PEER_SKIN_TONE_WARN: cand={cand_col['skin']['hex']} vs ref={ref_s['hex']} (dL={sdL:+.1f}, db={sdb:+.1f}, d(b-a)={sba:+.1f}, dE={sdE:.1f}; check yellow/tan cast vs peers)"
                )
        per_char[ck] = entry
    return dict(characters=per_char, advisories=advisories)


def render_color_swatch_strip(color_alignment: dict[str, Any], target_w: int = 1520) -> Image.Image | None:
    """Render a zero-seam touching swatch banner comparing [REF | CAND] hair and skin side by side."""
    chars = (color_alignment or {}).get("characters") or {}
    rows = [
        (ck, info)
        for ck, info in chars.items()
        if (info.get("cand_hair") and info.get("ref_hair")) or (info.get("cand_skin") and info.get("ref_skin"))
    ]
    if not rows:
        return None
    row_h = 68
    canvas = Image.new("RGB", (target_w, 26 + row_h * len(rows)), (14, 16, 22))
    dr = ImageDraw.Draw(canvas)
    dr.text(
        (12, 6),
        "ZERO-SEAM PEER COLOR SWATCH CHECK (LEFT=REF/PEER, RIGHT=CANDIDATE — 0px SEAM REVEALS DRIFT IMMEDIATELY)",
        fill=(255, 228, 120),
    )
    for idx, (ck, info) in enumerate(rows):
        y0 = 26 + idx * row_h
        dr.rectangle([0, y0, target_w - 1, y0 + row_h - 1], fill=(20, 22, 28))
        dr.text((12, y0 + 8), f"{ck.upper()} ({info.get('ref_source', '')})", fill=(210, 235, 255))

        # Hair touching swatch (x=220..440)
        if info.get("ref_hair") and info.get("cand_hair"):
            rh_rgb = tuple(info["ref_hair"]["rgb"])
            ch_rgb = tuple(info["cand_hair"]["rgb"])
            dr.rectangle([220, y0 + 6, 330, y0 + 44], fill=rh_rgb)
            dr.rectangle([330, y0 + 6, 440, y0 + 44], fill=ch_rgb)
            dr.rectangle([220, y0 + 6, 440, y0 + 44], outline=(230, 230, 230), width=1)
            hdL = info.get("hair_dL", 0.0)
            hdE = info.get("hair_dE", 0.0)
            hcol = (255, 110, 110) if (abs(hdL) >= 7.5 or hdE >= 10.0) else (150, 240, 175)
            dr.text(
                (220, y0 + 48),
                f"HAIR REF {info['ref_hair']['hex']} | CAND {info['cand_hair']['hex']}  dL={hdL:+.1f} dE={hdE:.1f}",
                fill=hcol,
            )

        # Skin touching swatch (x=820..1040)
        if info.get("ref_skin") and info.get("cand_skin"):
            rs_rgb = tuple(info["ref_skin"]["rgb"])
            cs_rgb = tuple(info["cand_skin"]["rgb"])
            dr.rectangle([820, y0 + 6, 930, y0 + 44], fill=rs_rgb)
            dr.rectangle([930, y0 + 6, 1040, y0 + 44], fill=cs_rgb)
            dr.rectangle([820, y0 + 6, 1040, y0 + 44], outline=(230, 230, 230), width=1)
            sdL = info.get("skin_dL", 0.0)
            sdb = info.get("skin_db", 0.0)
            sba = info.get("skin_b_minus_a_delta", 0.0)
            sdE = info.get("skin_dE", 0.0)
            scol = (255, 110, 110) if ((sba >= 3.8 and sdb >= 3.0) or abs(sdL) >= 8.5) else (150, 240, 175)
            dr.text(
                (820, y0 + 48),
                f"SKIN REF {info['ref_skin']['hex']} | CAND {info['cand_skin']['hex']}  dL={sdL:+.1f} db={sdb:+.1f} d(b-a)={sba:+.1f} dE={sdE:.1f}",
                fill=scol,
            )
    return canvas


def run_visual_probes(
    im: Image.Image,
    face_boxes_norm: list[list[float]],
    char_keys: list[str],
    *,
    peer_ims: list[Image.Image] | None = None,
    pack: dict[str, Any] | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    """Run all lightweight offline visual consistency probes."""
    lb = detect_letterbox_bars(im)
    skin = probe_skin_tone_lab(im, face_boxes_norm, char_keys, content_box=lb["content_box"])
    bleed = probe_dual_face_cross_bleed(im, face_boxes_norm, char_keys)
    color_align = probe_peer_color_alignment(
        im, face_boxes_norm, char_keys, peer_ims=peer_ims, pack=pack, root=root
    )
    alerts = []
    if lb["has_bars"]:
        alerts.append(
            f"[frame] FRAME_LETTERBOX_BARS: top={lb['top']:.1%} bot={lb['bottom']:.1%} left={lb['left']:.1%} right={lb['right']:.1%}"
        )
    advisories = list(skin["advisories"]) + list(bleed["advisories"]) + list(color_align["advisories"])
    return dict(
        letterbox=lb,
        skin_lab=skin,
        cross_bleed=bleed,
        color_alignment=color_align,
        alerts=alerts,
        advisories=advisories,
    )


def format_visual_badge(res: dict[str, Any]) -> str:
    lb = res.get("letterbox") or {}
    parts = ["BARS=DETECTED" if lb.get("has_bars") else "BARS=CLEAN"]
    skin_chars = (res.get("skin_lab") or {}).get("characters") or {}
    for ck, info in skin_chars.items():
        if "b" in info:
            tag = "MUD?" if info.get("orange_mud") else "OK"
            parts.append(f"{ck}:Lab({info['L']:.0f},{info['a']:.0f},{info['b']:.0f})[{tag}]")
    bleed = res.get("cross_bleed") or {}
    if bleed.get("applicable") and bleed.get("pairs"):
        mx = max(bleed["pairs"], key=lambda p: p["hog_sim"])
        bt = "BLEED?" if mx["cross_bleed"] else "OK"
        parts.append(f"DUAL_HOG={mx['hog_sim']:.2f}[{bt}]")
    return " | ".join(parts)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        # Synthetic smoke test
        clean = Image.new("RGB", (640, 360), (90, 60, 80))
        r0 = run_visual_probes(clean, [[0.3, 0.1, 0.6, 0.45]], ["eleanor"])
        assert not r0["letterbox"]["has_bars"]
        bars = Image.new("RGB", (640, 360), (0, 0, 0))
        bars.paste(Image.new("RGB", (640, 300), (140, 100, 120)), (0, 30))
        r1 = run_visual_probes(bars, [[0.3, 0.2, 0.6, 0.55]], ["eleanor"])
        assert r1["letterbox"]["has_bars"] and r1["alerts"]
        print("OK visual_consistency_probes self-test passed.")
    else:
        im = Image.open(sys.argv[1]).convert("RGB")
        print(json.dumps(run_visual_probes(im, [[0.3, 0.1, 0.7, 0.5]], ["subject"]), ensure_ascii=False, indent=2))
