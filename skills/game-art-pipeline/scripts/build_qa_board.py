#!/usr/bin/env python3
"""Post-call Red-Team QA Board generator (v2.5).

Fast tiered outputs:
- --triage mode (~1.5s): runs ONLY mechanical DWPose dual-image diff + FFT edge-shift + metrics.json (zero heavy board rendering during Step-1 dual-draft selection).
- Full / --final mode: outputs 2 consolidated Mega-Audit Sheets (so Main Agent & single-pass Blind Critic only need 2 read_file calls instead of 9!) plus individual raw artifacts:
  1. <tag>_audit_A.png : Hero 960 + Chapter Sequence Compare + Full-Body Outfit Compare + Pure 4-Way Face Board (checks H0 Aesthetic Appeal, H1, H2, H3, H4, H5 in ONE glance)
  2. <tag>_audit_B.png : 4-Panel X-Ray Anatomy Board [Color+Dual DWPose | B&W Sobel Lineart | Red/Cyan Anaglyph | Mirror Flip] + 2x Hands/Limbs/Pixel Details (checks Q1-Q4, H6b, H7 in ONE glance)
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pose_diff_audit import (
    BODY_EDGES,
    align_fig1_to_cand,
    diff_skeletons,
    edge_patch_shift,
    inspect_candidate_skeleton,
    make_anaglyph_diff,
    make_bw_lineart,
)
from perspective_probe import probe_perspective, format_probe_badge
from visual_consistency_probes import run_visual_probes, format_visual_badge, render_color_swatch_strip


def resolve_path(root: Path, rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (root / p)


def crop_norm(im: Image.Image, box_norm, size, nearest=False) -> Image.Image:
    l, t, r, b = box_norm
    w, h = im.size
    box = (max(0, round(l * w)), max(0, round(t * h)), min(w, round(r * w)), min(h, round(b * h)))
    c = im.crop(box)
    return fit_contain(c, *size, nearest=nearest)


def fit_contain_with_geom(im: Image.Image, target_w: int, target_h: int, bg=(20, 20, 24), nearest=False):
    scale = min(target_w / max(1, im.width), target_h / max(1, im.height))
    nw, nh = max(1, round(im.width * scale)), max(1, round(im.height * scale))
    resized = im.resize((nw, nh), Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (target_w, target_h), bg)
    ox, oy = (target_w - nw) // 2, (target_h - nh) // 2
    canvas.paste(resized, (ox, oy))
    return canvas, scale, ox, oy


def fit_contain(im: Image.Image, target_w: int, target_h: int, bg=(20, 20, 24), nearest=False) -> Image.Image:
    canvas, _, _, _ = fit_contain_with_geom(im, target_w, target_h, bg=bg, nearest=nearest)
    return canvas


def parse_boxes(spec: str):
    out = []
    if not spec:
        return out
    for part in spec.split(";"):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            label, coords = part.split(":", 1)
        else:
            label, coords = f"ROI{len(out)+1}", part
        vals = [float(x.strip()) for x in coords.split(",")]
        if len(vals) != 4:
            raise ValueError(f"Expected 4 normalized coords in '{part}'")
        out.append((label.strip(), vals))
    return out


def make_overlay(ref_im: Image.Image, cand_im: Image.Image, out_path: Path):
    p_aligned, _ = align_fig1_to_cand(ref_im, cand_im.size)
    Image.blend(p_aligned, cand_im, 0.5).save(out_path, quality=90)
    return out_path


def draw_dual_skeleton_on_tile(tile: Image.Image, crop_px: tuple[int, int, int, int],
                               scale: float, ox: int, oy: int,
                               fig1_pts: dict, cand_pts: dict) -> Image.Image:
    """Draw Fig 1 skeleton (Red) and Candidate skeleton (Cyan + Yellow neck bridge) inside a fit_contain tile."""
    out = tile.copy()
    draw = ImageDraw.Draw(out)
    cx0, cy0, _, _ = crop_px
    tw, th = out.size

    def _map(pt):
        return ((pt[0] - cx0) * scale + ox, (pt[1] - cy0) * scale + oy)

    def _in_tile(p):
        return -12 <= p[0] <= tw + 12 and -12 <= p[1] <= th + 12

    def _draw_one(pts_map, line_col, neck_col, r=4):
        pts = {int(k): v for k, v in pts_map.items()}
        for a, b in BODY_EDGES:
            if a in pts and b in pts:
                pa, pb = _map(pts[a]), _map(pts[b])
                if _in_tile(pa) or _in_tile(pb):
                    draw.line([pa, pb], fill=line_col, width=2)
        if 5 in pts and 6 in pts:
            sm = ((pts[5][0] + pts[6][0]) / 2.0, (pts[5][1] + pts[6][1]) / 2.0)
            psm = _map(sm)
            draw.ellipse([psm[0] - r, psm[1] - r, psm[0] + r, psm[1] + r], fill=neck_col)
            if 17 in pts:
                pch = _map(pts[17])
                draw.line([pch, psm], fill=neck_col, width=3)
        for k, v in pts.items():
            if k < 18:
                p = _map(v)
                if _in_tile(p):
                    draw.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=line_col)

    if fig1_pts:
        _draw_one(fig1_pts, (255, 70, 70), (255, 145, 70), r=3)
    if cand_pts:
        _draw_one(cand_pts, (0, 240, 255), (255, 235, 65), r=4)
    return out


def draw_1h_grid(im: Image.Image, head_px: float) -> Image.Image:
    """Overlay a calibrated 1-Head-Width (1H) measuring grid on a B&W contour image."""
    out = im.convert("RGB").copy()
    w, h = out.size
    step = max(24, int(round(head_px)))
    d = ImageDraw.Draw(out)
    col_line = (35, 130, 235)
    f_sz = max(14, int(round(w / 52.0)))
    try:
        font = ImageFont.load_default(size=f_sz)
    except TypeError:
        font = ImageFont.load_default()
    lw = max(1, int(round(w / 750.0)))
    for i, x in enumerate(range(0, w, step)):
        d.line([(x, 0), (x, h)], fill=col_line, width=lw)
        if i > 0:
            lbl = f"{i}H"
            d.rectangle([x + 2, 2, x + 2 + f_sz * 2, 4 + f_sz], fill=(255, 255, 255))
            d.text((x + 4, 2), lbl, fill=(10, 75, 195), font=font)
    for j, y in enumerate(range(0, h, step)):
        d.line([(0, y), (w, y)], fill=col_line, width=lw)
        if j > 0:
            lbl = f"{j}H"
            d.rectangle([2, y + 2, 4 + f_sz * 2, y + 4 + f_sz], fill=(255, 255, 255))
            d.text((4, y + 2), lbl, fill=(10, 75, 195), font=font)
    return out


def make_red_pose_overlay(cand_im: Image.Image, pose_im: Image.Image) -> Image.Image:
    """Paint Stage-0 pose-truth edges in blazing red directly over desaturated candidate."""
    p_al, _ = align_fig1_to_cand(pose_im.convert("RGB"), cand_im.size)
    p_gray = np.array(p_al.convert("L"), dtype=np.float32)
    gx = np.abs(p_gray[:, 2:] - p_gray[:, :-2])[1:-1, :]
    gy = np.abs(p_gray[2:, :] - p_gray[:-2, :])[:, 1:-1]
    mag = np.pad(np.sqrt(gx * gx + gy * gy), ((1, 1), (1, 1)))
    line_alpha = np.clip((mag - 16.0) / 42.0, 0.0, 1.0)
    c_arr = np.array(cand_im.convert("RGB"), dtype=np.float32)
    c_lum = c_arr.mean(axis=2, keepdims=True)
    c_dim = (c_arr * 0.45 + c_lum * 0.40) * 0.92
    red = np.zeros_like(c_dim)
    red[:, :, 0] = 255.0
    red[:, :, 1] = 28.0
    red[:, :, 2] = 28.0
    a = (line_alpha[:, :, None] * 0.90)
    comp = np.clip(c_dim * (1.0 - a) + red * a, 0, 255).astype(np.uint8)
    return Image.fromarray(comp)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack", required=True, help="Path to project_art_pack.json")
    p.add_argument("--candidate", required=True, help="Candidate image to audit")
    p.add_argument("--prev", default="", help="Previous stage image for 50/50 contour overlay")
    p.add_argument("--fig1", default="", help="Original Stage-0 Fig 1 image for dual-image DWPose diff & Red/Cyan anaglyph")
    p.add_argument("--pose-truth", default="", help="v2.7 Immutable Stage-0 3D skeleton/pose truth image (NEVER an intermediate AI draft!)")
    p.add_argument("--pose-crop", default="", help="Optional normalized l,t,r,b crop applied to --pose-truth/--fig1 to match candidate framing")
    p.add_argument("--chars", required=True, help="Comma-separated char keys in pack, e.g. eleanor,lydia")
    p.add_argument("--expr", default="", help="Optional comma-separated expression names matching --chars to pull Col 1 from facial_expression_sheet (e.g. dreamy,flustered,blush_pout)")
    p.add_argument("--outfit", default="", help="Comma-separated outfit_masters keys in pack for Full-Body Outfit Compare board")
    p.add_argument("--outfit-ref", default="", help="Optional comma-separated explicit outfit master image paths")
    p.add_argument("--face-boxes", required=True, help="Semicolon-separated normalized l,t,r,b boxes matching --chars order")
    p.add_argument("--anatomy-boxes", default="", help="Optional semicolon-separated head-neck-shoulders-torso boxes; auto-expanded from --face-boxes if omitted")
    p.add_argument("--detail-boxes", default="", help="Optional label:l,t,r,b;... boxes for 2x nearest inspection")
    p.add_argument("--chapter-prev", default="", help="Optional comma-separated prior chapter CG paths for full-frame sequence continuity board")
    p.add_argument("--orig-cg", default="", help="v2.7 Original shipped CG path when redesigning an existing CG (pins side-by-side in audit_A to guard core visual hook!)")
    p.add_argument("--out-dir", required=True, help="Output directory for QA board files")
    p.add_argument("--tag", default="qa", help="Filename prefix")
    p.add_argument("--final", action="store_true", help="Export 960x540 runtime PNG and run quantitative pixel/hair QA")
    p.add_argument("--triage", action="store_true", help="Fast Step-1 mechanical triage only (DWPose + intimacy scale + edge shift + metrics.json, ~1.5s)")
    p.add_argument("--anatomy-gate", action="store_true", help="v2.7 Stage-A Pure-Anatomy Gate right after Step 1: outputs 1H-gridded B&W + Red Pose-Truth Overlay + Mirror Flip board BEFORE Step 2!")
    p.add_argument("--shot-type", choices=["intimate", "dual", "fullbody", "wide", "pov_headless"], default="intimate", help="Framing type for v3.0.0 intimacy closeness gate (intimate>=0.130, dual/fullbody>=0.095; auto-switches to dual when >=2 chars)")
    p.add_argument("--head-shoulders", action="store_true", help="No lower body in the declared crop")
    p.add_argument("--check-all-figures", action="store_true", help="Always append full-frame Partner Limb Check X-Ray on audit_B")
    p.add_argument("--lower-box", default="", help="Optional normalized l,t,r,b box for lower-body B&W X-ray; auto-enabled when knees are detected")
    p.add_argument("--chain-box", default="", help="Optional normalized l,t,r,b box for v2.7 Full-Chain Spine-Waist-Hip-Thighs 3-panel X-ray")
    p.add_argument("--no-dwpose", action="store_true", help="Skip offline ONNX DWPose mechanical probe")
    args = p.parse_args()

    pack = json.loads(Path(args.pack).read_text(encoding="utf-8"))
    root = Path(pack["project_root"])
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cand_path = Path(args.candidate)
    cand_im = Image.open(cand_path).convert("RGB")
    chars = [c.strip() for c in args.chars.split(",") if c.strip()]
    fboxes = parse_boxes(args.face_boxes)
    if len(fboxes) != len(chars):
        raise ValueError(f"--face-boxes count ({len(fboxes)}) must match --chars count ({len(chars)})")

    effective_shot_type = "dual" if (args.shot_type == "intimate" and len(chars) >= 2) else args.shot_type

    persp_res = probe_perspective(cand_im)
    persp_badge = format_probe_badge(persp_res)
    peer_probe_ims = []
    if args.chapter_prev:
        for pp_s in [x.strip() for x in args.chapter_prev.split(",") if x.strip()]:
            pp_path = Path(pp_s)
            if pp_path.is_file():
                peer_probe_ims.append(Image.open(pp_path).convert("RGB"))
    vprobes_res = run_visual_probes(
        cand_im, [fb for _, fb in fboxes], chars, peer_ims=peer_probe_ims, pack=pack, root=root
    )
    vprobes_badge = format_visual_badge(vprobes_res)
    metrics_out = {
        "pipeline_version": "v3.0.0",
        "candidate": str(cand_path),
        "candidate_size": list(cand_im.size),
        "tag": args.tag,
        "shot_type": effective_shot_type,
        "runtime_960": None,
        "perspective": persp_res,
        "visual_probes": vprobes_res,
        "intimacy_scale": {},
        "pose_diff": {},
        "edge_shift": {},
        "mechanical_alerts": list(vprobes_res.get("alerts", [])),
        "notes": list(vprobes_res.get("advisories", [])),
        "mechanical_uncertain": [],
        "pixel_style": None,
        "hair_color": None,
    }

    def _record_intimacy(ckey_i: str, cand_metrics: dict):
        fh_r = cand_metrics.get("face_h_over_img_h")
        if fh_r is None:
            if effective_shot_type != "pov_headless":
                metrics_out["mechanical_alerts"].append(f"[{ckey_i}] FACE_MISSING")
            return
        metrics_out["intimacy_scale"][ckey_i] = {
            "face_h_over_img_h": fh_r,
            "eye_span_over_img_h": cand_metrics.get("eye_span_over_img_h"),
            "shot_type": effective_shot_type,
        }
        if effective_shot_type == "intimate":
            if fh_r < 0.13:
                metrics_out["mechanical_alerts"].append(
                    f"[{ckey_i}] INTIMACY_TOO_DISTANT: face_h/H={fh_r:.3f} (<0.130; calibrated 5/5 shipped solo intimate CGs are >=0.144 — pre-crop Stage-0 tighter!)"
                )
            elif fh_r < 0.14:
                metrics_out["notes"].append(
                    f"[{ckey_i}] INTIMACY_BORDERLINE: face_h/H={fh_r:.3f} (<0.140 target for solo intimate close-ups)"
                )
        elif effective_shot_type in ("dual", "fullbody"):
            if fh_r < 0.095:
                metrics_out["mechanical_alerts"].append(
                    f"[{ckey_i}] INTIMACY_TOO_DISTANT ({effective_shot_type}): face_h/H={fh_r:.3f} (<0.095 floor for {effective_shot_type})"
                )

    def _load_pose_truth():
        pt_path = args.pose_truth or args.fig1
        if not pt_path:
            return None, False
        self_ref = False
        if not args.pose_truth and args.prev and args.fig1:
            try:
                if Path(args.prev).resolve() == Path(args.fig1).resolve():
                    self_ref = True
            except Exception:
                pass
        pim = Image.open(pt_path).convert("RGB")
        if args.pose_crop:
            pc = [float(x) for x in args.pose_crop.split(",")]
            if len(pc) == 4:
                pw_i, ph_i = pim.size
                pim = pim.crop((round(pc[0] * pw_i), round(pc[1] * ph_i), round(pc[2] * pw_i), round(pc[3] * ph_i)))
        return pim, self_ref

    pose_truth_im, is_self_ref_fig1 = _load_pose_truth()
    if is_self_ref_fig1:
        metrics_out["mechanical_alerts"].append(
            "[PIPELINE GUARD] SELF_REF_FIG1: --fig1 equals --prev (comparing AI draft to itself!). Pass immutable Stage-0 --pose-truth!"
        )

    if args.triage or args.anatomy_gate:
        fig1_im = pose_truth_im
        ref_aligned = align_fig1_to_cand(fig1_im, cand_im.size)[0] if fig1_im is not None else None
        cw, ch = cand_im.size
        for ckey, (_, fb) in zip(chars, fboxes):
            if not args.no_dwpose:
                fc = ((fb[0] + fb[2]) / 2.0, (fb[1] + fb[3]) / 2.0)
                if fig1_im is not None:
                    pose_res = diff_skeletons(fig1_im, cand_im, cand_face_center_norm=fc)
                else:
                    pose_res = inspect_candidate_skeleton(cand_im, cand_face_center_norm=fc)
                metrics_out["pose_diff"][ckey] = {k: v for k, v in pose_res.items() if k not in ("fig1_points", "cand_points", "cand_all_points")}
                _record_intimacy(ckey, pose_res.get("cand_metrics", {}))
                for a in pose_res.get("alerts", []):
                    metrics_out["mechanical_alerts"].append(f"[{ckey}] {a}")
                for u in pose_res.get("uncertain", []):
                    metrics_out["mechanical_uncertain"].append(f"[{ckey}] {u}")
                for adv in pose_res.get("advisories", []):
                    metrics_out["notes"].append(f"[{ckey}] {adv}")
            if ref_aligned is not None:
                fl, ft, fr, fb_y = fb
                fw, fh = fr - fl, fb_y - ft
                box = (round(max(0.0, fl - fw * 0.65) * cw), round(max(0.0, ft - fh * 0.08) * ch),
                       round(min(1.0, fr + fw * 0.65) * cw), round(min(1.0, fb_y + fh * 1.15) * ch))
                eshift = edge_patch_shift(ref_aligned.crop(box), cand_im.crop(box))
                metrics_out["edge_shift"][ckey] = eshift
                if eshift.get("shift_mag_norm", 0.0) > 0.15:
                    metrics_out["mechanical_alerts"].append(
                        f"[{ckey}] HARD_STOP_LOSS_POSE_DRIFT (upper): shift={eshift['shift_mag_norm']:.1%} (>15% vs --pose-truth; DO NOT run Step 2 or surgical edits!)"
                    )
                if args.head_shoulders:
                    metrics_out['notes'].append('Lower body outside declared head-and-shoulders framing')
                    continue
                lbox_e = (0, round(0.25 * ch), cw, ch)
                eshift_low = edge_patch_shift(ref_aligned.crop(lbox_e), cand_im.crop(lbox_e))
                metrics_out["edge_shift"][f"{ckey}_lower"] = eshift_low
                if eshift_low.get("shift_mag_norm", 0.0) > 0.15:
                    metrics_out["mechanical_alerts"].append(
                        f"[{ckey}] HARD_STOP_LOSS_LOWER_DRIFT (torso/pelvis/thighs): shift={eshift_low['shift_mag_norm']:.1%} (>15% vs --pose-truth; DO NOT run Step 2!)"
                    )
        gate_board_out = None
        if args.anatomy_gate:
            fb0 = fboxes[0][1]
            head_px = max(48.0, (fb0[2] - fb0[0]) * cw * 0.62)
            bw_full = make_bw_lineart(cand_im, gain=2.7)
            p1_grid = draw_1h_grid(bw_full, head_px)
            p2_red = make_red_pose_overlay(cand_im, fig1_im) if fig1_im is not None else cand_im.copy()
            p3_mir = ImageOps.mirror(cand_im)
            gw, gh, hdr = 640, 360, 26
            gsheet = Image.new("RGB", (gw * 3, gh + hdr), (16, 16, 20))
            gd = ImageDraw.Draw(gsheet)
            titles = [
                f"1 B&W + 1H GRID (1H={int(round(head_px))}px) | {persp_badge}",
                "2 RED POSE-TRUTH OVERLAY ON CANDIDATE - EXPOSE MOVED THIGHS / INFLATED REAR" if fig1_im is not None else "2 CANDIDATE COLOR (NO --pose-truth!)",
                "3 FULL-BODY MIRROR FLIP - CHECK 3D TWIST & BALANCE",
            ]
            cols_t = [(255, 225, 110), (255, 110, 110), (160, 230, 255)]
            for idx_g, (im_g, tt, tc) in enumerate(zip([p1_grid, p2_red, p3_mir], titles, cols_t)):
                x0 = idx_g * gw
                gd.rectangle([x0, 0, x0 + gw - 1, hdr - 1], fill=(12, 12, 16))
                gd.text((x0 + 6, 6), tt[:78], fill=tc)
                gsheet.paste(fit_contain(im_g, gw, gh, nearest=False), (x0, hdr))
            gate_board_out = out_dir / f"{args.tag}_anatomy_gate.png"
            gsheet.save(gate_board_out)

        metrics_path = out_dir / f"{args.tag}_metrics.json"
        metrics_path.write_text(json.dumps(metrics_out, ensure_ascii=False, indent=2), encoding="utf-8")
        mode_lbl = "ANATOMY GATE (v3.0.0)" if args.anatomy_gate else "TRIAGE READY (v3.0.0)"
        print(f"{mode_lbl}: {metrics_path}")
        print(f"  PERSPECTIVE: {persp_badge}")
        if gate_board_out:
            print(f"  GATE_BOARD : {gate_board_out}")
        for ck, iv in metrics_out["intimacy_scale"].items():
            print(f"  INTIMACY [{ck}] face_h/H={iv['face_h_over_img_h']:.3f} (shot_type={iv['shot_type']})")
        for a in metrics_out["mechanical_alerts"]:
            print(f"  !! {a}")
        for u in metrics_out["mechanical_uncertain"]:
            print(f"  ?? {u}")
        if not metrics_out["mechanical_alerts"] and not metrics_out["mechanical_uncertain"]:
            print("  [MECHANICAL POSE DIFF: CLEAN]")
        return

    inspect_im = cand_im
    if args.final:
        rt_path = out_dir / f"{args.tag}-960.png"
        exp_script = resolve_path(root, pack["style_master"]["runtime_export_script"])
        r1 = subprocess.run([sys.executable, str(exp_script), str(cand_path), str(rt_path)], capture_output=True, text=True)
        if r1.returncode != 0:
            if "No module named 'cg_gate'" in (r1.stderr or ""):
                # Clean single-pass Lanczos 960x540 PNG export fallback if legacy cg_gate was removed
                cand_im.convert("RGB").resize((960, 540), Image.Resampling.LANCZOS).save(rt_path, format="PNG", optimize=True)
                print(f"  [EXPORT FALLBACK] legacy cg_gate missing; exported single-pass Lanczos 960x540 -> {rt_path}")
            else:
                print("EXPORT ERROR:", r1.stderr, file=sys.stderr)
                sys.exit(r1.returncode)
        metrics_out["runtime_960"] = str(rt_path)
        inspect_im = Image.open(rt_path).convert("RGB")

        pix_script = resolve_path(root, pack["style_master"]["pixel_qa_script"])
        r2 = subprocess.run([sys.executable, "-X", "utf8", str(pix_script), str(rt_path),
                             "--compare-current", "--json"], capture_output=True, encoding="utf-8", check=True)
        report = json.loads(r2.stdout)
        row, = report["candidates"]
        parsed = {key: row["measured"][key] for key in report["ranges"]}
        outside = row["outside_observed_range"]
        metrics_out["pixel_style"] = {
            "values": parsed,
            "ranges": report["ranges"],
            "reference_count": report["reference_count"],
            "outside_33cg_range": outside,
            "all_5_in_range": len(parsed) == 5 and not outside,
        }

        if "eleanor" in chars or "sophia" in chars:
            hair_script = resolve_path(root, pack["style_master"]["hair_qa_script"])
            r3 = subprocess.run([sys.executable, "-X", "utf8", str(hair_script), "--json", str(rt_path)], capture_output=True, encoding="utf-8")
            try:
                metrics_out["hair_color"] = json.loads(r3.stdout)
            except Exception:
                metrics_out["hair_color"] = {"raw": r3.stdout.strip()}

    hdr_h = 26

    # 1. Pure same-character 4-way canonical face comparison board
    tile_sz = (340, 340)
    face_sheet = Image.new("RGB", (tile_sz[0] * 4, (tile_sz[1] + hdr_h) * len(chars)), (20, 20, 24))
    draw = ImageDraw.Draw(face_sheet)

    exprs = [e.strip() for e in args.expr.split(",")] if args.expr else []
    for row_i, (ckey, (_, cbox)) in enumerate(zip(chars, fboxes)):
        cd = pack["characters"][ckey]
        expr_name = exprs[row_i] if row_i < len(exprs) else ""
        hd = Image.open(resolve_path(root, cd["hd_face_master"])).convert("RGB")
        t1 = crop_norm(hd, cd["master_face_crop_norm"], tile_sz, nearest=True)
        if cd.get("facial_expression_sheet"):
            sheet = Image.open(resolve_path(root, cd["facial_expression_sheet"])).convert("RGB")
            rows, cols = cd["facial_grid"]
            expr_name = expr_name or "warm_smile"
            rr, cc = cd["facial_expressions"][expr_name]
            t2 = crop_norm(sheet, ((cc+.12)/cols, (rr+.20)/rows, (cc+.88)/cols, (rr+.97)/rows), tile_sz, nearest=True)
            label = f"2 FACIAL / {expr_name} (identity only)"
        else:
            t2 = fit_contain(hd, *tile_sz)
            label = "2 HD PORTRAIT"
        t3 = crop_norm(cand_im, cbox, tile_sz, nearest=True)
        t4 = crop_norm(inspect_im, cbox, tile_sz, nearest=True)
        y0 = row_i * (tile_sz[1] + hdr_h)
        labels = [f"{ckey}: 1 HD IDENTITY", label, "3 CANDIDATE NATIVE", "4 CANDIDATE RUNTIME"]
        for col_i, (tile, lbl) in enumerate(zip([t1, t2, t3, t4], labels)):
            x0 = col_i * tile_sz[0]
            draw.rectangle([x0, y0, x0 + tile_sz[0] - 1, y0 + hdr_h - 1], fill=(12, 12, 16))
            draw.text((x0 + 6, y0 + 6), lbl, fill=(255, 230, 120) if col_i == 3 else (220, 225, 235))
            face_sheet.paste(tile, (x0, y0 + hdr_h))

    faces_out = out_dir / f"{args.tag}_faces_4way.png"
    face_sheet.save(faces_out)

    # 2. v2.4 FOUR-PANEL X-RAY ANATOMY & DUAL-IMAGE DIFF BOARD
    # Panels per char:
    #   [1] Color Crop + DWPose Dual Skeleton (Fig1=Red, Cand=Cyan, Neck=Yellow)
    #   [2] High-Contrast B&W Sobel Lineart X-Ray (strips lighting/hair gloss to expose broken contours)
    #   [3] Red/Cyan Anaglyph Registration Diff (Fig1=Red vs Cand=Cyan; drift pops in blazing red/cyan!)
    #   [4] Horizontal Mirror Flip (breaks habituation to reveal tilted head & uneven shoulders)
    aboxes = parse_boxes(args.anatomy_boxes) if args.anatomy_boxes else []
    if not aboxes:
        for ckey, (_, fb) in zip(chars, fboxes):
            fl, ft, fr, fb_y = fb
            fw, fh = fr - fl, fb_y - ft
            al = max(0.0, fl - fw * 0.65)
            at = max(0.0, ft - fh * 0.08)
            ar = min(1.0, fr + fw * 0.65)
            ab = min(1.0, fb_y + fh * 1.15)
            aboxes.append((ckey, [al, at, ar, ab]))

    fig1_im = pose_truth_im
    prev_im = Image.open(args.prev).convert("RGB") if args.prev else None
    ref_for_anaglyph = fig1_im if fig1_im is not None else prev_im
    ref_aligned = align_fig1_to_cand(ref_for_anaglyph, cand_im.size)[0] if ref_for_anaglyph is not None else None

    pw, ph = 380, 400
    xray_sheet = Image.new("RGB", (pw * 4, (ph + hdr_h) * len(aboxes)), (20, 20, 24))
    xdraw = ImageDraw.Draw(xray_sheet)

    cw, ch = cand_im.size
    lower_xray_boxes = []
    all_detected_people = []
    max_edge_shift = 0.0
    if args.lower_box:
        for lbl_l, b_l in parse_boxes(args.lower_box):
            lower_xray_boxes.append((lbl_l, b_l, {}))
    for row_i, ((ckey, box), (_, fb)) in enumerate(zip(aboxes, fboxes)):
        y0 = row_i * (ph + hdr_h)
        cx0, cy0 = round(box[0] * cw), round(box[1] * ch)
        cx1, cy1 = round(box[2] * cw), round(box[3] * ch)
        cand_crop = cand_im.crop((cx0, cy0, cx1, cy1))

        # Mechanical Track A: Dual-Image DWPose Differential (or single-image intimacy/lower-body probe if no --fig1)
        pose_res = None
        if not args.no_dwpose:
            fc = ((fb[0] + fb[2]) / 2.0, (fb[1] + fb[3]) / 2.0)
            if fig1_im is not None:
                pose_res = diff_skeletons(fig1_im, cand_im, cand_face_center_norm=fc)
            else:
                pose_res = inspect_candidate_skeleton(cand_im, cand_face_center_norm=fc)
            if not all_detected_people and pose_res.get("cand_all_points"):
                all_detected_people = pose_res["cand_all_points"]
            brief_pose = {k: v for k, v in pose_res.items() if k not in ("fig1_points", "cand_points", "cand_all_points")}
            metrics_out["pose_diff"][ckey] = brief_pose
            _record_intimacy(ckey, pose_res.get("cand_metrics", {}))
            for a in pose_res.get("alerts", []):
                metrics_out["mechanical_alerts"].append(f"[{ckey}] {a}")
            for u in pose_res.get("uncertain", []):
                metrics_out["mechanical_uncertain"].append(f"[{ckey}] {u}")
            for adv in pose_res.get("advisories", []):
                metrics_out["notes"].append(f"[{ckey}] {adv}")
            if not args.head_shoulders and pose_res.get("cand_metrics", {}).get("lower_body_bbox_norm") and not lower_xray_boxes:
                lower_xray_boxes.append((ckey, pose_res["cand_metrics"]["lower_body_bbox_norm"], pose_res.get("cand_points", {})))

        # Mechanical Track B: Pure-NumPy FFT Edge Cross-Correlation Shift Probe (always available!)
        eshift = None
        ref_crop = None
        if ref_aligned is not None:
            ref_crop = ref_aligned.crop((cx0, cy0, cx1, cy1))
            eshift = edge_patch_shift(ref_crop, cand_crop)
            metrics_out["edge_shift"][ckey] = eshift
            max_edge_shift = max(max_edge_shift, float(eshift.get("shift_mag_norm", 0.0)))
            if eshift["shift_mag_norm"] > 0.11:
                metrics_out["mechanical_alerts"].append(
                    f"[{ckey}] EDGE_PATCH_SHIFT: ROI shifted ({eshift['dx_norm']:+.1%}, {eshift['dy_norm']:+.1%}) vs ref"
                )

        # Panel 1: Color + Dual DWPose Skeleton Overlay
        p1_base, sc1, ox1, oy1 = fit_contain_with_geom(cand_crop, pw, ph, nearest=False)
        if pose_res and pose_res.get("available"):
            p1 = draw_dual_skeleton_on_tile(
                p1_base, (cx0, cy0, cx1, cy1), sc1, ox1, oy1,
                pose_res.get("fig1_points", {}), pose_res.get("cand_points", {})
            )
            st = pose_res.get("status", "NA")
            p1_lbl = f"1 COLOR+DWPOSE ({ckey}): {st}"
            p1_col = (255, 95, 95) if st == "ALERT" else ((255, 210, 80) if st == "UNCERTAIN" else (120, 245, 160))
        else:
            p1 = p1_base
            p1_lbl = f"1 COLOR TORSO ({ckey})"
            p1_col = (255, 225, 110)

        # Panel 2: High-Contrast B&W Sobel Lineart X-Ray
        bw_im = make_bw_lineart(cand_crop)
        p2 = fit_contain(bw_im, pw, ph, bg=(245, 245, 245), nearest=False)
        p2_lbl = f"2 B&W LINEART X-RAY ({ckey})"

        # Panel 3: Red/Cyan Anaglyph Registration Diff (Ref=Red, Cand=Cyan)
        if ref_crop is not None:
            ana_im = make_anaglyph_diff(ref_crop, cand_crop)
            p3 = fit_contain(ana_im, pw, ph, bg=(12, 12, 16), nearest=False)
            ref_tag = "FIG1" if fig1_im is not None else "PREV"
            shift_txt = f" d=({eshift['dx_norm']:+.0%},{eshift['dy_norm']:+.0%})" if eshift else ""
            p3_lbl = f"3 RED({ref_tag})/CYAN(CAND){shift_txt}"
        else:
            p3 = Image.new("RGB", (pw, ph), (28, 28, 34))
            p3_lbl = "3 ANAGLYPH DIFF (no --fig1)"

        # Panel 4: Horizontal Mirror Flip (Artist Symmetry/Tilt Check)
        flip_im = ImageOps.mirror(cand_crop)
        p4 = fit_contain(flip_im, pw, ph, nearest=False)
        p4_lbl = f"4 MIRROR FLIP CHECK ({ckey})"

        panels = [
            (p1, p1_lbl, p1_col),
            (p2, p2_lbl, (230, 235, 245)),
            (p3, p3_lbl, (255, 160, 140)),
            (p4, p4_lbl, (170, 225, 255)),
        ]
        for col_i, (ptile, plbl, pcol) in enumerate(panels):
            x0 = col_i * pw
            xdraw.rectangle([x0, y0, x0 + pw - 1, y0 + hdr_h - 1], fill=(12, 12, 16))
            xdraw.text((x0 + 6, y0 + 6), plbl[:52], fill=pcol)
            xray_sheet.paste(ptile, (x0, y0 + hdr_h))

    xray_out = out_dir / f"{args.tag}_anatomy_xray.png"
    xray_sheet.save(xray_out)

    # 2b. v2.6 Lower-Body B&W X-Ray (auto-triggered when knees appear in frame or --lower-box passed; strips dark stocking/mattress camouflage)
    lower_xray_out = None
    if lower_xray_boxes:
        lw, lh = 760, 380
        lsheet = Image.new("RGB", (lw * 2, (lh + hdr_h) * len(lower_xray_boxes)), (20, 20, 24))
        ldraw = ImageDraw.Draw(lsheet)
        for idx_l, (lbl_l, lbox, c_pts) in enumerate(lower_xray_boxes):
            y0_l = idx_l * (lh + hdr_h)
            lx0, ly0 = round(lbox[0] * cw), round(lbox[1] * ch)
            lx1, ly1 = round(lbox[2] * cw), round(lbox[3] * ch)
            lcrop = cand_im.crop((lx0, ly0, max(lx0 + 16, lx1), max(ly0 + 16, ly1)))
            lp1, sc_l, ox_l, oy_l = fit_contain_with_geom(lcrop, lw, lh, nearest=False)
            if c_pts:
                lp1 = draw_dual_skeleton_on_tile(lp1, (lx0, ly0, lx1, ly1), sc_l, ox_l, oy_l, {}, c_pts)
            lp2 = fit_contain(make_bw_lineart(lcrop, gain=2.8), lw, lh, bg=(245, 245, 245), nearest=False)
            ldraw.rectangle([0, y0_l, lw - 1, y0_l + hdr_h - 1], fill=(12, 12, 16))
            ldraw.text((8, y0_l + 6), f"LOWER BODY COLOR+DWPOSE ({lbl_l}) - Q5 OCCLUDED LIMB CHECK", fill=(255, 225, 110))
            lsheet.paste(lp1, (0, y0_l + hdr_h))
            ldraw.rectangle([lw, y0_l, lw * 2 - 1, y0_l + hdr_h - 1], fill=(12, 12, 16))
            ldraw.text((lw + 8, y0_l + 6), f"LOWER BODY B&W LINEART X-RAY ({lbl_l}) - TRACE THIGH/KNEE/CALF", fill=(230, 235, 245))
            lsheet.paste(lp2, (lw, y0_l + hdr_h))
        lower_xray_out = out_dir / f"{args.tag}_lower_xray.png"
        lsheet.save(lower_xray_out)

    # 2c. v2.7 Full-Chain Spine-Waist-Hip-Both-Thighs Forensic 3-Panel X-Ray:
    #     [1] Full-Chain Color | [2] B&W Contour + 1H Ruler Grid | [3] Blazing Red Stage-0 --pose-truth Overlay
    chain_xray_out = None
    cbox_norm = None
    if args.chain_box:
        parts_cb = [float(x) for x in args.chain_box.split(",")]
        if len(parts_cb) == 4:
            cbox_norm = parts_cb
    elif args.final:
        cbox_norm = [0.0, 0.18, 1.0, 1.0]
    if cbox_norm is not None:
        cx0 = max(0, min(cw - 16, round(cbox_norm[0] * cw)))
        cy0 = max(0, min(ch - 16, round(cbox_norm[1] * ch)))
        cx1 = max(cx0 + 16, min(cw, round(cbox_norm[2] * cw)))
        cy1 = max(cy0 + 16, min(ch, round(cbox_norm[3] * ch)))
        ccrop = cand_im.crop((cx0, cy0, cx1, cy1))
        fb0 = fboxes[0][1]
        head_px = max(44.0, (fb0[2] - fb0[0]) * cw * 0.62)
        cbw_grid = draw_1h_grid(make_bw_lineart(ccrop, gain=2.7), head_px)
        cred_ov = None
        if fig1_im is not None:
            fig1_al_c, _ = align_fig1_to_cand(fig1_im, cand_im.size)
            cred_ov = make_red_pose_overlay(ccrop, fig1_al_c.crop((cx0, cy0, cx1, cy1)))
        cw_p, ch_p = 506, 320
        csheet = Image.new("RGB", (cw_p * 3, ch_p + hdr_h), (20, 20, 24))
        cdraw = ImageDraw.Draw(csheet)
        cdraw.rectangle([0, 0, cw_p - 1, hdr_h - 1], fill=(12, 12, 16))
        cdraw.text((6, 6), "1 FULL-CHAIN COLOR (BACK/CHEST->WAIST->HIPS->2 THIGHS)", fill=(255, 225, 110))
        csheet.paste(fit_contain(ccrop, cw_p, ch_p, nearest=False), (0, hdr_h))
        cdraw.rectangle([cw_p, 0, cw_p * 2 - 1, hdr_h - 1], fill=(12, 12, 16))
        cdraw.text((cw_p + 6, 6), f"2 B&W CONTOUR + 1H GRID (1H={int(round(head_px))}px) - TRACE FEMURS", fill=(230, 235, 245))
        csheet.paste(fit_contain(cbw_grid, cw_p, ch_p, bg=(245, 245, 245), nearest=False), (cw_p, hdr_h))
        cdraw.rectangle([cw_p * 2, 0, cw_p * 3 - 1, hdr_h - 1], fill=(12, 12, 16))
        if cred_ov is not None:
            cdraw.text((cw_p * 2 + 6, 6), "3 RED STAGE-0 POSE-TRUTH OVERLAY - DETECT CENTAUR/DRIFT", fill=(255, 115, 115))
            csheet.paste(fit_contain(cred_ov, cw_p, ch_p, nearest=False), (cw_p * 2, hdr_h))
        else:
            cdraw.text((cw_p * 2 + 6, 6), "3 POSE-TRUTH OVERLAY (MISSING --pose-truth!)", fill=(255, 140, 140))
        chain_xray_out = out_dir / f"{args.tag}_full_chain_xray.png"
        csheet.save(chain_xray_out)

    # 2d. All-Figures / Partner Limb-Count X-Ray (surfaces extra hands / supporting figure limbs!)
    partner_xray_out = None
    extra_people = len(all_detected_people) > len(chars)
    if args.final and (args.check_all_figures or extra_people or args.head_shoulders or max_edge_shift > 0.15):
        partner_crops = []
        if extra_people:
            cast_centers = [(((fb[0] + fb[2]) * 0.5) * cw, ((fb[1] + fb[3]) * 0.5) * ch) for _, fb in fboxes]
            for pidx, pts_p in enumerate(all_detected_people):
                head_coords = [v[:2] for k, v in pts_p.items() if int(k) in (0, 1, 2, 5, 6, 17) and float(v[2]) >= 0.35]
                coords = [v[:2] for k, v in pts_p.items() if int(k) < 18 and float(v[2]) >= 0.35]
                if len(coords) < 3:
                    continue
                ref_c = head_coords if head_coords else coords
                px_c = sum(c[0] for c in ref_c) / len(ref_c)
                py_c = sum(c[1] for c in ref_c) / len(ref_c)
                if min(((px_c - ccx) ** 2 + (py_c - ccy) ** 2) ** 0.5 for ccx, ccy in cast_centers) > min(cw, ch) * 0.28:
                    xs = [c[0] for c in coords]
                    ys = [c[1] for c in coords]
                    pad_x, pad_y = cw * 0.10, ch * 0.10
                    bx0 = max(0, round(min(xs) - pad_x))
                    by0 = max(0, round(min(ys) - pad_y))
                    bx1 = min(cw, round(max(xs) + pad_x))
                    by1 = min(ch, round(max(ys) + pad_y))
                    if (bx1 - bx0) >= 64 and (by1 - by0) >= 64:
                        partner_crops.append((f"SECONDARY FIGURE #{pidx + 1}", (bx0, by0, bx1, by1), pts_p))
        if (args.check_all_figures or args.head_shoulders) and not partner_crops:
            avg_fx = sum((fb[0] + fb[2]) * 0.5 for _, fb in fboxes) / max(1, len(fboxes))
            if avg_fx <= 0.50:
                partner_crops.append(("RIGHT-HALF PARTNER REGION", (round(cw * 0.45), 0, cw, ch), {}))
            else:
                partner_crops.append(("LEFT-HALF PARTNER REGION", (0, 0, round(cw * 0.55), ch), {}))
        if partner_crops:
            pw_p, ph_p = 760, 400
            psheet = Image.new("RGB", (pw_p * 2, (ph_p + hdr_h) * len(partner_crops)), (20, 20, 24))
            pdraw = ImageDraw.Draw(psheet)
            for idx_p, (plbl, pbox_px, p_pts) in enumerate(partner_crops):
                y0_p = idx_p * (ph_p + hdr_h)
                pcrop = cand_im.crop(pbox_px)
                pt1, sc_p, ox_p, oy_p = fit_contain_with_geom(pcrop, pw_p, ph_p)
                if p_pts:
                    pt1 = draw_dual_skeleton_on_tile(pt1, pbox_px, sc_p, ox_p, oy_p, {}, p_pts)
                pt2 = fit_contain(make_bw_lineart(pcrop, gain=2.8), pw_p, ph_p, bg=(245, 245, 245))
                pdraw.rectangle([0, y0_p, pw_p - 1, y0_p + hdr_h - 1], fill=(28, 12, 16))
                pdraw.text((8, y0_p + 6), f"PARTNER LIMB CHECK ({plbl}) - COUNT ARMS<=2 & LEGS<=2", fill=(255, 160, 110))
                psheet.paste(pt1, (0, y0_p + hdr_h))
                pdraw.rectangle([pw_p, y0_p, pw_p * 2 - 1, y0_p + hdr_h - 1], fill=(28, 12, 16))
                pdraw.text((pw_p + 8, y0_p + 6), f"PARTNER B&W X-RAY ({plbl}) - CHECK EXTRA/FUSED LIMBS", fill=(255, 210, 140))
                psheet.paste(pt2, (pw_p, y0_p + hdr_h))
            partner_xray_out = out_dir / f"{args.tag}_partner_xray.png"
            psheet.save(partner_xray_out)

    # 3. Full-frame Overlays & Red/Cyan Anaglyph Diff
    overlay_out = None
    if prev_im is not None:
        overlay_out = make_overlay(prev_im, cand_im, out_dir / f"{args.tag}_overlay.jpg")
    fig1_overlay_out = None
    anaglyph_full_out = None
    if fig1_im is not None:
        fig1_aligned_full, _ = align_fig1_to_cand(fig1_im, cand_im.size)
        fig1_overlay_out = out_dir / f"{args.tag}_vs_fig1_overlay.jpg"
        Image.blend(fig1_aligned_full, cand_im, 0.5).save(fig1_overlay_out, quality=90)
        anaglyph_full_out = out_dir / f"{args.tag}_anaglyph_vs_fig1.jpg"
        make_anaglyph_diff(fig1_aligned_full, cand_im).save(anaglyph_full_out, quality=92)

    # 4. 2x/4x nearest-neighbor high-risk detail mosaic (v2.9: auto-append 4x visible hands if not already manually cropped!)
    dboxes = parse_boxes(args.detail_boxes)
    has_manual_hand = any("HAND" in lbl.upper() for lbl, _ in dboxes)
    auto_hand_boxes = []
    if not has_manual_hand:
        for ckey_h, pdict in metrics_out["pose_diff"].items():
            hmap = (pdict.get("cand_metrics") or {}).get("hand_boxes_norm") or {}
            for side_lbl, hbox in hmap.items():
                auto_hand_boxes.append((f"AUTO_4X_{ckey_h.upper()}_{side_lbl}", hbox))
    if not dboxes:
        dboxes = auto_hand_boxes + [
            ("UPPER_CENTER", [0.20, 0.00, 0.80, 0.50]),
            ("LOWER_CENTER", [0.18, 0.45, 0.82, 1.00]),
        ]
    elif auto_hand_boxes:
        dboxes = dboxes + auto_hand_boxes
    cols = 2
    rows = (len(dboxes) + 1) // 2
    dw, dh = 560, 420
    det_sheet = Image.new("RGB", (cols * dw, rows * (dh + hdr_h)), (20, 20, 24))
    ddraw = ImageDraw.Draw(det_sheet)
    for i, (lbl, box) in enumerate(dboxes):
        r_i, c_i = divmod(i, cols)
        x0, y0 = c_i * dw, r_i * (dh + hdr_h)
        w, h = inspect_im.size
        l, t, r, b = box
        crop = inspect_im.crop((round(l * w), round(t * h), round(r * w), round(b * h)))
        zoomed = fit_contain(crop, dw, dh, nearest=True)
        ddraw.rectangle([x0, y0, x0 + dw - 1, y0 + hdr_h - 1], fill=(12, 12, 16))
        ddraw.text((x0 + 8, y0 + 6), f"2x NEAREST: {lbl}", fill=(140, 240, 255))
        det_sheet.paste(zoomed, (x0, y0 + hdr_h))
    det_out = out_dir / f"{args.tag}_details_2x.png"
    det_sheet.save(det_out)

    # 5. Full-Body Canonical Outfit Master Compare Board
    outfit_paths = []
    if args.outfit:
        oreg = pack.get("outfit_masters", {})
        for ok in [x.strip() for x in args.outfit.split(",") if x.strip()]:
            od = oreg.get(ok)
            if not od:
                raise ValueError(f"Unknown --outfit key '{ok}'. Available: {list(oreg.keys())}")
            for field in ("design_master", "fullbody_standing"):
                if field in od:
                    short_f = "MASTER" if field == "design_master" else "FULLBODY"
                    outfit_paths.append((f"OUTFIT {short_f}: {ok}", resolve_path(root, od[field])))
    if args.outfit_ref:
        for rp in [x.strip() for x in args.outfit_ref.split(",") if x.strip()]:
            p_r = Path(rp)
            outfit_paths.append((f"OUTFIT REF: {p_r.name}", p_r))

    outfit_out = None
    if outfit_paths:
        ow, oh = 440, 520
        cand_panel_w = 640
        total_w = ow * len(outfit_paths) + cand_panel_w
        osheet = Image.new("RGB", (total_w, oh + hdr_h), (20, 20, 24))
        odraw = ImageDraw.Draw(osheet)
        x_cur = 0
        for lbl, opath in outfit_paths:
            oim = Image.open(opath).convert("RGB")
            odraw.rectangle([x_cur, 0, x_cur + ow - 1, hdr_h - 1], fill=(12, 12, 16))
            odraw.text((x_cur + 8, 6), lbl[:68], fill=(160, 235, 255))
            osheet.paste(fit_contain(oim, ow, oh, bg=(28, 28, 34)), (x_cur, hdr_h))
            x_cur += ow
        odraw.rectangle([x_cur, 0, x_cur + cand_panel_w - 1, hdr_h - 1], fill=(12, 12, 16))
        odraw.text((x_cur + 8, 6), f"CANDIDATE FULL GARMENT CHECK: {args.tag}", fill=(255, 230, 110))
        osheet.paste(fit_contain(inspect_im, cand_panel_w, oh, bg=(20, 20, 24)), (x_cur, hdr_h))
        outfit_out = out_dir / f"{args.tag}_outfit_compare.png"
        osheet.save(outfit_out)

    # 6. Full-frame sequence, redesign hook & perspective continuity board
    seq_out = None
    if args.chapter_prev or args.orig_cg:
        tiles = []
        if args.orig_cg:
            op = Path(args.orig_cg)
            tiles.append((f"ORIG SHIPPED (KEEP CORE HOOK): {op.name}", Image.open(op).convert("RGB")))
        if args.chapter_prev:
            prev_paths = [Path(x.strip()) for x in args.chapter_prev.split(",") if x.strip()]
            for idx, pp in enumerate(prev_paths, 1):
                tiles.append((f"CHAPTER CG: {pp.name}", Image.open(pp).convert("RGB")))
        tiles.append((f"CANDIDATE ({'960' if args.final else 'native'}): {args.tag}", inspect_im))
        sw, sh = 480, 270
        seq_sheet = Image.new("RGB", (sw * len(tiles), sh + hdr_h), (20, 20, 24))
        sdraw = ImageDraw.Draw(seq_sheet)
        for idx, (lbl, im_t) in enumerate(tiles):
            x0 = idx * sw
            sdraw.rectangle([x0, 0, x0 + sw - 1, hdr_h - 1], fill=(12, 12, 16))
            col_l = (255, 230, 120) if idx == len(tiles) - 1 else ((255, 165, 120) if (args.orig_cg and idx == 0) else (200, 225, 240))
            sdraw.text((x0 + 8, 6), lbl[:58], fill=col_l)
            seq_sheet.paste(im_t.resize((sw, sh), Image.Resampling.LANCZOS), (x0, hdr_h))
        seq_out = out_dir / f"{args.tag}_sequence_compare.png"
        seq_sheet.save(seq_out)

    # 7. v2.5 Consolidated 2-Sheet Mega Audit Boards (cuts review from 9 read_files -> 2 read_files!)
    def _stack_vertical(imgs, target_w=1520, bg=(16, 16, 20), pad=10):
        resized = []
        total_h = pad
        for im_s in imgs:
            if im_s is None:
                continue
            sc = target_w / max(1, im_s.width)
            nh = max(1, round(im_s.height * sc))
            resized.append(im_s.resize((target_w, nh), Image.Resampling.LANCZOS))
            total_h += nh + pad
        canvas = Image.new("RGB", (target_w, max(100, total_h)), bg)
        y = pad
        for im_r in resized:
            canvas.paste(im_r, (0, y))
            y += im_r.height + pad
        return canvas

    audit_a_parts = []
    swatch_strip = render_color_swatch_strip(vprobes_res.get("color_alignment") or {}, target_w=1520)
    if swatch_strip is not None:
        audit_a_parts.append(swatch_strip)
    if seq_out:
        audit_a_parts.append(Image.open(seq_out).convert("RGB"))
    else:
        audit_a_parts.append(inspect_im)
    if outfit_out:
        audit_a_parts.append(Image.open(outfit_out).convert("RGB"))
    audit_a_parts.append(Image.open(faces_out).convert("RGB"))
    audit_a_out = out_dir / f"{args.tag}_audit_A.png"
    _stack_vertical(audit_a_parts, target_w=1520).save(audit_a_out)

    # Prepend crisp v2.9 objective telemetry banner onto audit_B so Critic ALWAYS sees exact BG_HORIZON + face_h/H!
    int_txt = " | ".join(
        f"{ck}:face_h/H={iv['face_h_over_img_h']:.3f}" for ck, iv in metrics_out["intimacy_scale"].items()
    ) or "face_h/H=N/A"
    banner_b = Image.new("RGB", (1520, 48), (14, 18, 28))
    bdr = ImageDraw.Draw(banner_b)
    bdr.text((12, 6), f"OBJECTIVE PROBES (v3.0.0) | shot={effective_shot_type} | {persp_badge} | {int_txt}", fill=(255, 230, 120))
    bdr.text((12, 26), f"VISUAL PROBES | {vprobes_badge}", fill=(140, 235, 255))
    audit_b_parts = [banner_b, Image.open(xray_out).convert("RGB")]
    if chain_xray_out:
        audit_b_parts.append(Image.open(chain_xray_out).convert("RGB"))
    if partner_xray_out:
        audit_b_parts.append(Image.open(partner_xray_out).convert("RGB"))
    if lower_xray_out:
        audit_b_parts.append(Image.open(lower_xray_out).convert("RGB"))
    audit_b_parts.append(Image.open(det_out).convert("RGB"))
    audit_b_out = out_dir / f"{args.tag}_audit_B.png"
    _stack_vertical(audit_b_parts, target_w=1520).save(audit_b_out)

    metrics_path = out_dir / f"{args.tag}_metrics.json"
    metrics_path.write_text(json.dumps(metrics_out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"QA BOARD READY (v3.0.0) in {out_dir}:")
    print(f"  PERSPECTIVE: {persp_badge}")
    print(f"  AUDIT_A    : {audit_a_out}")
    print(f"  AUDIT_B    : {audit_b_out}")
    print(f"  faces      : {faces_out}")
    print(f"  xray_anat  : {xray_out}")
    if chain_xray_out:
        print(f"  chain_xray : {chain_xray_out}")
    if lower_xray_out:
        print(f"  lower_xray : {lower_xray_out}")
    if outfit_out:
        print(f"  outfit_cmp : {outfit_out}")
    if anaglyph_full_out:
        print(f"  anaglyph   : {anaglyph_full_out}")
    if overlay_out:
        print(f"  overlay    : {overlay_out}")
    if fig1_overlay_out:
        print(f"  vs_fig1    : {fig1_overlay_out}")
    print(f"  details    : {det_out}")
    if seq_out:
        print(f"  seq        : {seq_out}")
    print(f"  metrics    : {metrics_path}")
    for ck, iv in metrics_out["intimacy_scale"].items():
        print(f"  INTIMACY [{ck}] face_h/H={iv['face_h_over_img_h']:.3f} (shot_type={iv['shot_type']})")
    if metrics_out["mechanical_alerts"]:
        print("  [MECHANICAL ALERT!]")
        for a in metrics_out["mechanical_alerts"]:
            print(f"    !! {a}")
    if metrics_out["mechanical_uncertain"]:
        print("  [MECHANICAL UNCERTAIN - REQUIRE X-RAY VLM REVIEW!]")
        for u in metrics_out["mechanical_uncertain"]:
            print(f"    ?? {u}")
    if not metrics_out["mechanical_alerts"] and not metrics_out["mechanical_uncertain"] and metrics_out["pose_diff"]:
        print("  [MECHANICAL POSE DIFF: CLEAN]")
    if metrics_out["pixel_style"]:
        ps = metrics_out["pixel_style"]
        print(f"  PIXEL_STYLE all_5_in_range={ps['all_5_in_range']} values={ps['values']} outside={ps['outside_33cg_range']}")
    if metrics_out["hair_color"] and isinstance(metrics_out["hair_color"], dict) and "hue_delta_deg" in metrics_out["hair_color"]:
        hc = metrics_out["hair_color"]
        print(f"  HAIR_COLOR_FYI (non-blocking) median={hc.get('median_hex')} hue_delta_deg={hc.get('hue_delta_deg')} sat_delta={hc.get('sat_delta')}")


if __name__ == "__main__":
    main()
