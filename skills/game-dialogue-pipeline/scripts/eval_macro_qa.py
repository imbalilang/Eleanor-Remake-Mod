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
import base64
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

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


NORMAL_FINISH_REASONS = {"", "stop", "completed", "end_turn"}
DEFAULT_MULTIMODAL_WORKING_MAX_BYTES = 16_000_000
DEFAULT_MULTIMODAL_HARD_MAX_BYTES = 19_999_999
_HEADER_LINE_RE = re.compile(r"^#{1,4}\s+(.+)$")


def extract_one_line_premise_from_brief(brief_text: str) -> str:
    """Extract ONLY an explicit short markdown title header (`# ...`, <=45 CJK) from a brief.

    Unheaded plain/single-line briefs return empty string so Writer plot beats NEVER leak into blind L2 QA.
    """
    for ln in brief_text.splitlines():
        s = ln.strip()
        if not s:
            continue
        m = _HEADER_LINE_RE.match(s)
        if not m:
            return ""
        cleaned = m.group(1).strip()
        cjk_len = len(re.findall(r"[\u4e00-\u9fff]", cleaned))
        if not cleaned or cjk_len > 45 or "。" in cleaned:
            return ""
        return f"场次定位：{cleaned}"
    return ""


def _has_valid_image_magic(head: bytes) -> bool:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if head.startswith(b"\xff\xd8\xff"):
        return True
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return True
    return False


def preflight_multimodal_inputs(
    *,
    intro_file: Optional[Path] = None,
    cg_images: Optional[Sequence[Path]] = None,
    text_overhead_bytes: int = 0,
    working_max_bytes: int = DEFAULT_MULTIMODAL_WORKING_MAX_BYTES,
    hard_max_bytes: int = DEFAULT_MULTIMODAL_HARD_MAX_BYTES,
    validate_magic: bool = True,
) -> Tuple[bool, str, Dict[str, Any]]:
    """Pre-flight validate intro_file + cg_images BEFORE reserving budget or calling Writer/QA APIs (P0-02)."""
    imgs = [Path(p) for p in (cg_images or []) if p]
    info: Dict[str, Any] = {
        "intro_file": str(intro_file) if intro_file else None,
        "cg_count": len(imgs),
        "raw_image_bytes": 0,
        "estimated_payload_bytes": int(text_overhead_bytes),
    }
    if intro_file is not None:
        p = Path(intro_file)
        if not p.exists() or not p.is_file():
            return False, f"INTRO_FILE_NOT_FOUND: {p}", info
        try:
            intro_txt = p.read_text(encoding="utf-8-sig")
            info["estimated_payload_bytes"] += len(intro_txt.encode("utf-8"))
        except Exception as ex:
            return False, f"INTRO_FILE_UNREADABLE: {p} ({ex})", info

    est_bytes = info["estimated_payload_bytes"] + 2048
    raw_total = 0
    for idx, img_path in enumerate(imgs, 1):
        if not img_path.exists() or not img_path.is_file():
            return False, f"CG_IMAGE_NOT_FOUND(#{idx}): {img_path}", info
        sz = img_path.stat().st_size
        if sz <= 0:
            return False, f"CG_IMAGE_EMPTY(#{idx}): {img_path}", info
        raw_total += sz
        b64_len = 4 * ((sz + 2) // 3)
        est_bytes += b64_len + 256
        if est_bytes > hard_max_bytes or est_bytes > working_max_bytes:
            info["raw_image_bytes"] = raw_total
            info["estimated_payload_bytes"] = est_bytes
            return (
                False,
                f"MULTIMODAL_PAYLOAD_TOO_LARGE: estimated {est_bytes:,} bytes exceeds limit "
                f"(working<={working_max_bytes:,}, hard<{hard_max_bytes + 1:,}); compress CG copies before dispatch.",
                info,
            )
        if validate_magic:
            try:
                with img_path.open("rb") as fh:
                    head = fh.read(16)
            except Exception as ex:
                return False, f"CG_IMAGE_UNREADABLE(#{idx}): {img_path} ({ex})", info
            if not _has_valid_image_magic(head):
                return False, f"CG_IMAGE_INVALID_FORMAT(#{idx}): {img_path} (expected PNG/JPEG/WEBP)", info

    info["raw_image_bytes"] = raw_total
    info["estimated_payload_bytes"] = est_bytes
    return True, "OK", info


def build_qa_user_prompt(script_text: str, context_text: str = "", intro_text: str = "") -> str:
    parts: List[str] = []
    ctx = context_text.strip()
    if ctx:
        parts.append(f"【客观世界观、角色底色与场次前提】\n{ctx}")
    intro = intro_text.strip()
    if intro:
        parts.append(
            "【前场已播原文与锁定图上配文（既定真源：里面已出现的道具、事实、称呼与图上配文均已建立，"
            "绝不可误报为“前文未出现”；同时严查待审正文是否与前场冲突或把前场已说清的事当新情报复读）】\n"
            + intro
        )
    parts.append(f"请以真实玩家冷读视角，对下面这份单篇成品剧本做独立严格质检：\n\n{script_text.strip()}")
    return "\n\n".join(parts)


def build_multimodal_user_content(user_text: str, cg_images: Optional[Sequence[Path]] = None) -> Any:
    """Return plain str when no images are attached, or OpenAI-compatible vision content list when CG PNGs are provided."""
    imgs = [Path(p) for p in (cg_images or []) if p]
    if not imgs:
        return user_text
    multi_cg_note = ""
    if len(imgs) > 1 and "**切图**" not in user_text:
        later_labels = "、".join(f"CG 实图 {i}" for i in range(2, len(imgs) + 1))
        last_n = len(imgs)
        span_desc = f"图 {last_n}" if last_n == 2 else f"图 2–图 {last_n}"
        multi_cg_note = (
            f"【多图剧场播放时序说明】：标题「**CG后**」不是“全部 CG 播完之后”，而是从 CG 实图 1（图上配文结束）"
            f"开场、随正文依次推进到 {later_labels} 的整段伴随剧本（正式「**切图**」标记会在过审后按锚点后置插入）。"
            f"因此正文从图 1 状态起步并逐步演进到 {span_desc} 属于正常时序，严禁误判为“图 {last_n} 结束后的姿势倒带”。\n"
        )
    blocks: List[Dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                "【附带本场真实 CG 实图（按播放顺序）】\n"
                + multi_cg_note
                + "请直接对照下列真实画面像素核查红灯 2/4/6（衣物结构如无肩带/平滑无拉链/领口扣位置、真实道具与空桌/出入口、"
                "第二人称视角是否看得见、以及切图前后是否有多余静态 alt-text 播报旁白）；"
                "严禁做尺度审查（亲密 CG 完好衣物属正常表现，绝不因未脱光而拒稿）。"
            ),
        }
    ]
    for i, img_path in enumerate(imgs, 1):
        if not img_path.exists():
            raise FileNotFoundError(f"CG image not found: {img_path}")
        ext = img_path.suffix.lower().lstrip(".")
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else ("image/webp" if ext == "webp" else "image/png")
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        blocks.append({"type": "text", "text": f"--- CG 实图 {i}：{img_path.name} ---"})
        blocks.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    blocks.append({"type": "text", "text": user_text})
    serialized_bytes = len(json.dumps(blocks, ensure_ascii=False).encode("utf-8"))
    if serialized_bytes > DEFAULT_MULTIMODAL_HARD_MAX_BYTES:
        raise ValueError(
            f"MULTIMODAL_PAYLOAD_TOO_LARGE: serialized multimodal user content is {serialized_bytes:,} bytes "
            f"(hard ceiling < {DEFAULT_MULTIMODAL_HARD_MAX_BYTES + 1:,} bytes); compress CG attachments first."
        )
    return blocks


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
    norm_finish = str(finish_reason).strip().lower() if finish_reason is not None else ""
    if norm_finish == "length":
        invalid_reasons.append("truncated(finish_reason=length)")
    elif finish_reason is not None and norm_finish not in NORMAL_FINISH_REASONS:
        invalid_reasons.append(f"abnormal_finish_reason={finish_reason}")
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

    if norm_finish == "length":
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
    intro_text: str = "",
    cg_images: Optional[Sequence[Path]] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    max_tokens: Optional[int] = None,
    system_prompt_path: Optional[Path] = None,
    client=None,
) -> Dict[str, Any]:
    imgs = [Path(p) for p in (cg_images or []) if p]
    model_name = (model or os.environ.get("MACRO_QA_MODEL") or DEFAULT_MACRO_QA_MODEL).strip()
    sys_prompt = load_qa_system_prompt(system_prompt_path)
    user_text = build_qa_user_prompt(script_text, context_text, intro_text=intro_text)
    user_payload = build_multimodal_user_content(user_text, imgs)
    token_budget = max_tokens or int(os.environ.get("MACRO_QA_MAX_TOKENS", str(DEFAULT_MACRO_QA_MAX_TOKENS)))

    resolved_base = llm_mod.normalize_base_url(
        base_url
        or os.environ.get("MACRO_QA_BASE_URL", "").strip()
        or os.environ.get("OPENROUTER_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    )
    resolved_key = (
        api_key
        or os.environ.get("MACRO_QA_API_KEY", "").strip()
        or os.environ.get("OPENROUTER_API_KEY", "").strip()
    )

    if client is None and not resolved_key:
        raise RuntimeError(
            "Neither MACRO_QA_API_KEY nor OPENROUTER_API_KEY is set. Export one before running eval_macro_qa.py."
        )

    fb_base = llm_mod.normalize_base_url(
        os.environ.get("MACRO_QA_FALLBACK_BASE_URL", "").strip()
        or os.environ.get("OPENROUTER_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    )
    fb_key = (
        os.environ.get("MACRO_QA_FALLBACK_API_KEY", "").strip()
        or os.environ.get("OPENROUTER_API_KEY", "").strip()
    )
    fb_model = os.environ.get("MACRO_QA_FALLBACK_MODEL", "").strip() or None

    qa_temp_env = os.environ.get("MACRO_QA_TEMPERATURE", "0.0").strip()
    qa_temperature: Optional[float] = float(qa_temp_env) if qa_temp_env else 0.0

    # Always attempt the configured primary Claude endpoint (e.g. third-party relay) FIRST,
    # falling back to OpenRouter only on HTTP error, safety refusal, empty response, or QA_INVALID/QA_INCOMPLETE.
    call_res = llm_mod.chat_complete_with_fallback(
        sys_prompt=sys_prompt,
        user_prompt=user_payload,
        model=model_name,
        base_url=resolved_base,
        api_key=resolved_key,
        max_tokens=token_budget,
        temperature=qa_temperature,
        timeout=180,
        fallback_base_url=fb_base,
        fallback_api_key=fb_key,
        fallback_model=fb_model,
        label="MACRO-QA-MM" if imgs else "MACRO-QA",
        client=client,
    )
    parsed = parse_macro_qa_report(call_res["text"], finish_reason=call_res.get("finish_reason"))
    if (
        not call_res.get("fallback_used")
        and parsed["verdict"] in ("QA_INVALID", "QA_INCOMPLETE")
        and fb_key
        and fb_base.rstrip("/") != resolved_base.rstrip("/")
    ):
        fb_resolved_model = fb_model or llm_mod.map_model_for_endpoint(model_name, fb_base, DEFAULT_MACRO_QA_MODEL)
        print(
            f"  [{'MACRO-QA-MM' if imgs else 'MACRO-QA'} FALLBACK] primary ({resolved_base}) returned "
            f"{parsed['verdict']} ({parsed.get('invalid_reasons')}); retrying on {fb_base} ({fb_resolved_model})...",
            flush=True,
        )
        fb_res = llm_mod.chat_complete_with_fallback(
            sys_prompt=sys_prompt,
            user_prompt=user_payload,
            model=fb_resolved_model,
            base_url=fb_base,
            api_key=fb_key,
            max_tokens=token_budget,
            temperature=qa_temperature,
            timeout=180,
            label="MACRO-QA-FB",
        )
        fb_res["fallback_used"] = True
        fb_res["fallback_reason"] = f"primary_returned_{parsed['verdict']}"
        call_res = fb_res
        parsed = parse_macro_qa_report(call_res["text"], finish_reason=call_res.get("finish_reason"))
    parsed.update({k: call_res[k] for k in ("model", "base_url", "fallback_used", "fallback_reason", "finish_reason", "elapsed_s", "cost_usd", "usage")})
    parsed["multimodal"] = bool(imgs)
    parsed["cg_images"] = [p.name for p in imgs]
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

    # 6. Multimodal vision payload & intro-file injection check (zero API)
    import tempfile
    with tempfile.TemporaryDirectory(prefix="gdp_mm_qa_") as td:
        fake_png = Path(td) / "cg_test.png"
        fake_png.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        fake_png2 = Path(td) / "cg_test_2.png"
        fake_png2.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        utxt = build_qa_user_prompt("埃莉诺　测试。", "背景", intro_text="**图上 · 埃莉诺**　抱紧一点")
        assert "既定真源" in utxt and "抱紧一点" in utxt, utxt
        mm = build_multimodal_user_content(utxt, [fake_png])
        assert isinstance(mm, list) and any(
            b.get("type") == "image_url" and b["image_url"]["url"].startswith("data:image/png;base64,")
            for b in mm
        ), mm
        # P0-02: 2-CG note must NOT mention 图 3; missing file rejected by preflight
        mm2 = build_multimodal_user_content(utxt, [fake_png, fake_png2])
        assert "图 3" not in mm2[0]["text"] and "CG 实图 2" in mm2[0]["text"], mm2[0]["text"]
        ok_miss, msg_miss, _ = preflight_multimodal_inputs(cg_images=[Path(td) / "missing.png"])
        assert not ok_miss and "CG_IMAGE_NOT_FOUND" in msg_miss, (ok_miss, msg_miss)
        # P0-03: unheaded single-line brief must NOT leak into L2; failed finish_reason must NOT PASS
        assert extract_one_line_premise_from_brief("无标题单段梗概，稿末保留测试标记XYZ。") == ""
        assert "测试标题" in extract_one_line_premise_from_brief("# 测试标题\n正文梗概XYZ")
        assert "XYZ" not in extract_one_line_premise_from_brief("# 测试标题\n正文梗概XYZ")
        p_fail = parse_macro_qa_report(
            "\n".join(
                [
                    "- 红灯1_生造设定与世界观失焦：无",
                    "- 红灯2_物理时空与动作断层：无",
                    "- 红灯3_态度跳级与动机断裂：无",
                    "- 红灯4_说明书、常识违背与前后矛盾：无",
                    "- 红灯5_人设OOC与语态失真：无",
                    "- 红灯6_宏观打卡感与套路拼装AI味：无",
                    "- 质检结论：PASS",
                ]
            ),
            finish_reason="failed",
        )
        assert p_fail["verdict"] == "QA_INVALID" and not p_fail["valid_report"], p_fail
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
    ap.add_argument("--intro-file", type=Path, default=None,
                    help="Verbatim upstream intro & locked CG caption file (established truth for QA; prevents blind false alarms)")
    ap.add_argument("--cg-image", type=Path, action="append", default=[],
                    help="Real CG image path to attach for native Multimodal L2 QA (repeatable in playback order)")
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

    if args.intro_file or args.cg_image:
        mm_ok, mm_msg, _ = preflight_multimodal_inputs(intro_file=args.intro_file, cg_images=args.cg_image)
        if not mm_ok:
            print(f"[PREFLIGHT] {mm_msg}", file=sys.stderr)
            return 2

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

    intro_txt = args.intro_file.read_text(encoding="utf-8-sig") if args.intro_file else ""
    result = run_macro_qa(
        script_text,
        "\n\n".join(ctx_parts),
        intro_text=intro_txt,
        cg_images=args.cg_image,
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
