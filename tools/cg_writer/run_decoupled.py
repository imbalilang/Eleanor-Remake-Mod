#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Decoupled Two-Track Multi-CG Writer (v6.2).

Fixes the multi-CG quality drop diagnosed in 2026-12-17 18-draw ablation:
  1. Never mixes window (v5.4) and theatre (v6.2) into one API request.
  2. Never dumps 3,500-char legacy cast encyclopedias into the theatre pass.
  3. Never splits intimate theatre into 6-8 line per-CG segments.
  4. Never burdens the writer with **切图** syntax or visual prop checklists:
     - continuous_mode_d (e.g., maid_night_encore): 1-sentence implicit physical arc -> post-hoc cut injection.
     - showcase_mode_c (e.g., maid_night_costume): Frame-1-only blind master draft -> post-hoc branch/merge grafting.

Offline preview (0 cost):
  python -B -X utf8 tools/cg_writer/run_decoupled.py --chapter maid_night_encore_decoupled --stage theatre --out dist/preview_encore
Live draw (2 draws, concurrency=2):
  python -B -X utf8 tools/cg_writer/run_decoupled.py --chapter maid_night_encore_decoupled --stage theatre --out dist/run_encore --send
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def resolve_skill_dir() -> Path:
    candidates = []
    if os.getenv("GAME_DIALOGUE_SKILL"):
        candidates.append(Path(os.environ["GAME_DIALOGUE_SKILL"]))
    candidates.append(ROOT / "skills" / "game-dialogue-pipeline")
    candidates.append(Path.home() / ".agents" / "skills" / "game-dialogue-pipeline")
    candidates.append(Path.home() / ".gemini" / "config" / "skills" / "game-dialogue-pipeline")
    for p in candidates:
        if (p / "scripts" / "run_writer.py").exists():
            return p
    raise FileNotFoundError("Could not locate game-dialogue-pipeline skill directory.")


SKILL = resolve_skill_dir()
if str(SKILL / "scripts") not in sys.path:
    sys.path.insert(0, str(SKILL / "scripts"))

import eval_p5 as ep  # noqa: E402
import run_writer as writer  # noqa: E402

MODEL = os.getenv("WRITER_MODEL", writer.DEFAULT_MODEL)
CAP = 8000
SLOTS = ("A", "B")


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig").strip()


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_stage_prompts(cfg: dict, stage: str) -> Tuple[str, str]:
    fewshot = read(SKILL / "prompts" / "human_fewshot_pack_v54.md")
    if stage == "window":
        system = read(SKILL / "prompts" / "writer_system_prompt_window_v54.md")
        cast = read(HERE / "context" / cfg["cast"])
        user = "\n\n".join([cast, fewshot, "【本晚窗口戏】\n" + cfg["window_brief"]])
        return system, user
    if stage == "theatre":
        # Pure v6.2 zero-cut-syntax prompt + fewshot + minimal brief ONLY (zero legacy cast dump)
        system = read(SKILL / "prompts" / "writer_system_prompt_cg_theatre_v61.md")
        user = "\n\n".join([fewshot, cfg["theatre_brief"]])
        return system, user
    raise ValueError(f"Unsupported stage: {stage}")


def prepare_stage(out: Path, cfg: dict, stage: str) -> Tuple[str, str]:
    system, user = build_stage_prompts(cfg, stage)
    stage_dir = out / stage
    stage_dir.mkdir(parents=True, exist_ok=False)
    (stage_dir / "chapter.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (stage_dir / "system.md").write_text(system + "\n", encoding="utf-8")
    (stage_dir / "user.md").write_text(user + "\n", encoding="utf-8")
    req = {
        "scene": cfg["id"],
        "stage": stage,
        "multi_cg_track": cfg.get("multi_cg_track", "continuous_mode_d"),
        "model": MODEL,
        "api": os.getenv("WRITER_API_STYLE", "responses"),
        "max_output_tokens": CAP,
        "system_sha256": digest_bytes((stage_dir / "system.md").read_bytes()),
        "user_sha256": digest_bytes((stage_dir / "user.md").read_bytes()),
        "slots": list(SLOTS),
    }
    (stage_dir / "request.json").write_text(json.dumps(req, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[{cfg['id']}:{stage}] track={req['multi_cg_track']} sys={len(system)}c user={len(user)}c -> {stage_dir}")
    return system, user


def run_stage_draws(
    out: Path,
    cfg: dict,
    stage: str,
    inputs: Tuple[str, str],
    *,
    min_p4: float = 0.45,
    gold_p4: float = 0.55,
    min_p5: float = 0.58,
    min_ax2: float = 0.55,
    max_draws: int = 4,
) -> Dict[str, dict]:
    """[DEPRECATED legacy adapter] Use skills/game-dialogue-pipeline/scripts/run_writer.py (v8.1.1) for production."""
    stage_dir = out / stage
    system, user = inputs
    api_style = os.getenv("WRITER_API_STYLE", "responses")
    client = writer.build_client()
    eng = ep.get_frozen_p4_engine()
    mode = "window" if stage == "window" else "cg-theatre"
    scores: Dict[str, dict] = {}
    capped_draws = max(1, min(2, max_draws))
    slot_names = [chr(ord("A") + i) for i in range(capped_draws)]
    print(
        "[DEPRECATED] tools/cg_writer/run_decoupled.py is a legacy adapter; "
        "prefer skills/game-dialogue-pipeline/scripts/run_writer.py (--preset-mode dual, L0 gate, ledger & L2 QA). "
        f"Enforcing v8.1 2-draw round cap ({capped_draws} draw(s)).",
        flush=True,
    )

    for idx, slot in enumerate(slot_names):
        slot_dir = stage_dir / slot
        slot_dir.mkdir()
        raw, elapsed = writer.call_writer(
            client, system, user, model=MODEL, api_style=api_style, tag=f"{cfg['id']}_{stage}_{slot}"
        )
        cleaned = writer.spot_clean(raw)
        (slot_dir / "raw.txt").write_text(raw + "\n", encoding="utf-8")
        (slot_dir / "clean.txt").write_text(cleaned + "\n", encoding="utf-8")
        recs, meta = ep.parse_script_text(cleaned, f"{cfg['id']}_{stage}_{slot}")
        m = ep.score_p5_scene(
            eng, recs, route=cfg["route"], mode=mode,
            forbidden_words=cfg.get("forbidden", []),
            max_total_lines=48, choice_labels=meta["choice_labels"],
            unparsed_lines=meta.get("unparsed_lines"),
        )
        gate = ep.check_static_production_gate(
            m, min_p4_dlg=min_p4, gold_p4_dlg=gold_p4, min_p5=min_p5, min_ax2=min_ax2
        )
        scores[slot] = {"elapsed_s": elapsed, "metrics": m, "static_gate": gate}
        p4_disp = f"{m['p4_dlg']:.3f}" if m.get("p4_dlg") is not None else "REFUSED"
        print(
            f"  <- [{slot}] {elapsed}s | {gate['verdict']} | P5={m['p5']:.3f} Ax2={m['axis2_rhythm']:.3f} "
            f"P4_dlg={p4_disp} dx={m['dx_dlg']:+.3f} | "
            f"L={m['lines']} AIb={m['aibot_hits']} o32={m['over32']} blk={gate['block_reasons']}",
            flush=True,
        )
        if idx >= 1 and any(v["static_gate"]["passed"] for v in scores.values()):
            break

    any_passed = any(v["static_gate"]["passed"] for v in scores.values())
    (stage_dir / "scores.json").write_text(
        json.dumps({"passed": any_passed, "verdict": "PASS" if any_passed else "NO_PASS", "slots": scores}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if stage == "theatre":
        if any_passed:
            print("NEXT: Run Layer-2 eval_macro_qa.py + cold-read the passing clean.txt, then inject **切图** directives with:")
            print(f"  python \"{SKILL / 'scripts' / 'insert_cg_cuts.py'}\" --in <clean.txt> --out <final.txt> --after ... --before ...")
        else:
            print("VERDICT: NO_PASS — all draws failed static gate; DO NOT inject **切图** or ship any draft.")
    return scores


def main() -> int:
    ap = argparse.ArgumentParser(description="Decoupled Two-Track Multi-CG Writer (v6.2)")
    ap.add_argument("--chapter", required=True, help="JSON basename in tools/cg_writer/chapters/ (e.g. maid_night_encore_decoupled)")
    ap.add_argument("--stage", choices=("window", "theatre", "both"), default="theatre")
    ap.add_argument("--out", required=True, type=Path, help="New output directory")
    ap.add_argument("--min-p4", type=float, default=0.45, help="Static production min P4_dlg (default: 0.45; strict: 0.55)")
    ap.add_argument("--gold-p4", type=float, default=0.55, help="Static production gold P4_dlg (default: 0.55)")
    ap.add_argument("--min-p5", type=float, default=0.58, help="Static production min P5 (default: 0.58)")
    ap.add_argument("--min-ax2", type=float, default=0.55, help="Static production min Axis2 (default: 0.55)")
    ap.add_argument("--max-draws", type=int, default=4, help="Max draws before picking best (auto-stops after 2+ draws on pass)")
    ap.add_argument("--send", action="store_true", help="Actually call OpenRouter API (otherwise offline preview only)")
    args = ap.parse_args()

    cfg_path = HERE / "chapters" / (args.chapter if args.chapter.endswith(".json") else args.chapter + ".json")
    cfg = json.loads(read(cfg_path))
    stages = ("window", "theatre") if args.stage == "both" else (args.stage,)
    if args.send:
        print(
            "[DEPRECATED/BLOCKED] tools/cg_writer/run_decoupled.py --send is retired (P1-04). "
            "Use skills/game-dialogue-pipeline/scripts/run_writer.py (with L0 gate, ledger, dual-lane & Multimodal L2 QA) instead; "
            "omit --send to generate offline preview inputs only.",
            file=sys.stderr,
        )
        return 2
    for st in stages:
        prepare_stage(args.out, cfg, st)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
