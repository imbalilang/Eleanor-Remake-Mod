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
L1_RESCUE_MAX_CHANGED_LINES = 2
L1_RESCUE_MICRO_3LINE_CJK_RATIO = 0.03
L1_RESCUE_DEFAULT_CJK_RATIO = 0.06
L1_RESCUE_HARD_CJK_RATIO = 0.08
L1_RESCUE_MAX_OVER32_CHARS = 36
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


def check_l1_rescue_eligibility(
    eng,
    original_text: str,
    *,
    mode: str,
    route: Optional[str],
    forbidden: List[str],
    min_p4: float = 0.45,
    min_ax2: float = 0.50,
    truncated: bool = False,
) -> Tuple[bool, str, str, Dict[str, Any]]:
    """Verify an L1-blocked draft is a genuine near-miss (<=2 isolated mechanical slips, healthy rhythm/syntax).

    Hard-refuses structurally broken drafts (low Ax2, severe redlines, truncated output, >2 hits, or low P4 without a single clip trap)
    so `--allow-l1-rescue` can never be abused to rewrite bad drafts.
    """
    recs, meta = p5mod.parse_script_text(original_text, "original")
    m = p5mod.score_p5_scene(
        eng,
        recs,
        route=route,
        mode=mode,
        forbidden_words=forbidden,
        max_total_lines=48,
        choice_labels=meta["choice_labels"],
        unparsed_lines=meta.get("unparsed_lines"),
        truncated=truncated,
    )
    clip_lines = sum(
        1
        for _, _, sp, tx in recs
        if str(sp).lower() not in p5mod.NARRATOR_ALIASES and p5mod.p4mod.CLIPPED_TRUNC_RE.search(tx)
    )
    summary = {
        "p4_dlg": m.get("p4_dlg"),
        "axis2_rhythm": m.get("axis2_rhythm"),
        "clip_lines": clip_lines,
        "hard_redline_reasons": list(m.get("hard_redline_reasons") or []),
    }

    if m.get("p4_refused") or m.get("p4_dlg") is None:
        return False, "INELIGIBLE_L1_RESCUE", "Draft dialogue too short (<30 CJK); cannot L1-rescue.", summary
    if float(m.get("axis2_rhythm", 0.0)) < min_ax2:
        return (
            False,
            "INELIGIBLE_L1_RESCUE",
            f"Draft rhythm Axis2={m['axis2_rhythm']:.3f} < {min_ax2:.2f} (structural rhythm failure; must re-roll).",
            summary,
        )

    severe_reasons: List[str] = []
    if m.get("unparsed_lines"):
        severe_reasons.append(f"unparsed={len(m['unparsed_lines'])}")
    if m.get("truncated"):
        severe_reasons.append("truncated")
    if m.get("sensitive_hits"):
        severe_reasons.append(f"sensitive={m['sensitive_hits']}")
    if m.get("nar3p_hits"):
        severe_reasons.append(f"nar3p={m['nar3p_hits']}")
    if m.get("paren_hits"):
        severe_reasons.append(f"paren={m['paren_hits']}")
    if m.get("html_i_hits"):
        severe_reasons.append(f"html_i={m['html_i_hits']}")
    if mode == "cg-theatre" and m.get("tilde_hits"):
        severe_reasons.append(f"tilde={m['tilde_hits']}")
    if mode == "cg-theatre" and m.get("essay_slips"):
        severe_reasons.append(f"essay_slips={m['essay_slips']}")
    if m.get("choice_over24"):
        severe_reasons.append(f"choice_over24={len(m['choice_over24'])}")
    if int(m.get("lines", 0)) > 48:
        severe_reasons.append(f"lines={m['lines']}>48")
    if severe_reasons:
        return (
            False,
            "INELIGIBLE_L1_RESCUE",
            f"Draft has non-trivial structural/safety redlines ({severe_reasons}); must re-roll.",
            summary,
        )

    over32_detail = list(m.get("over32_detail") or [])
    too_long = [x for x in over32_detail if int(x.get("len", 99)) > L1_RESCUE_MAX_OVER32_CHARS]
    if too_long:
        return (
            False,
            "INELIGIBLE_L1_RESCUE",
            f"Over-32 line exceeds rescue trim cap (>{L1_RESCUE_MAX_OVER32_CHARS}c): {too_long}; must re-roll.",
            summary,
        )

    aibot_cnt = len(m.get("aibot_detail") or [])
    forb_cnt = len(set(m.get("forb_hits") or []))
    over32_cnt = len(over32_detail)
    minor_hits = aibot_cnt + forb_cnt + over32_cnt + clip_lines

    if minor_hits == 0:
        if float(m["p4_dlg"]) >= min_p4:
            return (
                False,
                "ALREADY_L1_PASS",
                "Draft already clears Layer-1 with 0 redlines; run Layer-2 QA directly instead of --allow-l1-rescue.",
                summary,
            )
        return (
            False,
            "INELIGIBLE_L1_RESCUE",
            f"Draft has 0 mechanical redlines and 0 clip traps, yet P4_dlg={m['p4_dlg']:.3f} < {min_p4:.2f} (syntax failure; must re-roll).",
            summary,
        )
    if minor_hits > 2:
        return (
            False,
            "INELIGIBLE_L1_RESCUE",
            f"Too many L1 slips ({minor_hits} > 2: aibot={aibot_cnt}, over32={over32_cnt}, forb={forb_cnt}, clip={clip_lines}); must re-roll.",
            summary,
        )
    if clip_lines == 0 and float(m["p4_dlg"]) < min_p4:
        return (
            False,
            "INELIGIBLE_L1_RESCUE",
            f"Draft P4_dlg={m['p4_dlg']:.3f} < {min_p4:.2f} with clip=0 (cannot rescue low-P4 syntax); must re-roll.",
            summary,
        )
    if clip_lines >= 1 and float(m["p4_dlg"]) < (min_p4 - 0.18):
        return (
            False,
            "INELIGIBLE_L1_RESCUE",
            f"Draft P4_dlg={m['p4_dlg']:.3f} too far below {min_p4:.2f} even with clip={clip_lines}; must re-roll.",
            summary,
        )

    return (
        True,
        "ELIGIBLE_L1_RESCUE",
        f"L1 near-miss confirmed (P4={m['p4_dlg']:.3f}, Ax2={m['axis2_rhythm']:.3f}, "
        f"slips={minor_hits}: aibot={aibot_cnt}, over32={over32_cnt}, forb={forb_cnt}, clip={clip_lines}).",
        summary,
    )


BLOCK_MARKER_RE = re.compile(r"^\s*(?:\[区块\|[^\]]+\]|#{1,4}\s+\S|===\s*[^=]+===)")
BRACKET_SPEAKER_RE = re.compile(r"^\s*\[([^|\]]+)\|(对白|表情|[^|\]]*)\|")
BRACKET_NARR_RE = re.compile(r"^\s*\[(旁白)\|")
FULLWIDTH_SPEAKER_RE = re.compile(r"^\s*([^\s　*#\[\]]+)　")
CUT_MARKER_RE = re.compile(r"^\s*\*\*切图\*\*")
EXPR_ONLY_LINE_RE = re.compile(r"^\s*\[[^|\]]+\|表情\|[^\]]+\]\s*$")
NUM_TOKEN_RE = re.compile(r"\d+(?:\.\d+)?")


def _extract_struct_markers(lines: List[str]) -> List[str]:
    out: List[str] = []
    for ln in lines:
        if STRUCT_MARKER_RE.match(ln) or BLOCK_MARKER_RE.match(ln):
            out.append(ln.strip())
    return out


def _extract_cut_positions(lines: List[str], *, count_narration: bool = True) -> List[Tuple[int, str]]:
    """Record each **切图** directive together with its relative dialogue/narration slot index."""
    pos: List[Tuple[int, str]] = []
    slot_idx = 0
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if CUT_MARKER_RE.match(s):
            pos.append((slot_idx, s))
            continue
        if STRUCT_MARKER_RE.match(s) or BLOCK_MARKER_RE.match(s):
            continue
        is_nar = bool(BRACKET_NARR_RE.match(s) or s.startswith("旁白　"))
        if count_narration or not is_nar:
            slot_idx += 1
    return pos


def _extract_prose_numbers(lines: List[str]) -> List[str]:
    """Extract numeric literals from non-marker dialogue/narration lines (guards 800->80 silent corruption)."""
    nums: List[str] = []
    for ln in lines:
        s = ln.strip()
        if not s or STRUCT_MARKER_RE.match(s) or BLOCK_MARKER_RE.match(s) or EXPR_ONLY_LINE_RE.match(s):
            continue
        nums.extend(NUM_TOKEN_RE.findall(s))
    return nums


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


def _speakers_match(
    orig_speakers: List[str],
    edit_speakers: List[str],
    *,
    allow_drop_narration: bool = False,
    max_dropped_narration: int = DEFAULT_MAX_CHANGED_LINES,
) -> Tuple[bool, int]:
    """Verify speaker slots are invariant; optionally permit dropping <=2 redundant 旁白 slots only."""
    if orig_speakers == edit_speakers:
        return True, 0
    if not allow_drop_narration:
        return False, 0
    is_nar = lambda s: s in ("B:旁白", "F:旁白")
    orig_dlg = [s for s in orig_speakers if not is_nar(s)]
    edit_dlg = [s for s in edit_speakers if not is_nar(s)]
    if orig_dlg != edit_dlg:
        return False, 0
    dropped_nar = 0
    j = 0
    for s in orig_speakers:
        if j < len(edit_speakers) and s == edit_speakers[j]:
            j += 1
        elif is_nar(s):
            dropped_nar += 1
        else:
            return False, 0
    if j != len(edit_speakers):
        return False, 0
    return (1 <= dropped_nar <= max_dropped_narration), dropped_nar


def compute_surgical_diff(
    original_text: str,
    edited_text: str,
    *,
    max_changed_lines: int = DEFAULT_MAX_CHANGED_LINES,
    max_cjk_change_ratio: float = DEFAULT_MAX_CJK_RATIO,
    allow_drop_narration: bool = False,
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
    orig_cuts = _extract_cut_positions(orig_lines, count_narration=not allow_drop_narration)
    edit_cuts = _extract_cut_positions(edit_lines, count_narration=not allow_drop_narration)
    orig_nums = _extract_prose_numbers(orig_lines)
    edit_nums = _extract_prose_numbers(edit_lines)
    orig_speakers = _extract_speaker_slots(orig_lines)
    edit_speakers = _extract_speaker_slots(edit_lines)
    speakers_ok, dropped_nar_cnt = _speakers_match(
        orig_speakers,
        edit_speakers,
        allow_drop_narration=allow_drop_narration,
        max_dropped_narration=min(DEFAULT_MAX_CHANGED_LINES, max_changed_lines),
    )
    structure_preserved = (orig_markers == edit_markers) and (orig_cuts == edit_cuts) and (orig_nums == edit_nums) and speakers_ok

    reasons: List[str] = []
    if changed_lines == 0:
        reasons.append("NO_CHANGES(draft and edited text are identical)")
    if changed_lines > max_changed_lines:
        reasons.append(f"TOO_MANY_LINES(changed={changed_lines} > cap={max_changed_lines}; return to Writer)")
    if cjk_ratio > max_cjk_change_ratio:
        reasons.append(f"TOO_MUCH_REWRITE(cjk_ratio={100*cjk_ratio:.1f}% > cap={100*max_cjk_change_ratio:.1f}%)")
    if orig_markers != edit_markers:
        reasons.append(f"STRUCTURE_DRIFT(markers before={orig_markers} vs after={edit_markers})")
    if orig_cuts != edit_cuts:
        reasons.append(f"CUT_POSITION_DRIFT(cuts before={orig_cuts} vs after={edit_cuts})")
    if orig_nums != edit_nums:
        reasons.append(f"PROTECTED_NUMBER_CHANGED(numbers before={orig_nums} vs after={edit_nums})")
    if not speakers_ok:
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
        "dropped_narration_lines": dropped_nar_cnt,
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
    pareto_dx_ok = (
        delta_p4 is not None
        and delta_p4 >= 0.0
        and delta_ax2 >= 0.0
        and m_after["dx_dlg"] >= -0.15
    )
    if delta_dx < -max_dx_drop - 1e-9 and not pareto_dx_ok:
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
    qa_report: Optional[Dict[str, Any]],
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
    allow_drop_narration: bool = False,
    allow_l1_rescue: bool = False,
    source_truncated: bool = False,
    skip_l2: bool = False,
    qa_runner: Optional[Callable[[str], Dict[str, Any]]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Run full surgical-fix verification pipeline and return (exit_code, receipt_dict)."""
    forb = forbidden or []
    receipt: Dict[str, Any] = {
        "pipeline_version": "8.2.5",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": mode,
        "route": route or "generic",
        "rescue_mode": "l1_near_miss_rescue" if allow_l1_rescue else "l2_surgical_fix",
        "source_sha256": _sha256_short(original_text),
        "edited_sha256": _sha256_short(edited_text),
        "original_qa": (
            {
                "verdict": qa_report.get("verdict"),
                "valid_report": qa_report.get("valid_report"),
                "red_count": qa_report.get("red_count"),
                "critical_hits": qa_report.get("critical_hits"),
                "hit_flags": [k for k, v in (qa_report.get("flags") or {}).items() if isinstance(v, dict) and v.get("hit")],
            }
            if qa_report is not None
            else {"verdict": "NOT_RUN_L1_RESCUE", "valid_report": False, "red_count": 0, "critical_hits": [], "hit_flags": []}
        ),
        "ship_allowed": False,
    }

    # 1. Eligibility check
    if allow_l1_rescue:
        # P0-01: NEVER allow --allow-l1-rescue to bypass an existing Layer-2 QA verdict (especially REJECT)!
        if qa_report is not None:
            q_verdict = str(qa_report.get("verdict", "QA_INVALID")).upper()
            q_crit = list(qa_report.get("critical_hits") or [])
            q_red = int(qa_report.get("red_count", 0))
            if q_verdict == "REJECT" or q_crit or q_red > 1:
                msg = (
                    f"L1-rescue refused: draft already has Layer-2 REJECT verdict "
                    f"(verdict={q_verdict}, red_count={q_red}, critical_hits={q_crit}); must rewrite via run_writer.py."
                )
                receipt["eligibility"] = {"ok": False, "code": "INELIGIBLE_MUST_REWRITE", "message": msg}
                receipt["final_verdict"] = "INELIGIBLE_MUST_REWRITE"
                receipt["action"] = msg
                return 2, receipt
            msg = (
                f"L1-rescue refused: --qa-report was supplied (verdict={q_verdict}). "
                "Use standard surgical fix (without --allow-l1-rescue) when a Layer-2 report already exists."
            )
            receipt["eligibility"] = {"ok": False, "code": "INELIGIBLE_L1_RESCUE_HAS_QA", "message": msg}
            receipt["final_verdict"] = "INELIGIBLE_L1_RESCUE_HAS_QA"
            receipt["action"] = msg
            return 2, receipt

        elig_ok, elig_code, elig_msg, l1_summary = check_l1_rescue_eligibility(
            eng,
            original_text,
            mode=mode,
            route=route,
            forbidden=forb,
            min_p4=min_p4,
            min_ax2=min_ax2,
            truncated=source_truncated,
        )
        receipt["eligibility"] = {"ok": elig_ok, "code": elig_code, "message": elig_msg, "l1_orig": l1_summary}
        if not elig_ok:
            receipt["final_verdict"] = elig_code
            receipt["action"] = elig_msg
            return 2, receipt
        effective_max_lines = min(max_changed_lines, HARD_CEILING_CHANGED_LINES)
        effective_max_cjk_ratio = min(max_cjk_change_ratio, L1_RESCUE_HARD_CJK_RATIO)
        if effective_max_lines > L1_RESCUE_MAX_CHANGED_LINES:
            # 3-line L1 rescue strictly limited to word-level micro-patches (<=3% CJK total)
            effective_max_cjk_ratio = min(effective_max_cjk_ratio, L1_RESCUE_MICRO_3LINE_CJK_RATIO)
    else:
        if qa_report is None:
            receipt["eligibility"] = {"ok": False, "code": "MISSING_QA_REPORT", "message": "--qa-report required unless --allow-l1-rescue is set."}
            receipt["final_verdict"] = "MISSING_QA_REPORT"
            return 2, receipt
        elig_ok, elig_code, elig_msg = check_fix_eligibility(
            qa_report, allow_coldread_tweak=allow_coldread_tweak
        )
        receipt["eligibility"] = {"ok": elig_ok, "code": elig_code, "message": elig_msg}
        if not elig_ok:
            receipt["final_verdict"] = elig_code
            return (0 if elig_code == "ALREADY_PASS" else 2), receipt
        effective_max_lines = max_changed_lines
        effective_max_cjk_ratio = max_cjk_change_ratio

    # 2. Diff scope check
    diff_info = compute_surgical_diff(
        original_text,
        edited_text,
        max_changed_lines=effective_max_lines,
        max_cjk_change_ratio=effective_max_cjk_ratio,
        allow_drop_narration=allow_drop_narration,
    )
    receipt["diff"] = {k: v for k, v in diff_info.items() if k != "unified_diff"}
    receipt["unified_diff"] = diff_info["unified_diff"]
    if allow_l1_rescue:
        orig_non_expr = [ln for ln in original_text.strip().splitlines() if not EXPR_ONLY_LINE_RE.match(ln)]
        edit_non_expr = [ln for ln in edited_text.strip().splitlines() if not EXPR_ONLY_LINE_RE.match(ln)]
        if orig_non_expr == edit_non_expr:
            receipt["final_verdict"] = "FIX_REJECTED_SCOPE"
            receipt["action"] = "L1 救稿未修改正文/旁白文本（仅改表情标记），禁止进入付费 L2 复审。"
            return 3, receipt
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

    # 9. --allow-drop-narration permits deleting <=2 redundant 旁白 lines ONLY; still blocks dialogue deletion
    nar_draft = "[旁白|她低头整理着袖口。]\n" + clean_draft
    rc10, r10 = run_surgical_fix_pipeline(
        eng=eng, original_text=nar_draft, edited_text=clean_draft,
        qa_report=qa_pass, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        allow_coldread_tweak=True, allow_drop_narration=False,
        qa_runner=lambda _: qa_pass,
    )
    assert rc10 == 3 and r10["final_verdict"] == "FIX_REJECTED_SCOPE", (rc10, r10)
    rc11, r11 = run_surgical_fix_pipeline(
        eng=eng, original_text=nar_draft, edited_text=clean_draft,
        qa_report=qa_pass, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        allow_coldread_tweak=True, allow_drop_narration=True,
        qa_runner=lambda _: qa_pass,
    )
    assert rc11 == 0 and r11["ship_allowed"] and r11["diff"]["dropped_narration_lines"] == 1, (rc11, r11)
    dropped_dlg = "\n".join(clean_draft.splitlines()[1:])
    rc12, r12 = run_surgical_fix_pipeline(
        eng=eng, original_text=clean_draft, edited_text=dropped_dlg,
        qa_report=qa_pass, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        allow_coldread_tweak=True, allow_drop_narration=True,
        qa_runner=lambda _: qa_pass,
    )
    assert rc12 == 3 and r12["final_verdict"] == "FIX_REJECTED_SCOPE", (rc12, r12)

    # 10. --allow-l1-rescue: valid L1 near-miss (over32=1 + aibot=1 pure delete on narration) clears L1 + L2 PASS without --qa-report
    l1_nearmiss = (
        clean_draft
        + "\n[旁白|她俯身贴近桌面把桌角那张单子轻轻按平了些，然后才转身往后屋门口走过去。]"
    )
    # 35 chars (>32, <=36) + aibot "俯身贴近" -> 2 isolated slips on 1 narration line
    l1_rescued = (
        clean_draft
        + "\n[旁白|她把桌角那张单子按平，然后才转身往后屋门口走过去。]"
    )
    rc13, r13 = run_surgical_fix_pipeline(
        eng=eng, original_text=l1_nearmiss, edited_text=l1_rescued,
        qa_report=None, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        max_cjk_change_ratio=L1_RESCUE_HARD_CJK_RATIO,
        allow_l1_rescue=True,
        qa_runner=lambda _: qa_pass,
    )
    assert rc13 == 0 and r13["ship_allowed"] and r13["final_verdict"] == "FIX_APPROVED", (rc13, r13)

    # 11. --allow-l1-rescue: refuses >6% prose rewrite (scope lock)
    l1_over_rewrite = l1_nearmiss.replace(
        "[埃莉诺|对白|少拿这话唬我。]",
        "[埃莉诺|对白|别拿这话唬我。]",
    ).replace(
        "[埃莉诺|对白|昨天送来的那批零件我按旧账清完了，剩下的明早再看。]",
        "[埃莉诺|对白|前天送来的东西我全都登记好了，剩下的以后慢慢算。]",
    )
    rc14, r14 = run_surgical_fix_pipeline(
        eng=eng, original_text=l1_nearmiss, edited_text=l1_over_rewrite,
        qa_report=None, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        max_cjk_change_ratio=L1_RESCUE_DEFAULT_CJK_RATIO,
        allow_l1_rescue=True,
        qa_runner=_spy_qa,
    )
    assert rc14 == 3 and r14["final_verdict"] == "FIX_REJECTED_SCOPE", (rc14, r14)

    # 12. --allow-l1-rescue: refuses >2 L1 hits (must re-roll)
    l1_multi_bad = (
        clean_draft
        .replace("[埃莉诺|对白|知道了，真啰嗦。]", "[埃莉诺|对白|少拿这话唬我。]")
        .replace("[店主|对白|路上看着台阶。]", "[店主|对白|算你识相，慢走。]")
        .replace("[店主|对白|压在镇纸底下了。]", "[店主|对白|某人自己忘放哪儿了。]")
    )
    rc15, r15 = run_surgical_fix_pipeline(
        eng=eng, original_text=l1_multi_bad, edited_text=clean_draft,
        qa_report=None, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        allow_l1_rescue=True,
        qa_runner=_spy_qa,
    )
    assert rc15 == 2 and r15["final_verdict"] == "INELIGIBLE_L1_RESCUE", (rc15, r15)

    # 13. --allow-l1-rescue: refuses severe redline (paren/sensitive) even if only 1 hit
    l1_paren = clean_draft.replace("[店主|对白|刚才顺手擦过一遍。]", "[店主|对白|刚才顺手擦过一遍（轻笑）。]")
    rc16, r16 = run_surgical_fix_pipeline(
        eng=eng, original_text=l1_paren, edited_text=clean_draft,
        qa_report=None, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        allow_l1_rescue=True,
        qa_runner=_spy_qa,
    )
    assert rc16 == 2 and r16["final_verdict"] == "INELIGIBLE_L1_RESCUE", (rc16, r16)

    # 17. L1-rescue with max_changed_lines=3 permits ultra-tiny word-level micro-patch (<=3% CJK)
    #     and HARD-BLOCKS larger 3-line rewrites (>3% CJK)!
    fixed_3line_big = (
        l1_rescued.replace("刚才顺手擦过一遍", "刚才已经抹过两回")
        .replace("看着台阶", "留神脚下")
    )
    rc17, r17 = run_surgical_fix_pipeline(
        eng=eng, original_text=l1_nearmiss, edited_text=fixed_3line_big,
        qa_report=None, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        max_changed_lines=3, max_cjk_change_ratio=0.06, allow_l1_rescue=True,
        qa_runner=lambda _: qa_pass,
    )
    assert rc17 == 3 and r17["final_verdict"] == "FIX_REJECTED_SCOPE", (rc17, r17)
    # On a full-length ~300c draft, a 3-line word-level micro-patch (<=3% CJK) passes!
    long_filler = "\n".join([
        "[埃莉诺|对白|外面风大得很，街角那盏旧灯刚才又闪了两下。]",
        "[店主|对白|灯丝早该换了，管区的人拖了两周也没来修。]",
        "[埃莉诺|对白|你这铺子柜台边上堆的杂物比上周还多了一层。]",
        "[店主|对白|老客人寄放的旧零件，过两天他们自己会来取。]",
    ])
    long_aibot = (
        clean_draft.replace("[埃莉诺|对白|知道了，真啰嗦。]", "[埃莉诺|对白|少拿这话唬我。]")
        + "\n"
        + long_filler
    )
    long_micro = (
        long_aibot.replace("少拿", "别拿")
        .replace("擦过一遍", "擦了一遍")
        .replace("看着台阶", "看清台阶")
    )
    rc18, r18 = run_surgical_fix_pipeline(
        eng=eng, original_text=long_aibot, edited_text=long_micro,
        qa_report=None, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        max_changed_lines=3, max_cjk_change_ratio=0.06, allow_l1_rescue=True,
        qa_runner=lambda _: qa_pass,
    )
    assert rc18 == 0 and r18["ship_allowed"] and r18["diff"]["changed_lines"] == 3 and r18["diff"]["cjk_change_ratio"] <= 0.03, (rc18, r18)

    # 19. P0-01 regressions: --allow-l1-rescue MUST honor existing REJECT ticket, block truncated source,
    #     block numeric/amount corruption (800->80), and block **切图** relative position drift!
    l2_reject_spy = {"n": 0}
    def _spy_reject(_txt: str) -> Dict[str, Any]:
        l2_reject_spy["n"] += 1
        return qa_pass

    rc19, r19 = run_surgical_fix_pipeline(
        eng=eng, original_text=l1_nearmiss, edited_text=l1_rescued,
        qa_report=qa_reject, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        allow_l1_rescue=True, qa_runner=_spy_reject,
    )
    assert rc19 == 2 and not r19["ship_allowed"] and r19["final_verdict"] == "INELIGIBLE_MUST_REWRITE" and l2_reject_spy["n"] == 0, (rc19, r19, l2_reject_spy)

    rc20, r20 = run_surgical_fix_pipeline(
        eng=eng, original_text=l1_nearmiss, edited_text=l1_rescued,
        qa_report=None, mode="window", route="maid", min_p4=0.0, min_ax2=0.0,
        allow_l1_rescue=True, source_truncated=True, qa_runner=_spy_reject,
    )
    assert rc20 == 2 and not r20["ship_allowed"] and r20["final_verdict"] == "INELIGIBLE_L1_RESCUE", (rc20, r20)

    num_orig = "[店主|对白|费用是800信用点。]"
    assert not compute_surgical_diff(num_orig, num_orig.replace("800", "80"))["ok"]
    cut_a = "\n".join(["**CG后**", "埃莉诺　我去问过，她还得在那边待两天。", "店主　她让你转告我？", "**切图**　img2", "埃莉诺　你可不许先走，我去把东西拿来。"])
    cut_b = "\n".join(["**CG后**", "埃莉诺　我去问过，她还得在那边待两天。", "**切图**　img2", "店主　她让你转告我？", "埃莉诺　你可不许先走，我去把东西拿来。"])
    assert not compute_surgical_diff(cut_a, cut_b)["ok"]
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
    ap.add_argument("--min-ax2", type=float, default=None,
                    help="Secondary Axis2 floor (default: 0.50; auto-relaxed to 0.0 when --npc is set)")
    ap.add_argument("--npc", action="store_true",
                    help="Match run_writer.py NPC track policy (default min-ax2=0.0 unless explicitly overridden)")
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
    ap.add_argument("--allow-drop-narration", action="store_true",
                    help="Allow deleting up to 2 redundant 旁白 lines only (dialogue speaker slots remain strictly locked)")
    ap.add_argument("--allow-l1-rescue", action="store_true",
                    help="Allow ultra-minimal L1 near-miss rescue (<=2 lines, <=6% CJK edit, pure delete / 1-2 char fix) without prior --qa-report; still requires full L1 PASS + L2 PASS")
    ap.add_argument("--character-card", type=Path, default=None)
    ap.add_argument("--no-character-card", action="store_true")
    ap.add_argument("--worldbook", type=Path, default=None)
    ap.add_argument("--state-facts", type=Path, default=None,
                    help="Optional cross-chapter story_state_facts.json (requires --scene-id)")
    ap.add_argument("--scene-id", default="")
    ap.add_argument("--qa-premise", default="")
    ap.add_argument("--intro-file", type=Path, default=None,
                    help="Verbatim upstream intro & locked CG caption file for Layer-2 QA")
    ap.add_argument("--cg-image", type=Path, action="append", default=[],
                    help="Real CG image path for native Multimodal Layer-2 QA (repeatable)")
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

    if not args.draft or (not args.qa_report and not args.allow_l1_rescue):
        ap.error("--draft and --qa-report are required unless --offline-self-test or --allow-l1-rescue is set.")
    if bool(args.edited) == bool(args.replace):
        ap.error("Provide exactly one of --edited <file> or --replace 'OLD=>NEW'.")
    line_ceiling = HARD_CEILING_CHANGED_LINES
    if args.max_changed_lines < 1 or args.max_changed_lines > line_ceiling:
        print(
            f"[SURGICAL-FIX] Refusing --max-changed-lines={args.max_changed_lines} "
            f"(allowed: 1..{line_ceiling}; larger edits must return to run_writer.py).",
            file=sys.stderr,
        )
        return 2
    effective_cjk_ratio = (
        L1_RESCUE_DEFAULT_CJK_RATIO
        if (args.allow_l1_rescue and args.max_cjk_change_ratio == DEFAULT_MAX_CJK_RATIO)
        else args.max_cjk_change_ratio
    )
    ratio_ceiling = L1_RESCUE_HARD_CJK_RATIO if args.allow_l1_rescue else HARD_CEILING_CJK_RATIO
    if effective_cjk_ratio <= 0 or effective_cjk_ratio > ratio_ceiling:
        print(
            f"[SURGICAL-FIX] Refusing --max-cjk-change-ratio={effective_cjk_ratio} "
            f"(allowed: (0, {ratio_ceiling}]).",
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

    qa_report = load_qa_report(args.qa_report) if args.qa_report else None
    stage_p4 = {"new": 0.35, "rewrite": 0.45, "gold": 0.55}
    min_p4 = args.min_p4 if args.min_p4 is not None else stage_p4.get(args.stage or "", 0.45)
    min_ax2 = args.min_ax2 if args.min_ax2 is not None else (0.0 if args.npc else 0.50)
    route = None if args.route == "generic" else args.route
    forb = [w.strip() for w in args.forbidden.split(",") if w.strip()]

    if not args.skip_l2 and (args.intro_file or args.cg_image):
        mm_ok, mm_msg, _ = macro_qa_mod.preflight_multimodal_inputs(
            intro_file=args.intro_file,
            cg_images=args.cg_image,
        )
        if not mm_ok:
            print(f"[SURGICAL-FIX] PREFLIGHT FAILED: {mm_msg}", file=sys.stderr)
            return 2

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

    qa_intro_txt = args.intro_file.read_text(encoding="utf-8-sig") if args.intro_file else ""
    qa_cg_imgs = list(args.cg_image or [])

    def _live_qa_runner(text_to_audit: str) -> Dict[str, Any]:
        return macro_qa_mod.run_macro_qa(
            text_to_audit,
            qa_ctx,
            intro_text=qa_intro_txt,
            cg_images=qa_cg_imgs,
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
        min_ax2=min_ax2,
        max_changed_lines=args.max_changed_lines,
        max_cjk_change_ratio=effective_cjk_ratio,
        max_p4_drop=args.max_p4_drop,
        max_ax2_drop=args.max_ax2_drop,
        max_dx_drop=args.max_dx_drop,
        allow_coldread_tweak=args.allow_coldread_tweak,
        allow_drop_narration=args.allow_drop_narration,
        allow_l1_rescue=args.allow_l1_rescue,
        skip_l2=args.skip_l2,
        qa_runner=None if args.skip_l2 else _live_qa_runner,
    )
    receipt["draft_path"] = str(args.draft)
    receipt["qa_report_path"] = str(args.qa_report) if args.qa_report else None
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
