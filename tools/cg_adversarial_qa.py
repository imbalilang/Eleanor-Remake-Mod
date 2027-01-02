#!/usr/bin/env python3
"""Layer-2 Independent Heterogeneous Multimodal 6-Red-Flag Adversarial Art QA (v3.1.0).

Modeled directly on game-dialogue-pipeline/scripts/eval_macro_qa.py:
  - Calls an independent heterogeneous vision model (default: Claude via MACRO_QA_* / OPENROUTER_*)
    at temperature=0.0 with ZERO producer prompts, ZERO numeric scores, and ZERO ugly-original
    comparison (eliminating the "better than the ugly original" halo effect).
  - Builds a clean blind inspection packet:
      1. Same-chapter triptych ([Kept Peers | Candidate] at 960x540) + zero-seam hair/skin swatch strip
      2. Direct face-to-face crop comparison ([HD Portrait | Kept Peer Faces | Candidate Face])
      3. Candidate full 960x540 image (+ optional Outfit Master comparison)
  - Enforces a deterministic Fail-Closed 6-Red-Flag verdict in Python:
      - Missing/unparseable flag or truncated output -> QA_INVALID / QA_INCOMPLETE (ship_allowed=False)
      - Any critical red flag (1, 2, 4, 6; or non-hand 3) OR >=2 flags OR model REJECT -> REJECT
      - Single isolatable minor flag (5, or isolated hand-only 3) with model LOCAL_FIX -> LOCAL_FIX
      - 0/6 flags AND model PASS -> PASS (ship_allowed=True)
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

TOOLS_DIR = Path(__file__).resolve().parent
ROOT = TOOLS_DIR.parent
SKILL_DIR = ROOT / "skills" / "game-art-pipeline"
SKILL_SCRIPTS = SKILL_DIR / "scripts"
DEFAULT_PACK = SKILL_DIR / "packs" / "eleanor_story_expand.json"
DEFAULT_PROMPT_PATH = SKILL_DIR / "prompts" / "adversarial_art_qa_v1.md"
DEFAULT_CLAUDE_MODEL = "claude-sonnet-5-6"

if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

from visual_consistency_probes import (
    _auto_detect_face_boxes,
    probe_peer_color_alignment,
    render_color_swatch_strip,
)

QA_VERSION = "adversarial-art-qa-v1.1.0"

# Producer only. Never put these questions or the producer's answers in the blind packet.
SELF_QUESTIONS = {
    "01_identity": "逐人等头高对定稿立绘和统一表情。遮住发饰后，眼型、眼距、中脸和下颌还能认出本人吗？眼尾或妆感是否让脸显得过熟？",
    "02_expression": "看眉、眼和嘴角，视线实际落在哪？双人是否同脸同表情？与上一镜相比，情绪是否自然推进，还是照搬表情锚点？",
    "03_hair_light": "对照立绘的刘海、编发和发束，再与前后镜同一受光面比发色和肤色。若偏灰或偏暗，环境投影和高光方向能解释吗？",
    "04_accessories": "按路线和本镜装束逐件核对耳坠、金珠、项圈、狗牌和发饰。该有或该无？形状、连接位置和清晰度是否一致？",
    "05_costume": "沿服装真源追一遍领口、衣袖、前后片、背带、腰线、拉链和袜口。换装后是否变了款式、材质，或恢复了明确去掉的部件？",
    "06_silhouette": "把原构图与成稿按相同裁框对齐。肩、胸廓、腰胯的朝向、外轮廓和左右体量是否符合本人的比例与透视？哪里被画宽、压扁或翻面？",
    "07_neck_arms": "沿耳后到锁骨，再从每侧肩追到肘和腕。颈长、肩宽、关节位置和肘后前臂粗细是否随转向自然变化？",
    "08_palms": "逐手标出主人、左右、掌心或手背。对照原姿势，用拇指所在侧、虎口和指甲交叉确认，是否翻掌或反腕？",
    "09_fingers": "放大每只手，从掌根追到指尖。拇指是否重复、指节是否弯对、与另一只手重叠处的指头各属于谁？被挡住的部分不猜。",
    "10_legs": "从胸廓经腰到骨盆，分别追两腿到膝、小腿和脚。近远侧粗细、缩短与遮挡能否解释轮廓？是否有肢体穿进家具？",
    "11_support": "重量落在哪？手、身体和接触物的边界、受压形变与投影是否对应？扶靠时有没有悬空、倾倒或借了画外不存在的支点？",
    "12_perspective": "对照床面、墙角、窗框或水面判断俯视角。人物头、躯干、腿是否服从同一机位？床垫等道具相对人体的尺寸是否合理？",
    "13_scene": "按实际播放分支并排看。窗口、床垫、灯具和道具的款式、方位、亮度与状态是否接得上？有没有凭空出现的门或家具？",
    "14_surface": "在 960 下同时比较两只手、脸、颈与新补区域，再对照《一起醒来》和同章图。线宽、色块、颗粒和锐度是否像出自同一画师？",
    "15_framing": "回看图 1 的动作关系、留白和视线落点。横裁后是否保留关键表现力？店主出镜、头部裁断、遮挡和本镜与上一镜的区别是否有依据？",
    "16_regression": "修改稿与修改前、原构图、已定稿并排。目标具体好在哪？脸、手势、衣饰、轮廓或光影有没有被连带改坏，旧问题有没有回来？",
}


def producer_checklist():
    return {key: dict(question=q, status='PENDING', evidence='') for key, q in SELF_QUESTIONS.items()}


FLAG_SPECS = [
    ("red1_face_hairstyle", r"红灯\s*1[_\s·\-:：]*换脸(?:或丢标志发型)?"),
    ("red2_color_drift", r"红灯\s*2[_\s·\-:：]*发色肤色(?:跨镜漂移)?"),
    ("red3_anatomy_hands", r"红灯\s*3[_\s·\-:：]*可见解剖(?:与(?:4x)?逐指硬伤)?"),
    ("red4_costume_props", r"红灯\s*4[_\s·\-:：]*服饰配饰(?:结构错漏)?"),
    ("red5_space_perspective", r"红灯\s*5[_\s·\-:：]*空间透视(?:与世界观穿帮)?"),
    ("red6_triptych_style", r"红灯\s*6[_\s·\-:：]*同章三联画风(?:割裂)?"),
]

# Critical flags: any single hit forces REJECT (orchestrator cannot override)
ALWAYS_CRITICAL_FLAGS = {
    "red1_face_hairstyle",
    "red2_color_drift",
    "red4_costume_props",
    "red6_triptych_style",
}

NORMAL_FINISH_REASONS = {"", "stop", "completed", "end_turn"}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _img_to_b64(im: Image.Image, *, fmt: str = "JPEG", quality: int = 90) -> tuple[str, str]:
    buf = io.BytesIO()
    if fmt.upper() == "PNG":
        im.convert("RGB").save(buf, format="PNG", optimize=True)
        mime = "image/png"
    else:
        im.convert("RGB").save(buf, format="JPEG", quality=quality)
        mime = "image/jpeg"
    return mime, base64.b64encode(buf.getvalue()).decode("ascii")


def _img_to_data_url(im: Image.Image, *, fmt: str = "JPEG", quality: int = 90) -> str:
    mime, b64 = _img_to_b64(im, fmt=fmt, quality=quality)
    return f"data:{mime};base64,{b64}"


def _open_rgb_clean(path: Path, bg=(24, 24, 28)) -> Image.Image:
    """Open image and alpha-composite RGBA onto clean neutral dark background (prevents magenta alpha artifacts)."""
    with Image.open(path) as im:
        if im.mode in ("RGBA", "LA") or ("transparency" in im.info):
            rgba = im.convert("RGBA")
            canvas = Image.new("RGBA", rgba.size, (*bg, 255))
            canvas.alpha_composite(rgba)
            return canvas.convert("RGB")
        return im.convert("RGB")


def _fit_contain(im: Image.Image, tw: int, th: int, bg=(18, 18, 22)) -> Image.Image:
    sc = min(tw / max(1, im.width), th / max(1, im.height))
    nw, nh = max(1, round(im.width * sc)), max(1, round(im.height * sc))
    rz = im.convert("RGB").resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (tw, th), bg)
    canvas.paste(rz, ((tw - nw) // 2, (th - nh) // 2))
    return canvas


def _crop_square_head(im: Image.Image, box_norm: list[float], *, top_pad: float = 0.35, bot_pad: float = 0.25) -> Image.Image:
    """Crop a 1:1 square centered around the head/crown/upper-shoulders for equal-scale identity comparison."""
    w, h = im.size
    l, t, r, b = box_norm
    x0_raw, y0_raw, x1_raw, y1_raw = l * w, t * h, r * w, b * h
    bw, bh = max(16.0, x1_raw - x0_raw), max(16.0, y1_raw - y0_raw)
    cx = 0.5 * (x0_raw + x1_raw)
    cy = 0.5 * ((y0_raw - bh * top_pad) + (y1_raw + bh * bot_pad))
    side = max(bw * 1.45, bh * (1.0 + top_pad + bot_pad))
    side = min(side, float(min(w, h)))
    x0 = int(round(max(0.0, min(w - side, cx - side * 0.5))))
    y0 = int(round(max(0.0, min(h - side, cy - side * 0.5))))
    x1 = int(round(min(float(w), x0 + side)))
    y1 = int(round(min(float(h), y0 + side)))
    if x1 - x0 < 16 or y1 - y0 < 16:
        return im.convert("RGB")
    return im.convert("RGB").crop((x0, y0, x1, y1))


def build_blind_packet(
    cand_path: Path,
    chars: list[str],
    *,
    peer_paths: list[Path] | None = None,
    outfit_keys: list[str] | None = None,
    face_boxes_norm: list[list[float]] | None = None,
    pack_path: Path = DEFAULT_PACK,
    swatch_mode: str = "auto",
    include_swatch: bool | None = None,
    include_lab_telemetry: bool | None = None,
    extra_telemetry: str = "",
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Assemble strictly blind visual comparison boards + objective facts (NO ugly original, NO producer notes).

    swatch_mode:
      - 'auto' (default, empirically calibrated): attach zero-seam swatch & L1 Lab telemetry ONLY when
        Layer-1 color_alignment advisories fire; otherwise keep Pure Vision to avoid synthetic-swatch false positives.
      - 'always': always attach zero-seam swatch & L1 Lab telemetry.
      - 'never': Pure Vision only (no swatch, no Lab numbers).
    """
    pack = json.loads(pack_path.read_text(encoding="utf-8-sig"))
    root = Path(pack.get("project_root", str(ROOT)))
    cand_im = _open_rgb_clean(cand_path)
    cand_960 = cand_im.resize((960, 540), Image.Resampling.LANCZOS)

    peer_paths = [p for p in (peer_paths or []) if p.is_file()]
    peer_ims = [_open_rgb_clean(p) for p in peer_paths]

    # Auto-detect candidate face boxes if not explicitly provided
    if not face_boxes_norm:
        detected = _auto_detect_face_boxes(cand_im)
        if len(detected) >= len(chars):
            face_boxes_norm = detected[: len(chars)]
        else:
            face_boxes_norm = [[0.2, 0.05, 0.8, 0.55] for _ in chars]

    color_align = probe_peer_color_alignment(
        cand_im, face_boxes_norm, chars, peer_ims=peer_ims, pack=pack, root=root
    )
    l1_color_triggered = bool(color_align.get("advisories"))
    if include_swatch is None:
        if swatch_mode == "always":
            eff_swatch = True
        elif swatch_mode == "never":
            eff_swatch = False
        else:
            eff_swatch = l1_color_triggered
    else:
        eff_swatch = bool(include_swatch)
    if include_lab_telemetry is None:
        if swatch_mode == "always":
            eff_lab = True
        elif swatch_mode == "never":
            eff_lab = False
        else:
            eff_lab = l1_color_triggered
    else:
        eff_lab = bool(include_lab_telemetry)

    hdr_h = 30
    images_for_vlm: list[tuple[str, Image.Image]] = []

    # 1. Triptych / Same-Chapter Continuity Board (+ optional Zero-Seam Swatch Strip)
    tiles = [(f"KEPT PEER {i+1}: {p.name}", pim.resize((640, 360), Image.Resampling.LANCZOS))
             for i, (p, pim) in enumerate(zip(peer_paths, peer_ims))]
    tiles.append(("CANDIDATE TO AUDIT (960)", cand_960.resize((640, 360), Image.Resampling.LANCZOS)))
    tw, th = 640, 360
    trip_w = tw * len(tiles)
    trip_im = Image.new("RGB", (trip_w, th + hdr_h), (16, 16, 20))
    tdr = ImageDraw.Draw(trip_im)
    for idx, (lbl, tim) in enumerate(tiles):
        x0 = idx * tw
        col = (255, 225, 110) if idx == len(tiles) - 1 else (180, 225, 250)
        tdr.rectangle([x0, 0, x0 + tw - 1, hdr_h - 1], fill=(12, 12, 16))
        tdr.text((x0 + 8, 7), lbl[:60], fill=col)
        trip_im.paste(tim, (x0, hdr_h))

    if eff_swatch:
        swatch = render_color_swatch_strip(color_align, target_w=trip_w)
        if swatch is not None:
            combined = Image.new("RGB", (trip_w, swatch.height + trip_im.height), (14, 16, 22))
            combined.paste(swatch, (0, 0))
            combined.paste(trip_im, (0, swatch.height))
            trip_im = combined
    images_for_vlm.append(("panel_1_triptych_and_swatch", trip_im))

    # 2. Direct 1:1 Equal-Head-Scale Identity Prosecutor Board (HD Portrait | Peer Face(s) | Candidate Face)
    face_rows: list[Image.Image] = []
    peer_boxes_all = [_auto_detect_face_boxes(pim) for pim in peer_ims]
    fw_tile, fh_tile = 420, 420
    for idx_c, (ck, cbox) in enumerate(zip(chars, face_boxes_norm)):
        cinfo = (pack.get("characters") or {}).get(ck) or {}
        ftiles: list[tuple[str, Image.Image]] = []
        mp = cinfo.get("hd_face_master")
        if mp and (root / mp).is_file():
            mim = _open_rgb_clean(root / mp)
            mcrop = cinfo.get("master_face_crop_norm") or [0.24, 0.02, 0.72, 0.62]
            ftiles.append((f"{ck.upper()} HD PORTRAIT (1:1 HEAD)", _fit_contain(_crop_square_head(mim, mcrop, top_pad=0.06, bot_pad=0.04), fw_tile, fh_tile)))
        for p_i, (pp, pim, pboxes) in enumerate(zip(peer_paths, peer_ims, peer_boxes_all), 1):
            if pboxes:
                pbox = pboxes[min(idx_c, len(pboxes) - 1)]
                ftiles.append((f"{ck.upper()} PEER {p_i} (1:1 HEAD)", _fit_contain(_crop_square_head(pim, pbox, top_pad=0.32, bot_pad=0.22), fw_tile, fh_tile)))
        ftiles.append((f"{ck.upper()} CANDIDATE (1:1 HEAD)", _fit_contain(_crop_square_head(cand_im, cbox, top_pad=0.22, bot_pad=0.18), fw_tile, fh_tile)))
        row_im = Image.new("RGB", (fw_tile * len(ftiles), fh_tile + hdr_h), (16, 16, 20))
        fdr = ImageDraw.Draw(row_im)
        for j, (flbl, fim) in enumerate(ftiles):
            x0 = j * fw_tile
            fcol = (255, 225, 110) if j == len(ftiles) - 1 else (175, 235, 255)
            fdr.rectangle([x0, 0, x0 + fw_tile - 1, hdr_h - 1], fill=(12, 12, 16))
            fdr.text((x0 + 8, 7), flbl[:46], fill=fcol)
            row_im.paste(fim, (x0, hdr_h))
        face_rows.append(row_im)
    if face_rows:
        max_fw = max(r.width for r in face_rows)
        total_fh = sum(r.height for r in face_rows)
        faces_board = Image.new("RGB", (max_fw, total_fh), (16, 16, 20))
        y_cur = 0
        for fr in face_rows:
            faces_board.paste(fr, (0, y_cur))
            y_cur += fr.height
        images_for_vlm.append(("panel_2_faces_identity", faces_board))

    # 3. Full-size Candidate 960x540 (plus Outfit Master side-by-side if available)
    outfit_panels: list[tuple[str, Image.Image]] = []
    oreg = pack.get("outfit_masters") or {}
    for ok in (outfit_keys or []):
        od = oreg.get(ok) or {}
        dm = od.get("design_master")
        if dm and (root / dm).is_file():
            oim = _open_rgb_clean(root / dm)
            # If the outfit contract forbids earrings and this is a portrait-ratio full-body master, crop out the head to avoid false earring confusion
            if "no earrings" in str(od.get("contract") or "").lower() and oim.height > oim.width * 1.15:
                oim = oim.crop((0, int(oim.height * 0.24), oim.width, oim.height))
            outfit_panels.append((f"OUTFIT MASTER (GARMENT): {ok}", oim))
    if outfit_panels:
        ow, oh = 440, 540
        cand_w = 960
        comb_w = ow * len(outfit_panels) + cand_w
        panel3 = Image.new("RGB", (comb_w, oh + hdr_h), (16, 16, 20))
        p3d = ImageDraw.Draw(panel3)
        xc = 0
        for olbl, oim in outfit_panels:
            p3d.rectangle([xc, 0, xc + ow - 1, hdr_h - 1], fill=(12, 12, 16))
            p3d.text((xc + 8, 7), olbl[:52], fill=(170, 235, 255))
            panel3.paste(_fit_contain(oim, ow, oh, bg=(26, 26, 32)), (xc, hdr_h))
            xc += ow
        p3d.rectangle([xc, 0, xc + cand_w - 1, hdr_h - 1], fill=(12, 12, 16))
        p3d.text((xc + 8, 7), "CANDIDATE FULL 960x540 (ANATOMY / HANDS / OUTFIT / SPACE)", fill=(255, 225, 110))
        panel3.paste(cand_960, (xc, hdr_h))
        images_for_vlm.append(("panel_3_outfit_and_full_candidate", panel3))
    else:
        images_for_vlm.append(("panel_3_full_candidate", cand_960))

    saved_panels = {}
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, im_p in images_for_vlm:
            p_out = out_dir / f"{name}.jpg"
            im_p.save(p_out, quality=90)
            saved_panels[name] = str(p_out)

    # Anti-self-deception objective card ONLY:
    # NEVER feed producer's subjective hair/face prose adjectives into external QA (they can accidentally
    # rationalize wide bare foreheads, frizzy curls, or dull hair color!). Force pure visual comparison
    # directly against Panel 2 (1:1 equal-head-scale HD Portrait + Peer Faces) & Panel 1 (3-CG Triptych).
    fact_lines = ["【待审客观真源卡（反自我欺骗锁定：角色长相/刘海/发质/发色/画风一律直接以图1与图2实图为唯一真源，不提供制作方文字形容）】"]
    outfit_contracts = []
    outfit_by_char: dict[str, list[str]] = {}
    for ok in (outfit_keys or []):
        od = oreg.get(ok) or {}
        if od.get("contract"):
            cstr = str(od["contract"])
            outfit_contracts.append((ok, cstr))
            ochar = str(od.get("character") or "").strip().lower()
            if ochar:
                outfit_by_char.setdefault(ochar, []).append(cstr.lower())
    joined_outfit_contracts = " ".join(c for _, c in outfit_contracts).lower()
    for ck in chars:
        ci = (pack.get("characters") or {}).get(ck) or {}
        fact_lines.append(
            f"- 角色 `{ck}` ({ci.get('display_name', ck)})：请直接肉眼对比图 2 等头高立绘与兄弟 CG 真图——重点核查额头宽窄与眉心垂缕刘海、"
            "发束粗细与平顺/卷度质感、上庭与下颌脸型年龄感、眼型大小与上眼线粗细、发色明度色温。"
        )
        if ci.get("body_spec"):
            fact_lines.append(f"  - 身材骨架基准：{ci['body_spec']}")
        # Check per-character outfit contract overrides before emitting default accessories
        ck_contracts = " ".join(outfit_by_char.get(ck.lower(), [])) or joined_outfit_contracts
        suppress_acc = (
            "no earrings" in ck_contracts
            or "bare earlobes" in ck_contracts
            or (ck.lower() == "lydia" and ("no pink rose" in ck_contracts or "bunny-ear" in ck_contracts))
        )
        if ci.get("accessories") and not suppress_acc:
            fact_lines.append(f"  - 默认必检配饰硬约束（严禁简化错型）：{ci['accessories']}")
    if len(chars) >= 2:
        dual_rules = pack.get("dual_rules") or {}
        ratio_rule = str(dual_rules.get("eleanor_lydia_bust_ratio") or "").strip()
        if ratio_rule and {"eleanor", "lydia"} <= {c.lower() for c in chars}:
            fact_lines.append(
                f"- 双人相对体型硬约束（图 2 等头高会抹平大小差，必须在图 3 全图直接核查！）：{ratio_rule}；"
                "Lydia (160cm) 整体骨架、肩胸体量与丰满度必须明显大于或高于 Eleanor (158cm)，严禁出现 Lydia 看起来反而更瘦小低矮的体型倒挂！"
            )
        if len(face_boxes_norm) >= 2:
            box_parts = []
            for ck, fb in zip(chars, face_boxes_norm):
                fw, fh = fb[2] - fb[0], fb[3] - fb[1]
                box_parts.append(f"{ck}(top_y={fb[1]:.3f}, w={fw:.3f}, h={fh:.3f})")
            fact_lines.append(
                "- 图 3 全图实测双人头框相对站位：" + " vs ".join(box_parts)
                + "（数值供核查全图相对身高/骨架比例，防止前大后小透视造成体型倒挂）。"
            )
    for ok, ocontract in outfit_contracts:
        fact_lines.append(f"- 服装契约 `{ok}`（本镜唯一配饰与服装准绳，优先于角色日常配饰）：{ocontract}")
    if peer_paths:
        fact_lines.append(
            "- 空间与场景真源：严格以图 1 中已保留的同章兄弟 CG（KEPT PEER）所展示的房间、窗景、床铺与灯光为准；"
            "兄弟 CG 中已经存在的舱窗/景物属既定真源，严禁误判穿帮；仅拦截候选图相对兄弟 CG 凭空引入的违和景物或透视撕裂。"
        )
    else:
        wc_rules = (pack.get("world_contract") or {}).get("hard_rules") or []
        if wc_rules:
            fact_lines.append("- 世界观空间硬规则：" + " ".join(wc_rules[:1]))

    if eff_lab:
        fact_lines.append("")
        fact_lines.append("【Layer-1 离线客观色差实测（候选 vs 同章保留兄弟 CG / 真源）】")
        for ck, info in (color_align.get("characters") or {}).items():
            parts = [f"参考源={info.get('ref_source')}"]
            if info.get("cand_hair") and info.get("ref_hair"):
                parts.append(
                    f"发色 REF={info['ref_hair']['hex']} vs CAND={info['cand_hair']['hex']} "
                    f"(ΔL*={info.get('hair_dL'):+.1f}, ΔE={info.get('hair_dE'):.1f})"
                )
            if info.get("cand_skin") and info.get("ref_skin"):
                parts.append(
                    f"肤色 REF={info['ref_skin']['hex']} vs CAND={info['cand_skin']['hex']} "
                    f"(ΔL*={info.get('skin_dL'):+.1f}, Δb*={info.get('skin_db'):+.1f}, Δ(b-a)={info.get('skin_b_minus_a_delta'):+.1f}, ΔE={info.get('skin_dE'):.1f})"
                )
            fact_lines.append(f"- {ck}: " + " | ".join(parts))
        if color_align.get("advisories"):
            fact_lines.append("- L1 色偏预警：" + "; ".join(color_align["advisories"]))
    if extra_telemetry.strip():
        fact_lines.append("")
        fact_lines.append("【附带客观机械读数】")
        fact_lines.append(extra_telemetry.strip())

    fact_lines.append("")
    fact_lines.append(
        "请严格按照系统指令中的 6 红灯硬契约，直接对照附带三张拼板（图1=同章三联对照"
        + ("与零缝隙色条" if eff_swatch else "")
        + "，图2=立绘/兄弟CG/候选大脸直比，图3=服装真源与960全图）独立给出 8 行冷酷裁决。"
    )

    return dict(
        images=images_for_vlm,
        saved_panels=saved_panels,
        user_text="\n".join(fact_lines),
        color_alignment=color_align,
        swatch_mode=swatch_mode,
        include_swatch=eff_swatch,
        include_lab_telemetry=eff_lab,
        candidate_sha256=_sha256_file(cand_path),
    )


def parse_six_red_flags(raw_text: str, finish_reason: str = "stop") -> dict[str, Any]:
    """Deterministic Fail-Closed parser for the 6-Red-Flag adversarial visual QA contract."""
    text = (raw_text or "").strip()
    truncated = finish_reason not in NORMAL_FINISH_REASONS
    flags: dict[str, dict[str, Any]] = {}
    missing: list[str] = []

    for key, pattern in FLAG_SPECS:
        m = re.search(
            rf"(?m)^[ \t\-\*]*{pattern}[ \t]*[:：][ \t]*\*{{0,2}}(有|无)\*{{0,2}}(.*)$",
            text,
        )
        if not m:
            missing.append(key)
            continue
        val = m.group(1) == "有"
        reason = m.group(2).strip().lstrip("。.:：-—（(").rstrip("）)")
        flags[key] = dict(hit=val, detail=reason)

    vm = re.search(r"(?m)^[ \t\-\*]*质检结论[ \t]*[:：][ \t]*\*{0,2}(PASS|LOCAL_FIX|REJECT)\*{0,2}\b", text)
    model_verdict = vm.group(1) if vm else None

    sm = re.search(r"(?m)^[ \t\-\*]*一句话冷读裁决[ \t]*[:：][ \t]*\*{0,2}(.+?)\*{0,2}$", text)
    summary = sm.group(1).strip() if sm else ""

    if re.search(r"没有收到(?:任何)?图片|图未送达|没有实际图像", text):
        return dict(
            verdict="QA_INVALID",
            ship_allowed=False,
            model_verdict=model_verdict,
            flags=flags,
            missing_flags=missing,
            hit_flags=[k for k, v in flags.items() if v["hit"]],
            summary=summary,
            reason="Endpoint failed to forward vision images to the model (text-only relay detected)",
        )

    if truncated:
        return dict(
            verdict="QA_INCOMPLETE",
            ship_allowed=False,
            model_verdict=model_verdict,
            flags=flags,
            missing_flags=missing,
            hit_flags=[k for k, v in flags.items() if v["hit"]],
            summary=summary,
            reason=f"Truncated completion (finish_reason={finish_reason})",
        )
    if missing or model_verdict is None:
        return dict(
            verdict="QA_INVALID",
            ship_allowed=False,
            model_verdict=model_verdict,
            flags=flags,
            missing_flags=missing,
            hit_flags=[k for k, v in flags.items() if v["hit"]],
            summary=summary,
            reason=f"Missing required red-flag fields ({missing}) or verdict ({model_verdict})",
        )

    hit_flags = [k for k, v in flags.items() if v["hit"]]
    critical_hits = [k for k in hit_flags if k in ALWAYS_CRITICAL_FLAGS]

    # Check if red3_anatomy_hands hit is strictly a single isolated hand issue eligible for LOCAL_FIX
    red3_non_local = False
    if "red3_anatomy_hands" in hit_flags:
        detail3 = flags["red3_anatomy_hands"]["detail"]
        hand_only = bool(re.search(r"单手|一只手|手指|拇指|手部|腕", detail3)) and not bool(
            re.search(r"臀|腿|腰|颈|肩|胸|躯干|比例|双腿|多处|全身", detail3)
        )
        if not hand_only or model_verdict != "LOCAL_FIX":
            red3_non_local = True

    if critical_hits or red3_non_local or len(hit_flags) >= 2 or model_verdict == "REJECT":
        enforced = "REJECT"
        ship_allowed = False
    elif len(hit_flags) == 1:
        enforced = "LOCAL_FIX"
        ship_allowed = False
    elif len(hit_flags) == 0 and model_verdict == "PASS":
        enforced = "PASS"
        ship_allowed = True
    else:
        enforced = "REJECT"
        ship_allowed = False

    return dict(
        verdict=enforced,
        ship_allowed=ship_allowed,
        model_verdict=model_verdict,
        flags=flags,
        missing_flags=[],
        hit_flags=hit_flags,
        critical_hits=critical_hits,
        summary=summary,
        reason="0/6 red flags" if ship_allowed else f"Blocked by flags={hit_flags} (model={model_verdict})",
    )


def _detect_api_style(base_url: str, model: str, api_style: str = "auto") -> str:
    if api_style in ("anthropic", "openai"):
        return api_style
    low_u = (base_url or "").lower()
    low_m = (model or "").lower()
    if "openrouter.ai" in low_u:
        return "openai"
    if "anthropic.com" in low_u or "ccodezh.com" in low_u or low_m.startswith("claude-"):
        return "anthropic"
    return "openai"


def _resolve_endpoints(
    model_override: str = "",
    base_url_override: str = "",
    api_key_override: str = "",
) -> list[tuple[str, str, str]]:
    """Return strictly authorized (base_url, api_key, model) endpoint(s).

    SECURITY / COST GUARDRAIL:
      - NEVER silently fall back to OPENROUTER_API_KEY or any unauthorized provider/model.
      - Uses only explicit caller arguments, ART_QA_* env vars, or MACRO_QA_* env vars.
    """
    endpoints: list[tuple[str, str, str]] = []
    if api_key_override and base_url_override:
        m = (model_override or os.environ.get("ART_QA_MODEL") or DEFAULT_CLAUDE_MODEL).strip()
        endpoints.append((base_url_override.strip().rstrip("/"), api_key_override.strip(), m))
        return endpoints

    art_key = (api_key_override or os.environ.get("ART_QA_API_KEY") or "").strip()
    art_url = (base_url_override or os.environ.get("ART_QA_BASE_URL") or "").strip().rstrip("/")
    art_model = (model_override or os.environ.get("ART_QA_MODEL") or DEFAULT_CLAUDE_MODEL).strip()
    if art_key and art_url:
        endpoints.append((art_url, art_key, art_model))
        return endpoints

    mq_key = (api_key_override or os.environ.get("MACRO_QA_API_KEY") or "").strip()
    mq_url = (base_url_override or os.environ.get("MACRO_QA_BASE_URL") or "").strip().rstrip("/")
    mq_model = (model_override or os.environ.get("MACRO_QA_MODEL") or DEFAULT_CLAUDE_MODEL).strip()
    if mq_key and mq_url:
        endpoints.append((mq_url, mq_key, mq_model))
        return endpoints

    return endpoints


def _call_anthropic_vision(
    base_url: str,
    api_key: str,
    model: str,
    sys_prompt: str,
    user_text: str,
    images: list[tuple[str, Image.Image]],
    *,
    temperature: float = 0.0,
    max_tokens: int = 4096,
    timeout: int = 120,
) -> dict[str, Any]:
    """Call native Anthropic /v1/messages endpoint with base64 image blocks (works on Claude relays like api.ccodezh.com)."""
    content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]
    for name, im in images:
        mime, b64 = _img_to_b64(im, fmt="JPEG", quality=90)
        content.append({"type": "text", "text": f"[{name}]"})
        content.append({
            "type": "image",
            "source": {"type": "base64", "media_type": mime, "data": b64},
        })

    payload: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "system": sys_prompt,
        "messages": [{"role": "user", "content": content}],
    }
    root_url = base_url.rstrip("/")
    if root_url.endswith("/v1"):
        url = root_url + "/messages"
    else:
        url = root_url + "/v1/messages"

    def _send(pl: dict[str, Any]) -> dict[str, Any]:
        data = json.dumps(pl, ensure_ascii=False).encode("utf-8")
        hdrs = {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "User-Agent": "game-art-pipeline/3.1.0",
        }
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hdrs, method="POST"), timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError:
            raise
        except urllib.error.URLError:
            direct_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with direct_opener.open(urllib.request.Request(url, data=data, headers=hdrs, method="POST"), timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))

    t0 = time.monotonic()
    try:
        raw_resp = _send(payload)
    except urllib.error.HTTPError as he:
        if he.code == 400 and "temperature" in payload:
            pl2 = {k: v for k, v in payload.items() if k != "temperature"}
            raw_resp = _send(pl2)
        else:
            raise
    elapsed_ms = int((time.monotonic() - t0) * 1000)
    blocks = raw_resp.get("content") or []
    text = "\n".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
    return dict(
        text=str(text),
        finish_reason=str(raw_resp.get("stop_reason") or "end_turn"),
        model=str(raw_resp.get("model") or model),
        base_url=base_url,
        api_style="anthropic",
        usage=raw_resp.get("usage") or {},
        latency_ms=elapsed_ms,
    )


def _call_chat_vision(
    base_url: str,
    api_key: str,
    model: str,
    sys_prompt: str,
    user_text: str,
    images: list[tuple[str, Image.Image]],
    *,
    temperature: float = 0.0,
    max_tokens: int = 4096,
    timeout: int = 120,
) -> dict[str, Any]:
    content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]
    for name, im in images:
        content.append({"type": "text", "text": f"[{name}]"})
        content.append({"type": "image_url", "image_url": {"url": _img_to_data_url(im, fmt="JPEG", quality=90)}})

    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": content},
        ],
    }
    url = base_url.rstrip("/") + "/chat/completions"

    def _send(pl: dict[str, Any]) -> dict[str, Any]:
        data = json.dumps(pl, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "game-art-pipeline/3.1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    t0 = time.monotonic()
    try:
        raw_resp = _send(payload)
    except urllib.error.HTTPError as he:
        if he.code == 400 and "temperature" in payload:
            pl2 = {k: v for k, v in payload.items() if k != "temperature"}
            raw_resp = _send(pl2)
        else:
            raise
    elapsed_ms = int((time.monotonic() - t0) * 1000)
    choice = (raw_resp.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    text = msg.get("content") or ""
    if isinstance(text, list):
        text = "\n".join(part.get("text", "") for part in text if isinstance(part, dict))
    return dict(
        text=str(text),
        finish_reason=str(choice.get("finish_reason") or "stop"),
        model=str(raw_resp.get("model") or model),
        base_url=base_url,
        usage=raw_resp.get("usage") or {},
        latency_ms=elapsed_ms,
    )


def run_adversarial_qa(
    cand_path: Path,
    chars: list[str],
    *,
    peer_paths: list[Path] | None = None,
    outfit_keys: list[str] | None = None,
    face_boxes_norm: list[list[float]] | None = None,
    pack_path: Path = DEFAULT_PACK,
    prompt_path: Path = DEFAULT_PROMPT_PATH,
    model: str = "",
    base_url: str = "",
    api_key: str = "",
    api_style: str = "auto",
    swatch_mode: str = "auto",
    include_swatch: bool | None = None,
    include_lab_telemetry: bool | None = None,
    extra_telemetry: str = "",
    out_dir: Path | None = None,
    dry_run: bool = False,
    prosecutor_only: bool = False,
) -> dict[str, Any]:
    """Build blind packet and execute heterogeneous multimodal 6-red-flag QA (temperature=0.0).

    When prosecutor_only=True ($0, zero API calls): generates the 1:1 equal-head-scale 4-way
    prosecutor board + triptych/swatch + full candidate panel AND writes `prosecutor_indictment.json`
    scaffold so the full-context Main Agent performs Hostile Prosecutor review FIRST before any
    external heterogeneous call.
    """
    sys_prompt = prompt_path.read_text(encoding="utf-8-sig").strip()
    packet = build_blind_packet(
        cand_path,
        chars,
        peer_paths=peer_paths,
        outfit_keys=outfit_keys,
        face_boxes_norm=face_boxes_norm,
        pack_path=pack_path,
        swatch_mode="always" if prosecutor_only else swatch_mode,
        include_swatch=True if prosecutor_only else include_swatch,
        include_lab_telemetry=True if prosecutor_only else include_lab_telemetry,
        extra_telemetry=extra_telemetry,
        out_dir=out_dir,
    )
    if prosecutor_only:
        scaffold = {
            "mode": "MAIN_AGENT_HOSTILE_PROSECUTOR_V1",
            "producer_questions": SELF_QUESTIONS,
            "candidate": str(cand_path),
            "candidate_sha256": packet["candidate_sha256"],
            "rule": "有罪推定：主 Agent 拥有完整上下文，是第一对抗主力；须先肉眼核对 panel_2 等头高四图板与 panel_1 三联色条，逐条起诉以下 5 项，任意 1 项确凿硬伤或 >=2 项边缘漂移叠加（Compound Drift）即内部直接 REJECT，严禁外包给异构模型替自己开脱。",
            "counts": {
                "1_forehead_and_center_bangs": {"status": "PENDING", "indictment": ""},
                "2_hair_ribbon_texture_and_silhouette": {"status": "PENDING", "indictment": ""},
                "3_face_proportion_eyes_and_age": {"status": "PENDING", "indictment": ""},
                "4_peer_color_lineart_and_garment_cut": {"status": "PENDING", "indictment": ""},
                "5_compound_drift_veto": {"status": "PENDING", "marginal_drift_count": 0, "indictment": ""},
            },
            "verdict": "PENDING",
        }
        scaffold_path = ""
        if out_dir is not None:
            p_scaf = out_dir / "prosecutor_indictment.json"
            p_scaf.write_text(json.dumps(scaffold, ensure_ascii=False, indent=2), encoding="utf-8")
            scaffold_path = str(p_scaf)
        return dict(
            version=QA_VERSION,
            prosecutor_only=True,
            candidate=str(cand_path),
            candidate_sha256=packet["candidate_sha256"],
            saved_panels=packet["saved_panels"],
            prosecutor_indictment=scaffold_path,
            color_alignment=packet["color_alignment"],
        )
    if dry_run:
        return dict(
            version=QA_VERSION,
            dry_run=True,
            candidate=str(cand_path),
            candidate_sha256=packet["candidate_sha256"],
            swatch_mode=packet["swatch_mode"],
            include_swatch=packet["include_swatch"],
            include_lab_telemetry=packet["include_lab_telemetry"],
            saved_panels=packet["saved_panels"],
            color_alignment=packet["color_alignment"],
            user_text=packet["user_text"],
        )

    endpoints = _resolve_endpoints(
        model_override=model, base_url_override=base_url, api_key_override=api_key
    )
    if not endpoints:
        raise RuntimeError(
            "No authorized Layer-2 QA endpoint configured. "
            "Set ART_QA_BASE_URL + ART_QA_API_KEY (or MACRO_QA_BASE_URL + MACRO_QA_API_KEY) "
            "or pass --base-url and --api-key-file explicitly. Silent OpenRouter fallback is disabled."
        )

    last_err = ""
    api_res = None
    for idx_ep, (ep_url, ep_key, ep_model) in enumerate(endpoints):
        style = _detect_api_style(ep_url, ep_model, api_style=api_style)
        caller = _call_anthropic_vision if style == "anthropic" else _call_chat_vision
        try:
            api_res = caller(
                ep_url, ep_key, ep_model, sys_prompt, packet["user_text"], packet["images"], temperature=0.0
            )
            break
        except urllib.error.HTTPError as he:
            body = he.read().decode("utf-8", errors="replace")[:400]
            last_err = f"HTTP {he.code} at {ep_url} ({ep_model}, style={style}): {body}"
            if idx_ep + 1 < len(endpoints):
                continue
            raise RuntimeError(last_err) from he
        except Exception as exc:
            last_err = f"{type(exc).__name__} at {ep_url} ({ep_model}, style={style}): {exc}"
            if idx_ep + 1 < len(endpoints):
                continue
            raise RuntimeError(last_err) from exc

    parsed = parse_six_red_flags(api_res["text"], finish_reason=api_res["finish_reason"])
    return dict(
        version=QA_VERSION,
        candidate=str(cand_path),
        candidate_sha256=packet["candidate_sha256"],
        chars=chars,
        outfits=outfit_keys or [],
        peers=[str(p) for p in (peer_paths or [])],
        swatch_mode=packet["swatch_mode"],
        include_swatch=packet["include_swatch"],
        include_lab_telemetry=packet["include_lab_telemetry"],
        model=api_res["model"],
        base_url=api_res["base_url"],
        latency_ms=api_res["latency_ms"],
        usage=api_res["usage"],
        finish_reason=api_res["finish_reason"],
        color_alignment=packet["color_alignment"],
        saved_panels=packet["saved_panels"],
        raw_response=api_res["text"],
        **parsed,
    )


def offline_self_test() -> bool:
    pass_txt = "\n".join([
        "- 红灯1_换脸或丢标志发型：无（五官与中分拱形刘海与立绘一致）",
        "- 红灯2_发色肤色跨镜漂移：无（三联图与色条色温统一）",
        "- 红灯3_可见解剖与逐指硬伤：无（颈肩腰腿与右手四指自然）",
        "- 红灯4_服饰配饰结构错漏：无（白兔连体衣与袖口耳环完整）",
        "- 红灯5_空间透视与世界观穿帮：无（封闭套房枕被俯拍自洽）",
        "- 红灯6_同章三联画风割裂：无（暖棕像素赛璐璐与左右同源）",
        "- 质检结论：PASS",
        "- 一句话冷读裁决：与同章三联图高度融洽，可直接入库。",
    ])
    p0 = parse_six_red_flags(pass_txt)
    assert p0["verdict"] == "PASS" and p0["ship_allowed"] is True and not p0["hit_flags"], p0

    # Critical red flag MUST force REJECT even if model tries to rubber-stamp PASS!
    sneaky_txt = pass_txt.replace(
        "- 红灯2_发色肤色跨镜漂移：无（三联图与色条色温统一）",
        "- 红灯2_发色肤色跨镜漂移：有（头发明显暗成深栗棕，肤色发黄）",
    )
    p1 = parse_six_red_flags(sneaky_txt)
    assert p1["verdict"] == "REJECT" and p1["ship_allowed"] is False and "red2_color_drift" in p1["critical_hits"], p1

    # Single minor space bug + LOCAL_FIX -> LOCAL_FIX (still ship_allowed=False)
    local_txt = pass_txt.replace(
        "- 红灯5_空间透视与世界观穿帮：无（封闭套房枕被俯拍自洽）",
        "- 红灯5_空间透视与世界观穿帮：有（右上角窗框露出一小块违和绿植）",
    ).replace("- 质检结论：PASS", "- 质检结论：LOCAL_FIX")
    p2 = parse_six_red_flags(local_txt)
    assert p2["verdict"] == "LOCAL_FIX" and p2["ship_allowed"] is False, p2

    # Markdown bold **有** / **REJECT** formatting must parse cleanly
    bold_txt = pass_txt.replace("：无", "：**无**").replace("：PASS", "：**PASS**")
    p_bold = parse_six_red_flags(bold_txt)
    assert p_bold["verdict"] == "PASS" and p_bold["ship_allowed"] is True, p_bold

    # Missing flag or truncated -> Fail-Closed QA_INVALID / QA_INCOMPLETE
    p3 = parse_six_red_flags("- 红灯1_换脸或丢标志发型：无\n- 质检结论：PASS")
    assert p3["verdict"] == "QA_INVALID" and p3["ship_allowed"] is False, p3
    p4 = parse_six_red_flags(pass_txt, finish_reason="length")
    assert p4["verdict"] == "QA_INCOMPLETE" and p4["ship_allowed"] is False, p4
    assert _detect_api_style("https://api.ccodezh.com", "claude-sonnet-5-6") == "anthropic"
    assert _detect_api_style("https://openrouter.ai/api/v1", "anthropic/claude-sonnet-5.6") == "openai"
    return True


def _load_key_file(path: Path) -> tuple[str, str]:
    """Parse simple Key/Url text config file (e.g. 'Url:...' / 'Key:...')."""
    url, key = "", ""
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        kl = k.strip().lower()
        if kl in ("url", "base_url", "base-url"):
            url = v.strip()
        elif kl in ("key", "api_key", "api-key"):
            key = v.strip()
    return url, key


def main():
    ap = argparse.ArgumentParser(description="Layer-2 Independent Heterogeneous Multimodal 6-Red-Flag Art QA")
    ap.add_argument("--candidate", help="Candidate image path")
    ap.add_argument("--chars", help="Comma-separated character keys (e.g. lydia or eleanor,lydia)")
    ap.add_argument("--outfit", default="", help="Comma-separated outfit master keys")
    ap.add_argument("--peers", default="", help="Comma-separated kept same-chapter peer CG paths")
    ap.add_argument("--face-boxes", default="", help="Optional semicolon-separated l,t,r,b normalized face boxes")
    ap.add_argument("--pack", default=str(DEFAULT_PACK))
    ap.add_argument("--prompt", default=str(DEFAULT_PROMPT_PATH))
    ap.add_argument("--model", default="")
    ap.add_argument("--base-url", default="")
    ap.add_argument("--api-key-file", default="", help="Optional local Url:/Key: credential file (never logged)")
    ap.add_argument("--api-style", choices=["auto", "anthropic", "openai"], default="auto")
    ap.add_argument("--swatch-mode", choices=["auto", "always", "never"], default="auto",
                    help="auto=attach swatch+Lab only when L1 color advisories fire (default); always; never")
    ap.add_argument("--no-swatch", action="store_true", help="Ablation: omit zero-seam swatch strip")
    ap.add_argument("--no-lab-telemetry", action="store_true", help="Ablation: omit L1 Lab numbers (pure blind vision)")
    ap.add_argument("--out-dir", default="", help="Optional directory to save blind panels + JSON report")
    ap.add_argument("--out", default="", help="Optional JSON output path")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--prosecutor-only", action="store_true",
                    help="$0 Main-Agent Hostile Prosecutor board + 5-count indictment scaffold (no API calls)")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        offline_self_test()
        print("OK cg_adversarial_qa offline self-test passed.")
        return 0

    if not args.candidate or not args.chars:
        ap.error("--candidate and --chars are required unless --self-test is given")

    chars = [c.strip() for c in args.chars.split(",") if c.strip()]
    outfits = [o.strip() for o in args.outfit.split(",") if o.strip()]
    peers = [Path(p.strip()) for p in args.peers.split(",") if p.strip()]
    fboxes = None
    if args.face_boxes.strip():
        fboxes = [[float(x) for x in part.split(",")] for part in args.face_boxes.split(";") if part.strip()]

    base_url = args.base_url
    api_key = ""
    if args.api_key_file:
        fu, fk = _load_key_file(Path(args.api_key_file))
        base_url = base_url or fu
        api_key = fk

    res = run_adversarial_qa(
        Path(args.candidate),
        chars,
        peer_paths=peers,
        outfit_keys=outfits,
        face_boxes_norm=fboxes,
        pack_path=Path(args.pack),
        prompt_path=Path(args.prompt),
        model=args.model,
        base_url=base_url,
        api_key=api_key,
        api_style=args.api_style,
        swatch_mode=args.swatch_mode,
        include_swatch=False if args.no_swatch else None,
        include_lab_telemetry=False if args.no_lab_telemetry else None,
        out_dir=Path(args.out_dir) if args.out_dir else None,
        dry_run=args.dry_run,
        prosecutor_only=args.prosecutor_only,
    )
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if (args.dry_run or args.prosecutor_only or res.get("ship_allowed")) else 6


if __name__ == "__main__":
    raise SystemExit(main())
