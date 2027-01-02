#!/usr/bin/env python3
"""v2.4 Dual-Image Same-Algorithm Anatomy & Structural Diff Probe.

Zero-hallucination mechanical track for game-art-pipeline:
1. Pure PIL+NumPy X-ray visualizers (no cv2/torch needed):
   - High-contrast B&W Sobel lineart (strips seductive hair/lighting gloss to expose broken neck/shoulder contours)
   - Red/Cyan Anaglyph Registration Diff (Fig 1 = Red, Candidate = Cyan; overlap = neutral gray, drift = loud red/cyan ghosting)
   - Pure-NumPy normalized cross-correlation edge-shift probe (fallback/complement to DWPose)
2. Offline DWPose (onnxruntime CPU, ~/.cache/cg_geometry/{yolox_l.onnx, dw-ll_ucoco_384.onnx}):
   - Runs identical 3-view consensus DWPose on BOTH Stage-0 Fig 1 and Candidate
   - Computes Domain-Gap-Cancelling relative deltas:
     * Neck clearance ratio (chin/nose-to-shoulder-midpoint normalized by shoulder width)
     * Head-to-shoulder-midpoint displacement & lateral shift
     * Shoulder tilt angle delta & shoulder-width ratio (catches dropped / vanished shoulders)
     * Arm segment angle drift (shoulder->elbow->wrist)
     * Hand chirality / thumb-pinky polarity flip (catches reversed hands on pillows/props)
"""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageOps

DWPOSE_CACHE = Path.home() / ".cache" / "cg_geometry"
YOLOX_NAME = "yolox_l.onnx"
DWPOSE_NAME = "dw-ll_ucoco_384.onnx"

# Body (0..16), Chin (31 in 133-pt WholeBody = face_68[8]), Left Hand (91..111), Right Hand (112..132)
KP_IDX = list(range(17)) + [31] + list(range(91, 133))
KP_SWAP = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 31] + list(range(112, 133)) + list(range(91, 112))
# Local indices after selecting KP_IDX:
# 0:nose, 1:leye, 2:reye, 3:lear, 4:rear, 5:lsh, 6:rsh, 7:lelb, 8:relb, 9:lwri, 10:rwri,
# 11:lhip, 12:rhip, 13:lknee, 14:rknee, 15:lank, 16:rank, 17:chin,
# 18..38: lhand (0=wrist, 4=thumb, 5=index_mcp, 17=pinky_mcp)
# 39..59: rhand (0=wrist, 4=thumb, 5=index_mcp, 17=pinky_mcp)

BODY_EDGES = [
    (0, 17), (1, 0), (2, 0), (1, 3), (2, 4),
    (5, 6), (5, 7), (7, 9), (6, 8), (8, 10),
    (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
]


def align_fig1_to_cand(fig1_im: Image.Image, cand_size: tuple[int, int]) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Align Fig 1 into Candidate's frame (centered pad if Fig 1 is narrower aspect, exact resize if matched).
    Returns (aligned_rgb_image, active_box_xyxy).
    """
    cw, ch = cand_size
    pa = fig1_im.width / max(1, fig1_im.height)
    ca = cw / max(1, ch)
    if abs(pa - ca) < 0.04:
        return fig1_im.resize((cw, ch), Image.Resampling.LANCZOS), (0, 0, cw, ch)
    elif ca > pa:
        nw = round(ch * pa)
        p_fit = fig1_im.resize((nw, ch), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (cw, ch), (20, 20, 24))
        x0 = (cw - nw) // 2
        canvas.paste(p_fit, (x0, 0))
        return canvas, (x0, 0, x0 + nw, ch)
    else:
        nh = round(cw / pa)
        p_fit = fig1_im.resize((cw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (cw, ch), (20, 20, 24))
        y0 = (ch - nh) // 2
        canvas.paste(p_fit, (0, y0))
        return canvas, (0, y0, cw, y0 + nh)


def sobel_magnitude(im: Image.Image) -> np.ndarray:
    """Fast pure-NumPy Sobel edge magnitude in [0, 255] float32."""
    gray = np.asarray(im.convert("L"), dtype=np.float32)
    # 3x3 Gaussian-like slight smoothing [1,2,1]/4 separable to suppress pixel dithering noise
    p = np.pad(gray, 1, mode="edge")
    sm = (
        p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:]
        + 2 * p[1:-1, :-2] + 4 * p[1:-1, 1:-1] + 2 * p[1:-1, 2:]
        + p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]
    ) / 16.0
    q = np.pad(sm, 1, mode="edge")
    gx = (q[:-2, 2:] + 2 * q[1:-1, 2:] + q[2:, 2:]) - (q[:-2, :-2] + 2 * q[1:-1, :-2] + q[2:, :-2])
    gy = (q[2:, :-2] + 2 * q[2:, 1:-1] + q[2:, 2:]) - (q[:-2, :-2] + 2 * q[:-2, 1:-1] + q[:-2, 2:])
    mag = np.hypot(gx, gy)
    return mag


def make_bw_lineart(im: Image.Image, gain: float = 2.4) -> Image.Image:
    """High-contrast B&W X-ray lineart (black ink on white paper) stripping color/glow/shading."""
    mag = sobel_magnitude(im)
    # Percentile-adaptive contrast so both crisp pixel art & soft anime produce clean ink lines
    p95 = max(25.0, float(np.percentile(mag, 95)))
    norm = np.clip((mag / p95) * gain * 255.0, 0, 255)
    # Suppress faint flat-plane shading noise below 14%
    norm = np.where(norm < 36.0, 0.0, norm)
    inv = (255.0 - norm).astype(np.uint8)
    return Image.fromarray(inv, mode="L").convert("RGB")


def make_anaglyph_diff(ref_im: Image.Image, cand_im: Image.Image) -> Image.Image:
    """Red/Cyan registration diff on aligned crops:
    - Fig 1 edges/luma -> Red channel
    - Candidate edges/luma -> Green+Blue (Cyan) channels
    - Exact overlap -> Neutral gray/white; Drift/shift -> Blazing Red vs Cyan ghosting!
    """
    if ref_im.size != cand_im.size:
        ref_im = ref_im.resize(cand_im.size, Image.Resampling.LANCZOS)
    g_ref = np.asarray(ref_im.convert("L"), dtype=np.float32)
    g_cand = np.asarray(cand_im.convert("L"), dtype=np.float32)
    # Boost edges into the luma signal so silhouette displacement pops sharply even across relighting
    e_ref = np.clip(sobel_magnitude(ref_im) * 1.4, 0, 255)
    e_cand = np.clip(sobel_magnitude(cand_im) * 1.4, 0, 255)
    # Dark canvas, bright lines + soft grayscale context
    r_ch = np.clip(g_ref * 0.42 + e_ref * 0.95, 0, 255).astype(np.uint8)
    gb_ch = np.clip(g_cand * 0.42 + e_cand * 0.95, 0, 255).astype(np.uint8)
    rgb = np.stack([r_ch, gb_ch, gb_ch], axis=-1)
    return Image.fromarray(rgb, mode="RGB")


def edge_patch_shift(ref_crop: Image.Image, cand_crop: Image.Image, grid_size: int = 160) -> dict:
    """Pure-NumPy FFT phase/edge cross-correlation measuring rigid translation (dx, dy) of cand relative to ref."""
    r_s = ref_crop.resize((grid_size, grid_size), Image.Resampling.LANCZOS)
    c_s = cand_crop.resize((grid_size, grid_size), Image.Resampling.LANCZOS)
    er = sobel_magnitude(r_s)
    ec = sobel_magnitude(c_s)
    er = er - er.mean()
    ec = ec - ec.mean()
    # FFT cross-correlation
    fr = np.fft.rfft2(er)
    fc = np.fft.rfft2(ec)
    cc = np.fft.irfft2(fc * np.conj(fr), s=(grid_size, grid_size))
    # Restrict search to +/- 30% of patch
    max_shift = int(grid_size * 0.30)
    cc_shift = np.fft.fftshift(cc)
    mid = grid_size // 2
    window = cc_shift[mid - max_shift:mid + max_shift + 1, mid - max_shift:mid + max_shift + 1]
    iy, ix = np.unravel_index(np.argmax(window), window.shape)
    dy = int(iy - max_shift)
    dx = int(ix - max_shift)
    denom = max(1e-6, float(np.linalg.norm(er) * np.linalg.norm(ec)))
    zero_corr = float(cc[0, 0] / denom)
    peak_corr = float(window[iy, ix] / denom)
    return {
        "dx_norm": round(dx / grid_size, 4),
        "dy_norm": round(dy / grid_size, 4),
        "shift_mag_norm": round(math.hypot(dx, dy) / grid_size, 4),
        "zero_shift_edge_corr": round(zero_corr, 4),
        "peak_edge_corr": round(peak_corr, 4),
    }


def _load_dwpose_sessions():
    yolox_p = DWPOSE_CACHE / YOLOX_NAME
    dw_p = DWPOSE_CACHE / DWPOSE_NAME
    if not (yolox_p.exists() and dw_p.exists()):
        return None, None
    try:
        import onnxruntime as ort
    except Exception:
        return None, None
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    det = ort.InferenceSession(str(yolox_p), opts, providers=["CPUExecutionProvider"])
    pose = ort.InferenceSession(str(dw_p), opts, providers=["CPUExecutionProvider"])
    return det, pose


def _detect_people(im: Image.Image, net) -> list[tuple[np.ndarray, np.ndarray]]:
    w, h = im.size
    k = 640.0 / max(w, h)
    batch = np.full((640, 640, 3), 114, dtype=np.float32)
    sample = np.asarray(im.resize((int(w * k), int(h * k)), Image.Resampling.BILINEAR))
    batch[:len(sample), :sample.shape[1]] = sample[:, :, ::-1]
    pred = net.run(None, {"images": batch.transpose(2, 0, 1)[None]})[0][0]
    grids, steps = [], []
    for step in (8, 16, 32):
        n = 640 // step
        grids.append(np.indices((n, n))[::-1].reshape(2, -1).T)
        steps.extend([step] * (n * n))
    scale = np.array(steps)[:, None] / k
    center = (pred[:, :2] + np.vstack(grids)) * scale
    radius = np.exp(pred[:, 2:4]) * scale / 2.0
    scores = pred[:, 4] * pred[:, 5]
    boxes = []
    for i in scores.argsort()[::-1]:
        if scores[i] < 0.25 or len(boxes) >= 4:
            break
        lo = np.maximum(center[i] - radius[i], 0)
        hi = np.minimum(center[i] + radius[i], [w, h])
        if min(hi - lo) < 70:
            continue
        for x, y in boxes:
            overlap = np.prod(np.maximum(np.minimum(hi, y) - np.maximum(lo, x), 0))
            if overlap / max(1e-6, (np.prod(hi - lo) + np.prod(y - x) - overlap)) > 0.45:
                break
        else:
            boxes.append((lo, hi))
    if boxes:
        return boxes
    # Fallback for pure-white-background anatomical mannequin lineart where YOLOX finds no textured photo person:
    # compute tight non-white foreground bounding box so DWPose crops accurately instead of using padded 16:9 frame!
    arr = np.asarray(im, dtype=np.uint8)
    fg = np.any(arr < 240, axis=2)
    if fg.any() and fg.mean() < 0.85:
        ys, xs = np.where(fg)
        lo = np.array([max(0.0, float(xs.min()) - 10), max(0.0, float(ys.min()) - 10)], dtype=float)
        hi = np.array([min(float(w), float(xs.max()) + 10), min(float(h), float(ys.max()) + 10)], dtype=float)
        if min(hi - lo) >= 70:
            return [(lo, hi)]
    return [(np.zeros(2), np.array([w, h], dtype=float))]


def _locate_person(im: Image.Image, net, box: tuple[np.ndarray, np.ndarray]) -> dict:
    lo, hi = box
    mid = (lo + hi) / 2.0
    unit = float(np.max((hi - lo) / np.array([288.0, 384.0])))
    batch, transforms = [], []
    for factor, flip in [(1.08, False), (1.25, False), (1.08, True)]:
        s = unit * factor
        origin = mid - s * np.array([144.0, 192.0])
        a = im.transform((288, 384), Image.Transform.AFFINE, (s, 0, origin[0], 0, s, origin[1]), Image.Resampling.BILINEAR)
        x = np.asarray(a, dtype=np.float32)
        batch.append(x[:, ::-1] if flip else x)
        transforms.append((s, origin))
    data = (np.stack(batch) - np.array([123.675, 116.28, 103.53], dtype=np.float32)) / np.array([58.395, 57.12, 57.375], dtype=np.float32)
    x_sim, y_sim = net.run(None, {"input": data.transpose(0, 3, 1, 2).astype(np.float32)})
    pts = np.stack([x_sim.argmax(2) / 2.0, y_sim.argmax(2) / 2.0], axis=-1)
    conf = np.minimum(x_sim.max(2), y_sim.max(2))
    pts[2, :, 0] = 287.0 - pts[2, :, 0]
    for i, (s, origin) in enumerate(transforms):
        pts[i] = pts[i] * s + origin

    sel_pts = np.stack([pts[0, KP_IDX], pts[1, KP_IDX], pts[2, KP_SWAP]])
    sel_conf = np.stack([conf[0, KP_IDX], conf[1, KP_IDX], conf[2, KP_SWAP]])

    span = float(max(hi - lo))
    w, h = im.size
    res = {}
    for k in range(sel_pts.shape[1]):
        p = sel_pts[:, k]
        c = sel_conf[:, k]
        tol = max(5.0, span * (0.045 if k < 18 else 0.024))
        good = (c >= 0.30) & (p[:, 0] > 1) & (p[:, 1] > 1) & (p[:, 0] < w - 1) & (p[:, 1] < h - 1)
        if good.sum() < 2:
            continue
        xy = np.median(p[good], axis=0)
        err = float(np.linalg.norm(p[good] - xy, axis=1).max())
        if err > tol:
            continue
        res[k] = [float(xy[0]), float(xy[1]), round(float(np.median(c[good])), 3), round(err, 1)]
    return res


def _extract_single_orientation(im: Image.Image, det, pose, target_center_px=None) -> dict:
    boxes = _detect_people(im, det)
    people = []
    for box in boxes:
        pts = _locate_person(im, pose, box)
        area = float(np.prod(box[1] - box[0]))
        cx, cy = (box[0] + box[1]) / 2.0
        hx, hy = (pts[0][0], pts[0][1]) if 0 in pts else (cx, cy)
        people.append({"box": [float(v) for v in np.concatenate(box)], "area": area, "head": [hx, hy], "points": pts})
    if not people:
        return {"available": True, "points": {}, "num_people": 0}
    if target_center_px is not None:
        tx, ty = target_center_px
        best = min(people, key=lambda d: math.hypot(d["head"][0] - tx, d["head"][1] - ty))
    else:
        best = max(people, key=lambda d: d["area"] * max(1, len(d["points"])))
    return {"available": True, "box": best["box"], "points": best["points"], "num_people": len(people), "all_points": [p["points"] for p in people]}


def _rotate_pts_back(pts: dict, rot_deg_cw: int, orig_w: int, orig_h: int) -> dict:
    """Map keypoints from CW-rotated image back to original image coordinates."""
    out = {}
    for k, v in pts.items():
        rx, ry = v[0], v[1]
        if rot_deg_cw == 90:
            # PIL rotate(-90, expand=True): new_w=orig_h, new_h=orig_w; (x', y') = (orig_h - 1 - y, x)
            ox, oy = ry, (orig_h - 1.0) - rx
        elif rot_deg_cw == 270:
            # PIL rotate(+90, expand=True): new_w=orig_h, new_h=orig_w; (x', y') = (y, orig_w - 1 - x)
            ox, oy = (orig_w - 1.0) - ry, rx
        else:
            ox, oy = rx, ry
        out[k] = [float(ox), float(oy), v[2], v[3]]
    return out


def _edge_portrait(im, pose, detection):
    """Recover a cropped head & shoulders before a lying-pose rotation splits the subject."""
    if detection.get("num_people") != 1:
        return None
    w,h = im.size
    l,t,r,b = detection["box"]
    if t > .07*h or b < .91*h or (l > .05*w and r < .95*w):
        return None
    choices = []
    # Include square and landscape boxes for shoulders beyond a tight face crop.
    # Uniform sweep independent of the other image. Keep all landmarks in original pixels.
    for percent in range(60, 121, 4):
        width = percent / 100
        # A portrait-width crop of the detected side, with the same original coordinates.
        left = max(0,w-h*width) if l+r > w else 0
        pts = _locate_person(im, pose, (np.array([left,0]), np.array([min(w,left+h*width),h])))
        keys = (0,1,2,5,6,17)
        if not all(k in pts for k in keys):
            continue
        mid = (np.array(pts[1][:2])+np.array(pts[2][:2]))/2
        if not (l <= mid[0] <= r and mid[1]<pts[0][1]<pts[17][1] and
                abs(pts[1][0]-pts[2][0]) > .10*h and
                pts[17][1]-mid[1] > .17*h and min(pts[k][1] for k in (5,6))>mid[1]):
            continue
        choices.append(pts)
    if not choices:
        return None
    # Use the most confident complete detection for the limbs. For a single
    # consistent face cluster, pool the six head/shoulder landmarks so that one
    # confident but unstable shoulder estimate cannot decide neck clearance.
    pts = max(choices, key=lambda p: sum(p[k][2] for k in keys)).copy()
    xy = np.array([[sample[k][:2] for k in keys] for sample in choices])
    center = np.median(xy, axis=0)
    consistent = np.max(np.linalg.norm(xy - center, axis=2), axis=1) <= .08*h
    if consistent.sum() >= 2 and consistent.mean() > .5:
        for j, k in enumerate(keys):
            samples = np.array([sample[k] for sample in choices])[consistent]
            coords = np.median(samples, axis=0)
            scatter = np.median(np.linalg.norm(samples[:, :2] - coords[:2], axis=1))
            coords[3] = max(coords[3], scatter)
            pts[k] = coords.tolist()
    return dict(detection,points=pts,all_points=[pts],rot_deg_cw=0,portrait_probe=True)


def extract_skeleton(im: Image.Image, det=None, pose=None, target_center_px=None) -> dict:
    """Run offline 3-view consensus DWPose; if lying-down pose misses shoulders/nose, auto-probe 90/270 deg rotations."""
    if det is None or pose is None:
        det, pose = _load_dwpose_sessions()
    if det is None or pose is None:
        return {"available": False, "points": {}}
    best = _extract_single_orientation(im, det, pose, target_center_px=target_center_px)
    body_hits = sum(1 for k in (0, 5, 6, 7, 8, 17) if k in best["points"])
    points = best["points"]
    # DWPose may assign both eyes to the same eye on a large, partly cropped head.
    incomplete = not all(k in points for k in (0,1,2,5,6,17))
    if incomplete or (points[17][1] - (points[1][1] + points[2][1])/2 > .17*im.height
                      and abs(points[1][0] - points[2][0]) < .10*im.height):
        portrait = _edge_portrait(im,pose,best)
        if portrait:
            return portrait
    if body_hits >= 4 and (5 in best["points"] and 6 in best["points"]):
        best["rot_deg_cw"] = 0
        return best

    # Fallback for sideways/lying-down CGs (e.g. bed poses where upright detector misses shoulders)
    w, h = im.size
    candidates = [(body_hits, 0, best)]
    for rot_cw in (90, 270):
        pil_ang = -90 if rot_cw == 90 else 90
        im_r = im.rotate(pil_ang, expand=True)
        t_rot = None
        if target_center_px is not None:
            tx, ty = target_center_px
            t_rot = ((h - 1.0) - ty, tx) if rot_cw == 90 else (ty, (w - 1.0) - tx)
        res_r = _extract_single_orientation(im_r, det, pose, target_center_px=t_rot)
        pts_back = _rotate_pts_back(res_r["points"], rot_cw, w, h)
        res_r["points"] = pts_back
        res_r["all_points"] = [_rotate_pts_back(p, rot_cw, w, h) for p in res_r.get("all_points", [])]
        res_r["rot_deg_cw"] = rot_cw
        hits = sum(1 for k in (0, 5, 6, 7, 8, 17) if k in pts_back)
        candidates.append((hits, rot_cw, res_r))

    candidates.sort(key=lambda t: (int(5 in t[2]["points"] and 6 in t[2]["points"]), t[0]), reverse=True)
    return candidates[0][2]


def _pt(pts: dict, k: int, min_score: float = 0.0):
    if k not in pts:
        return None
    v = pts[k]
    if min_score > 0.0 and len(v) >= 3 and float(v[2]) < min_score:
        return None
    return np.array(v[:2], dtype=float)


def _vec_angle_deg(a: np.ndarray, b: np.ndarray) -> float:
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def _angle_diff_deg(a1: float, a2: float) -> float:
    d = (a1 - a2 + 180.0) % 360.0 - 180.0
    return abs(d)


def _hand_chirality(pts: dict, base: int):
    """2D signed cross product (index_mcp - wrist) x (pinky_mcp - wrist) + thumb side."""
    w = _pt(pts, base + 0)
    th = _pt(pts, base + 4)
    idx = _pt(pts, base + 5)
    pky = _pt(pts, base + 17)
    if w is None or idx is None or pky is None:
        return None
    v1 = idx - w
    v2 = pky - w
    n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if min(n1, n2) < 8.0:
        return None
    cross = float((v1[0] * v2[1] - v1[1] * v2[0]) / (n1 * n2))
    out = {"palm_cross": round(cross, 3), "sign": 1 if cross >= 0 else -1}
    if th is not None:
        vt = th - w
        nt = np.linalg.norm(vt)
        if nt >= 8.0:
            tcross = float((vt[0] * v2[1] - vt[1] * v2[0]) / (nt * n2))
            out["thumb_pinky_cross"] = round(tcross, 3)
            out["thumb_sign"] = 1 if tcross >= 0 else -1
    return out


def compute_kinematic_metrics(pts: dict, img_w: int = 0, img_h: int = 0) -> dict:
    """Compute scale-invariant head-neck-shoulder-arm-leg & intimacy-scale metrics for one skeleton."""
    m = {}
    nose = _pt(pts, 0)
    chin = _pt(pts, 17)
    leye, reye = _pt(pts, 1), _pt(pts, 2)
    lsh, rsh = _pt(pts, 5), _pt(pts, 6)

    if leye is not None and reye is not None:
        m["eye_span"] = round(float(np.linalg.norm(reye - leye)), 2)
        eye_mid = (leye + reye) / 2.0
    else:
        eye_mid = nose

    if eye_mid is not None and chin is not None:
        m["face_h"] = round(float(np.linalg.norm(chin - eye_mid)), 2)
    elif m.get("eye_span", 0) > 8:
        m["face_h"] = round(float(m["eye_span"] * 1.35), 2)

    if img_h and img_h > 0 and m.get("face_h", 0) > 0:
        m["face_h_over_img_h"] = round(float(m["face_h"] / img_h), 4)
    if img_h and img_h > 0 and m.get("eye_span", 0) > 0:
        m["eye_span_over_img_h"] = round(float(m["eye_span"] / img_h), 4)

    if lsh is not None and rsh is not None:
        sh_mid = (lsh + rsh) / 2.0
        sh_vec = rsh - lsh
        sh_w = float(np.linalg.norm(sh_vec))
        m["shoulder_width"] = round(sh_w, 2)
        m["shoulder_mid"] = [round(float(sh_mid[0]), 1), round(float(sh_mid[1]), 1)]
        m["shoulder_angle_deg"] = round(_vec_angle_deg(lsh, rsh), 2)
        # Body-frame unit normal perpendicular to shoulder line, oriented toward head (rotation-invariant for lying poses!)
        if sh_w > 10:
            sh_hat = sh_vec / sh_w
            n_hat = np.array([-sh_hat[1], sh_hat[0]], dtype=float)
            ref_head = nose if nose is not None else chin
            if ref_head is not None and float(np.dot(ref_head - sh_mid, n_hat)) < 0:
                n_hat = -n_hat
            if nose is not None:
                m["nose_to_shmid_ratio"] = round(float(np.linalg.norm(nose - sh_mid) / sh_w), 4)
                m["nose_axial_neck_ratio"] = round(float(np.dot(nose - sh_mid, n_hat) / sh_w), 4)
                m["nose_lateral_offset_ratio"] = round(float(np.dot(nose - sh_mid, sh_hat) / sh_w), 4)
            if chin is not None:
                c_ax = float(np.dot(chin - sh_mid, n_hat))
                m["chin_to_shmid_ratio"] = round(float(np.linalg.norm(chin - sh_mid) / sh_w), 4)
                m["chin_axial_neck_ratio"] = round(float(c_ax / sh_w), 4)
                if m.get("face_h", 0) > 8:
                    # 100% scale- and rotation-invariant neck length relative to face height!
                    m["chin_to_shmid_over_faceh"] = round(float(np.linalg.norm(chin - sh_mid) / m["face_h"]), 4)
                    m["chin_axial_over_faceh"] = round(float(c_ax / m["face_h"]), 4)
    else:
        m["missing_shoulder"] = [s for s, k in [("L_shoulder", 5), ("R_shoulder", 6)] if k not in pts]

    # Arm angles & lengths (v2.9: gate behind >=0.55 confidence to suppress occluded-limb false alerts)
    for side, s_k, e_k, w_k in [("L", 5, 7, 9), ("R", 6, 8, 10)]:
        s, e, w = _pt(pts, s_k, 0.55), _pt(pts, e_k, 0.55), _pt(pts, w_k, 0.55)
        if s is not None and e is not None:
            m[f"{side}_upper_arm_deg"] = round(_vec_angle_deg(s, e), 1)
            m[f"{side}_upper_arm_len"] = round(float(np.linalg.norm(e - s)), 1)
        if e is not None and w is not None:
            m[f"{side}_forearm_deg"] = round(_vec_angle_deg(e, w), 1)
            m[f"{side}_forearm_len"] = round(float(np.linalg.norm(w - e)), 1)

    lh = _hand_chirality(pts, 18)
    rh = _hand_chirality(pts, 39)
    if lh:
        m["L_hand"] = lh
    if rh:
        m["R_hand"] = rh

    # v2.9 Auto visible hand bounding boxes (for mandatory 4x nearest-neighbor finger verification!)
    if img_w and img_h:
        hand_boxes = {}
        for side_lbl, base_k, wrist_k in [("L_HAND", 18, 9), ("R_HAND", 39, 10)]:
            hpts = []
            for hk in range(base_k, base_k + 21):
                p_h = _pt(pts, hk, 0.42)
                if p_h is not None:
                    hpts.append(p_h)
            if len(hpts) >= 5:
                arr_h = np.vstack(hpts)
                x0, y0 = float(arr_h[:, 0].min()), float(arr_h[:, 1].min())
                x1, y1 = float(arr_h[:, 0].max()), float(arr_h[:, 1].max())
                span = max(x1 - x0, y1 - y0, min(img_w, img_h) * 0.08)
                cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
                half = span * 0.85
                bx0 = max(0.0, (cx - half) / img_w)
                by0 = max(0.0, (cy - half) / img_h)
                bx1 = min(1.0, (cx + half) / img_w)
                by1 = min(1.0, (cy + half) / img_h)
                if (bx1 - bx0) >= 0.04 and (by1 - by0) >= 0.04:
                    hand_boxes[side_lbl] = [round(bx0, 4), round(by0, 4), round(bx1, 4), round(by1, 4)]
        if hand_boxes:
            m["hand_boxes_norm"] = hand_boxes

    # Hand span vs face/forearm ratio (catches small-face + oversized-hand proportion inflation)
    for side, wrist_k, base_k in [("L", 9, 18), ("R", 10, 39)]:
        wp = _pt(pts, wrist_k, 0.35)
        if wp is None:
            wp = _pt(pts, base_k, 0.35)
        if wp is not None:
            valid_dists = []
            for hk in range(base_k + 1, base_k + 21):
                p_h = _pt(pts, hk, 0.42)
                if p_h is not None:
                    valid_dists.append(float(np.linalg.norm(p_h - wp)))
            if len(valid_dists) >= 5:
                h_span = max(valid_dists)
                m[f"{side}_hand_span"] = round(h_span, 1)
                if m.get("face_h", 0) > 8:
                    m[f"{side}_hand_over_faceh"] = round(h_span / m["face_h"], 3)
                if m.get(f"{side}_forearm_len", 0) > 12:
                    m[f"{side}_hand_over_forearm"] = round(h_span / m[f"{side}_forearm_len"], 3)

    # v2.7 Pelvis / Hip midpoint & torso-to-face elongation ratio (v2.9: gate hips >=0.55 conf!)
    lhip, rhip = _pt(pts, 11, 0.55), _pt(pts, 12, 0.55)
    hip_pts = [p for p in (lhip, rhip) if p is not None]
    if hip_pts:
        h_mid = sum(hip_pts) / len(hip_pts)
        m["hip_mid"] = [round(float(h_mid[0]), 1), round(float(h_mid[1]), 1)]
        if lhip is not None and rhip is not None:
            m["hip_width"] = round(float(np.linalg.norm(rhip - lhip)), 2)
        if "shoulder_mid" in m:
            sh_mid_v = np.array(m["shoulder_mid"], dtype=float)
            t_len = float(np.linalg.norm(h_mid - sh_mid_v))
            m["torso_len"] = round(t_len, 2)
            if m.get("face_h", 0) > 8:
                m["torso_len_over_faceh"] = round(float(t_len / m["face_h"]), 4)

    # v2.6 Lower-body tracking (v2.9: gate knees/ankles >=0.55 conf so long dresses don't spam false alerts!)
    lower_pts = []
    lower_kpts_present = []
    for side, h_k, k_k, a_k in [("L", 11, 13, 15), ("R", 12, 14, 16)]:
        hp, kn, an = _pt(pts, h_k, 0.55), _pt(pts, k_k, 0.55), _pt(pts, a_k, 0.55)
        for idx_k, pt_v in [(h_k, hp), (k_k, kn), (a_k, an)]:
            if pt_v is not None:
                lower_pts.append(pt_v)
                lower_kpts_present.append(idx_k)
        if hp is not None and kn is not None:
            m[f"{side}_thigh_len"] = round(float(np.linalg.norm(kn - hp)), 1)
            m[f"{side}_thigh_deg"] = round(_vec_angle_deg(hp, kn), 1)
        if kn is not None and an is not None:
            m[f"{side}_calf_len"] = round(float(np.linalg.norm(an - kn)), 1)
            m[f"{side}_calf_deg"] = round(_vec_angle_deg(kn, an), 1)
            if hp is not None:
                v_th = hp - kn
                v_cf = an - kn
                nt, nc = np.linalg.norm(v_th), np.linalg.norm(v_cf)
                if nt > 8 and nc > 8:
                    cos_a = float(np.clip(np.dot(v_th, v_cf) / (nt * nc), -1.0, 1.0))
                    m[f"{side}_knee_inner_deg"] = round(math.degrees(math.acos(cos_a)), 1)
    if lower_kpts_present:
        m["lower_kpts_present"] = sorted(lower_kpts_present)
    if img_w and img_h and any(k in lower_kpts_present for k in (13, 14)) and len(lower_pts) >= 2:
        arr = np.vstack(lower_pts)
        pad_x = max(40.0, img_w * 0.12)
        pad_y = max(30.0, img_h * 0.12)
        lx0 = max(0.0, float(arr[:, 0].min()) - pad_x) / img_w
        ly0 = max(0.0, float(arr[:, 1].min()) - pad_y) / img_h
        lx1 = min(float(img_w), float(arr[:, 0].max()) + pad_x) / img_w
        ly1 = min(float(img_h), float(arr[:, 1].max()) + pad_y) / img_h
        m["lower_body_bbox_norm"] = [round(lx0, 3), round(ly0, 3), round(lx1, 3), round(ly1, 3)]
    return m


def inspect_candidate_skeleton(cand_im: Image.Image, cand_face_center_norm=None) -> dict:
    """Single-image candidate DWPose probe (intimacy scale + lower-body visibility when --fig1 is omitted)."""
    cw, ch = cand_im.size
    det, pose = _load_dwpose_sessions()
    if det is None or pose is None:
        return {"available": False, "cand_metrics": {}, "cand_points": {}}
    target_px = (cand_face_center_norm[0] * cw, cand_face_center_norm[1] * ch) if cand_face_center_norm else None
    s_cand = extract_skeleton(cand_im, det, pose, target_center_px=target_px)
    m_cand = compute_kinematic_metrics(s_cand["points"], img_w=cw, img_h=ch)
    return {
        "available": True,
        "people": s_cand.get("num_people", 0),
        "nose": list(map(float, s_cand["points"][0][:2])) if 0 in s_cand["points"] else None,
        "cand_rot_deg": s_cand.get("rot_deg_cw", 0),
        "cand_metrics": m_cand,
        "cand_points": {str(k): v for k, v in s_cand["points"].items()},
        "cand_all_points": [{str(k): v for k, v in p.items()} for p in s_cand.get("all_points", [])],
        "alerts": [],
        "uncertain": [],
        "advisories": [],
        "status": "SINGLE_ONLY",
    }


def diff_skeletons(fig1_im: Image.Image, cand_im: Image.Image, cand_face_center_norm=None) -> dict:
    """Dual-Image Same-Algorithm DWPose Differential: cancels anime domain gap by subtracting Fig 1 from Candidate."""
    # Measure like-for-like at the installed resolution when the reference is a
    # runtime frame. Upsampling that frame can move joints on an unchanged face.
    if fig1_im.size == (960,540) and cand_im.width > 960:
        result = diff_skeletons(fig1_im, cand_im.resize(fig1_im.size, Image.Resampling.LANCZOS),
                                cand_face_center_norm)
        for layer in ("fig1_points","cand_points"):
            for point in result.get(layer,{}).values():
                point[0] *= cand_im.width/960
                point[1] *= cand_im.height/540
        for pmap in result.get("cand_all_points", []):
            for point in pmap.values():
                point[0] *= cand_im.width/960
                point[1] *= cand_im.height/540
        result["pose_grid"] = [960,540]
        return result
    cw, ch = cand_im.size
    fig1_aligned, _ = align_fig1_to_cand(fig1_im, (cw, ch))
    det, pose = _load_dwpose_sessions()
    if det is None or pose is None:
        return {"available": False, "alerts": [], "reason": "DWPose ONNX weights or onnxruntime not available"}

    target_px = (cand_face_center_norm[0] * cw, cand_face_center_norm[1] * ch) if cand_face_center_norm else None
    s_ref = extract_skeleton(fig1_aligned, det, pose, target_center_px=target_px)
    s_cand = extract_skeleton(cand_im, det, pose, target_center_px=target_px)

    m_ref = compute_kinematic_metrics(s_ref["points"], img_w=cw, img_h=ch)
    m_cand = compute_kinematic_metrics(s_cand["points"], img_w=cw, img_h=ch)

    alerts = []
    deltas = {}

    # 1. Head absolute displacement relative to Fig 1 (normalized by image height!)
    n_ref, n_cand = _pt(s_ref["points"], 0), _pt(s_cand["points"], 0)
    if n_ref is not None and n_cand is not None:
        dx_h = float((n_cand[0] - n_ref[0]) / cw)
        dy_h = float((n_cand[1] - n_ref[1]) / ch)
        disp = math.hypot(dx_h, dy_h)
        deltas["head_shift_norm"] = {"dx": round(dx_h, 4), "dy": round(dy_h, 4), "mag": round(disp, 4)}
        if disp > 0.085:
            alerts.append(f"HEAD_DRIFT: head shifted ({dx_h:+.1%}, {dy_h:+.1%}) relative to Fig 1 (>8.5% frame)")

    # 2. Missing shoulder / unverified Fig 1 pose check (NEVER silently return CLEAN!)
    uncertain_reasons = []
    if m_ref.get("missing_shoulder"):
        uncertain_reasons.append(f"FIG1_POSE_UNVERIFIED: Fig 1 DWPose missed {m_ref['missing_shoulder']} (verify on X-ray/Anaglyph board!)")
    if m_cand.get("missing_shoulder"):
        alerts.append(f"MISSING_SHOULDER: Candidate DWPose could not verify {m_cand['missing_shoulder']}")

    # 3. Rotation- & scale-invariant neck clearance collapse (chin/nose to shoulder midpoint relative to Fig 1)
    if "chin_axial_neck_ratio" in m_ref and "chin_axial_neck_ratio" in m_cand:
        r_neck = m_ref["chin_axial_neck_ratio"]
        c_neck = m_cand["chin_axial_neck_ratio"]
        deltas["chin_axial_neck_ratio"] = {"fig1": r_neck, "cand": c_neck, "delta": round(c_neck - r_neck, 4)}
        if r_neck > 0.10 and c_neck < r_neck * 0.65:
            alerts.append(f"NECK_COLLAPSE: axial chin-to-shoulder ratio collapsed {r_neck:.2f} -> {c_neck:.2f} (>35% drop vs Fig 1)")
        elif c_neck < 0.06:
            alerts.append(f"NECK_ZERO: chin sits practically on top of shoulder line ({c_neck:.2f})")
    elif "nose_axial_neck_ratio" in m_ref and "nose_axial_neck_ratio" in m_cand:
        r_n = m_ref["nose_axial_neck_ratio"]
        c_n = m_cand["nose_axial_neck_ratio"]
        deltas["nose_axial_neck_ratio"] = {"fig1": r_n, "cand": c_n, "delta": round(c_n - r_n, 4)}
        if r_n > 0.25 and c_n < r_n * 0.72:
            alerts.append(f"NECK_COLLAPSE: axial nose-to-shoulder ratio collapsed {r_n:.2f} -> {c_n:.2f} vs Fig 1")

    if "chin_axial_over_faceh" in m_ref and "chin_axial_over_faceh" in m_cand:
        rf = m_ref["chin_axial_over_faceh"]
        cf = m_cand["chin_axial_over_faceh"]
        deltas["chin_axial_over_faceh"] = {"fig1": rf, "cand": cf, "delta": round(cf - rf, 4)}
        if rf > 0.22 and cf < rf * 0.60:
            alerts.append(f"NECK_TO_FACE_COLLAPSE: neck/face ratio dropped {rf:.2f} -> {cf:.2f} (>40% drop vs Fig 1)")

    # 3b. Lateral head offset relative to shoulder center (catches head shoved crookedly to left/right of sternum!)
    if "nose_lateral_offset_ratio" in m_ref and "nose_lateral_offset_ratio" in m_cand:
        lat_d = abs(m_cand["nose_lateral_offset_ratio"] - m_ref["nose_lateral_offset_ratio"])
        deltas["head_lateral_offset_delta"] = round(lat_d, 4)
        if lat_d > 0.18:
            alerts.append(f"HEAD_OFF_CENTER: head shifted laterally by {lat_d:.2f}x shoulder width vs Fig 1")

    # 4. Shoulder slope & width ratio drift
    if "shoulder_angle_deg" in m_ref and "shoulder_angle_deg" in m_cand:
        ang_d = _angle_diff_deg(m_cand["shoulder_angle_deg"], m_ref["shoulder_angle_deg"])
        deltas["shoulder_angle_delta_deg"] = round(ang_d, 1)
        if ang_d > 14.0:
            alerts.append(f"SHOULDER_TILT_DRIFT: shoulder line tilted by {ang_d:.1f} deg vs Fig 1 (>14 deg)")
    if "shoulder_width" in m_ref and "shoulder_width" in m_cand and m_ref["shoulder_width"] > 20:
        sw_ratio = m_cand["shoulder_width"] / m_ref["shoulder_width"]
        deltas["shoulder_width_ratio"] = round(sw_ratio, 3)
        if sw_ratio < 0.75 or sw_ratio > 1.30:
            alerts.append(f"SHOULDER_WIDTH_DRIFT: shoulder span ratio = {sw_ratio:.2f}x Fig 1")

    # 5. Arm joint angle drift
    for k in ("L_upper_arm_deg", "R_upper_arm_deg", "L_forearm_deg", "R_forearm_deg"):
        if k in m_ref and k in m_cand:
            d = _angle_diff_deg(m_cand[k], m_ref[k])
            deltas[f"{k}_delta"] = round(d, 1)
            if d > 22.0:
                alerts.append(f"ARM_ANGLE_DRIFT ({k}): drifted {d:.1f} deg vs Fig 1 (>22 deg)")

    # 6. Hand thumb/palm polarity flip
    for side in ("L_hand", "R_hand"):
        if side in m_ref and side in m_cand:
            r_h, c_h = m_ref[side], m_cand[side]
            if abs(r_h.get("palm_cross", 0)) > 0.25 and abs(c_h.get("palm_cross", 0)) > 0.25:
                if r_h["sign"] != c_h["sign"]:
                    alerts.append(f"HAND_POLARITY_FLIP ({side}): index-pinky palm cross flipped sign vs Fig 1 ({r_h['palm_cross']} -> {c_h['palm_cross']})")
            if "thumb_sign" in r_h and "thumb_sign" in c_h:
                if abs(r_h.get("thumb_pinky_cross", 0)) > 0.25 and abs(c_h.get("thumb_pinky_cross", 0)) > 0.25:
                    if r_h["thumb_sign"] != c_h["thumb_sign"]:
                        alerts.append(f"THUMB_SIDE_FLIP ({side}): thumb-pinky chirality flipped vs Fig 1")

    # 7. v2.7 Lower-body / Pelvis / Hip / Thigh / Knee differential (catches centaur stretch & displaced thighs!)
    if "hip_mid" in m_ref and "hip_mid" in m_cand:
        dx_hip = (m_cand["hip_mid"][0] - m_ref["hip_mid"][0]) / max(1, cw)
        dy_hip = (m_cand["hip_mid"][1] - m_ref["hip_mid"][1]) / max(1, ch)
        h_disp = math.hypot(dx_hip, dy_hip)
        deltas["hip_shift_norm"] = {"dx": round(dx_hip, 4), "dy": round(dy_hip, 4), "mag": round(h_disp, 4)}
        if h_disp > 0.11:
            alerts.append(f"HIP_DRIFT: hip midpoint shifted ({dx_hip:+.1%}, {dy_hip:+.1%}) vs Pose-Truth (>11% frame)")

    if "torso_len_over_faceh" in m_ref and "torso_len_over_faceh" in m_cand and m_ref["torso_len_over_faceh"] > 0.3:
        t_ratio = m_cand["torso_len_over_faceh"] / m_ref["torso_len_over_faceh"]
        deltas["torso_elongation_ratio"] = round(t_ratio, 3)
        if t_ratio < 0.72 or t_ratio > 1.28:
            alerts.append(f"TORSO_PELVIS_STRETCH: torso/face ratio = {t_ratio:.2f}x Pose-Truth (centaur elongation or waist collapse!)")

    for k in ("L_thigh_deg", "R_thigh_deg"):
        if k in m_ref and k in m_cand:
            d = _angle_diff_deg(m_cand[k], m_ref[k])
            deltas[f"{k}_delta"] = round(d, 1)
            if d > 20.0:
                alerts.append(f"THIGH_ANGLE_DRIFT ({k}): drifted {d:.1f} deg vs Pose-Truth (>20 deg)")

    for k in ("L_knee_inner_deg", "R_knee_inner_deg"):
        if k in m_ref and k in m_cand:
            d = abs(m_cand[k] - m_ref[k])
            deltas[f"{k}_delta"] = round(d, 1)
            if d > 25.0:
                alerts.append(f"KNEE_ANGLE_DRIFT ({k}): changed {d:.1f} deg vs Pose-Truth (>25 deg)")

    ref_low = set(m_ref.get("lower_kpts_present", [])) & {11, 12, 13, 14}
    cand_low = set(m_cand.get("lower_kpts_present", [])) & {11, 12, 13, 14}
    lost_low = sorted(ref_low - cand_low)
    if len(lost_low) >= 2:
        uncertain_reasons.append(f"LOWER_LIMB_LOST: Candidate lost {len(lost_low)} Pose-Truth hip/knee joints {lost_low} (verify on 1H Grid & Red Overlay!)")

    advisories = []
    # 6b. Hand span vs face proportion advisory (calibrated non-blocking telemetry until holdout-locked)
    for side in ("L", "R"):
        c_hf = m_cand.get(f"{side}_hand_over_faceh")
        r_hf = m_ref.get(f"{side}_hand_over_faceh")
        if c_hf is not None:
            deltas[f"{side}_hand_over_faceh"] = {"fig1": r_hf, "cand": c_hf}
            infl = (c_hf / r_hf) if (r_hf and r_hf > 0.2) else 1.0
            c_hfa = m_cand.get(f"{side}_hand_over_forearm")
            fa_txt = f", hand/forearm={c_hfa:.2f}x" if c_hfa is not None else ""
            ref_txt = f" (ref={r_hf:.2f}x, +{infl - 1.0:.0%})" if r_hf is not None else ""
            if (c_hf > 1.60 and infl > 1.12) or (r_hf is not None and infl > 1.25 and c_hf > 1.35):
                advisories.append(
                    f"HAND_OVERSIZED_VS_FACE ({side}_hand): hand/face={c_hf:.2f}x{ref_txt}{fa_txt} — verify hand scale vs face"
                )
            elif c_hf > 1.50 and infl > 1.10:
                advisories.append(
                    f"HAND_LARGE_CHECK ({side}_hand): hand/face={c_hf:.2f}x{ref_txt}{fa_txt} — verify foreshortening vs oversized hand"
                )

    if alerts:
        status = "ALERT"
    elif uncertain_reasons:
        status = "UNCERTAIN"
    else:
        status = "CLEAN"

    return {
        "available": True,
        "fig1_rot_deg": s_ref.get("rot_deg_cw", 0),
        "people": s_cand.get("num_people", 0),
        "nose": list(map(float, s_cand["points"][0][:2])) if 0 in s_cand["points"] else None,
        "cand_rot_deg": s_cand.get("rot_deg_cw", 0),
        "fig1_metrics": m_ref,
        "cand_metrics": m_cand,
        "deltas": deltas,
        "alerts": alerts,
        "uncertain": uncertain_reasons,
        "advisories": advisories,
        "status": status,
        "fig1_points": {str(k): v for k, v in s_ref["points"].items()},
        "cand_points": {str(k): v for k, v in s_cand["points"].items()},
        "cand_all_points": [{str(k): v for k, v in p.items()} for p in s_cand.get("all_points", [])],
    }


def draw_skeleton_overlay(base_im: Image.Image, crop_box_px: tuple[int, int, int, int],
                          fig1_pts: dict, cand_pts: dict, scale_x: float = 1.0, scale_y: float = 1.0) -> Image.Image:
    """Draw Fig 1 skeleton (Red) vs Candidate skeleton (Cyan) onto a cropped tile."""
    out = base_im.copy()
    draw = ImageDraw.Draw(out)
    x0, y0, _, _ = crop_box_px

    def _draw_one(pts_map, color, r=4):
        pts = {int(k): v for k, v in pts_map.items()}
        for a, b in BODY_EDGES:
            if a in pts and b in pts:
                pa = ((pts[a][0] - x0) * scale_x, (pts[a][1] - y0) * scale_y)
                pb = ((pts[b][0] - x0) * scale_x, (pts[b][1] - y0) * scale_y)
                draw.line([pa, pb], fill=color, width=2)
        # Draw neck bridge explicitly: chin (17) -> shoulder_mid(5,6)
        if 5 in pts and 6 in pts:
            smx = ((pts[5][0] + pts[6][0]) / 2.0 - x0) * scale_x
            smy = ((pts[5][1] + pts[6][1]) / 2.0 - y0) * scale_y
            draw.ellipse([smx - r, smy - r, smx + r, smy + r], fill=color)
            if 17 in pts:
                cx = (pts[17][0] - x0) * scale_x
                cy = (pts[17][1] - y0) * scale_y
                draw.line([(cx, cy), (smx, smy)], fill=(255, 235, 70) if color == (0, 240, 255) else (255, 120, 80), width=3)
        for k, v in pts.items():
            if k < 18:
                px = (v[0] - x0) * scale_x
                py = (v[1] - y0) * scale_y
                draw.ellipse([px - r, py - r, px + r, py + r], fill=color)

    if fig1_pts:
        _draw_one(fig1_pts, (255, 75, 75), r=4)
    if cand_pts:
        _draw_one(cand_pts, (0, 240, 255), r=4)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fig1", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--face-center", default="", help="Optional normalized x,y face center e.g. 0.42,0.20")
    p.add_argument("--json-out", default="")
    args = p.parse_args()

    f_im = Image.open(args.fig1).convert("RGB")
    c_im = Image.open(args.candidate).convert("RGB")
    fc = tuple(float(v) for v in args.face_center.split(",")) if args.face_center else None
    res = diff_skeletons(f_im, c_im, cand_face_center_norm=fc)
    # Remove raw points from stdout summary for readability
    brief = {k: v for k, v in res.items() if k not in ("fig1_points", "cand_points")}
    print(json.dumps(brief, ensure_ascii=False, indent=2))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
