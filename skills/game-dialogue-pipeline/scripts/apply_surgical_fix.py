#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Controlled MINOR_FIX Surgical Patch & Dual-Reverify Closed Loop (v8.2.0).

Solves the production gap between fail-closed Layer-2 MINOR_FIX rejection and costly full-scene re-draws:
  1. Eligibility Guard: ONLY accepts valid Layer-2 `MINOR_FIX` reports (1 local hit in red2/red3/red4,
     zero critical hits red1/red5/red6) — or `PASS` with explicit `--allow-coldread-tweak`.
     `REJECT`, `QA_INVALID`, `QA_INCOMPLETE`, or >=2 hits are hard-refused (must return to Writer).
  2. Scope Cap: Computes exact line diff; enforces `changed_lines <= 2` (hard ceiling 3),
     `cjk_change_ratio <= 0.15` (hard ceiling 0.25), and structural marker invariance.
  3. Layer-1 Non-Regression Gate ($0): Scores original & edited drafts with frozen P4/P5;
     blocks BEFORE spending Layer-2 API budget if any new redline / unparsed line appears,
     if P4/Axis2 drops below static floor, or if P4 drops > 0.03 / Axis2 drops > 0.05 / dx drops > 0.03.
  4. Mandatory Layer-2 Re-Audit: Re-runs isolated 6-red-flag QA (including `--state-facts` if provided);
     `ship_allowed=True` (`FIX_APPROVED`) ONLY when Layer-2 flips cleanly to valid 6/6 `PASS`!
  5. Immutable Receipt: Saves `SURGICAL_FIX_RECEIPT.json` and `SURGICAL_FIX_DIFF.patch` for full auditability.

Exit codes:
  0 = FIX_APPROVED (ship_allowed=True) or ALREADY_PASS
  2 = Ineligible QA report / invalid arguments
  3 = FIX_REJECTED_SCOPE (diff exceeds surgical bounds or structural drift)
  4 = FIX_REJECTED_L1 (Layer-1 redline or P4/Axis2/dx regression)
  5 = FIX_QA_PENDING (--skip-l2 dry run; ship_allowed=False)
  6 = FIX_REJECTED_L2 (Layer-2 re-audit did not flip to valid PASS)
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import eval_macro_qa as macro_qa_mod  # noqa: E402
import eval_p5 as p5mod  # noqa: E402
import story_state_facts as state_facts_mod  # noqa: E402

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
STRUCT_MARKER_RE = re.compile(
    r"^\s*\*\*(切图|选\d+|选项|合流|交易后|成交|未成交|CG后|睡前|图上[^*]*)\*\*"
)

DEFAULT_MAX_CHANGED_LINES = 2
HARD_CEILING_CHANGED_LINES = 3
DEFAULT_MAX_CJK_RATIO = 0.15
HARD_CEILING_CJK_RATIO = 0.25
DEFAULT_MAX_P4_DROP = 0.03
DEFAULT_MAX_AX2_DROP = 0.05
DEFAULT_MAX_DX_DROP = 0.03


def _sha256_short(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def load_qa_report(path: Path) -> Dict[str, Any]:
    """Load Layer-2 QA report from eval_macro_qa JSON, run_writer SUMMARY.json, or raw text."""
    raw = path.read_text(encoding="utf-8-sig").strip()
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
        if isinstance(data, dict) and "macro_qa" in data and isinstance(data["macro_qa"], dict):
            data = data["macro_qa"]
        if not isinstance(data, dict):
            raise ValueError(f"QA JSON {path} does not contain a valid QA object.")
        if "valid_report" not in data and "raw_text" in data:
            return macro_qa_mod.parse_macro_qa_report(
                str(data["raw_text"]),
                finish_reason=data.get("finish_reason"),
            )
        return data
    return macro_qa_mod.parse_macro_qa_report(raw)


def apply_inline_replacements(draft_text: str, rules: List[str]) -> str:
    """Apply exact unique `OLD=>NEW` substring replacements."""
    text = draft_text
    for rule in rules:
        if "=>" not in rule:
            raise ValueError(f"Invalid --replace rule (expected 'OLD=>NEW'): {rule!r}")
        old_s, new_s = rule.split("=>", 1)
        if not old_s:
            raise ValueError(f"--replace old substring cannot be empty: {rule!r}")
        cnt = text.count(old_s)
        if cnt != 1:
            raise ValueError(
                f"--replace anchor must match uniquely (matched {cnt} times): {old_s!r}"
            )
        text = text.replace(old_s, new_s, 1)
    return text


def check_fix_eligibility(
    qa_report: Dict[str, Any],
    *,
    allow_coldread_tweak: bool = False,
) -> Tuple[bool, str, str]:
    """Return (eligible, code, message). Fail-closed on invalid/incomplete/REJECT reports."""
    verdict = str(qa_report.get("verdict", "QA_INVALID")).upper()
    valid = bool(qa_report.get("valid_report", False))
    crit = list(qa_report.get("critical_hits") or [])
    red_count = int(qa_report.get("red_count", 0))

    if not valid or verdict in ("QA_INVALID", "QA_INCOMPLETE"):
        return (
            False,
            "INELIGIBLE_QA_INVALID",
            f"Original QA report is not valid ({verdict}; reasons={qa_report.get('invalid_reasons', [])}). Re-audit first.",
        )
    if verdict == "REJECT" or crit or red_count > 1:
        return (
            False,
            "INELIGIBLE_MUST_REWRITE",
            f"Surgical fix refused: verdict={verdict}, red_count={red_count}, critical_hits={crit}. "
            "Structural/OOC/AI-checklist/multi-flag defects MUST return to run_writer.py.",
        )
    if verdict == "PASS":
        if allow_coldread_tweak:
            return True, "ELIGIBLE_COLDREAD_TWEAK", "Original QA already PASS; running under --allow-coldread-tweak."
        return (
            False,
            "ALREADY_PASS",
            "Original QA report is already PASS (0/6 red flags). Pass --allow-coldread-tweak if applying a minimal cold-read polish.",
        )
    if verdict == "MINOR_FIX":
        return True, "ELIGIBLE_MINOR_FIX", "Original QA report is valid MINOR_FIX (1 local hit); eligible for surgical fix."
    return False, "INELIGIBLE_UNKNOWN", f"Unrecognized QA verdict: {verdict}"


BLOCK_MARKER_RE = re.compile(r"^\s*(?:\[区块\|[^\]]+\]|#{1,4}\s+\S|===\s*[^=]+===)")
BRACKET_SPEAKER_RE = re.compile(r"^\s*\[([^|\]]+)\|(对白|表情|[^|\]]*)\|")
BRACKET_NARR_RE = re.compile(r"^\s*\[(旁白)\|")
FULLWIDTH_SPEAKER_RE = re.compile(r"^\s*([^\s　*#\[\]]+)　")


def _extract_struct_markers(lines: List[str]) -> List[str]:
    out: List[str] = []
    for ln in lines:
        if STRUCT_MARKER_RE.match(ln) or BLOCK_MARKER_RE.match(ln):
            out.append(ln.strip())
    return out


def _extract_speaker_slots(lines: List[str]) -> List[str]:
    """Capture the ordered speaker/line-kind sequence so surgical edits cannot swap speakers or drop lines."""
    slots: List[str] = []
    for ln in lines:
        s = ln.strip()
        if not s or STRUCT_MARKER_RE.match(s) or BLOCK_MARKER_RE.match(s):
            continue
        m_b = BRACKET_SPEAKER_RE.match(s)
        if m_b:
            slots.append(f"B:{m_b.group(1)}:{m_b.group(2)}")
            continue
        m_n = BRACKET_NARR_RE.match(s)
        if m_n:
            slots.append("B:旁白")
            continue
        m_f = FULLWIDTH_SPEAKER_RE.match(s)
        if m_f:
            slots.append(f"F:{m_f.group(1)}")
    return slots


def compute_surgical_diff(
    original_text: str,
    edited_text: str,
    *,
    max_changed_lines: int = DEFAULT_MAX_CHANGED_LINES,
    max_cjk_change_ratio: float = DEFAULT_MAX_CJK_RATIO,
) -> Dict[str, Any]:
    """Verify edit stays strictly inside surgical bounds (<=2 lines, <=15% CJK, zero structural drift)."""
    orig_lines = original_text.strip().splitlines()
    edit_lines = edited_text.strip().splitlines()
    sm = difflib.SequenceMatcher(None, orig_lines, edit_lines)

    changed_lines = 0
    changed_orig_line_nums: List[int] = []
    changed_edit_line_nums: List[int] = []
    changed_cjk = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        span = max(i2 - i1, j2 - j1)
        changed_lines += span
        changed_orig_line_nums.extend(range(i1 + 1, i2 + 1))
        changed_edit_line_nums.extend(range(j1 + 1, j2 + 1))
        old_chunk = "".join(CJK_RE.findall("\n".join(orig_lines[i1:i2])))
        new_chunk = "".join(CJK_RE.findall("\n".join(edit_lines[j1:j2])))
        csm = difflib.SequenceMatcher(None, old_chunk, new_chunk)
        for ctag, ci1, ci2, cj1, cj2 in csm.get_opcodes():
            if ctag != "equal":
                changed_cjk += max(ci2 - ci1, cj2 - cj1)

    orig_cjk = max(1, len(CJK_RE.findall(original_text)))
    cjk_ratio = round(changed_cjk / orig_cjk, 4)

    orig_markers = _extract_struct_markers(orig_lines)
    edit_markers = _extract_struct_markers(edit_lines)
    orig_speakers = _extract_speaker_slots(orig_lines)
    edit_speakers = _extract_speaker_slots(edit_lines)
    structure_preserved = (orig_markers == edit_markers) and (orig_speakers == edit_speakers)

    reasons: List[str] = []
    if changed_lines == 0:
        reasons.append("NO_CHANGES(draft and edited text are identical)")
    if changed_lines > max_changed_lines:
        reasons.append(f"TOO_MANY_LINES(changed={changed_lines} > cap={max_changed_lines}; return to Writer)")
    if cjk_ratio > max_cjk_change_ratio:
        reasons.append(f"TOO_MUCH_REWRITE(cjk_ratio={100*cjk_ratio:.1f}% > cap={100*max_cjk_change_ratio:.1f}%)")
    if orig_markers != edit_markers:
        reasons.append(f"STRUCTURE_DRIFT(markers before={orig_markers} vs after={edit_markers})")
    if orig_speakers != edit_speakers:
        reasons.append("SPEAKER_OR_SLOT_DRIFT(speaker attribution or dialogue line slots changed)")

    udiff = "".join(
        difflib.unified_diff(
            [ln + "\n" for ln in orig_lines],
            [ln + "\n" for ln in edit_lines],
            fromfile="original_draft.txt",
            tofile="surgical_fixed.txt",
            n=1,
        )
    )
    return {
        "ok": len(reasons) == 0,
        "reasons": reasons,
        "changed_lines": changed_lines,
        "max_changed_lines": max_changed_lines,
        "changed_orig_line_nums": changed_orig_line_nums,
        "changed_edit_line_nums": changed_edit_line_nums,
        "changed_cjk": changed_cjk,
        "orig_cjk": orig_cjk,
        "cjk_change_ratio": cjk_ratio,
        "structure_preserved": structure_preserved,
        "unified_diff": udiff,
    }


def evaluate_l1_non_regression(
    eng,
    original_text: str,
    edited_text: str,
    *,
    mode: str,
    route: Optional[str],
    forbidden: List[str],
    min_p4: float = 0.45,
    min_ax2: float = 0.50,
    max_p4_drop: float = DEFAULT_MAX_P4_DROP,
    max_ax2_drop: float = DEFAULT_MAX_AX2_DROP,
    max_dx_drop: float = DEFAULT_MAX_DX_DROP,
) -> Dict[str, Any]:
    """Verify edited text introduces zero redlines and zero statistically meaningful regression vs original."""
    orig_recs, orig_meta = p5mod.parse_script_text(original_text, "original")
    edit_recs, edit_meta = p5mod.parse_script_text(edited_text, "edited")

    m_before = p5mod.score_p5_scene(
        eng,
        orig_recs,
        route=route,
        mode=mode,
        forbidden_words=forbidden,
        max_total_lines=48,
        choice_labels=orig_meta["choice_labels"],
        unparsed_lines=orig_meta.get("unparsed_lines"),
    )
    m_after = p5mod.score_p5_scene(
        eng,
        edit_recs,
        route=route,
        mode=mode,
        forbidden_words=forbidden,
        max_total_lines=48,
        choice_labels=edit_meta["choice_labels"],
        unparsed_lines=edit_meta.get("unparsed_lines"),
    )
    g_after = p5mod.check_static_production_gate(
        m_after,
        min_p4_dlg=min_p4,
        min_ax2=min_ax2,
    )

    p4_b = m_before.get("p4_dlg")
    p4_a = m_after.get("p4_dlg")
    delta_p4 = round(p4_a - p4_b, 4) if (p4_b is not None and p4_a is not None) else None
    delta_ax2 = round(m_after["axis2_rhythm"] - m_before["axis2_rhythm"], 4)
    delta_dx = round(m_after["dx_dlg"] - m_before["dx_dlg"], 4)

    blocks: List[str] = []
    if not m_after["hard_redlines_ok"]:
        blocks.append(f"HARD_REDLINES({m_after['hard_redline_reasons']})")
    if m_after.get("p4_refused"):
        blocks.append("REFUSED_TOO_SHORT(<30 CJK dialogue)")
    elif not g_after["replace_allowed"]:
        blocks.append(f"BELOW_STATIC_FLOOR({g_after['block_reasons']})")
    if delta_p4 is not None and delta_p4 < -max_p4_drop - 1e-9:
        blocks.append(f"P4_REGRESSION({p4_b:.3f}->{p4_a:.3f}, delta={delta_p4:+.3f} < -{max_p4_drop:.2f})")
    if delta_ax2 < -max_ax2_drop - 1e-9:
        blocks.append(
            f"AX2_REGRESSION({m_before['axis2_rhythm']:.3f}->{m_after['axis2_rhythm']:.3f}, "
            f"delta={delta_ax2:+.3f} < -{max_ax2_drop:.2f})"
        )
    if delta_dx < -max_dx_drop - 1e-9:
        blocks.append(
            f"DX_REGRESSION({m_before['dx_dlg']:+.3f}->{m_after['dx_dlg']:+.3f}, "
            f"delta={delta_dx:+.3f} < -{max_dx_drop:.2f})"
        )

    return {
        "ok": len(blocks) == 0,
        "block_reasons": blocks,
        "before": {
            "p4_dlg": p4_b,
            "p5": m_before["p5"],
            "axis2_rhythm": m_before["axis2_rhythm"],
            "dx_dlg": m_before["dx_dlg"],
            "cjk": m_before["cjk"],
            "hard_redline_reasons": m_before["hard_redline_reasons"],
        },
        "after": {
            "p4_dlg": p4_a,
            "p5": m_after["p5"],
            "axis2_rhythm": m_after["axis2_rhythm"],
            "dx_dlg": m_after["dx_dlg"],
            "cjk": m_after["cjk"],
            "hard_redline_reasons": m_after["hard_redline_reasons"],
            "static_verdict": g_after["verdict"],
            "low_confidence": bool(m_after.get("low_confidence")),
        },
        "delta": {
            "p4_dlg": delta_p4,
            "axis2_rhythm": delta_ax2,
            "dx_dlg": delta_dx,
        },
    }


def run_surgical_fix_pipeline(
    *,
    eng,
    original_text: str,
    edited_text: str,
    qa_report: Dict[str, Any],
    mode: str,
    route: Optional[str],
    forbidden: Optional[List[str]] = None,
    min_p4: float = 0.45,
    min_ax2: float = 0.50,
    max_changed_lines: int = DEFAULT_MAX_CHANGED_LINES,
    max_cjk_change_ratio: float = DEFAULT_MAX_CJK_RATIO,
    max_p4_drop: float = DEFAULT_MAX_P4_DROP,
    max_ax2_drop: float = DEFAULT_MAX_AX2_DROP,
    max_dx_drop: float = DEFAULT_MAX_DX_DROP,
    allow_coldread_tweak: bool = False,
    skip_l2: bool = False,
    qa_runner: Optional[Callable[[str], Dict[str, Any]]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Run full surgical-fix verification pipeline and return (exit_code, receipt_dict)."""
    forb = forbidden or []
    receipt: Dict[str, Any] = {
        "pipeline_version": "8.2.0",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": mode,
        "route": route or "generic",
        "source_sha256": _sha256_short(original_text),
        "edited_sha256": _sha256_short(edited_text),
        "original_qa": {
            "verdict": qa_report.get("verdict"),
            "valid_report": qa_report.get("valid_report"),
            "red_count": qa_report.get("red_count"),
            "critical_hits": qa_report.get("critical_hits"),
            "hit_flags": [k for k, v in (qa_report.get("flags") or {}).items() if isinstance(v, dict) and v.get("hit")],
        },
        "ship_allowed": False,
    }

    # 1. Eligibility check
    elig_ok, elig_code, elig_msg = check_fix_eligibility(
        qa_report, allow_coldread_tweak=allow_coldread_tweak
    )
    receipt["eligibility"] = {"ok": elig_ok, "code": elig_code, "message": elig_msg}
    if not elig_ok:
        receipt["final_verdict"] = elig_code
        return (0 if elig_code == "ALREADY_PASS" else 2), receipt

    # 2. Diff scope check
    diff_info = compute_surgical_diff(
        original_text,
        edited_text,
        max_changed_lines=max_changed_lines,
        max_cjk_change_ratio=max_cjk_change_ratio,
    )
    receipt["diff"] = {k: v for k, v in diff_info.items() if k != "unified_diff"}
    receipt["unified_diff"] = diff_info["unified_diff"]
    if not diff_info["ok"]:
        receipt["final_verdict"] = "FIX_REJECTED_SCOPE"
        receipt["action"] = "改动超出定点手术红线，禁止手改入库；请退回 run_writer.py 调整 Brief 重抽。"
        return 3, receipt

    # 3. Layer-1 Non-Regression ($0)
    l1_info = evaluate_l1_non_regression(
        eng,
        original_text,
        edited_text,
        mode=mode,
        route=route,
        forbidden=forb,
        min_p4=min_p4,
        min_ax2=min_ax2,
        max_p4_drop=max_p4_drop,
        max_ax2_drop=max_ax2_drop,
        max_dx_drop=max_dx_drop,
    )
    receipt["l1_recheck"] = l1_info
    if not l1_info["ok"]:
        receipt["final_verdict"] = "FIX_REJECTED_L1"
        receipt["action"] = f"定点修改触发第 1 层退化或硬红线（{l1_info['block_reasons']}），已拦截（未调用第 2 层 API）。"
        return 4, receipt

    # 4. Mandatory Layer-2 Re-Audit
    if skip_l2:
        receipt["l2_recheck"] = {"verdict": "SKIPPED", "valid_report": False}
        receipt["final_verdict"] = "FIX_QA_PENDING"
        receipt["ship_allowed"] = False
        receipt["action"] = "仅完成 L1 无退化预检（--skip-l2），ship_allowed=False；必须去掉 --skip-l2 完成第 2 层复审全绿方可入库。"
        return 5, receipt

    if qa_runner is None:
        raise RuntimeError("qa_runner callback is required when skip_l2 is False.")

    try:
        l2_after = qa_runner(edited_text)
    except Exception as ex:
        l2_after = {
            "verdict": "QA_INVALID",
            "valid_report": False,
            "invalid_reasons": [f"qa_runtime_error: {ex}"],
            "red_count": 0,
            "parsed_flags": 0,
            "total_flags": len(macro_qa_mod.FLAG_KEYS),
            "critical_hits": [],
            "raw_text": f"[QA_ERROR] {ex}",
            "cost_usd": None,
        }

    receipt["l2_recheck"] = {
        "verdict": l2_after.get("verdict"),
        "valid_report": bool(l2_after.get("valid_report")),
        "parsed_flags": l2_after.get("parsed_flags", 0),
        "total_flags": l2_after.get("total_flags", len(macro_qa_mod.FLAG_KEYS)),
        "red_count": l2_after.get("red_count", 0),
        "critical_hits": l2_after.get("critical_hits", []),
        "invalid_reasons": l2_after.get("invalid_reasons", []),
        "model": l2_after.get("model"),
        "cost_usd": l2_after.get("cost_usd"),
        "raw_text": l2_after.get("raw_text", ""),
    }

    l2_ok = bool(l2_after.get("valid_report") and str(l2_after.get("verdict", "")).upper() == "PASS")
    if l2_ok:
        receipt["final_verdict"] = "FIX_APPROVED"
        receipt["ship_allowed"] = True
        receipt["action"] = "定点手术通过（改动在红线内 + L1 零退化 + L2 复审 6/6 全绿 PASS），进入第 3 层冷读确认即可入库。"
        return 0, receipt

    receipt["final_verdict"] = "FIX_REJECTED_L2"
    receipt["ship_allowed"] = False
    receipt["action"] = (
        f"第 2 层复审未翻绿（verdict={l2_after.get('verdict')}），禁止入库；请检查残余问题或退回 run_writer.py 重抽。"
    )
    return 6, receipt


def offline_self_test() -> bool:
    eng = p5mod.get_frozen_p4_engine()

    clean_draft = "\n".join([
        "[埃莉诺|对白|把灯挪过去点，这桌上灰太厚了。]",
        "[店主|对白|刚才顺手擦过一遍。]",
        "[埃莉诺|对白|你那是拿袖子糊弄过去吧。]",
        "[埃莉诺|对白|昨天送来的那批零件我按旧账清完了，剩下的明早再看。]",
        "[店主|对白|别赶太急，窗口明天照常开。]",
        "[埃莉诺|对白|急不急轮不到你催，我自己心里有数。]",
        "[埃莉诺|对白|对了，柜台角那张单子别又压在最底下找不着。]",
        "[店主|对白|压在镇纸底下了。]",
        "[埃莉诺|对白|行，那我先回后屋把账核对完，省得明天又乱。]",
        "[店主|对白|路上看着台阶。]",
        "[埃莉诺|对白|知道了，真啰嗦。]",
    ])
    fixed_1line = clean_draft.replace(
        "[埃莉诺|对白|刚才顺手擦过一遍。]" if False else "[埃莉诺|对白|把灯挪过去点，这桌上灰太厚了。]",
        "[埃莉诺|对白|把灯挪开半寸，这桌上灰太厚了。]",
    )
    assert fixed_1line != clean_draft

    qa_minor = macro_qa_mod.parse_macro_qa_report(
        "- 红灯1_生造设定与世界观失焦：无\n"
        "- 红灯2_物理时空与动作断层：有。“挪过去点”方向表述略歧义。\n"
        "- 红灯3_态度跳级与动机断裂：无\n"
        "- 红灯4_说明书、常识违背与前后矛盾：无\n"
        "- 红灯5_人设OOC与语态失真：无\n"
        "- 红灯6_宏观打卡感与套路拼装AI味：无\n"
        "- 质检结论：MINOR_FIX\n"
        "- 一句话总评：改一字即可。"
    )
    qa_reject = macro_qa_mod.parse_macro_qa_report(
        "- 红灯1_生造设定与世界观失焦：有。生造律法。\n"
        "- 红灯2_物理时空与动作断层：无\n"
        "- 红灯3_态度跳级与动机断裂：无\n"
        "- 红灯4_说明书、常识违背与前后矛盾：无\n"
        "- 红灯5_人设OOC与语态失真：无\n"
        "- 红灯6_宏观打卡感与套路拼装AI味：无\n"
        "- 质检结论：REJECT\n"
        "- 一句话总评：须重写。"
    )
    qa_invalid = macro_qa_mod.parse_macro_qa_report("格式错误，无法评估")
    qa_pass = macro_qa_mod.parse_macro_qa_report(
        "- 红灯1_生造设定与世界观失焦：无\n"
        "- 红灯2_物理时空与动作断层：无\n"
        "- 红灯3_态度跳级与动机断裂：无\n"
        "- 红灯4_说明书、常识违背与前后矛盾：无\n"
        "- 红灯5_人设OOC与语态失真：无\n"
        "- 红灯6_宏观打卡感与套路拼装AI味：无\n"
        "- 质检结论：PASS\n"
        "- 一句话总评：全绿。"
    )

    # 1. REJECT report hard-refused
    rc1, r1 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=fixed_1line,
        qa_report=qa_reject, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        qa_runner=lambda _: qa_pass,
    )
    assert rc1 == 2 and not r1["ship_allowed"] and r1["final_verdict"] == "INELIGIBLE_MUST_REWRITE", (rc1, r1)

    # 2. QA_INVALID hard-refused
    rc2, r2 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=fixed_1line,
        qa_report=qa_invalid, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        qa_runner=lambda _: qa_pass,
    )
    assert rc2 == 2 and not r2["ship_allowed"] and r2["final_verdict"] == "INELIGIBLE_QA_INVALID", (rc2, r2)

    # 3. Scope cap blocks >2 changed lines
    edited_4lines = (
        clean_draft.replace("灰太厚了", "全是灰尘")
        .replace("擦过一遍", "抹过一回")
        .replace("糊弄过去", "敷衍过去")
        .replace("真啰嗦", "少管我")
    )
    rc3, r3 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=edited_4lines,
        qa_report=qa_minor, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        qa_runner=lambda _: qa_pass,
    )
    assert rc3 == 3 and not r3["ship_allowed"] and r3["final_verdict"] == "FIX_REJECTED_SCOPE", (rc3, r3)

    # 4. L1 redline introduced by surgical edit blocks BEFORE calling L2!
    l2_called = {"n": 0}

    def _spy_qa(_txt: str) -> Dict[str, Any]:
        l2_called["n"] += 1
        return qa_pass

    bad_l1_edit = clean_draft.replace(
        "[店主|对白|刚才顺手擦过一遍。]",
        "[店主|对白|刚才顺手擦过一遍（轻笑）。]",
    )
    rc4, r4 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=bad_l1_edit,
        qa_report=qa_minor, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        qa_runner=_spy_qa,
    )
    assert rc4 == 4 and not r4["ship_allowed"] and r4["final_verdict"] == "FIX_REJECTED_L1" and l2_called["n"] == 0, (rc4, r4, l2_called)

    # 5. L2 re-audit still MINOR_FIX or QA_INVALID -> blocked (exit 6, ship_allowed=False)
    rc5, r5 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=fixed_1line,
        qa_report=qa_minor, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        qa_runner=lambda _: qa_minor,
    )
    assert rc5 == 6 and not r5["ship_allowed"] and r5["final_verdict"] == "FIX_REJECTED_L2", (rc5, r5)

    # 6. --skip-l2 dry run NEVER unlocks ship_allowed
    rc6, r6 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=fixed_1line,
        qa_report=qa_minor, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        skip_l2=True,
    )
    assert rc6 == 5 and not r6["ship_allowed"] and r6["final_verdict"] == "FIX_QA_PENDING", (rc6, r6)

    # 7. Clean 1-line fix + L1 non-regression + L2 flips to valid 6/6 PASS -> FIX_APPROVED (ship_allowed=True)
    rc7, r7 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=fixed_1line,
        qa_report=qa_minor, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        qa_runner=lambda _: qa_pass,
    )
    # 8. Speaker swap or block ID drift must be hard-refused at scope stage (exit 3) BEFORE L2!
    swapped_speaker = clean_draft.replace("[店主|对白|刚才顺手擦过一遍。]", "[埃莉诺|对白|刚才顺手擦过一遍。]")
    rc8, r8 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=swapped_speaker,
        qa_report=qa_minor, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        qa_runner=_spy_qa,
    )
    assert rc8 == 3 and not r8["ship_allowed"] and r8["final_verdict"] == "FIX_REJECTED_SCOPE", (rc8, r8)
    block_orig = "[区块|dv12_b004]\n" + clean_draft
    block_edit = "[区块|dv12_b003]\n" + clean_draft
    rc9, r9 = run_surgical_fix_pipeline(
        eng=eng, original_text=block_orig, edited_text=block_edit,
        qa_report=qa_minor, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        qa_runner=_spy_qa,
    )
    assert rc9 == 3 and not r9["ship_allowed"] and r9["final_verdict"] == "FIX_REJECTED_SCOPE", (rc9, r9)
    assert rc7 == 0 and r7["ship_allowed"] and r7["final_verdict"] == "FIX_APPROVED", (rc7, r7)

    # 8. --allow-coldread-tweak permits 1-line tweak on PASS draft when re-verified
    rc8, r8 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=fixed_1line,
        qa_report=qa_pass, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        allow_coldread_tweak=True,
        qa_runner=lambda _: qa_pass,
    )
    assert rc8 == 0 and r8["ship_allowed"] and r8["final_verdict"] == "FIX_APPROVED", (rc8, r8)
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Controlled MINOR_FIX Surgical Patch & Dual-Reverify Closed Loop (v8.2.0)")
    ap.add_argument("--draft", type=Path, help="Original Layer-1 passing draft text file")
    ap.add_argument("--qa-report", type=Path, help="Original Layer-2 QA report (.json or .txt)")
    ap.add_argument("--edited", type=Path, default=None, help="Minimally edited draft file")
    ap.add_argument("--replace", action="append", default=[],
                    help="Inline exact unique replacement rule 'OLD=>NEW' (repeatable; alternative to --edited)")
    ap.add_argument("--mode", choices=("window", "cg-theatre"), default="window")
    ap.add_argument("--route", choices=("common", "love", "dual", "maid", "rev", "generic"), default="generic")
    ap.add_argument("--stage", choices=("new", "rewrite", "gold"), default=None)
    ap.add_argument("--min-p4", type=float, default=None)
    ap.add_argument("--min-ax2", type=float, default=0.50)
    ap.add_argument("--forbidden", default="")
    ap.add_argument("--max-changed-lines", type=int, default=DEFAULT_MAX_CHANGED_LINES,
                    help=f"Max changed lines allowed (default: {DEFAULT_MAX_CHANGED_LINES}, hard ceiling: {HARD_CEILING_CHANGED_LINES})")
    ap.add_argument("--max-cjk-change-ratio", type=float, default=DEFAULT_MAX_CJK_RATIO,
                    help=f"Max CJK change ratio (default: {DEFAULT_MAX_CJK_RATIO}, hard ceiling: {HARD_CEILING_CJK_RATIO})")
    ap.add_argument("--max-p4-drop", type=float, default=DEFAULT_MAX_P4_DROP)
    ap.add_argument("--max-ax2-drop", type=float, default=DEFAULT_MAX_AX2_DROP)
    ap.add_argument("--max-dx-drop", type=float, default=DEFAULT_MAX_DX_DROP)
    ap.add_argument("--allow-coldread-tweak", action="store_true",
                    help="Allow minimal surgical polish even when original QA was already PASS (still enforces full dual recheck)")
    ap.add_argument("--character-card", type=Path, default=None)
    ap.add_argument("--no-character-card", action="store_true")
    ap.add_argument("--worldbook", type=Path, default=None)
    ap.add_argument("--state-facts", type=Path, default=None,
                    help="Optional cross-chapter story_state_facts.json (requires --scene-id)")
    ap.add_argument("--scene-id", default="")
    ap.add_argument("--qa-premise", default="")
    ap.add_argument("--model", default=os.environ.get("MACRO_QA_MODEL", macro_qa_mod.DEFAULT_MACRO_QA_MODEL))
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--skip-l2", action="store_true",
                    help="Dry-run scope + L1 check only (sets FIX_QA_PENDING, ship_allowed=False, exit 5)")
    ap.add_argument("--out", type=Path, default=None, help="Output directory for fixed draft, diff, and JSON receipt")
    ap.add_argument("--offline-self-test", action="store_true")
    args = ap.parse_args()

    if args.offline_self_test:
        offline_self_test()
        print("OK apply_surgical_fix offline self-test passed.")
        return 0

    if not args.draft or not args.qa_report:
        ap.error("--draft and --qa-report are required unless --offline-self-test is set.")
    if bool(args.edited) == bool(args.replace):
        ap.error("Provide exactly one of --edited <file> or --replace 'OLD=>NEW'.")
    if args.max_changed_lines < 1 or args.max_changed_lines > HARD_CEILING_CHANGED_LINES:
        print(
            f"[SURGICAL-FIX] Refusing --max-changed-lines={args.max_changed_lines} "
            f"(allowed: 1..{HARD_CEILING_CHANGED_LINES}; larger edits must return to run_writer.py).",
            file=sys.stderr,
        )
        return 2
    if args.max_cjk_change_ratio <= 0 or args.max_cjk_change_ratio > HARD_CEILING_CJK_RATIO:
        print(
            f"[SURGICAL-FIX] Refusing --max-cjk-change-ratio={args.max_cjk_change_ratio} "
            f"(allowed: (0, {HARD_CEILING_CJK_RATIO}]).",
            file=sys.stderr,
        )
        return 2

    original_text = args.draft.read_text(encoding="utf-8-sig")
    try:
        edited_text = (
            args.edited.read_text(encoding="utf-8-sig")
            if args.edited
            else apply_inline_replacements(original_text, args.replace)
        )
    except Exception as ex:
        print(f"[SURGICAL-FIX] Edit preparation failed: {ex}", file=sys.stderr)
        return 2

    qa_report = load_qa_report(args.qa_report)
    stage_p4 = {"new": 0.35, "rewrite": 0.45, "gold": 0.55}
    min_p4 = args.min_p4 if args.min_p4 is not None else stage_p4.get(args.stage or "", 0.45)
    route = None if args.route == "generic" else args.route
    forb = [w.strip() for w in args.forbidden.split(",") if w.strip()]

    ctx_parts: List[str] = []
    if not args.no_character_card:
        cc = args.character_card or macro_qa_mod.DEFAULT_CHARACTER_CARD_PATH
        if cc.exists():
            ctx_parts.append(cc.read_text(encoding="utf-8-sig").strip())
    if args.worldbook:
        ctx_parts.append(args.worldbook.read_text(encoding="utf-8-sig").strip())
    sf_meta = None
    if args.state_facts:
        if not args.scene_id.strip():
            ap.error("--scene-id is required when --state-facts is set.")
        sf_data = state_facts_mod.load_state_facts(args.state_facts)
        ctx_parts.append(state_facts_mod.format_for_qa(sf_data, args.scene_id.strip(), route=route))
        sf_meta = {
            "path": str(args.state_facts),
            "scene_id": args.scene_id.strip(),
            "route": route or "generic",
            "sha256": state_facts_mod.compute_facts_sha256(sf_data, args.scene_id.strip(), route=route),
            "downstream_scenes": state_facts_mod.find_downstream_scenes(sf_data, args.scene_id.strip(), route=route),
        }
    if args.qa_premise.strip():
        ctx_parts.append(f"【本场客观前提】\n{args.qa_premise.strip()}")
    qa_ctx = "\n\n".join(ctx_parts)

    def _live_qa_runner(text_to_audit: str) -> Dict[str, Any]:
        return macro_qa_mod.run_macro_qa(
            text_to_audit,
            qa_ctx,
            model=args.model,
            base_url=args.base_url,
        )

    eng = p5mod.get_frozen_p4_engine()
    rc, receipt = run_surgical_fix_pipeline(
        eng=eng,
        original_text=original_text,
        edited_text=edited_text,
        qa_report=qa_report,
        mode=args.mode,
        route=route,
        forbidden=forb,
        min_p4=min_p4,
        min_ax2=args.min_ax2,
        max_changed_lines=args.max_changed_lines,
        max_cjk_change_ratio=args.max_cjk_change_ratio,
        max_p4_drop=args.max_p4_drop,
        max_ax2_drop=args.max_ax2_drop,
        max_dx_drop=args.max_dx_drop,
        allow_coldread_tweak=args.allow_coldread_tweak,
        skip_l2=args.skip_l2,
        qa_runner=None if args.skip_l2 else _live_qa_runner,
    )
    receipt["draft_path"] = str(args.draft)
    receipt["qa_report_path"] = str(args.qa_report)
    if sf_meta is not None:
        receipt["state_facts"] = sf_meta

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "SURGICAL_FIX_RECEIPT.json").write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        if receipt.get("unified_diff"):
            (args.out / "SURGICAL_FIX_DIFF.patch").write_text(
                receipt["unified_diff"], encoding="utf-8"
            )
        if receipt.get("final_verdict") in ("FIX_APPROVED", "FIX_QA_PENDING"):
            (args.out / "FIXED_clean.txt").write_text(edited_text.strip() + "\n", encoding="utf-8")

    print(
        f"SURGICAL_FIX: {receipt['final_verdict']} | ship_allowed={receipt['ship_allowed']} | rc={rc}"
    )
    if receipt.get("diff"):
        d = receipt["diff"]
        print(
            f"  diff: changed_lines={d['changed_lines']}/{d['max_changed_lines']} "
            f"cjk_ratio={100*d['cjk_change_ratio']:.1f}% struct_ok={d['structure_preserved']}"
        )
    if receipt.get("l1_recheck"):
        l1 = receipt["l1_recheck"]
        b, a, dl = l1["before"], l1["after"], l1["delta"]
        p4_b = f"{b['p4_dlg']:.3f}" if b["p4_dlg"] is not None else "REFUSED"
        p4_a = f"{a['p4_dlg']:.3f}" if a["p4_dlg"] is not None else "REFUSED"
        print(
            f"  L1: ok={l1['ok']} | P4={p4_b}->{p4_a} Ax2={b['axis2_rhythm']:.3f}->{a['axis2_rhythm']:.3f} "
            f"dx={b['dx_dlg']:+.3f}->{a['dx_dlg']:+.3f} | blocks={l1['block_reasons']}"
        )
    if receipt.get("l2_recheck"):
        l2 = receipt["l2_recheck"]
        print(
            f"  L2: verdict={l2.get('verdict')} valid={l2.get('valid_report')} "
            f"parsed={l2.get('parsed_flags',0)}/{l2.get('total_flags',6)} red={l2.get('red_count',0)}"
        )
    if receipt.get("action"):
        print(f"NEXT STEP: {receipt['action']}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
