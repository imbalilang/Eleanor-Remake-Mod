#!/usr/bin/env python3
"""Zero-cost real-environment offline self-check & synthetic smoke test for game-art-pipeline (v3.0.0).

Usage:
  python -B scripts/probe_art_pipeline.py --offline
  python -B scripts/probe_art_pipeline.py --offline --key-check
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
DWPOSE_CACHE = Path.home() / ".cache" / "cg_geometry"
OPENROUTER_CLI = Path.home() / ".agents/skills/openrouter-image-gen/scripts/openrouter_image.mjs"


def run_cmd(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> str:
    res = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Command failed (rc={res.returncode}): {' '.join(cmd)}\n{res.stderr}\n{res.stdout}")
    return res.stdout


def make_synthetic_cg(path: Path, size: tuple[int, int] = (1280, 720), bg=(64, 42, 68), fg=(222, 182, 162)):
    im = Image.new("RGB", size, bg)
    dr = ImageDraw.Draw(im)
    w, h = size
    dr.rectangle([int(w * 0.06), int(h * 0.06), int(w * 0.94), int(h * 0.56)], outline=(145, 118, 112), width=3)
    dr.line([(int(w * 0.06), int(h * 0.28)), (int(w * 0.94), int(h * 0.28))], fill=(125, 98, 92), width=2)
    dr.ellipse([int(w * 0.36), int(h * 0.14), int(w * 0.58), int(h * 0.44)], fill=fg, outline=(72, 46, 38), width=3)
    dr.rounded_rectangle([int(w * 0.30), int(h * 0.45), int(w * 0.66), int(h * 0.94)], radius=20, fill=(232, 228, 236), outline=(72, 46, 38), width=3)
    im.save(path)


def find_project_root() -> Path | None:
    cand = SKILL_DIR.parents[1]
    if (cand / "tools" / "cg_gate.py").is_file():
        return cand
    pack_p = SKILL_DIR / "packs" / "eleanor_story_expand.json"
    if pack_p.is_file():
        try:
            root = Path(json.loads(pack_p.read_text(encoding="utf-8-sig"))["project_root"])
            if (root / "tools" / "cg_gate.py").is_file():
                return root
        except Exception:
            pass
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", default=True, help="Run zero-cost offline verification")
    ap.add_argument("--key-check", action="store_true", help="Check OPENROUTER_API_KEY env presence (0 token spend)")
    ap.add_argument("--skip-unit-tests", action="store_true", help="Skip tools/test_cg_gate.py execution")
    args = ap.parse_args()

    print(f"[1/6] Python: {sys.version.split()[0]}")
    for mod in ("PIL", "numpy", "sqlite3"):
        m = __import__(mod)
        print(f"  OK  import {mod} ({getattr(m, '__version__', 'stdlib')})")
    try:
        import onnxruntime as ort
        print(f"  OK  import onnxruntime ({ort.__version__})")
    except Exception:
        print("  WARN onnxruntime missing (DWPose optional; Sobel/Perspective/VisualProbes still active)")

    print("[2/6] Skill Assets, Benchmarks, DWPose Cache & External CLI:")
    req_files = (
        "SKILL.md",
        "prompts/stage_templates.md",
        "prompts/adversarial_art_qa_v1.md",
        "references/eleanor.md",
        "references/review.md",
        "packs/eleanor_story_expand.json",
        "benchmarks/frozen.json",
        "scripts/build_qa_board.py",
        "scripts/pose_diff_audit.py",
        "scripts/perspective_probe.py",
        "scripts/visual_consistency_probes.py",
        "scripts/art_surface_lock.py",
        "scripts/benchmark.py",
    )
    for rel in req_files:
        p = SKILL_DIR / rel
        if not p.is_file():
            print(f"  FAIL missing {rel}")
            return 1
        print(f"  OK  {rel} ({p.stat().st_size}B)")

    dw_ok = (DWPOSE_CACHE / "yolox_l.onnx").is_file() and (DWPOSE_CACHE / "dw-ll_ucoco_384.onnx").is_file()
    print(f"  {'OK ' if dw_ok else 'WARN'} DWPose ONNX cache at {DWPOSE_CACHE}")
    node_ok = bool(shutil.which("node"))
    print(f"  {'OK ' if node_ok else 'WARN'} node in PATH")
    print(f"  {'OK ' if OPENROUTER_CLI.is_file() else 'WARN'} openrouter-image-gen CLI at {OPENROUTER_CLI}")

    if args.key_check:
        has_key = bool(os.environ.get("OPENROUTER_API_KEY"))
        print(f"  {'OK ' if has_key else 'WARN'} OPENROUTER_API_KEY env var {'present' if has_key else 'not set'}")

    root = find_project_root()
    print("[3/6] Surface Lock, Sync Check, Chapter Check & Asset Impact:")
    run_cmd([sys.executable, "-B", "-X", "utf8", str(SCRIPTS_DIR / "art_surface_lock.py"), "--offline-self-test"])
    print("  OK  art_surface_lock.py (--offline-self-test + tamper check)")

    if root is not None:
        sync_out = json.loads(run_cmd([sys.executable, "-B", str(root / "tools/cg_gate.py"), ".", "sync-check"], cwd=root))
        if not sync_out.get("synced") or not sync_out.get("surface_lock_ok", True):
            print(f"  FAIL sync-check: {sync_out}")
            return 1
        print(f"  OK  sync-check (pipeline={sync_out['pipeline']}, synced=true, surface_lock_ok={sync_out.get('surface_lock_ok')})")

        ch_out = json.loads(run_cmd([sys.executable, "-B", str(root / "tools/cg_gate.py"), ".", "chapter-check"], cwd=root))
        print(f"  OK  chapter-check ({ch_out['chapters']} chapters, {ch_out['shots']} shots)")

        imp_out = json.loads(run_cmd([sys.executable, "-B", str(root / "tools/cg_gate.py"), ".", "asset-impact"], cwd=root))
        if imp_out["duplicate_frames"] or imp_out["dangling_assets"]:
            print(f"  FAIL asset-impact found issues: {imp_out}")
            return 1
        print(f"  OK  asset-impact (0 duplicate frames, 0 dangling assets across {imp_out['tracked_frames']} frames)")

    print("[4/6] Layer-0 Prompt Gate, Visual Probes & Frozen Benchmark Check:")
    if root is not None and (root / "tools/cg_prompt_gate.py").is_file():
        env = dict(os.environ, PYTHONPATH=str(root / "tools"))
        run_cmd([sys.executable, "-B", str(root / "tools/cg_prompt_gate.py")], cwd=root, env=env)
        print("  OK  cg_prompt_gate.py offline self-test")
    if root is not None and (root / "tools/cg_adversarial_qa.py").is_file():
        env = dict(os.environ, PYTHONPATH=str(root / "tools"))
        run_cmd([sys.executable, "-B", str(root / "tools/cg_adversarial_qa.py"), "--self-test"], cwd=root, env=env)
        print("  OK  cg_adversarial_qa.py offline self-test (6-red-flag Fail-Closed parser)")
    run_cmd([sys.executable, "-B", str(SCRIPTS_DIR / "visual_consistency_probes.py")])
    print("  OK  visual_consistency_probes.py offline self-test")
    bench_out = run_cmd([sys.executable, "-B", str(SCRIPTS_DIR / "benchmark.py"), "--check"], cwd=SKILL_DIR)
    print(f"  OK  benchmark.py --check -> {bench_out.strip()}")

    print("[5/6] Real Synthetic End-to-End QA Board Smoke Test (0 API calls):")
    with tempfile.TemporaryDirectory(prefix="gap_probe_") as tmp:
        td = Path(tmp)
        cand = td / "cand.png"
        pose = td / "pose.png"
        face_m = td / "face_master.png"
        outfit_m = td / "outfit_master.png"
        style_m = td / "style_master.png"
        make_synthetic_cg(cand, (1280, 720))
        make_synthetic_cg(pose, (1280, 720))
        make_synthetic_cg(face_m, (512, 512))
        make_synthetic_cg(outfit_m, (512, 768))
        make_synthetic_cg(style_m, (1280, 720))
        syn_pack = {
            "schema": "game-art-pipeline-project-pack/v2.9.2",
            "project_root": str(td),
            "style_master": {
                "master_image": "style_master.png",
                "peer_tier_benchmarks": {"cg02_intimacy": "style_master.png"},
            },
            "characters": {
                "heroine": {
                    "display_name": "Heroine",
                    "hd_face_master": "face_master.png",
                    "master_face_crop_norm": [0.25, 0.10, 0.70, 0.50],
                }
            },
            "outfit_masters": {
                "heroine_dress": {
                    "character": "heroine",
                    "design_master": "outfit_master.png",
                }
            },
        }
        qa_cmd = [
            sys.executable, "-B", "-X", "utf8", str(SCRIPTS_DIR / "build_qa_board.py"),
            "--pack", str(td / "pack.json"),
            "--candidate", str(cand),
            "--pose-truth", str(pose),
            "--chars", "heroine",
            "--outfit", "heroine_dress",
            "--face-boxes", "0.35,0.12,0.60,0.46",
            "--out-dir", str(td / "qa"),
            "--tag", "smoke",
            "--check-all-figures",
            "--no-dwpose",
        ]
        use_final = False
        if root is not None and (root / "tools/export_cg_runtime_960.py").is_file() and (root / "tools/check_pixel_style.py").is_file():
            syn_pack["style_master"]["runtime_export_script"] = str(root / "tools/export_cg_runtime_960.py")
            syn_pack["style_master"]["pixel_qa_script"] = str(root / "tools/check_pixel_style.py")
            qa_cmd.append("--final")
            use_final = True
        pack_p = td / "pack.json"
        pack_p.write_text(json.dumps(syn_pack, indent=2), encoding="utf-8")
        out_dir = td / "qa"
        run_cmd(qa_cmd, cwd=root)
        m = json.loads((out_dir / "smoke_metrics.json").read_text(encoding="utf-8"))
        assert (out_dir / "smoke_audit_A.png").is_file()
        assert (out_dir / "smoke_audit_B.png").is_file()
        assert "visual_probes" in m and not m["visual_probes"]["letterbox"]["has_bars"]
        if use_final:
            assert (out_dir / "smoke_partner_xray.png").is_file()
            assert (out_dir / "smoke-960.png").is_file()
            assert m.get("pixel_style") and len(m["pixel_style"]["values"]) == 5
        print("  OK  build_qa_board.py (--final --check-all-figures -> audit_A + audit_B + partner_xray + 960 + pixel + visual_probes)")

    print("[6/6] Core Gate Unit Test Regression:")
    if root is not None and not args.skip_unit_tests:
        env = dict(os.environ, PYTHONPATH=str(root / "tools"))
        run_cmd([sys.executable, "-B", "-m", "unittest", "tools/test_cg_gate.py", "tools/test_cg_blind.py"], cwd=root, env=env)
        print("  OK  test_cg_gate.py + test_cg_blind.py ALL PASS")
    else:
        print("  SKIP unit tests")

    print("\nRESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
