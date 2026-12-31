#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Migration & Environment Self-Check for game-dialogue-pipeline.

Usage:
  python scripts/probe_writer.py --offline      # Zero API calls: verify deps, prompts, frozen P4 & examples
  python scripts/probe_writer.py --key-check    # Also verify OPENROUTER_API_KEY auth (zero token spend)
  python scripts/probe_writer.py --live-ping    # Send a tiny 10-token ping to verify WRITER_MODEL responds
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "google/gemini-4-argon"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def check_offline() -> bool:
    ok = True
    print(f"[1/4] Python: {sys.version.split()[0]}")
    for mod in ("numpy", "openai"):
        try:
            __import__(mod)
            print(f"  OK  import {mod}")
        except ImportError as ex:
            print(f"  FAIL import {mod}: {ex} (run: pip install -r requirements.txt)")
            ok = False

    print("[2/4] Prompts & Frozen Model:")
    required = [
        SKILL_DIR / "prompts" / "architect_system_prompt_v1.md",
        SKILL_DIR / "prompts" / "writer_system_prompt_window_steady_v81.md",
        SKILL_DIR / "prompts" / "writer_system_prompt_window_coldcut_v81.md",
        SKILL_DIR / "prompts" / "writer_system_prompt_cg_steady_v81.md",
        SKILL_DIR / "prompts" / "writer_system_prompt_cg_coldcut_v81.md",
        SKILL_DIR / "prompts" / "writer_system_prompt_cg_dialogue_steady_v1.md",
        SKILL_DIR / "prompts" / "writer_system_prompt_cg_dialogue_coldcut_v1.md",
        SKILL_DIR / "prompts" / "writer_system_prompt_window_v54.md",
        SKILL_DIR / "prompts" / "writer_system_prompt_cg_theatre_v61.md",
        SKILL_DIR / "prompts" / "human_fewshot_pack_v54.md",
        SKILL_DIR / "prompts" / "human_fewshot_pack_senior_friend_v1.md",
        SKILL_DIR / "prompts" / "human_fewshot_pack_npc_vanilla_v1.md",
        SKILL_DIR / "prompts" / "qa_macro_v2.md",
        SKILL_DIR / "prompts" / "adversarial_multimodal_critic_v1.md",
        SKILL_DIR / "prompts" / "qa_character_card_template.md",
        SKILL_DIR / "prompts" / "state_facts_template.json",
        SKILL_DIR / "resources" / "writer_prompt_lock.json",
        SKILL_DIR / "examples" / "qa_character_card_eleanor.md",
        SKILL_DIR / "resources" / "p4_frozen_v3.json",
    ]
    for p in required:
        if p.exists() and p.stat().st_size > 0:
            sha = hashlib.sha256(p.read_bytes()).hexdigest()[:12]
            print(f"  OK  {p.relative_to(SKILL_DIR)} ({p.stat().st_size}B, sha256={sha})")
        else:
            print(f"  FAIL missing {p.relative_to(SKILL_DIR)}")
            ok = False

    if not ok:
        return False

    print("[3/4] Loading standalone frozen P4/P5 engine, Architect linter, Writer & Layer-2 macro QA:")
    import _llm_client as llm_mod
    import apply_surgical_fix as fix_mod
    import eval_p5 as p5mod
    import eval_macro_qa as macro_qa_mod
    import eval_prompt_gate as prompt_gate_mod
    import insert_cg_cuts as cut_mod  # noqa: F401
    import run_architect as arch_mod
    import run_canary as canary_mod
    import run_writer as writer_mod  # noqa: F401
    import story_state_facts as state_facts_mod

    eng = p5mod.get_frozen_p4_engine()
    llm_mod.offline_self_test()
    p5mod.offline_self_test()
    cut_mod.offline_self_test()
    state_facts_mod.offline_self_test()
    macro_qa_mod.offline_self_test()
    fix_mod.offline_self_test()
    arch_mod.offline_self_test()
    prompt_gate_mod.offline_self_test()
    writer_mod.offline_self_test()
    canary_mod.offline_self_test()
    print(f"  OK  P4 version={eng.manifest.get('version')} folds={sorted(eng.route_models.keys())} | shared LLM client + P5/Pareto + CG cut injector + state-facts + prompt gate(v1.3) + architect(brief-batch) + fail-closed QA + surgical-fix + writer surface lock + canary OK")

    print("[4/4] Offline parser & redline smoke test on bundled format fixtures (not production-gate samples):")
    for fname, mode in [("sample_window_v54.txt", "window"), ("sample_cg_theatre_v61.txt", "cg-theatre")]:
        ep = SKILL_DIR / "examples" / fname
        if not ep.exists():
            print(f"  WARN missing example {fname}")
            continue
        recs, meta = p5mod.parse_script_text(ep.read_text(encoding="utf-8-sig"), ep.stem)
        m = p5mod.score_p5_scene(
            eng, recs, route=None, mode=mode, choice_labels=meta["choice_labels"],
            unparsed_lines=meta.get("unparsed_lines"),
        )
        status = "OK " if m["hard_redlines_ok"] else "FAIL"
        p4_s = f"{m['p4_dlg']:.3f}" if m.get("p4_dlg") is not None else "REFUSED"
        print(f"  {status} {fname} ({mode}, parse/redline fixture) | P5={m['p5']:.3f} Ax2={m['axis2_rhythm']:.3f} P4_dlg={p4_s} unparsed={len(meta.get('unparsed_lines',[]))} redlines={m['hard_redline_reasons']}")
        if not m["hard_redlines_ok"]:
            ok = False
    return ok


def check_key() -> bool:
    import run_writer as rw

    cfg = rw.resolve_writer_config()
    key = str(cfg["api_key"])
    if not key:
        print("FAIL Neither WRITER_API_KEY nor OPENROUTER_API_KEY is set.")
        return False
    base = str(cfg["base_url"]).rstrip("/")
    hdrs = dict(cfg["headers"])
    hdrs["Authorization"] = f"Bearer {key}"
    url = f"{base}/auth/key" if "openrouter.ai" in base.lower() else f"{base}/models"
    req = urllib.request.Request(url, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            print(f"OK   Auth check HTTP {resp.status} ({url}) -> {body[:120]}")
    except urllib.error.HTTPError as ex:
        print(f"FAIL Auth check HTTP {ex.code} ({url}): {ex.read().decode('utf-8', errors='ignore')[:200]}")
        return False
    except Exception as ex:
        print(f"FAIL Network error ({url}): {ex}")
        return False

    if cfg["is_opencode"]:
        usage_url = "https://opencode.ai/inference/go/v1/usage"
        ureq = urllib.request.Request(usage_url, headers=hdrs)
        try:
            with urllib.request.urlopen(ureq, timeout=15) as uresp:
                ubody = json.loads(uresp.read().decode("utf-8", errors="ignore"))
                u = ubody.get("usage", {})
                r_pct = (u.get("rolling") or {}).get("percent")
                w_pct = (u.get("weekly") or {}).get("percent")
                m_pct = (u.get("monthly") or {}).get("percent")
                print(f"OK   OpenCode Go quota: rolling={r_pct}% weekly={w_pct}% monthly={m_pct}%")
        except Exception as ex:
            print(f"WARN OpenCode Go usage lookup skipped: {ex}")
    return True


def live_ping() -> bool:
    import run_writer as rw

    cfg = rw.resolve_writer_config()
    model = str(cfg["model"])
    style = str(cfg["api_style"])
    client = rw.build_client(cfg)
    raw, el = rw.call_writer(
        client,
        "Reply with exactly OK.",
        "Ping",
        model=model,
        api_style=style,
        tag="live_ping",
    )
    print(f"OK   live-ping {model} ({style} @ {cfg['base_url']}) in {el}s -> {raw[:40]!r}")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify portable game-dialogue-pipeline environment")
    ap.add_argument("--offline", action="store_true", help="Run offline environment + frozen model check")
    ap.add_argument("--key-check", action="store_true", help="Verify OPENROUTER_API_KEY without spending tokens")
    ap.add_argument("--live-ping", action="store_true", help="Send tiny ping to WRITER_MODEL")
    args = ap.parse_args()

    if not (args.offline or args.key_check or args.live_ping):
        args.offline = True

    ok = True
    if args.offline or args.key_check or args.live_ping:
        ok = check_offline() and ok
    if args.key_check or args.live_ping:
        ok = check_key() and ok
    if args.live_ping and ok:
        ok = live_ping() and ok

    print("\nRESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
