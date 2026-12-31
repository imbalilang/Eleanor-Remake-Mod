#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Frozen Writer Surface Lock & 3-Scene Canary Regression Gate (v8.2.1 · Lock 3).

Prevents silent prompt-design regressions by locking the exact sha256 fingerprint of:
  1. All active Writer system prompts (`writer_system_prompt_*_v81.md`, `npc_v1.md`)
  2. All standard few-shot packs (`human_fewshot_pack_*.md`)
  3. `run_writer.build_draw_plan` + `COLDCUT_BRIEF_WRAPPER` assembly logic

Any edit to the frozen Writer surface breaks `probe_writer.py --offline` (`WRITER_SURFACE_LOCK_BROKEN`)
until validated by the 3-scene Canary Regression (`--run-canary --update-lock`).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import inspect
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
PROMPTS_DIR = SKILL_DIR / "prompts"
RESOURCES_DIR = SKILL_DIR / "resources"
CANARY_DIR = SKILL_DIR / "examples" / "canary_set"
LOCK_FILE = RESOURCES_DIR / "writer_prompt_lock.json"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import eval_prompt_gate as prompt_gate_mod  # noqa: E402
import eval_p5 as p5mod  # noqa: E402
import run_writer as writer_mod  # noqa: E402

LOCKED_PROMPT_FILES = [
    "prompts/writer_system_prompt_window_steady_v81.md",
    "prompts/writer_system_prompt_window_coldcut_v81.md",
    "prompts/writer_system_prompt_cg_steady_v81.md",
    "prompts/writer_system_prompt_cg_coldcut_v81.md",
    "prompts/writer_system_prompt_window_npc_v1.md",
    "prompts/human_fewshot_pack_v54.md",
    "prompts/human_fewshot_pack_senior_friend_v1.md",
    "prompts/human_fewshot_pack_npc_vanilla_v1.md",
]

CANARY_CASES = [
    ("canary_love_window", "love", "heroine", "canary_love_window.md"),
    ("canary_maid_window", "maid", "heroine", "canary_maid_window.md"),
    ("canary_dual_window", "dual", "senior_friend", "canary_dual_window.md"),
]


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()[:16]


def compute_writer_surface_fingerprint() -> Dict[str, Any]:
    files: Dict[str, str] = {}
    for rel in LOCKED_PROMPT_FILES:
        p = SKILL_DIR / rel
        if not p.exists():
            files[rel] = "MISSING"
        else:
            files[rel] = _sha256_text(p.read_text(encoding="utf-8-sig"))
    composer_blob = (
        inspect.getsource(writer_mod.build_draw_plan)
        + "\n===WRAPPER===\n"
        + str(writer_mod.COLDCUT_BRIEF_WRAPPER)
    )
    return {
        "schema_version": "1.0",
        "files": files,
        "composer_sha256": _sha256_text(composer_blob),
    }


def verify_writer_surface_lock(lock_path: Path = LOCK_FILE) -> Tuple[bool, List[str]]:
    if not lock_path.exists():
        return False, [f"WRITER_SURFACE_LOCK_MISSING: {lock_path} does not exist (run run_canary.py --init-lock)."]
    locked = json.loads(lock_path.read_text(encoding="utf-8-sig"))
    live = compute_writer_surface_fingerprint()
    diffs: List[str] = []
    locked_files = locked.get("files") or {}
    for rel, live_h in live["files"].items():
        exp_h = locked_files.get(rel)
        if exp_h != live_h:
            diffs.append(f"file_changed:{rel} (locked={exp_h}, live={live_h})")
    if locked.get("composer_sha256") != live["composer_sha256"]:
        diffs.append(
            f"composer_changed:run_writer.build_draw_plan (locked={locked.get('composer_sha256')}, live={live['composer_sha256']})"
        )
    if diffs:
        return (
            False,
            [
                "WRITER_SURFACE_LOCK_BROKEN: Frozen Writer prompt/fewshot/composer surface was modified without canary verification: "
                + "; ".join(diffs)
                + ". Run `python scripts/run_canary.py --run-canary --update-lock` to prove zero regression before unlocking."
            ],
        )
    return True, []


def write_lock_file(canary_metrics: Optional[Dict[str, Any]] = None, lock_path: Path = LOCK_FILE) -> Dict[str, Any]:
    fp = compute_writer_surface_fingerprint()
    fp["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fp["pipeline_version"] = "8.2.1"
    if canary_metrics is not None:
        fp["canary_baseline"] = canary_metrics
    elif lock_path.exists():
        prev = json.loads(lock_path.read_text(encoding="utf-8-sig"))
        if "canary_baseline" in prev:
            fp["canary_baseline"] = prev["canary_baseline"]
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps(fp, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return fp


def run_live_canary(*, out_root: Path, baseline_p4: float = 0.42) -> Tuple[bool, Dict[str, Any]]:
    run_id = datetime.now(timezone.utc).strftime("run_%Y%m%d_%H%M%S")
    run_dir = out_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    per_case: List[Dict[str, Any]] = []
    for cid, route, fs, fname in CANARY_CASES:
        brief = CANARY_DIR / fname
        c_out = run_dir / f"out_{cid}"
        cmd = [
            sys.executable, "-B", "-X", "utf8",
            str(SCRIPTS_DIR / "run_writer.py"),
            "--mode", "window", "--route", route, "--scene-id", cid,
            "--brief", str(brief), "--fewshot", fs,
            "--stage", "new", "--draws", "2", "--out", str(c_out),
        ]
        proc = subprocess.run(cmd, check=False)
        sp = c_out / "SUMMARY.json"
        if proc.returncode != 0 or not sp.exists():
            per_case.append({
                "case": cid,
                "ok": False,
                "valid_exec": False,
                "reason": f"EXEC_FAILED(rc={proc.returncode}, has_summary={sp.exists()})",
            })
            continue
        s = json.loads(sp.read_text(encoding="utf-8"))
        draws = s.get("draws") or []
        lanes = {d.get("lane") for d in draws if d.get("lane")}
        valid_lanes = {"lane_a_steady", "lane_b_coldcut"}
        bad_lanes = sorted(lanes - valid_lanes)
        trunc_or_bad = [
            f"D{d.get('draw')}:{d.get('finish_reason')}"
            for d in draws
            if d.get("truncated") or str(d.get("finish_reason") or "").strip().lower() not in ("", "stop", "completed", "end_turn")
        ]
        if len(draws) != 2 or lanes != valid_lanes or bad_lanes or trunc_or_bad or s.get("draw_errors"):
            per_case.append({
                "case": cid,
                "ok": False,
                "valid_exec": False,
                "reason": (
                    f"INCOMPLETE_DRAWS(draws={len(draws)}, lanes={sorted(lanes)}, "
                    f"bad_lanes={bad_lanes}, bad_finish={trunc_or_bad}, errors={len(s.get('draw_errors') or [])})"
                ),
            })
            continue
        best = max(draws, key=lambda d: (d["metrics"].get("p4_dlg") or -1.0))
        m = best["metrics"]
        per_case.append({
            "case": cid,
            "ok": bool(m["hard_redlines_ok"]),
            "valid_exec": True,
            "best_p4": m.get("p4_dlg"),
            "best_ax2": m.get("axis2_rhythm"),
            "best_dx": m.get("dx_dlg"),
            "redlines": m.get("hard_redline_reasons"),
            "jaccard": s.get("cross_lane_jaccard_4gram"),
        })

    p4s = [c["best_p4"] for c in per_case if c.get("valid_exec") and isinstance(c.get("best_p4"), (int, float))]
    ax2s = [c["best_ax2"] for c in per_case if c.get("valid_exec") and isinstance(c.get("best_ax2"), (int, float))]
    mean_p4 = round(sum(p4s) / len(p4s), 4) if p4s else 0.0
    mean_ax2 = round(sum(ax2s) / len(ax2s), 4) if ax2s else 0.0
    all_valid = len(per_case) == len(CANARY_CASES) and all(c.get("valid_exec") for c in per_case)
    all_red_ok = all_valid and all(c.get("ok") for c in per_case)
    passed = all_red_ok and (mean_p4 >= baseline_p4 - 0.02) and (mean_ax2 >= 0.65)
    metrics = {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "passed": passed,
        "all_valid_exec": all_valid,
        "mean_best_p4": mean_p4,
        "mean_best_ax2": mean_ax2,
        "baseline_p4_floor": round(baseline_p4 - 0.02, 4),
        "all_redlines_ok": all_red_ok,
        "cases": per_case,
    }
    return passed, metrics


def offline_self_test() -> bool:
    eng = p5mod.get_frozen_p4_engine()
    # 1. Verify all 3 canary briefs exist and pass the strict v1.3 L0 final-payload gate
    for cid, _, fs, fname in CANARY_CASES:
        p = CANARY_DIR / fname
        assert p.exists(), f"Missing canary brief: {p}"
        fs_p = prompt_gate_mod.resolve_fewshot_spec(fs)
        res = prompt_gate_mod.evaluate_prompt_bundle(
            mode="window",
            brief_text=p.read_text(encoding="utf-8-sig"),
            fewshot_text=fs_p.read_text(encoding="utf-8-sig"),
            fewshot_path=fs_p,
            eng=eng,
        )
        assert res["passed"], f"Canary brief {cid} failed L0: {res['hard_redlines']}"
        assert res["non_fewshot_cjk"] <= 350 and res["total_neg_rule_count"] <= 3, (cid, res)

    # 2. Verify live writer surface matches locked file (and tamper detection works!)
    ok, errs = verify_writer_surface_lock()
    assert ok, errs
    with tempfile.TemporaryDirectory(prefix="gdp_lock_test_") as td:
        tampered = Path(td) / "tampered_lock.json"
        fp = compute_writer_surface_fingerprint()
        fp["composer_sha256"] = "0000000000000000"
        tampered.write_text(json.dumps(fp), encoding="utf-8")
        ok_t, errs_t = verify_writer_surface_lock(tampered)
        assert not ok_t and any("WRITER_SURFACE_LOCK_BROKEN" in e for e in errs_t), errs_t
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Frozen Writer Surface Lock & 3-Scene Canary Regression Gate (v8.2.1)")
    ap.add_argument("--verify-lock", action="store_true", help="Verify frozen Writer prompts & composer match lock file")
    ap.add_argument("--init-lock", action="store_true", help="Initialize lock file from current verified Writer surface")
    ap.add_argument("--force", action="store_true", help="Allow --init-lock to overwrite an existing lock file")
    ap.add_argument("--run-canary", action="store_true", help="Run live 3-scene Canary regression (6 draws)")
    ap.add_argument("--update-lock", action="store_true", help="Update lock file ONLY if --run-canary passes")
    ap.add_argument("--out", type=Path, default=None, help="Output directory for live canary runs")
    ap.add_argument("--offline-self-test", action="store_true")
    args = ap.parse_args()

    if args.offline_self_test:
        offline_self_test()
        print("OK run_canary offline self-test passed.")
        return 0
    if args.init_lock:
        if LOCK_FILE.exists() and not args.force:
            print(
                f"REFUSED: {LOCK_FILE} already exists. Use --run-canary --update-lock (or pass --force explicitly).",
                file=sys.stderr,
            )
            return 2
        fp = write_lock_file()
        print(f"OK initialized {LOCK_FILE} (files={len(fp['files'])}, composer={fp['composer_sha256']})")
        return 0
    if args.run_canary:
        out_dir = args.out or Path(tempfile.mkdtemp(prefix="gdp_canary_"))
        base_p4 = 0.42
        if LOCK_FILE.exists():
            prev = json.loads(LOCK_FILE.read_text(encoding="utf-8-sig"))
            base_p4 = float((prev.get("canary_baseline") or {}).get("mean_best_p4", 0.42))
        passed, metrics = run_live_canary(out_root=out_dir, baseline_p4=base_p4)
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
        if passed and args.update_lock:
            write_lock_file(canary_metrics=metrics)
            print(f"CANARY PASSED -> updated {LOCK_FILE}")
        return 0 if passed else 6
    ok, errs = verify_writer_surface_lock()
    if ok:
        print(f"OK writer surface lock verified ({LOCK_FILE}).")
        return 0
    for e in errs:
        print(e, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
