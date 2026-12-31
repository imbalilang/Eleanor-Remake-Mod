#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Upstream Narrative Route Architect CLI (v1.0).

Formalizes upstream route architecture before handing clean Opt-2 factual briefs to `run_writer.py`.
Supports three strict tasks:
  - `review`    : Audit an existing route outline for premature payoff, theme-recitation, or player-betrayal.
  - `blueprint` : Generate Product A (route-wide 5-field beat table, zero quoted dialogue) for author sign-off.
  - `brief`     : Expand one approved chapter from Product A into Product B (Opt-2 brief ready for `run_writer.py`).

Environment variables (never hardcoded):
  - ARCHITECT_API_KEY  -> fallback MACRO_QA_API_KEY  -> fallback OPENROUTER_API_KEY
  - ARCHITECT_BASE_URL -> fallback MACRO_QA_BASE_URL -> fallback OPENROUTER_BASE_URL -> https://openrouter.ai/api/v1
  - ARCHITECT_MODEL    -> fallback MACRO_QA_MODEL    -> default anthropic/claude-opus-5.6

Usage:
  # Recommended modular 3-layer invocation (Meta-Worldbook loaded dynamically):
  python scripts/run_architect.py --task blueprint \
    --principles ./PROJECT_PRINCIPLES.md \
    --worldbook ./game_world_mechanics.md \
    --route-doc ./route_direction_and_contracts.md \
    --out ./arch_blueprint.md
  # Optional Layer-2 style card (--style ./arch_style_cool.md) or single combined file (--input ./pack.md)
  python scripts/run_architect.py --task brief --principles ./PROJECT_PRINCIPLES.md --route-doc ./route_doc.md --blueprint ./arch_blueprint.md --scene v2_a4c2 --out ./brief_v2_a4c2.md
  python scripts/run_architect.py --offline-self-test
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
PROMPTS_DIR = SKILL_DIR / "prompts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _llm_client as llm_mod  # noqa: E402
import eval_prompt_gate as prompt_gate_mod  # noqa: E402
import story_state_facts as state_facts_mod  # noqa: E402

DEFAULT_BASE_URL = llm_mod.DEFAULT_OPENROUTER_URL
DEFAULT_ARCHITECT_MODEL = "anthropic/claude-opus-5.6"
DEFAULT_ARCHITECT_MAX_TOKENS = 16000

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
QUOTE_PAT = re.compile(r"[“「『\"]([^”」』\"\n]{6,})[”」』\"]")
SPEECH_VERB_QUOTE_PAT = re.compile(
    r"(?:店主|主角|她|他|埃莉诺|客人|侦探|熟客|母亲)(?:只?说|答|问|回|喊|低声道|冷声道|轻声道|道)[：:]\s*[“「『\"]([^”」』\"\n]{2,})[”」』\"]"
)
BLUEPRINT_REQUIRED_FIELDS = ("情绪位移", "事件与玩法锚点", "潜台词暗流", "DO NOT SAY", "前后衔接")
MICRO_ACTION_SLIPS = re.compile(r"(指节发白|耳根|耳尖|唇角弯起|微微一颤|低头吻|挡住半张脸|呼吸顿住|哽着脖子)")


def load_architect_system_prompt(
    override: Optional[Path] = None,
    style_card: Optional[Path] = None,
) -> str:
    path = override or (PROMPTS_DIR / "architect_system_prompt_v1.md")
    base = path.read_text(encoding="utf-8-sig").strip()
    if style_card:
        overlay = style_card.read_text(encoding="utf-8-sig").strip()
        if overlay:
            return f"{base}\n\n## 附：当前岗位风格调校（Layer-2）\n{overlay}"
    return base


def compose_meta_worldbook(
    *,
    principles_path: Optional[Path] = None,
    worldbook_path: Optional[Path] = None,
    route_doc_path: Optional[Path] = None,
    combined_input_path: Optional[Path] = None,
    state_facts_path: Optional[Path] = None,
    route: Optional[str] = None,
    scene_id: str = "",
) -> str:
    """Assemble Layer-3 dynamic Meta-Worldbook for the Architect from modular project files."""
    sections: List[str] = []
    if principles_path:
        sections.append(f"【项目创作原则（动态装载）】\n{principles_path.read_text(encoding='utf-8-sig').strip()}")
    if worldbook_path:
        sections.append(f"【世界观与游戏机制硬边界（动态装载）】\n{worldbook_path.read_text(encoding='utf-8-sig').strip()}")
    if route_doc_path:
        sections.append(f"【作者路线走向、锚点与章节契约（动态装载）】\n{route_doc_path.read_text(encoding='utf-8-sig').strip()}")
    if state_facts_path:
        sf_data = state_facts_mod.load_state_facts(state_facts_path)
        sections.append(
            state_facts_mod.format_for_architect(
                sf_data,
                route=route or None,
                scene_id=scene_id.strip() or None,
            )
        )
    if combined_input_path:
        sections.append(combined_input_path.read_text(encoding="utf-8-sig").strip())
    if not sections:
        raise ValueError("Provide at least one of --principles/--worldbook/--route-doc/--state-facts or --input.")
    return "\n\n---\n\n".join(sections)


def build_architect_user_prompt(
    task: str,
    input_pack: str,
    *,
    blueprint_text: str = "",
    scene_id: str = "",
) -> str:
    if task == "review":
        return (
            "【任务模式：review（全线大纲挑刺）】\n"
            "请严格按模式 A 格式，只输出致命宏观病灶与最小修正方向，严禁代写拟写台词。\n\n"
            f"{input_pack.strip()}"
        )
    if task == "blueprint":
        return (
            "【任务模式：blueprint（产物 A · 全线节拍总控表）】\n"
            "请严格按模式 B 格式输出，每章严格包含 5 个标准字段且正文 ≤120 字；"
            "严禁出现任何带引号的拟写台词/金句，严禁出现主角终局忏悔洗白，严禁违背输入包中的物理与玩法契约。\n\n"
            f"{input_pack.strip()}"
        )
    if task == "refactor":
        return (
            "【任务模式：refactor（产物 A' · 存量路线最小改动架构调整）】\n"
            "请严格按模式 C 格式输出：先写 1 句全线张力总纲，再输出全线处置表（逐章标 KEEP / TWEAK / REWRITE 与简短理由，"
            "默认尽量保留已成立章节与固定 CG/夜戏），最后仅对标为 REWRITE 与 TWEAK 的章节输出标准 5 字段节拍；"
            "严禁出现任何带引号的拟写台词/金句，严禁写微表情，严禁违背输入包中的创作原则与玩法硬契约。\n\n"
            f"{input_pack.strip()}"
        )
    if task == "brief":
        parts = [
            f"【任务模式：brief（产物 B · 单章下游交接 Brief，目标章节：{scene_id}）】",
            "请严格按模式 D 格式，仅针对目标章节展开 160–240 汉字的 Opt-2 极简纯戏核 Brief（一段式推进、绝不写 1/2/3 分条编排、全篇否定禁令词 ≤2 处、零代码标识、零截断短否定词如不卖/拿不到），"
            "直接可供下游主笔模型使用；严禁写任何带引号的拟写台词/金句、微表情或白名单外第三方角色。",
            input_pack.strip(),
        ]
        if blueprint_text.strip():
            parts.append(f"【作者已批准的全线节拍总控表（产物 A）】\n{blueprint_text.strip()}")
        return "\n\n".join(parts)
    if task == "brief-batch":
        targets = scene_id.strip() or "蓝图中的全部章节"
        parts = [
            f"【任务模式：brief-batch（产物 B' · 单次批量展开多章 Brief，目标章节：{targets}）】",
            "请严格按模式 E 格式，在一次回复中逐章展开上述全部章节的极简 Opt-2 Brief："
            "每章前单独一行输出分隔符 `=== SCENE: <scene_id> ===`，正文严格按模式 D 三块格式（`# 场景：<id>《<章名>》` / `- 来客与空间：` / `- 剧情推进：` / `- 契约与禁忌：`），"
            "每章正文 160–240 汉字，一段式纯戏核、不写 1/2/3 编排、否定禁令词 ≤2 处、零代码标识、零引号台词、严守 allowed_speakers 绝不出现第三方现场搭话。",
            input_pack.strip(),
        ]
        if blueprint_text.strip():
            parts.append(f"【作者已批准的全线节拍总控表（产物 A）】\n{blueprint_text.strip()}")
        return "\n\n".join(parts)
    raise ValueError(f"Unsupported task: {task}")


def parse_brief_batch_strict(text: str) -> Tuple[List[Tuple[str, str]], List[str], List[str]]:
    """Parse brief-batch output preserving order and reporting duplicate or empty scene blocks."""
    items: List[Tuple[str, str]] = []
    seen: set = set()
    duplicates: List[str] = []
    empties: List[str] = []
    pat = re.compile(r"(?m)^\s*===\s*SCENE\s*:\s*([A-Za-z0-9_-]+)\s*===\s*$")
    matches = list(pat.finditer(text))
    for i, m in enumerate(matches):
        sid = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if not sid:
            continue
        if sid in seen:
            duplicates.append(sid)
        else:
            seen.add(sid)
        if not body:
            empties.append(sid)
        items.append((sid, body))
    return items, sorted(set(duplicates)), sorted(set(empties))


def parse_brief_batch(text: str) -> Dict[str, str]:
    """Split a brief-batch Architect response into {scene_id: brief_markdown}."""
    items, _, _ = parse_brief_batch_strict(text)
    out: Dict[str, str] = {}
    for sid, body in items:
        if sid and body and sid not in out:
            out[sid] = body
    return out


def _lint_single_brief_l0(sid: str, brief_body: str) -> List[str]:
    warns: List[str] = []
    pos_lines, _ = prompt_gate_mod._split_positive_brief_lines(brief_body)
    cjk = len(CJK_RE.findall("\n".join(pos_lines)))
    if cjk < 100 or cjk > 340:
        warns.append(f"{sid}: brief 汉字数={cjk}，超出极简 Opt-2 建议区间(160–240, 软顶 340)")
    clips = prompt_gate_mod._find_clip_hits(pos_lines)
    if clips:
        warns.append(f"{sid}: 命中 L0 截断诱发词 {clips[:4]}")
    code_leaks = sorted(set(prompt_gate_mod.CODE_TOKEN_LEAK_RE.findall(brief_body)))
    if code_leaks:
        warns.append(f"{sid}: 泄漏工程/代码标识符 {code_leaks[:4]}")
    neg_cnt = len(prompt_gate_mod.NEG_RULE_RE.findall(brief_body))
    if neg_cnt > prompt_gate_mod.PAYLOAD_MAX_NEG_RULES:
        warns.append(f"{sid}: 否定禁令词超载({neg_cnt}>{prompt_gate_mod.PAYLOAD_MAX_NEG_RULES})")
    gw = prompt_gate_mod.detect_brief_ghostwriting(brief_body)
    if gw["hard"]:
        warns.append(f"{sid}: 疑似无引号越界代写台词 {gw['samples'][:3]}")
    cramped = [int(m.group(1)) for m in prompt_gate_mod.CRAMPED_LINE_CAP_RE.finditer(brief_body) if int(m.group(1)) < prompt_gate_mod.MIN_WINDOW_LINE_CAP]
    if cramped:
        warns.append(f"{sid}: 行数上限过窄({min(cramped)}行<{prompt_gate_mod.MIN_WINDOW_LINE_CAP}行，会压爆 Axis2，请改为不超过 26 行)")
    return warns


def lint_architect_output(task: str, text: str, *, expected_scenes: Optional[List[str]] = None) -> Dict[str, Any]:
    """Mechanical boundary check ensuring Architect does not leak dialogue, micro-actions, or L0 traps."""
    quoted_hits: List[str] = []
    for line in text.splitlines():
        if re.search(r"DO NOT SAY|禁说破|禁词|称呼|标题|章节", line, flags=re.I):
            continue
        for m in QUOTE_PAT.finditer(line):
            frag = m.group(1).strip()
            if len(CJK_RE.findall(frag)) >= 6:
                quoted_hits.append(frag)
        for m in SPEECH_VERB_QUOTE_PAT.finditer(line):
            frag = m.group(1).strip()
            if frag not in quoted_hits:
                quoted_hits.append(frag)

    micro_hits = MICRO_ACTION_SLIPS.findall(text)
    cjk_len = len(CJK_RE.findall(text))
    warnings: List[str] = []

    if quoted_hits:
        warnings.append(f"疑似越权拟写台词/金句 {len(quoted_hits)} 处: {quoted_hits[:3]}")
    if micro_hits:
        warnings.append(f"疑似越权写微表情/镜头摆拍: {sorted(set(micro_hits))}")

    blueprint_chapters = 0
    missing_fields: Dict[str, List[str]] = {}
    batch_scenes: List[str] = []
    structural_errors: List[str] = []
    if task in ("blueprint", "refactor"):
        sections = re.split(r"(?m)^###\s+", text)
        for sec in sections[1:]:
            head = sec.splitlines()[0].strip()
            blueprint_chapters += 1
            miss = [f for f in BLUEPRINT_REQUIRED_FIELDS if f not in sec]
            if miss:
                missing_fields[head] = miss
        if blueprint_chapters == 0:
            warnings.append(f"{task} 未检测到任何 `### <scene_id>` 章节块")
        if missing_fields:
            warnings.append(f"部分章节缺少标准字段: {missing_fields}")
    elif task == "brief":
        warnings.extend(_lint_single_brief_l0("brief", text))
    elif task == "brief-batch":
        items, dup_ids, empty_ids = parse_brief_batch_strict(text)
        parsed = {sid: body for sid, body in items if body}
        batch_scenes = [sid for sid, _ in items]
        if not items:
            msg = "brief-batch 未检测到任何 `=== SCENE: <scene_id> ===` 分隔块"
            warnings.append(msg)
            structural_errors.append(msg)
        if dup_ids:
            msg = f"brief-batch 存在重复章节 ID（禁止覆盖）: {dup_ids}"
            warnings.append(msg)
            structural_errors.append(msg)
        if empty_ids:
            msg = f"brief-batch 存在空内容章节块: {empty_ids}"
            warnings.append(msg)
            structural_errors.append(msg)
        if expected_scenes:
            exp_set = set(expected_scenes)
            got_set = set(parsed.keys())
            missing = [s for s in expected_scenes if s not in got_set]
            extra = sorted(got_set - exp_set)
            if missing:
                msg = f"brief-batch 缺少目标章节: {missing}"
                warnings.append(msg)
                structural_errors.append(msg)
            if extra:
                msg = f"brief-batch 包含多余未请求章节: {extra}"
                warnings.append(msg)
                structural_errors.append(msg)
        for sid, body in items:
            if body:
                warnings.extend(_lint_single_brief_l0(sid, body))

    return {
        "ok": len(warnings) == 0,
        "structural_ok": len(structural_errors) == 0,
        "structural_errors": structural_errors,
        "task": task,
        "cjk_len": cjk_len,
        "quoted_dialogue_hits": quoted_hits,
        "micro_action_hits": sorted(set(micro_hits)),
        "blueprint_chapters": blueprint_chapters,
        "batch_scenes": batch_scenes,
        "missing_fields": missing_fields,
        "warnings": warnings,
    }


def map_model_for_endpoint(model_name: str, target_base_url: str) -> str:
    """Translate relay Claude slugs (e.g. claude-opus-5-6) to OpenRouter slugs (anthropic/claude-opus-5.6)."""
    return llm_mod.map_model_for_endpoint(model_name, target_base_url, DEFAULT_ARCHITECT_MODEL)


def run_architect(
    task: str,
    input_pack: str,
    *,
    blueprint_text: str = "",
    scene_id: str = "",
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    max_tokens: Optional[int] = None,
    system_prompt_path: Optional[Path] = None,
    style_card_path: Optional[Path] = None,
) -> Dict[str, Any]:
    model_name = (
        model
        or os.environ.get("ARCHITECT_MODEL", "").strip()
        or os.environ.get("MACRO_QA_MODEL", "").strip()
        or DEFAULT_ARCHITECT_MODEL
    )
    resolved_key = (
        api_key
        or os.environ.get("ARCHITECT_API_KEY", "").strip()
        or os.environ.get("MACRO_QA_API_KEY", "").strip()
        or os.environ.get("OPENROUTER_API_KEY", "").strip()
    )
    if not resolved_key:
        raise RuntimeError(
            "No API key found. Set ARCHITECT_API_KEY, MACRO_QA_API_KEY, or OPENROUTER_API_KEY."
        )
    resolved_base = (
        base_url
        or os.environ.get("ARCHITECT_BASE_URL", "").strip()
        or os.environ.get("MACRO_QA_BASE_URL", "").strip()
        or os.environ.get("OPENROUTER_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    ).rstrip("/")
    token_budget = max_tokens or int(os.environ.get("ARCHITECT_MAX_TOKENS", str(DEFAULT_ARCHITECT_MAX_TOKENS)))

    fb_base = (
        os.environ.get("ARCHITECT_FALLBACK_BASE_URL", "").strip()
        or os.environ.get("MACRO_QA_FALLBACK_BASE_URL", "").strip()
        or os.environ.get("OPENROUTER_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    ).rstrip("/")
    fb_key = (
        os.environ.get("ARCHITECT_FALLBACK_API_KEY", "").strip()
        or os.environ.get("MACRO_QA_FALLBACK_API_KEY", "").strip()
        or os.environ.get("OPENROUTER_API_KEY", "").strip()
    )
    fb_model = (
        os.environ.get("ARCHITECT_FALLBACK_MODEL", "").strip()
        or os.environ.get("MACRO_QA_FALLBACK_MODEL", "").strip()
        or None
    )

    sys_prompt = load_architect_system_prompt(system_prompt_path, style_card_path)
    user_prompt = build_architect_user_prompt(
        task, input_pack, blueprint_text=blueprint_text, scene_id=scene_id
    )

    call_res = llm_mod.chat_complete_with_fallback(
        sys_prompt=sys_prompt,
        user_prompt=user_prompt,
        model=model_name,
        base_url=resolved_base,
        api_key=resolved_key,
        max_tokens=token_budget,
        timeout=240,
        fallback_base_url=fb_base,
        fallback_api_key=fb_key,
        fallback_model=fb_model,
        label="ARCHITECT",
    )
    raw = call_res["text"]
    exp_scenes = [s.strip() for s in scene_id.split(",") if s.strip()] if task == "brief-batch" else None
    lint = lint_architect_output(task, raw, expected_scenes=exp_scenes)
    if call_res["finish_reason"] == "length":
        lint["warnings"].append(f"输出达到 max_tokens={token_budget} 上限被截断(finish_reason=length)，请调大 --max-tokens")
        lint["ok"] = False

    return {
        "task": task,
        "model": call_res["model"],
        "base_url": call_res["base_url"],
        "fallback_used": call_res["fallback_used"],
        "fallback_reason": call_res["fallback_reason"],
        "finish_reason": call_res["finish_reason"],
        "max_tokens": token_budget,
        "elapsed_s": call_res["elapsed_s"],
        "cost_usd": call_res["cost_usd"],
        "lint": lint,
        "text": raw,
        "usage": call_res["usage"],
    }


def offline_self_test() -> bool:
    good_bp = """全线总纲：契约悬而不破，重金投入拉满悬念，终局划契见真心。

### v2_a2c2《交完班》
- 情绪位移：按契听差 → 第一次主动多留片刻
- 事件与玩法锚点：打烊交账后她未立刻离开，隔窗谈及母亲旧案以外的个人心事。
- 潜台词暗流：她开始把窗口当成可以卸下防备的地方。
- DO NOT SAY：不恨了、就算没卖身契也不走、我喜欢你
- 前后衔接：承接前幕护短与围裙日常，为第三幕重金投入蓄势。"""
    l1 = lint_architect_output("blueprint", good_bp)
    assert l1["ok"] and l1["blueprint_chapters"] == 1, l1

    bad_bp = """### v2_a4c2《旧约那一页》
- 情绪位移：戒备 → 敞开
- 事件与玩法锚点：她说“你往我身上砸了那么多钱等的不就是今天收网变现吗”，店主只说：“你签。”，他指节发白。
- 潜台词暗流：无
- DO NOT SAY：爱
- 前后衔接：接结局。"""
    l2 = lint_architect_output("blueprint", bad_bp)
    assert not l2["ok"] and len(l2["quoted_dialogue_hits"]) == 2 and "指节发白" in l2["micro_action_hits"], l2
    assert map_model_for_endpoint("claude-opus-5-6", "https://openrouter.ai/api/v1") == "anthropic/claude-opus-5.6"
    assert map_model_for_endpoint("claude-sonnet-5-6", "https://openrouter.ai/api/v1") == "anthropic/claude-sonnet-5.6"

    batch_sample = (
        "=== SCENE: demo_a ===\n"
        "# 场景：demo_a《旧货抬价》\n"
        "- 来客与空间：纯爱线终局后白昼窗口，埃莉诺便装在窗外，店主在窗内，无第三方。\n"
        "- 剧情推进：一名上层旧识刚在外头托她面子想压价买店里一件旧货，她当场挡回后顺路来窗前叮嘱店主按足价开。店主随口报出足价，她反嫌低了，理直气壮替店主往高里抬，停在她得意护短处。\n"
        "- 契约与禁忌：纯线性窗口对话，不超过 24 行，单行 ≤32 字；禁词：主人、晚班铃。\n\n"
        "=== SCENE: demo_b ===\n"
        "# 场景：demo_b《照旧收费》\n"
        "- 来客与空间：革命军线终局后白昼窗口，埃莉诺制服在窗外，店主在窗内，无第三方。\n"
        "- 剧情推进：近来托她办事的人多，有人塞来一只旧怀表口称不值钱，她拿来请店主掌眼。店主估出高价，她明白分量太重决定退回；店主仍按老规矩伸手收看货费，她反倒松快付账，停在克制余韵处。\n"
        "- 契约与禁忌：纯线性窗口对话，不超过 24 行，单行 ≤32 字；禁词：主人、告白。\n"
    )
    parsed_b = parse_brief_batch(batch_sample)
    assert sorted(parsed_b.keys()) == ["demo_a", "demo_b"], parsed_b
    lb = lint_architect_output("brief-batch", batch_sample, expected_scenes=["demo_a", "demo_b"])
    assert lb["ok"] and lb["batch_scenes"] == ["demo_a", "demo_b"], lb
    lb_dup = lint_architect_output(
        "brief-batch",
        batch_sample + "\n=== SCENE: demo_a ===\n重复块\n=== SCENE: demo_c ===\n多余块\n",
        expected_scenes=["demo_a", "demo_b"],
    )
    assert not lb_dup["ok"] and any("重复" in w for w in lb_dup["warnings"]) and any("多余" in w for w in lb_dup["warnings"]), lb_dup
    lb_bad = lint_architect_output("brief", batch_sample + "\n前情 MaidV2State.Ended==true，拿不到。", expected_scenes=None)
    assert not lb_bad["ok"] and any("CODE_TOKEN_LEAK" in w or "代码" in w for w in lb_bad["warnings"]), lb_bad
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Upstream Narrative Route Architect CLI (v8.2.1)")
    ap.add_argument("--task", choices=("review", "blueprint", "refactor", "brief", "brief-batch"), default="blueprint")
    ap.add_argument("--principles", type=Path, default=None, help="Layer-3: Project principles file (e.g. PROJECT_PRINCIPLES.md)")
    ap.add_argument("--worldbook", type=Path, default=None, help="Layer-3: Worldview & gameplay mechanics boundary file")
    ap.add_argument("--route-doc", type=Path, default=None, help="Layer-3: Author route direction, anchors & chapter contracts")
    ap.add_argument("--state-facts", type=Path, default=None,
                    help="Layer-3: Optional cross-chapter story_state_facts.json continuity ledger")
    ap.add_argument("--route", default=None, help="Optional route filter for --state-facts (e.g. maid | rev | love | dual)")
    ap.add_argument("--input", type=Path, default=None, help="Optional single combined input pack (alternative to modular flags)")
    ap.add_argument("--style", type=Path, default=None, help="Optional Layer-2 role style overlay card")
    ap.add_argument("--blueprint", type=Path, default=None, help="Approved Product A blueprint (for --task brief / brief-batch)")
    ap.add_argument("--scene", default="", help="Target scene_id (required when --task brief)")
    ap.add_argument("--scenes", default="", help="Comma-separated scene_ids (for --task brief-batch)")
    ap.add_argument("--model", default=None)
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--max-tokens", type=int, default=None, help=f"Max output+thinking tokens (default: {DEFAULT_ARCHITECT_MAX_TOKENS})")
    ap.add_argument("--system-prompt", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None, help="Save markdown output (and .meta.json alongside)")
    ap.add_argument("--out-dir", type=Path, default=None, help="For --task brief-batch: auto-split into brief_<scene_id>.md files here")
    ap.add_argument("--allow-warn", action="store_true", help="Exit 0 even when architect lint emits warnings")
    ap.add_argument("--offline-self-test", action="store_true")
    args = ap.parse_args()

    if args.offline_self_test:
        offline_self_test()
        print("OK run_architect offline self-test passed.")
        return 0

    if not any((args.principles, args.worldbook, args.route_doc, args.state_facts, args.input)):
        ap.error("Provide modular Layer-3 inputs (--principles / --worldbook / --route-doc / --state-facts) or --input.")
    if args.task == "brief" and not args.scene:
        ap.error("--scene is required when --task brief.")
    if args.task == "brief-batch" and not (args.scenes or args.blueprint):
        ap.error("--scenes or --blueprint is required when --task brief-batch.")

    target_scene_spec = args.scenes.strip() if args.task == "brief-batch" else args.scene.strip()
    input_pack = compose_meta_worldbook(
        principles_path=args.principles,
        worldbook_path=args.worldbook,
        route_doc_path=args.route_doc,
        combined_input_path=args.input,
        state_facts_path=args.state_facts,
        route=args.route,
        scene_id=args.scene if args.task == "brief" else "",
    )
    bp_text = args.blueprint.read_text(encoding="utf-8-sig") if args.blueprint else ""
    res = run_architect(
        args.task,
        input_pack,
        blueprint_text=bp_text,
        scene_id=target_scene_spec,
        model=args.model,
        base_url=args.base_url,
        max_tokens=args.max_tokens,
        system_prompt_path=args.system_prompt,
        style_card_path=args.style,
    )

    lint = res["lint"]
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(res["text"] + "\n", encoding="utf-8")
        meta = {k: v for k, v in res.items() if k != "text"}
        meta["approved"] = bool(lint["ok"])
        args.out.with_suffix(".meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    if args.task == "brief-batch" and args.out_dir:
        structural_ok = bool(lint.get("structural_ok", lint["ok"]))
        if structural_ok and (lint["ok"] or args.allow_warn) and res.get("finish_reason") != "length":
            args.out_dir.mkdir(parents=True, exist_ok=True)
            split_map = parse_brief_batch(res["text"])
            for sid, body in split_map.items():
                (args.out_dir / f"brief_{sid}.md").write_text(body.strip() + "\n", encoding="utf-8")
            print(f"Split {len(split_map)} brief(s) -> {args.out_dir}: {sorted(split_map.keys())}")
        else:
            print("[WARN] brief-batch structural/lint failed or output truncated; skipped writing split brief files to --out-dir.", flush=True)

    print(f"=== Architect [{res['task']} | {res['model']}] ({res['elapsed_s']}s) ===")
    print(f"LINT: {'PASS' if lint['ok'] else 'WARN'} | approved={lint['ok']} | cjk={lint['cjk_len']} | warnings={lint['warnings']}")
    print(res["text"])
    structural_ok = bool(lint.get("structural_ok", True))
    return 0 if (structural_ok and (lint["ok"] or args.allow_warn)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
