#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Layer-2 Independent Macro, Physics, Character-OOC & Anti-Checklist QA (v2.0 · 6-Red-Flag Strict Gate).

Designed to run ONLY AFTER Layer-1 frozen `eval_p5.py` has selected a winning candidate.
Never does pairwise A/B scoring and NEVER feeds the Writer's step-by-step Brief as "exempt premises"
(which previously turned QA into a Brief checklist rubber-stamp).

Instead, Layer-2 QA audits the finished script cold using ONLY:
  1. Objective worldview & character voice card (e.g. `examples/qa_character_card_eleanor.md` or custom `--character-card`)
  2. One-sentence objective scene premise (`--premise` / `--qa-context`)
  3. 6 quote-backed red flags with code-enforced deterministic verdict:
     - 0/6 red flags                           -> PASS (ship_allowed = True)
     - 1/6 local bug (red2/red3/red4 only)     -> MINOR_FIX (ship_allowed = False; fix & re-audit)
     - >=2/6 OR any of red1/red5/red6 OR model REJECT -> REJECT (ship_allowed = False; rewrite)

Environment variables (never hardcoded):
  - MACRO_QA_API_KEY     (optional; falls back to OPENROUTER_API_KEY)
  - MACRO_QA_BASE_URL    (optional; falls back to OPENROUTER_BASE_URL -> https://openrouter.ai/api/v1)
  - MACRO_QA_MODEL       (default: anthropic/claude-sonnet-5.6; e.g. claude-opus-5-6 on Claude relays)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
PROMPTS_DIR = SKILL_DIR / "prompts"
EXAMPLES_DIR = SKILL_DIR / "examples"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _llm_client as llm_mod  # noqa: E402
import story_state_facts as state_facts_mod  # noqa: E402

DEFAULT_BASE_URL = llm_mod.DEFAULT_OPENROUTER_URL
DEFAULT_MACRO_QA_MODEL = "anthropic/claude-sonnet-5.6"
DEFAULT_MACRO_QA_MAX_TOKENS = 8000
DEFAULT_QA_PROMPT_PATH = PROMPTS_DIR / "qa_macro_v2.md"
DEFAULT_CHARACTER_CARD_PATH = EXAMPLES_DIR / "qa_character_card_eleanor.md"

FLAG_KEYS = [
    ("red1_invented_lore", r"红灯\s*1[_\s·\-:：]*生造设定(?:与世界观失焦)?"),
    ("red2_action_gap", r"红灯\s*2[_\s·\-:：]*(?:物理时空与)?动作断层"),
    ("red3_pacing_jump", r"红灯\s*3[_\s·\-:：]*态度跳级(?:与动机断裂)?"),
    ("red4_exposition", r"红灯\s*4[_\s·\-:：]*说明书(?:[、,，]常识违背与前后矛盾|或过度解释)?"),
    ("red5_ooc", r"红灯\s*5[_\s·\-:：]*人设\s*OOC(?:与语态失真)?"),
    ("red6_ai_checklist", r"红灯\s*6[_\s·\-:：]*宏观打卡感(?:与套路拼装\s*AI\s*味)?"),
]

# Any single hit on these critical structural/character/AI-template flags forces REJECT in code
CRITICAL_FLAG_KEYS = {"red1_invented_lore", "red5_ooc", "red6_ai_checklist"}


def load_qa_system_prompt(override: Optional[Path] = None) -> str:
    path = override or DEFAULT_QA_PROMPT_PATH
    return path.read_text(encoding="utf-8-sig").strip()


def extract_one_line_premise_from_brief(brief_text: str) -> str:
    """Extract ONLY the top 1-line scene header from a brief (NEVER leak numbered Writer beats to QA)."""
    for ln in brief_text.splitlines():
        s = ln.strip()
        if not s:
            continue
        cleaned = re.sub(r"^#+\s*", "", s).strip()
        return f"场次定位：{cleaned}"
    return ""


def build_qa_user_prompt(script_text: str, context_text: str = "") -> str:
    ctx = context_text.strip()
    if ctx:
        return f"【客观世界观、角色底色与场次前提】\n{ctx}\n\n请以真实玩家冷读视角，对下面这份单篇成品剧本做独立严格质检：\n\n{script_text.strip()}"
    return f"请以真实玩家冷读视角，对下面这份单篇成品剧本做独立严格质检：\n\n{script_text.strip()}"


def parse_macro_qa_report(raw_text: str, *, finish_reason: Optional[str] = None) -> Dict[str, Any]:
    """Parse structured 6-red-flag output and apply strict fail-closed code-enforced verdict.

    Fail-closed contract (v8.1.1):
      - Truncated response (`finish_reason == "length"`) -> QA_INCOMPLETE (never PASS)
      - Missing any of the 6 flags, duplicate/conflicting flags, or missing explicit verdict -> QA_INVALID (never PASS)
      - Valid 6-flag report: REJECT if model_verdict==REJECT or red_count>=2 or any critical flag (1/5/6);
        MINOR_FIX if red_count==1 or model_verdict==MINOR_FIX; PASS only if all 6 flags are '无' and verdict==PASS.
    """
    text = str(raw_text or "").strip()
    flags: Dict[str, Dict[str, Any]] = {}
    red_count = 0
    parsed_flag_count = 0
    missing_flags: List[str] = []
    duplicate_flags: List[str] = []
    missing_evidence: List[str] = []

    for key, label_pat in FLAG_KEYS:
        matches = list(
            re.finditer(
                rf"^\s*[-*•]?\s*\**{label_pat}\**\s*[:：]\s*\**(有|无)\**(.*)$",
                text,
                flags=re.M | re.I,
            )
        )
        if not matches:
            missing_flags.append(key)
            flags[key] = {"hit": False, "parsed": False, "detail": "(未解析到该项)"}
            continue
        parsed_flag_count += 1
        if len(matches) > 1:
            duplicate_flags.append(key)
        vals = [m.group(1) for m in matches]
        hit = "有" in vals
        last_m = matches[-1]
        detail = last_m.group(2).strip(" 。.：:*-")
        if len(detail) < 2:
            # Capture indented/sub-bullet continuation lines belonging to this flag
            tail_lines: List[str] = []
            for raw_ln in text[last_m.end():].splitlines():
                if not raw_ln.strip():
                    continue
                if re.match(r"^\s*[-*•]?\s*\**(?:红灯\s*[1-6]|质检结论|一句话总评)", raw_ln):
                    break
                tail_lines.append(raw_ln.strip().lstrip("-*• ").strip())
            if tail_lines:
                detail = " ".join(tail_lines).strip(" 。.：:*-")
        if hit:
            red_count += 1
            if len(detail) < 2:
                missing_evidence.append(key)
        flags[key] = {"hit": hit, "parsed": True, "detail": detail}

    vm_matches = list(re.finditer(r"质检结论\**\s*[:：]\s*\**(PASS|MINOR_FIX|REJECT)\**", text, flags=re.I))
    model_verdict = vm_matches[-1].group(1).upper() if vm_matches else None
    verdict_conflict = len({m.group(1).upper() for m in vm_matches}) > 1

    sm = re.search(r"一句话总评\**\s*[:：]\s*(.+)", text)
    summary = sm.group(1).strip().strip("*") if sm else ""

    invalid_reasons: List[str] = []
    if finish_reason == "length":
        invalid_reasons.append("truncated(finish_reason=length)")
    if missing_flags:
        invalid_reasons.append(f"missing_flags={missing_flags}")
    if duplicate_flags:
        invalid_reasons.append(f"duplicate_flags={duplicate_flags}")
    if model_verdict is None:
        invalid_reasons.append("missing_explicit_verdict")
    if verdict_conflict:
        invalid_reasons.append("conflicting_verdicts")

    critical_hits = [k for k in CRITICAL_FLAG_KEYS if flags.get(k, {}).get("hit")]
    valid_report = len(invalid_reasons) == 0

    if finish_reason == "length":
        enforced_verdict = "QA_INCOMPLETE"
        verdict_escalated = True
    elif not valid_report:
        enforced_verdict = "QA_INVALID"
        verdict_escalated = True
    elif model_verdict == "REJECT" or red_count >= 2 or critical_hits:
        enforced_verdict = "REJECT"
        verdict_escalated = enforced_verdict != model_verdict
    elif red_count == 1 or model_verdict == "MINOR_FIX":
        enforced_verdict = "MINOR_FIX"
        verdict_escalated = enforced_verdict != model_verdict
    else:
        enforced_verdict = "PASS"
        verdict_escalated = False

    return {
        "verdict": enforced_verdict,
        "valid_report": valid_report,
        "invalid_reasons": invalid_reasons,
        "model_verdict": model_verdict or "MISSING",
        "verdict_escalated": verdict_escalated,
        "red_count": red_count,
        "parsed_flags": parsed_flag_count,
        "total_flags": len(FLAG_KEYS),
        "critical_hits": critical_hits,
        "missing_evidence": missing_evidence,
        "flags": flags,
        "summary": summary,
        "raw_text": text,
    }


def combine_with_p5(p5_gate: Dict[str, Any], macro_qa: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Combine Layer-1 frozen P5 gate with Layer-2 strict fail-closed 6-red-flag QA.

    Rule:
      - Layer-1 blocked -> P5_BLOCKED (ship_allowed = False)
      - Layer-2 skipped (None) -> QA_PENDING (ship_allowed = False; candidate only!)
      - Layer-2 QA_INCOMPLETE / QA_INVALID -> ship_allowed = False
      - Layer-2 REJECT -> MACRO_REJECT (ship_allowed = False; must rewrite)
      - Layer-2 MINOR_FIX -> MACRO_MINOR_FIX (ship_allowed = False; must fix & re-audit)
      - Layer-1 passed + valid Layer-2 PASS (6/6 parsed, 0 hits) -> PASS_ALL (ship_allowed = True, pending Layer-3 cold read)
    """
    l1_ok = bool(p5_gate.get("replace_allowed"))
    l1_verdict = p5_gate.get("verdict", "UNKNOWN")
    if not l1_ok:
        return {
            "combined_verdict": "P5_BLOCKED",
            "ship_allowed": False,
            "layer1_verdict": l1_verdict,
            "layer2_verdict": macro_qa.get("verdict") if macro_qa else "SKIPPED",
            "action": "先修复或重抽通过第 1 层冻结 P4/P5 与硬红线门禁，再进入第 2 层独立质检。",
        }
    if not macro_qa:
        return {
            "combined_verdict": "QA_PENDING",
            "ship_allowed": False,
            "layer1_verdict": l1_verdict,
            "layer2_verdict": "SKIPPED",
            "action": "仅保存候选稿（QA_PENDING，不可直接入库）；入库前必须补跑第 2 层 eval_macro_qa.py（完整 6 红灯全绿）与第 3 层人工冷读。",
        }
    l2_verdict = str(macro_qa.get("verdict", "QA_INVALID")).upper()
    if l2_verdict == "QA_INCOMPLETE":
        return {
            "combined_verdict": "QA_INCOMPLETE",
            "ship_allowed": False,
            "layer1_verdict": l1_verdict,
            "layer2_verdict": l2_verdict,
            "action": "第 2 层审稿输出被长度截断（QA_INCOMPLETE），禁止放行；请调大 MACRO_QA_MAX_TOKENS 后重审。",
        }
    if l2_verdict == "QA_INVALID" or not macro_qa.get("valid_report", True):
        return {
            "combined_verdict": "QA_INVALID",
            "ship_allowed": False,
            "layer1_verdict": l1_verdict,
            "layer2_verdict": "QA_INVALID",
            "action": f"第 2 层审稿回包格式无效或缺项（{macro_qa.get('invalid_reasons', [])}），禁止放行；请检查审稿模型输出并重审。",
        }
    if l2_verdict == "REJECT":
        return {
            "combined_verdict": "MACRO_REJECT",
            "ship_allowed": False,
            "layer1_verdict": l1_verdict,
            "layer2_verdict": l2_verdict,
            "action": "第 2 层严审判定 REJECT（命中人设 OOC / 宏观打卡 AI 味 / 生造设定或 ≥2 项硬伤），严禁入库！请重构场景前提或 Brief 后再抽。",
        }
    if l2_verdict == "PASS":
        return {
            "combined_verdict": "PASS_ALL",
            "ship_allowed": True,
            "layer1_verdict": l1_verdict,
            "layer2_verdict": l2_verdict,
            "action": "双层全绿（6/6 项完整解析且 0 红灯），进入第 3 层 30 秒人工冷读确认后方可入库。",
        }
    return {
        "combined_verdict": "MACRO_MINOR_FIX",
        "ship_allowed": False,
        "layer1_verdict": l1_verdict,
        "layer2_verdict": l2_verdict,
        "action": "第 2 层抓出 1 处局部硬伤（MINOR_FIX，默认不放行）；请定点修复该处穿帮后，复跑 eval_p5.py 与 eval_macro_qa.py 均绿方可入库。",
    }


def has_dedicated_macro_qa_endpoint() -> bool:
    return bool(os.environ.get("MACRO_QA_BASE_URL", "").strip() or os.environ.get("MACRO_QA_API_KEY", "").strip())


def map_model_for_endpoint(model_name: str, target_base_url: str) -> str:
    return llm_mod.map_model_for_endpoint(model_name, target_base_url, DEFAULT_MACRO_QA_MODEL)


def run_macro_qa(
    script_text: str,
    context_text: str = "",
    *,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    max_tokens: Optional[int] = None,
    system_prompt_path: Optional[Path] = None,
    client=None,
) -> Dict[str, Any]:
    model_name = (model or os.environ.get("MACRO_QA_MODEL") or DEFAULT_MACRO_QA_MODEL).strip()
    sys_prompt = load_qa_system_prompt(system_prompt_path)
    user_prompt = build_qa_user_prompt(script_text, context_text)
    token_budget = max_tokens or int(os.environ.get("MACRO_QA_MAX_TOKENS", str(DEFAULT_MACRO_QA_MAX_TOKENS)))

    resolved_base = (
        base_url
        or os.environ.get("MACRO_QA_BASE_URL", "").strip()
        or os.environ.get("OPENROUTER_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    ).rstrip("/")
    resolved_key = (
        api_key
        or os.environ.get("MACRO_QA_API_KEY", "").strip()
        or os.environ.get("OPENROUTER_API_KEY", "").strip()
    )
    if client is None and not resolved_key:
        raise RuntimeError(
            "Neither MACRO_QA_API_KEY nor OPENROUTER_API_KEY is set. Export one before running eval_macro_qa.py."
        )

    fb_base = (
        os.environ.get("MACRO_QA_FALLBACK_BASE_URL", "").strip()
        or os.environ.get("OPENROUTER_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    ).rstrip("/")
    fb_key = (
        os.environ.get("MACRO_QA_FALLBACK_API_KEY", "").strip()
        or os.environ.get("OPENROUTER_API_KEY", "").strip()
    )
    fb_model = os.environ.get("MACRO_QA_FALLBACK_MODEL", "").strip() or None

    call_res = llm_mod.chat_complete_with_fallback(
        sys_prompt=sys_prompt,
        user_prompt=user_prompt,
        model=model_name,
        base_url=resolved_base,
        api_key=resolved_key,
        max_tokens=token_budget,
        timeout=180,
        fallback_base_url=fb_base,
        fallback_api_key=fb_key,
        fallback_model=fb_model,
        label="MACRO-QA",
        client=client,
    )
    parsed = parse_macro_qa_report(call_res["text"], finish_reason=call_res.get("finish_reason"))
    parsed.update({k: call_res[k] for k in ("model", "base_url", "fallback_used", "fallback_reason", "finish_reason", "elapsed_s", "cost_usd", "usage")})
    return parsed


def offline_self_test() -> bool:
    # 1. Model tries to soften an OOC + 2-red-flag hit into MINOR_FIX -> code escalates to REJECT!
    sample_softened = """- 红灯1_生造设定与世界观失焦：无
- 红灯2_物理时空与动作断层：有。“还疼吗”前文从未写疼。
- 红灯3_态度跳级与动机断裂：无
- 红灯4_说明书、常识违背与前后矛盾：无
- 红灯5_人设OOC与语态失真：有。冷面店主油滑说“非卖品，大小姐”。
- 红灯6_宏观打卡感与套路拼装AI味：无
- 质检结论：MINOR_FIX
- 一句话总评：微调即可。"""
    p1 = parse_macro_qa_report(sample_softened)
    assert p1["verdict"] == "REJECT" and p1["verdict_escalated"] and p1["red_count"] == 2, p1
    c1 = combine_with_p5({"verdict": "PASS_GOLD", "replace_allowed": True}, p1)
    assert c1["combined_verdict"] == "MACRO_REJECT" and not c1["ship_allowed"], c1

    # 2. Single local action gap (red2 only) -> MINOR_FIX (ship_allowed = False until fixed!)
    sample_minor = """- **红灯1_生造设定与世界观失焦**：无
- **红灯2_物理时空与动作断层**：有。“从窗台上缩回手”，前文未写扶窗台。
- **红灯3_态度跳级与动机断裂**：无
- **红灯4_说明书、常识违背与前后矛盾**：无
- **红灯5_人设OOC与语态失真**：无
- **红灯6_宏观打卡感与套路拼装AI味**：无
- **质检结论**：MINOR_FIX
- **一句话总评**：开头补一笔扶窗台即可。"""
    p2 = parse_macro_qa_report(sample_minor)
    assert p2["verdict"] == "MINOR_FIX" and p2["red_count"] == 1 and not p2["verdict_escalated"], p2
    c2 = combine_with_p5({"verdict": "PASS", "replace_allowed": True}, p2)
    assert c2["combined_verdict"] == "MACRO_MINOR_FIX" and not c2["ship_allowed"], c2

    # 3. Clean 0/6 PASS -> PASS_ALL (ship_allowed = True)
    sample_pass = """- 红灯1_生造设定与世界观失焦：无
- 红灯2_物理时空与动作断层：无
- 红灯3_态度跳级与动机断裂：无
- 红灯4_说明书、常识违背与前后矛盾：无
- 红灯5_人设OOC与语态失真：无
- 红灯6_宏观打卡感与套路拼装AI味：无
- 质检结论：PASS
- 一句话总评：人物底色与空间逻辑均成立。"""
    p3 = parse_macro_qa_report(sample_pass)
    assert p3["verdict"] == "PASS" and p3["valid_report"] and p3["parsed_flags"] == 6 and p3["red_count"] == 0, p3
    c3 = combine_with_p5({"verdict": "PASS", "replace_allowed": True}, p3)
    assert c3["combined_verdict"] == "PASS_ALL" and c3["ship_allowed"], c3

    # 4. P0-01 fail-closed regressions: garbage / missing flags / verdict-only / truncated / duplicate / skipped QA
    l1_pass = {"verdict": "PASS", "replace_allowed": True}
    for bad_txt in ("格式错误，无法评估", "红灯1_生造设定与世界观失焦：无", "质检结论：PASS"):
        pb = parse_macro_qa_report(bad_txt)
        cb = combine_with_p5(l1_pass, pb)
        assert pb["verdict"] == "QA_INVALID" and not pb["valid_report"], (bad_txt, pb)
        assert cb["combined_verdict"] == "QA_INVALID" and not cb["ship_allowed"], (bad_txt, cb)

    p_trunc = parse_macro_qa_report("红灯1_生造设定与世界观失焦：无", finish_reason="length")
    c_trunc = combine_with_p5(l1_pass, p_trunc)
    assert p_trunc["verdict"] == "QA_INCOMPLETE" and not c_trunc["ship_allowed"], (p_trunc, c_trunc)

    p_dup = parse_macro_qa_report(sample_pass + "\n- 红灯1_生造设定与世界观失焦：有。生造道具。")
    assert p_dup["verdict"] == "QA_INVALID" and not p_dup["valid_report"], p_dup

    c_skip = combine_with_p5(l1_pass, None)
    assert c_skip["combined_verdict"] == "QA_PENDING" and not c_skip["ship_allowed"], c_skip

    # 5. Multi-line indented evidence under a flag must be parsed cleanly without false missing_evidence
    sample_multiline = """- 红灯1_生造设定与世界观失焦：无
- 红灯2_物理时空与动作断层：有。
  - 原句：“快点划账”
  - 病因：纯对话场无余额变动。
- 红灯3_态度跳级与动机断裂：无
- 红灯4_说明书、常识违背与前后矛盾：无
- 红灯5_人设OOC与语态失真：无
- 红灯6_宏观打卡感与套路拼装AI味：无
- 质检结论：MINOR_FIX
- 一句话总评：删掉假划账即可。"""
    p_ml = parse_macro_qa_report(sample_multiline)
    assert p_ml["verdict"] == "MINOR_FIX" and p_ml["missing_evidence"] == [] and "快点划账" in p_ml["flags"]["red2_action_gap"]["detail"], p_ml
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Layer-2 Independent 6-Red-Flag Strict Macro QA (v2.0)")
    ap.add_argument("--file", type=Path, help="Script text file to audit")
    ap.add_argument("--character-card", type=Path, default=None,
                    help="Objective worldview & character voice card (default: examples/qa_character_card_eleanor.md)")
    ap.add_argument("--no-character-card", action="store_true", help="Do not auto-load default character card")
    ap.add_argument("--worldbook", type=Path, default=None, help="Optional compact objective worldbook excerpt")
    ap.add_argument("--state-facts", type=Path, default=None,
                    help="Optional cross-chapter story_state_facts.json (requires --scene-id)")
    ap.add_argument("--scene-id", default="", help="Scene ID inside --state-facts")
    ap.add_argument("--route", default=None, help="Optional route key inside --state-facts")
    ap.add_argument("--premise", default="", help="One-sentence objective scene premise (preferred over --brief)")
    ap.add_argument("--context", default="", help="Inline objective background context string")
    ap.add_argument("--brief", type=Path, default=None,
                    help="Deprecated for QA: only its 1-line title header is extracted to avoid Brief rubber-stamping")
    ap.add_argument("--model", default=os.environ.get("MACRO_QA_MODEL", DEFAULT_MACRO_QA_MODEL))
    ap.add_argument("--base-url", default=None, help="Override API base URL (default: MACRO_QA_BASE_URL or OPENROUTER_BASE_URL)")
    ap.add_argument("--system-prompt", type=Path, default=None, help="Override QA system prompt (default: qa_macro_v2.md)")
    ap.add_argument("--out", type=Path, default=None, help="Optional path to save JSON report")
    ap.add_argument("--offline-self-test", action="store_true", help="Run zero-API parser & gate self-test")
    args = ap.parse_args()

    if args.offline_self_test:
        offline_self_test()
        print("OK eval_macro_qa v2.0 offline self-test passed.")
        return 0

    if not args.file:
        ap.error("--file is required unless --offline-self-test is set.")

    script_text = args.file.read_text(encoding="utf-8-sig")
    ctx_parts = []
    if not args.no_character_card:
        cc_path = args.character_card or DEFAULT_CHARACTER_CARD_PATH
        if cc_path.exists():
            ctx_parts.append(cc_path.read_text(encoding="utf-8-sig").strip())
    if args.worldbook:
        ctx_parts.append(args.worldbook.read_text(encoding="utf-8-sig").strip())
    sf_meta = None
    if args.state_facts:
        if not args.scene_id.strip():
            ap.error("--scene-id is required when --state-facts is set.")
        sf_data = state_facts_mod.load_state_facts(args.state_facts)
        ctx_parts.append(state_facts_mod.format_for_qa(sf_data, args.scene_id.strip(), route=args.route))
        sf_meta = {
            "path": str(args.state_facts),
            "scene_id": args.scene_id.strip(),
            "route": args.route,
            "sha256": state_facts_mod.compute_facts_sha256(sf_data, args.scene_id.strip(), route=args.route),
        }
    if args.premise.strip():
        ctx_parts.append(f"【本场客观前提】\n{args.premise.strip()}")
    if args.context.strip():
        ctx_parts.append(args.context.strip())
    if args.brief:
        print("  [QA-ISOLATION] --brief passed; extracting ONLY 1-line header (never leaking Writer beats to QA).", flush=True)
        hdr = extract_one_line_premise_from_brief(args.brief.read_text(encoding="utf-8-sig"))
        if hdr:
            ctx_parts.append(hdr)

    result = run_macro_qa(
        script_text,
        "\n\n".join(ctx_parts),
        model=args.model,
        base_url=args.base_url,
        system_prompt_path=args.system_prompt,
    )
    if sf_meta is not None:
        result["state_facts"] = sf_meta
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    cost_s = f"${result['cost_usd']:.5f}" if isinstance(result.get("cost_usd"), (int, float)) else "n/a"
    esc = f" [ESCALATED from {result['model_verdict']}]" if result.get("verdict_escalated") else ""
    print(f"=== Macro QA v2 [{result['model']}] ({result['elapsed_s']}s, {cost_s}) ===")
    print(f"VERDICT: {result['verdict']}{esc} (red_flags={result['red_count']}/{result['total_flags']}, critical={result['critical_hits']})")
    print(result["raw_text"])
    return 0 if result["verdict"] == "PASS" else (1 if result["verdict"] == "MINOR_FIX" else 2)


if __name__ == "__main__":
    raise SystemExit(main())
