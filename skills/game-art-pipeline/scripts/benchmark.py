"""Reproducible blind runs, separate reviewer inputs, keys and results."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
from PIL import Image, ImageDraw, ImageOps
from build_qa_board import draw_1h_grid, fit_contain
from pose_diff_audit import make_bw_lineart, inspect_candidate_skeleton
from perspective_probe import probe_perspective, format_probe_badge

SKILL = Path(__file__).resolve().parents[1]


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def save(p, data):
    with p.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def frozen():
    pack = load(SKILL/"packs/eleanor_story_expand.json")
    db = load(SKILL/"benchmarks/frozen.json")
    root = Path(pack["project_root"])/db["root"]
    hashes = [c["sha256"] for cases in db["sets"].values() for c in cases]
    if len(hashes) != len(set(hashes)):
        raise ValueError("Duplicate case across frozen sets")
    files = {}
    for h in set(hashes + db["peers"]):
        p = root/(h+".png")
        if hashlib.sha256(p.read_bytes()).hexdigest() != h:
            raise ValueError(f"Frozen sample changed: {h}")
        files[h] = p
    return db, files, root


def build(split):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--seed", type=int)
    args = ap.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.tag):
        ap.error("Invalid tag")
    db, files, root = frozen()
    run = root.parent/"runs-292"/split/args.tag
    run.mkdir(parents=True, exist_ok=False)
    work_dir = run/"blind"
    work_dir.mkdir()
    cases = list(db["sets"][split])
    random.Random(args.seed).shuffle(cases)
    key, form = {}, {}
    for i, h in enumerate([db["peers"][0],db["peers"][2 if split=="calibration" else 1]]):
        Image.open(files[h]).convert("RGB").resize((960,540)).save(work_dir/f"peer_{i}.png")
    for idx,c in enumerate(cases, 1):
        src = files[c["sha256"]]
        code = f"CASE_{idx:02}"
        im_orig = Image.open(src).convert("RGB")
        im = im_orig.resize((960, 540), Image.Resampling.LANCZOS)
        img_out = work_dir / f"{code}_color.png"
        im.save(img_out)

        persp = probe_perspective(im)
        pbadge = format_probe_badge(persp)
        hw, fh_r, hboxes = 145, None, {}
        sk = inspect_candidate_skeleton(im)
        cm = (sk or {}).get("cand_metrics") or {}
        if cm.get("face_h"):
            hw = max(95, min(280, int(round(cm["face_h"] * 1.15))))
        fh_r = cm.get("face_h_over_img_h")
        hboxes = cm.get("hand_boxes_norm") or {}

        bw = make_bw_lineart(im)
        gridded = draw_1h_grid(bw, hw)
        mir = ImageOps.mirror(im)

        pw, ph, hdr = 640, 360, 32
        top_w = pw * 3
        has_hands = bool(hboxes)
        extra_h = (320 + 28) if has_hands else 0
        board = Image.new("RGB", (top_w, hdr + ph + extra_h), (16, 18, 22))
        dr = ImageDraw.Draw(board)
        fh_s = f"{fh_r:.3f}" if fh_r is not None else "N/A"
        dr.text((10, 8), f"{code} | face_h/H={fh_s} | {pbadge}", fill=(255, 230, 120))
        dr.text((pw + 10, 8), f"2 B&W CONTOUR + 1H GRID (1H={hw}px)", fill=(230, 235, 240))
        dr.text((pw * 2 + 10, 8), "3 HORIZONTAL MIRROR FLIP", fill=(110, 210, 255))
        board.paste(im.resize((pw, ph), Image.Resampling.LANCZOS), (0, hdr))
        board.paste(gridded.resize((pw, ph), Image.Resampling.LANCZOS), (pw, hdr))
        board.paste(mir.resize((pw, ph), Image.Resampling.LANCZOS), (pw * 2, hdr))

        if has_hands:
            y_row2 = hdr + ph
            ow, oh = im_orig.size
            for hi, (side_lbl, (l, t, r, b)) in enumerate(sorted(hboxes.items())):
                if hi >= 3:
                    break
                x0 = hi * pw
                crop = im_orig.crop((int(l * ow), int(t * oh), int(r * ow), int(b * oh)))
                zoomed = fit_contain(crop, pw, 320, nearest=True)
                dr.rectangle([x0, y_row2, x0 + pw - 1, y_row2 + 27], fill=(12, 14, 20))
                dr.text((x0 + 10, y_row2 + 7), f"AUTO HAND COUNT CHECK: {side_lbl}", fill=(120, 245, 255))
                board.paste(zoomed, (x0, y_row2 + 28))

        board_out = work_dir / f"{code}_board.png"
        board.save(board_out)


        key[code] = {k:c[k] for k in ("id","truth","sha256")}
        form[code] = {"verdict":"", "evidence":""}
    if split == "jacket":
        face_test(work_dir)
    save(run/"private-key.json", key)
    save(work_dir/"review.json", form)
    print(f"Built {len(key)} anonymous boards in {work_dir}")


def face_test(work_dir):
    pack = load(SKILL/"packs/eleanor_story_expand.json")
    root = Path(pack["project_root"])
    char = pack["characters"]["eleanor"]
    sheet = Image.new("RGB",(4*280,2*310),"#202027")
    draw = ImageDraw.Draw(sheet)
    def tile(i,label,src,rect):
        with Image.open(src) as im:
            im = im.convert("RGBA")
        face = im.crop(tuple(round(v*n) for v,n in zip(rect,im.size*2)))
        face = ImageOps.contain(face,(276,280),method=Image.Resampling.NEAREST)
        x,y = (i%4)*280, (i//4)*310
        draw.text((x+6,y+4),label,fill="white")
        sheet.paste(face,(x+(280-face.width)//2,y+22),face)
    tile(0,"HD",root/char["hd_face_master"],char["master_face_crop_norm"])
    for i,expr in enumerate(["warm_smile","smile"],1):
        row,col=char["facial_expressions"][expr]
        rows,cols=char["facial_grid"]
        tile(i,expr,root/char["facial_expression_sheet"],((col+.07)/cols,(row+.07)/rows,(col+.93)/cols,(row+.98)/rows))
    for i,src in enumerate(sorted(work_dir.glob("*_color.png")),3):
        tile(i,src.name,src,(.115,0,.32,.33))
    sheet.save(work_dir/"identity.png")


def score(run):
    key, form = load(run/"private-key.json"), load(run/"blind/review.json")
    if set(key) != set(form):
        raise ValueError("Missing or extra cases")
    counts = {"TP":0,"TN":0,"FP":0,"FN":0}
    for code, case in key.items():
        pred = form[code]["verdict"]
        if pred not in ("PASS","FAIL") or not form[code]["evidence"].strip():
            raise ValueError(f"Incomplete review {code}")
        counts[("T" if case["truth"] == pred else "F") + pred[0].replace("F","N")] += 1
    tp, tn, fp, fn = (counts[k] for k in ("TP","TN","FP","FN"))
    counts["positive_recall"] = tp/(tp+fn) if tp+fn else None
    counts["negative_rejection"] = tn/(tn+fp) if tn+fp else None
    counts["accuracy"] = (counts["TP"]+counts["TN"])/len(key)
    save(run/"results.json", dict(metrics=counts, review=form))
    print(counts)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--check"]:
        print({k:len(v) for k,v in frozen()[0]["sets"].items()})
    elif sys.argv[1:2] == ["--score"]:
        score(Path(sys.argv[2]))
    else:
        build("jacket")
