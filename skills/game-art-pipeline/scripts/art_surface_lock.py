#!/usr/bin/env python3
"""Frozen Art Prompt & Review Surface Lock + Canary Unlock Gate (v3.0.0).

Migrated from game-dialogue-pipeline/scripts/run_canary.py:
Locks the exact SHA-256 fingerprint of:
  1. Skill review & prompt templates (`prompts/stage_templates.md`, `references/review.md`)
  2. Generation & cold/final review surface functions when project tools/ are present:
     - `cg_recipe.contract`, `cg_recipe.edit_prompt`, `cg_recipe.STYLE_PROMPT`
     - `cg_cold.QUESTIONS`, `cg_cold.evaluate`
     - `cg_review.RUBRIC_GUIDE`, `cg_review.assessment`

Any unauthorized modification breaks `--verify-lock` (`ART_SURFACE_LOCK_BROKEN`) until
validated with a benchmark canary score report (`--update-lock --canary-report <results.json>`).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import inspect
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
RESOURCES_DIR = SKILL_DIR / "resources"
LOCK_FILE = RESOURCES_DIR / "art_surface_lock.json"

LOCKED_SKILL_FILES = (
    "prompts/stage_templates.md",
    "references/review.md",
)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()[:16]


def _find_project_tools() -> Path | None:
    # Project layout: <repo>/skills/game-art-pipeline/scripts/art_surface_lock.py -> <repo>/tools
    cand = SKILL_DIR.parents[1] / "tools"
    if (cand / "cg_recipe.py").is_file():
        return cand
    pack_p = SKILL_DIR / "packs" / "eleanor_story_expand.json"
    if pack_p.is_file():
        try:
            root = Path(json.loads(pack_p.read_text(encoding="utf-8-sig"))["project_root"])
            if (root / "tools" / "cg_recipe.py").is_file():
                return root / "tools"
        except Exception:
            pass
    return None


def compute_art_surface_fingerprint() -> dict[str, Any]:
    files: dict[str, str] = {}
    for rel in LOCKED_SKILL_FILES:
        p = SKILL_DIR / rel
        files[rel] = _sha256_text(p.read_text(encoding="utf-8-sig")) if p.is_file() else "MISSING"

    code_hashes: dict[str, str] = {}
    tools_dir = _find_project_tools()
    if tools_dir is not None:
        if str(tools_dir) not in sys.path:
            sys.path.insert(0, str(tools_dir))
        import cg_cold
        import cg_recipe
        import cg_review

        code_hashes["cg_recipe.generation_surface"] = _sha256_text(
            inspect.getsource(cg_recipe.contract)
            + "\n===EDIT===\n"
            + inspect.getsource(cg_recipe.edit_prompt)
            + "\n===STYLE===\n"
            + str(cg_recipe.STYLE_PROMPT)
        )
        code_hashes["cg_cold.rubric_surface"] = _sha256_text(
            json.dumps(cg_cold.QUESTIONS, sort_keys=True, ensure_ascii=False)
            + "\n===EVAL===\n"
            + inspect.getsource(cg_cold.evaluate)
        )
        code_hashes["cg_review.rubric_surface"] = _sha256_text(
            json.dumps(cg_review.RUBRIC_GUIDE, sort_keys=True, ensure_ascii=False)
            + "\n===ASSESS===\n"
            + inspect.getsource(cg_review.assessment)
        )

    return {
        "schema_version": "1.0",
        "pipeline_version": "v3.0.0",
        "files": files,
        "code": code_hashes,
    }


def verify_art_surface_lock(lock_path: Path = LOCK_FILE) -> tuple[bool, list[str]]:
    if not lock_path.is_file():
        return False, [f"ART_SURFACE_LOCK_MISSING: {lock_path} does not exist (run art_surface_lock.py --init-lock)."]
    locked = json.loads(lock_path.read_text(encoding="utf-8-sig"))
    live = compute_art_surface_fingerprint()
    diffs: list[str] = []
    for rel, live_h in live["files"].items():
        exp_h = (locked.get("files") or {}).get(rel)
        if exp_h != live_h:
            diffs.append(f"file_changed:{rel} (locked={exp_h}, live={live_h})")
    if live["code"] and locked.get("code"):
        for key, live_h in live["code"].items():
            exp_h = locked["code"].get(key)
            if exp_h != live_h:
                diffs.append(f"code_changed:{key} (locked={exp_h}, live={live_h})")
    if diffs:
        return (
            False,
            [
                "ART_SURFACE_LOCK_BROKEN: Frozen art prompt/rubric surface was modified without canary verification: "
                + "; ".join(diffs)
                + ". Run offline benchmark calibration (`benchmark.py`) and update via `art_surface_lock.py --update-lock --canary-report <results.json>`."
            ],
        )
    return True, []


def _validate_canary_report(report_path: Path, prev_lock: dict[str, Any] | None) -> dict[str, Any]:
    data = json.loads(report_path.read_text(encoding="utf-8-sig"))
    metrics = data.get("metrics") or {}
    rec = metrics.get("positive_recall")
    rej = metrics.get("negative_rejection")
    if rec is None or rej is None:
        raise ValueError("Canary report missing positive_recall / negative_rejection metrics")
    prev_m = (prev_lock or {}).get("canary_baseline") or {}
    min_rec = max(0.75, float(prev_m.get("positive_recall", 0.75)) - 0.05)
    min_rej = max(0.75, float(prev_m.get("negative_rejection", 0.75)) - 0.05)
    if float(rec) < min_rec or float(rej) < min_rej:
        raise ValueError(
            f"Canary regression blocked unlock: recall={rec:.3f} (floor {min_rec:.3f}), "
            f"rejection={rej:.3f} (floor {min_rej:.3f})"
        )
    return {
        "report": report_path.as_posix(),
        "positive_recall": round(float(rec), 4),
        "negative_rejection": round(float(rej), 4),
        "accuracy": round(float(metrics.get("accuracy", 0.0)), 4),
    }


def write_lock_file(canary_metrics: dict[str, Any] | None = None, lock_path: Path = LOCK_FILE) -> dict[str, Any]:
    fp = compute_art_surface_fingerprint()
    fp["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if canary_metrics is not None:
        fp["canary_baseline"] = canary_metrics
    elif lock_path.is_file():
        prev = json.loads(lock_path.read_text(encoding="utf-8-sig"))
        if "canary_baseline" in prev:
            fp["canary_baseline"] = prev["canary_baseline"]
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps(fp, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return fp


def offline_self_test() -> bool:
    ok, errs = verify_art_surface_lock()
    assert ok, errs
    with tempfile.TemporaryDirectory(prefix="gap_lock_test_") as td:
        tampered = Path(td) / "tampered_lock.json"
        fp = compute_art_surface_fingerprint()
        fp["files"][LOCKED_SKILL_FILES[0]] = "0000000000000000"
        tampered.write_text(json.dumps(fp), encoding="utf-8")
        ok_t, errs_t = verify_art_surface_lock(tampered)
        assert not ok_t and any("ART_SURFACE_LOCK_BROKEN" in e for e in errs_t), errs_t
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify-lock", action="store_true")
    ap.add_argument("--init-lock", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--update-lock", action="store_true")
    ap.add_argument("--canary-report", type=Path, default=None)
    ap.add_argument("--offline-self-test", action="store_true")
    args = ap.parse_args()

    if args.offline_self_test:
        offline_self_test()
        print("OK art_surface_lock offline self-test passed.")
        return 0
    if args.init_lock:
        if LOCK_FILE.is_file() and not args.force:
            print(f"REFUSED: {LOCK_FILE} already exists. Use --update-lock --canary-report (or --force).", file=sys.stderr)
            return 2
        fp = write_lock_file()
        print(f"OK initialized {LOCK_FILE} (files={len(fp['files'])}, code={len(fp['code'])})")
        return 0
    if args.update_lock:
        if not args.canary_report or not args.canary_report.is_file():
            print("REFUSED: --update-lock requires a valid --canary-report <benchmark results.json>.", file=sys.stderr)
            return 2
        prev = json.loads(LOCK_FILE.read_text(encoding="utf-8-sig")) if LOCK_FILE.is_file() else None
        cm = _validate_canary_report(args.canary_report, prev)
        fp = write_lock_file(canary_metrics=cm)
        print(f"OK canary passed -> updated {LOCK_FILE} ({cm})")
        return 0

    ok, errs = verify_art_surface_lock()
    if ok:
        print(f"OK art surface lock verified ({LOCK_FILE}).")
        return 0
    for e in errs:
        print(e, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
