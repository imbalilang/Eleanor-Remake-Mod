#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Portable Standalone P5 Dual-Axis Human-Feel Screener & Pareto Replacement Gate.

Zero workspace dependencies: loads the immutable frozen P4 v3.0 snapshot directly
from ../resources/p4_frozen_v3.json and supports:
  - Bracket scripts: [旁白|...] / [角色|对白|...] / [角色|表情|...] / [区块|...]
  - CG theatre scripts: **CG后** / **选1** / **选2** / **合流** / **切图** / 角色　正文
  - JSON arrays: [{"speaker": "...", "text": "..."}]

CLI usage:
  python scripts/eval_p5.py --file draft.txt [--mode window|cg-theatre] [--route generic] [--json]
  python scripts/eval_p5.py --compare old.txt new.txt [--mode window|cg-theatre] [--route generic] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
FROZEN_PATH = SKILL_DIR / "resources" / "p4_frozen_v3.json"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import eval_gauge_p4 as p4mod  # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")

AI_ROMANCE_CLICHE_RE = re.compile(
    r"脸颊微红|唇角[^。！？]{0,4}弯起|耳尖泛起|眼里却带着笑|温热[^。！？]{0,4}呼吸|"
    r"嗓音压得极软|眸色微暗|心头微微一颤|喉结滚动|空气仿佛凝固"
)

PERFORMED_BANTER_RE = re.compile(
    r"怎么[，,]你还想|少拿这话|打一开始就没安好心|谁说我不|干嘛[，,]你不就是|"
    r"那还用你说|别得意忘形|少在这儿绕弯子|你可别跟我说|听见没有[，,]主人"
)

# 9 SillyTavern / AIbot flirting cliché families (hard zero-tolerance gate)
AIBOT_FLIRT_PATS: List[Tuple[str, str]] = [
    ("耳尖/耳根红", r"耳[尖根](泛红|微红|通红|发红|微热|发烫|红着|骤红|烧|热)"),
    ("微凉/微热指尖", r"(微凉|微热|滚烫)的?指尖|指尖(微凉|微热|轻轻|轻搭|勾住|滑过|摩挲|蜷)"),
    ("呼吸/鼻尖/耳畔", r"呼吸(拂过|温热|放缓|近得)|鼻尖(几乎)?(蹭|相抵|拂)|拂过.*(耳畔|鼻尖|手背)"),
    ("俯身/倾身贴近", r"欺身|(?:俯身|倾身|探身|贴近|凑近).{0,8}(?:窗|耳|肩|脸|台|近)"),
    ("勾住衣袖/尾指", r"(勾住|钩住|搭上|蹭过).{0,6}(尾指|手指|衣袖|袖口|手背|衣角)"),
    ("某人", r"某人"),
    ("少拿…/算你…", r"少(拿|来|糊弄|笑|得意|贫嘴|瞧不起|说这种|啰嗦)|算你(会说话|眼光|识相|眼神|守信|有心)"),
    ("唇角/眉眼弯起", r"(唇角|嘴角|眉眼|眼角).{0,4}(弯|勾|翘)"),
    ("微X叠词", r"微[凉热红颤喘笑软]"),
]

# Explicit anatomical/fluid terms prohibited in Steam-safe indirect intimate writing
SENSITIVE_EXPLICIT_WORDS: List[str] = [
    "肉棒", "阴茎", "阳具", "龟头", "铃口", "小穴", "嫩穴", "蜜穴", "花穴", "后穴",
    "阴蒂", "乳头", "精液", "白浊", "爱液", "淫水", "口交", "肛交", "乳交",
    "中出", "内射", "颜射", "射精", "高潮喷", "潮吹", "抽插", "套弄", "母狗",
]
SENSITIVE_HANDJOB_RE = re.compile(r"(?<![亲顺随单双左右手])手交(?![给代接到出了回还换])")
SENSITIVE_INSERT_RE = re.compile(r"插进(?!.{0,3}(?:发间|头发|发丝|发里|衣兜|口袋|兜里|袖口|泥里|土里))")

# AI essay/report summary markers watched in intimate CG theatre mode
CG_ESSAY_SLIPS: List[str] = [
    "不知过了多久", "平日", "原本端着", "嗔怪", "微微发颤",
    "今晚谁也别想睡", "别想出这道帘子",
]

NARRATOR_THIRD_PERSON_RE = re.compile(r"店主|老板|玩家")
PAREN_ACTION_RE = re.compile(r"[（(][^）)]{1,20}[）)]")
BRACKET_LINE_RE = re.compile(r"^\[([^|\[\]]+)(?:\|(?:对白|旁白))?\|(.+)\]$")
BRACKET_EXPR_RE = re.compile(r"^\[([^|\[\]]+)\|表情\|([a-z_]+)\]$")
BRACKET_BLOCK_RE = re.compile(r"^\[区块\|([a-zA-Z0-9_.\-]+)\]$")
CHOICE_LINE_RE = re.compile(r"^\*\*选(\d+)\*\*\s*　?\s*(.+)$")

NARRATOR_ALIASES = {"narrator", "narration", "旁白"}
PLAYER_ALIASES = {"player", "店主", "玩家", "主角"}

_CACHED_ENG: Optional[p4mod.P4OutOfFoldEngine] = None


def get_frozen_p4_engine(frozen_path: Path = FROZEN_PATH) -> p4mod.P4OutOfFoldEngine:
    """Load the immutable frozen P4 v3.0 engine (standalone, zero workspace files)."""
    global _CACHED_ENG
    if _CACHED_ENG is None:
        if not frozen_path.exists():
            raise FileNotFoundError(f"Missing frozen P4 snapshot: {frozen_path}")
        _CACHED_ENG = p4mod.P4OutOfFoldEngine(
            units=[],
            use_expanded_vanilla=True,
            frozen_path=frozen_path,
            rebuild_frozen=False,
        )
    return _CACHED_ENG


def _normalize_speaker(sp: str) -> str:
    s = str(sp or "").strip()
    sl = s.lower()
    if sl in NARRATOR_ALIASES:
        return "Narrator"
    if sl in PLAYER_ALIASES:
        return "Player"
    return s or "NPC"


VALID_EXPR_TAGS = {"angry", "determined", "hurt", "neutral", "sad", "serious", "smile", "soft", "tsun"}
EXPR_FALLBACK_MAP = {
    "tired": "sad",
    "shy": "tsun",
    "blush": "soft",
    "happy": "smile",
    "calm": "neutral",
    "cold": "serious",
    "smirk": "smile",
}


def parse_script_text(raw: str, default_bid: str = "scene") -> Tuple[List[Tuple[str, int, str, str]], dict]:
    """Auto-parse bracket scripts, CG theatre scripts, or JSON arrays into score records."""
    stripped = raw.strip()
    meta = {
        "format": "unknown",
        "choice_labels": [],
        "cg_swaps": [],
        "expr_count": 0,
        "unknown_expr_tags": [],
        "expr_normalize_hints": {},
        "unparsed_lines": [],
    }

    # 1. JSON format
    if stripped.startswith("[") or stripped.startswith("{"):
        try:
            obj = json.loads(stripped)
            lines_list = None
            if isinstance(obj, list):
                lines_list = obj
            elif isinstance(obj, dict):
                if "lines" in obj and isinstance(obj["lines"], list):
                    lines_list = obj["lines"]
                else:
                    # dict of block_id -> list of {speaker, text}
                    recs = []
                    idx = 0
                    for bid, val in obj.items():
                        arr = val["lines"] if isinstance(val, dict) and "lines" in val else val
                        if isinstance(arr, list):
                            for row in arr:
                                if isinstance(row, dict) and (row.get("text") or row.get("zh")):
                                    sp = _normalize_speaker(row.get("speaker") or row.get("spk") or "NPC")
                                    tx = str(row.get("text") or row.get("zh") or "").strip()
                                    if row.get("expr"):
                                        meta["expr_count"] += 1
                                    recs.append((str(bid), idx, sp, tx))
                                    idx += 1
                    if recs:
                        meta["format"] = "json_blocks"
                        return recs, meta
            if lines_list is not None:
                recs = []
                for idx, row in enumerate(lines_list):
                    if isinstance(row, dict):
                        sp = _normalize_speaker(row.get("speaker") or row.get("spk") or "NPC")
                        tx = str(row.get("text") or row.get("zh") or "").strip()
                        if row.get("expr"):
                            meta["expr_count"] += 1
                        if tx:
                            recs.append((default_bid, idx, sp, tx))
                meta["format"] = "json_lines"
                return recs, meta
        except json.JSONDecodeError:
            pass

    # 2. Line-oriented text (bracket window script OR CG theatre script)
    recs: List[Tuple[str, int, str, str]] = []
    cur_bid = default_bid
    idx = 0
    saw_bracket = False
    saw_cg = False

    for raw_line_no, raw_ln in enumerate(raw.splitlines(), 1):
        s = raw_ln.strip()
        if not s or s.startswith("```") or s.startswith(">") or s.startswith("#") or s.startswith("[/区块"):
            continue
        m_blk = BRACKET_BLOCK_RE.match(s)
        if m_blk:
            cur_bid = m_blk.group(1)
            saw_bracket = True
            continue
        m_ex = BRACKET_EXPR_RE.match(s)
        if m_ex:
            meta["expr_count"] += 1
            parts = s.strip("[]").split("|")
            if len(parts) >= 3:
                etag = parts[2].strip().lower()
                if etag and etag not in VALID_EXPR_TAGS:
                    if etag not in meta["unknown_expr_tags"]:
                        meta["unknown_expr_tags"].append(etag)
                    meta["expr_normalize_hints"][etag] = EXPR_FALLBACK_MAP.get(etag, "neutral")
            saw_bracket = True
            continue
        if s in ("**CG后**", "**合流**", "**交易后**", "**成交**", "**未成交**", "**睡前**"):
            cur_bid = "cg_post" if s == "**CG后**" else ("cg_merge" if s == "**合流**" else s.strip("*"))
            saw_cg = True
            continue
        if s.startswith("**图上"):
            saw_cg = True
            continue
        if s.startswith("**切图**"):
            _, _, key = s.partition("　")
            meta["cg_swaps"].append(key.strip())
            saw_cg = True
            continue
        m_ch = CHOICE_LINE_RE.match(s)
        if m_ch:
            label = m_ch.group(2).strip()
            meta["choice_labels"].append(label)
            cur_bid = f"choice_{m_ch.group(1)}"
            recs.append((cur_bid, idx, "Player", label))
            idx += 1
            saw_cg = True
            continue
        m_br = BRACKET_LINE_RE.match(s)
        if m_br:
            sp = _normalize_speaker(m_br.group(1))
            tx = m_br.group(2).strip()
            if tx:
                recs.append((cur_bid, idx, sp, tx))
                idx += 1
            saw_bracket = True
            continue
        # Full-width space `角色　正文`
        if "　" in s:
            who, _, tx = s.partition("　")
            who = who.strip()
            tx = tx.strip()
            if who == "切图":
                meta["cg_swaps"].append(tx)
                saw_cg = True
                continue
            if who and tx and len(who) <= 8:
                recs.append((cur_bid, idx, _normalize_speaker(who), tx))
                idx += 1
                saw_cg = True
                continue
        # P0-03: never silently drop malformed/unrecognized non-empty script lines
        meta["unparsed_lines"].append({"line_no": raw_line_no, "text": s[:80]})

    meta["format"] = "cg_theatre" if saw_cg and not saw_bracket else ("bracket" if saw_bracket else "plain")
    return recs, meta


def _strip_inline_action(text: str) -> str:
    t = re.sub(r"</?i>", lambda m: "（" if m.group(0) == "<i>" else "）", text)
    t = re.sub(r"（[^）]*）|\([^)]*\)|\*[^*]*\*", "", t)
    return t.strip()


def compute_axis2_rhythm(records: Sequence[Tuple[str, int, str, str]]) -> dict:
    npc_lines = [
        t for _, _, sp, t in records
        if str(sp).lower() not in ("narrator", "player", "security_notice", "narration", "旁白", "店主", "玩家")
    ]
    nar_lines = [t for _, _, sp, t in records if str(sp).lower() in NARRATOR_ALIASES]
    pl_lines = [t for _, _, sp, t in records if str(sp).lower() in PLAYER_ALIASES]

    clean_npc = [c for c in (_strip_inline_action(t) for t in npc_lines) if CJK.findall(c)]
    n = len(clean_npc)
    if n == 0:
        return {
            "n_npc": 0, "n_nar": len(nar_lines), "n_pl": len(pl_lines),
            "mean_len": 0.0, "sd_len": 0.0, "cv_len": 0.0,
            "short12_raw": 0.0, "short12_nat": 0.0, "long20_rate": 0.0,
            "comma_rate": 0.0, "max_comma_streak": 0, "staccato_rate": 0.0,
            "cliche_hits": 0, "performed_banter_hits": 0, "rhythm_score": 0.0,
        }

    lens = [len(CJK.findall(t)) for t in clean_npc]
    mean_l = statistics.mean(lens)
    sd_l = statistics.stdev(lens) if n > 1 else 0.0
    cv_l = sd_l / mean_l if mean_l > 0 else 0.0

    short12_raw_cnt = 0
    short12_nat_cnt = 0
    staccato_cnt = 0
    for t, L in zip(clean_npc, lens):
        is_clip = bool(p4mod.CLIPPED_TRUNC_RE.search(t))
        is_stacc = (L <= 3 and t.endswith("。"))
        if is_stacc:
            staccato_cnt += 1
        if L <= 12:
            short12_raw_cnt += 1
            if not is_clip and not is_stacc:
                short12_nat_cnt += 1

    short12_raw = short12_raw_cnt / n
    short12_nat = short12_nat_cnt / n
    long20_rate = sum(1 for L in lens if L >= 20) / n
    comma_rate = sum(1 for t in clean_npc if "，" in t) / n

    max_streak = 0
    cur = 0
    prev_bid = None
    for bid, _, sp, txt in records:
        spl = str(sp).lower()
        if spl in ("narrator", "player", "security_notice", "narration", "旁白", "店主", "玩家"):
            if spl in PLAYER_ALIASES:
                cur = 0
            continue
        if bid != prev_bid:
            cur = 0
            prev_bid = bid
        ct = _strip_inline_action(txt)
        if not CJK.findall(ct):
            continue
        if "，" in ct:
            cur += 1
            if cur > max_streak:
                max_streak = cur
        else:
            cur = 0

    all_text = "\n".join(t for _, _, _, t in records)
    cliche_hits = len(AI_ROMANCE_CLICHE_RE.findall(all_text))
    banter_hits = len(PERFORMED_BANTER_RE.findall("\n".join(clean_npc)))

    def _ramp(val: float, lo: float, hi: float) -> float:
        return 0.5 if hi == lo else max(0.0, min(1.0, (val - lo) / (hi - lo)))

    s_cv = _ramp(cv_l, 0.20, 0.48)
    s_short = _ramp(short12_nat, 0.06, 0.42)
    if short12_nat > 0.72:
        s_short = max(0.3, s_short - (short12_nat - 0.72) * 2.0)
    s_comma = _ramp(0.92 - comma_rate, 0.0, 0.40)
    s_streak = _ramp(8.0 - max_streak, 0.0, 6.0)
    stacc_pen = min(0.25, staccato_cnt / n * 1.5)
    cliche_pen = min(0.25, cliche_hits * 0.12)
    banter_pen = min(0.20, max(0, banter_hits - 1) * 0.06)

    rhythm_score = max(
        0.0,
        min(
            1.0,
            0.35 * s_cv + 0.30 * s_short + 0.22 * s_comma + 0.13 * s_streak
            - stacc_pen - cliche_pen - banter_pen,
        ),
    )
    return {
        "n_npc": n, "n_nar": len(nar_lines), "n_pl": len(pl_lines),
        "mean_len": round(mean_l, 1), "sd_len": round(sd_l, 1), "cv_len": round(cv_l, 3),
        "short12_raw": round(short12_raw, 3), "short12_nat": round(short12_nat, 3),
        "long20_rate": round(long20_rate, 3), "comma_rate": round(comma_rate, 3),
        "max_comma_streak": max_streak, "staccato_rate": round(staccato_cnt / n, 3),
        "cliche_hits": cliche_hits, "performed_banter_hits": banter_hits,
        "rhythm_score": round(rhythm_score, 3),
    }


def detect_aibot_flirt(records: Sequence[Tuple[str, int, str, str]]) -> List[Dict[str, object]]:
    hits = []
    for _, idx, sp, txt in records:
        for name, pat in AIBOT_FLIRT_PATS:
            m = re.search(pat, txt)
            if m:
                hits.append({"line_idx": idx, "speaker": sp, "type": name, "match": m.group(0), "text": txt})
    return hits


def score_p5_scene(
    eng: p4mod.P4OutOfFoldEngine,
    records: List[Tuple[str, int, str, str]],
    *,
    route: Optional[str] = None,
    mode: str = "window",
    forbidden_words: Optional[Sequence[str]] = None,
    max_line_chars: int = 32,
    max_total_lines: Optional[int] = 48,
    p5_gate: float = 0.0,
    choice_labels: Optional[Sequence[str]] = None,
    unparsed_lines: Optional[Sequence[dict]] = None,
    truncated: bool = False,
) -> dict:
    """Unified dual-axis P4-primary + rhythm + redline evaluation for window & CG theatre."""
    if not records:
        raise ValueError("No dialogue lines parsed from input.")

    r_all = eng.score_records(records, route=route)
    dlg_recs = [r for r in records if str(r[2]).lower() not in NARRATOR_ALIASES]
    r_dlg = eng.score_records(dlg_recs, route=route)

    t1 = r_all.get("track1") or {}
    t1d = r_dlg.get("track1") or {}
    ax2 = compute_axis2_rhythm(records)

    p4_all_refused = r_all.get("status") == "refused" or r_all.get("p4") is None
    p4_dlg_refused = r_dlg.get("status") == "refused" or r_dlg.get("p4") is None
    p4_all_val: Optional[float] = None if p4_all_refused else float(r_all["p4"])
    # P1-02: NEVER borrow p4_all when dialogue-only P4 is refused (<30 CJK)!
    p4_dlg_val: Optional[float] = None if p4_dlg_refused else float(r_dlg["p4"])

    dlg_cjk = int(t1d.get("n_cjk", sum(len(CJK.findall(t)) for _, _, _, t in dlg_recs)))
    low_confidence = bool(r_dlg.get("low_conf", True))
    evidence_sufficient = (not p4_dlg_refused) and (not low_confidence)
    refusal_reason = str(r_dlg.get("reason", "")) if p4_dlg_refused else ""

    dx_all_val = float(t1.get("delex_np", 0.0)) if not p4_all_refused else 0.0
    dx_dlg = float(t1d.get("delex_np", 0.0)) if not p4_dlg_refused else 0.0
    clip_all = float(t1.get("clipped_trunc", 0.0))
    clip_pen = min(0.35, clip_all * 5.0)
    # P4-primary scoring: P4_dlg dominates (65%) with Axis2 rhythm as secondary guard (35%)
    axis1 = max(0.0, min(1.0, (p4_dlg_val if p4_dlg_val is not None else 0.0) - clip_pen))
    p5_mech = round(0.65 * axis1 + 0.35 * ax2["rhythm_score"], 3)

    if p4_dlg_val is None:
        band = "拒评(对白过短<30字)"
    elif low_confidence:
        band = f"低置信(对白{dlg_cjk}字<250)"
    elif p4_dlg_val >= 0.55:
        band = "优秀(P4≥0.55)"
    elif p4_dlg_val >= 0.45:
        band = "改写达标(P4≥0.45)"
    elif p4_dlg_val >= 0.35:
        band = "新稿及格(P4≥0.35)"
    else:
        band = "不及格(P4<0.35)"

    aibot_detail = detect_aibot_flirt(records)
    forb_words = list(forbidden_words or [])
    forb_hits: List[str] = []
    over_lines: List[Dict[str, object]] = []
    nar_3p: List[Dict[str, object]] = []
    paren_hits: List[Dict[str, object]] = []
    sens_hits: List[str] = []
    essay_slips: List[str] = []
    inline_tag_hits = 0
    tilde_hits = 0

    for _, idx, sp, txt in records:
        for fw in forb_words:
            if fw and fw in txt:
                forb_hits.append(fw)
        if len(txt) > max_line_chars:
            over_lines.append({"line_idx": idx, "speaker": sp, "len": len(txt), "text": txt})
        if str(sp).lower() in NARRATOR_ALIASES and NARRATOR_THIRD_PERSON_RE.search(txt):
            nar_3p.append({"line_idx": idx, "text": txt})
        if PAREN_ACTION_RE.search(txt):
            paren_hits.append({"line_idx": idx, "text": txt})
        if "<i>" in txt or "</i>" in txt:
            inline_tag_hits += 1
        if "~" in txt or "～" in txt:
            tilde_hits += 1
        for sw in SENSITIVE_EXPLICIT_WORDS:
            if sw in txt:
                sens_hits.append(sw)
        if SENSITIVE_HANDJOB_RE.search(txt):
            sens_hits.append("手交")
        if SENSITIVE_INSERT_RE.search(txt):
            sens_hits.append("插进")
        if mode == "cg-theatre":
            for ew in CG_ESSAY_SLIPS:
                if ew in txt:
                    essay_slips.append(ew)

    choice_over24 = [lbl for lbl in (choice_labels or []) if len(lbl) > 24]
    cjk = sum(len(CJK.findall(t)) for _, _, _, t in records)
    n_lines = len(records)
    line_cap_ok = (max_total_lines is None) or (n_lines <= max_total_lines)

    hard_reasons: List[str] = []
    if aibot_detail:
        hard_reasons.append(f"aibot={len(aibot_detail)}")
    if over_lines:
        hard_reasons.append(f"over{max_line_chars}={len(over_lines)}")
    if choice_over24:
        hard_reasons.append(f"choice_over24={len(choice_over24)}")
    if forb_hits:
        hard_reasons.append(f"forb={sorted(set(forb_hits))}")
    if nar_3p:
        hard_reasons.append(f"nar3p={len(nar_3p)}")
    if paren_hits:
        hard_reasons.append(f"paren={len(paren_hits)}")
    if sens_hits:
        hard_reasons.append(f"sensitive={sorted(set(sens_hits))}")
    if mode == "cg-theatre" and tilde_hits:
        hard_reasons.append(f"tilde={tilde_hits}")
    if mode == "cg-theatre" and essay_slips:
        hard_reasons.append(f"essay_slips={sorted(set(essay_slips))}")
    if not line_cap_ok:
        hard_reasons.append(f"lines={n_lines}>{max_total_lines}")
    if inline_tag_hits:
        hard_reasons.append(f"html_i={inline_tag_hits}")
    unparsed_list = list(unparsed_lines or [])
    if unparsed_list:
        hard_reasons.append(f"unparsed_lines={len(unparsed_list)}")
    if truncated:
        hard_reasons.append("truncated_output")

    gate_reasons = list(hard_reasons)
    if p5_mech < p5_gate:
        gate_reasons.insert(0, f"P5={p5_mech:.3f}<{p5_gate:.2f}")

    return {
        "mode": mode,
        "route": route or "generic",
        "lines": n_lines,
        "cjk": cjk,
        "dlg_cjk": dlg_cjk,
        "p5": p5_mech,
        "band": band,
        "p4_all": round(p4_all_val, 3) if p4_all_val is not None else None,
        "p4_dlg": round(p4_dlg_val, 3) if p4_dlg_val is not None else None,
        "p4_refused": p4_dlg_refused,
        "p4_refusal_reason": refusal_reason,
        "low_confidence": low_confidence,
        "evidence_sufficient": evidence_sufficient,
        "dx_all": round(dx_all_val, 3),
        "dx_dlg": round(dx_dlg, 3),
        "clip": round(clip_all, 3),
        "axis1_syntax": round(axis1, 3),
        "axis2_rhythm": ax2["rhythm_score"],
        "cv": ax2["cv_len"],
        "short12": round(ax2["short12_nat"] * 100, 1),
        "comma": round(ax2["comma_rate"] * 100, 1),
        "streak": ax2["max_comma_streak"],
        "aibot_hits": len(aibot_detail),
        "aibot_detail": aibot_detail,
        "over32": len(over_lines),
        "over32_detail": over_lines,
        "choice_over24": choice_over24,
        "forb_hits": sorted(set(forb_hits)),
        "nar3p_hits": len(nar_3p),
        "paren_hits": len(paren_hits),
        "sensitive_hits": sorted(set(sens_hits)),
        "essay_slips": sorted(set(essay_slips)),
        "tilde_hits": tilde_hits,
        "html_i_hits": inline_tag_hits,
        "unparsed_lines": unparsed_list,
        "truncated": bool(truncated),
        "hard_redlines_ok": len(hard_reasons) == 0,
        "hard_redline_reasons": hard_reasons,
        "passed_gate": len(gate_reasons) == 0,
        "gate_reasons": gate_reasons,
    }


def check_pareto_replace_gate(
    new_metrics: dict,
    old_metrics: Optional[dict] = None,
    *,
    min_ax2_gain: float = 0.10,
    min_p4_gain: float = 0.04,
    min_dx_gain: float = 0.04,
    max_ax2_drop: float = 0.05,
    max_p4_drop_long: float = 0.03,
    floor_p4_dlg: float = 0.45,
    min_ax2: float = 0.50,
) -> dict:
    """P4-primary Pareto non-regression replacement gate for optimizing existing copy (v8.1.1).

    Enforces ALL THREE:
      1. Zero hard redlines & P4 not refused
      2. Absolute rewrite floor (P4_dlg >= 0.45 AND Axis2 >= 0.50) + non-regression vs old copy
      3. Meaningful net gain (ΔP4_dlg >= +0.04 OR Δdx >= +0.04 OR ΔAxis2 >= +0.10 OR clearing old redline)
         so +0.001 noise never triggers a replacement.
    """
    block_reasons: List[str] = list(new_metrics.get("hard_redline_reasons", []))
    improved_axes: List[str] = []

    if new_metrics.get("p4_refused") or new_metrics.get("p4_dlg") is None:
        block_reasons.append(f"P4拒评({new_metrics.get('p4_refusal_reason') or '对白不足30字'})")
        return {
            "replace_allowed": False,
            "verdict": "REFUSED_TOO_SHORT",
            "mode": "p4_rewrite_pareto",
            "improved_axes": [],
            "block_reasons": block_reasons,
            "deltas": None,
        }

    new_ax2 = float(new_metrics.get("axis2_rhythm", 0.0))
    new_p4 = float(new_metrics["p4_dlg"])
    new_dx = float(new_metrics.get("dx_dlg", -0.30))
    new_cm = float(new_metrics.get("comma", 100.0))
    new_p5 = float(new_metrics.get("p5", 0.0))

    if old_metrics is None:
        if new_p4 < floor_p4_dlg:
            block_reasons.append(f"P4_dlg={new_p4:.3f}<{floor_p4_dlg:.2f}")
        if new_ax2 < min_ax2:
            block_reasons.append(f"Axis2={new_ax2:.3f}<{min_ax2:.2f}")
        if not block_reasons:
            improved_axes.append("fresh_p4_floor_passed")
        return {
            "replace_allowed": len(block_reasons) == 0,
            "verdict": "PASS_REPLACE" if not block_reasons else "KEEP_ORIGINAL",
            "mode": "fresh_scene_floor",
            "improved_axes": improved_axes,
            "block_reasons": block_reasons,
            "deltas": None,
        }

    old_ax2 = float(old_metrics.get("axis2_rhythm", 0.0))
    old_p4 = float(old_metrics["p4_dlg"]) if old_metrics.get("p4_dlg") is not None else 0.0
    old_dx = float(old_metrics.get("dx_dlg", -0.30))
    old_cm = float(old_metrics.get("comma", 100.0))
    old_p5 = float(old_metrics.get("p5", 0.0))
    old_had_redline = bool(old_metrics.get("hard_redline_reasons"))

    d_ax2 = round(new_ax2 - old_ax2, 3)
    d_p4 = round(new_p4 - old_p4, 3)
    d_dx = round(new_dx - old_dx, 3)
    d_p5 = round(new_p5 - old_p5, 3)
    deltas = {"ax2": d_ax2, "p4_dlg": d_p4, "dx_dlg": d_dx, "p5": d_p5}

    # 1. Absolute rewrite floors (unified with static gate!)
    if new_p4 < floor_p4_dlg:
        block_reasons.append(f"未达改写线(P4_dlg={new_p4:.3f}<{floor_p4_dlg:.2f})")
    if new_ax2 < min_ax2:
        block_reasons.append(f"未达节奏底线(Axis2={new_ax2:.3f}<{min_ax2:.2f})")

    # 2. Meaningful net improvement detection
    if d_ax2 >= min_ax2_gain or (old_cm >= 80.0 and new_cm <= 65.0):
        improved_axes.append(f"Axis2({old_ax2:.3f}->{new_ax2:.3f}, cm {old_cm:.0f}%->{new_cm:.0f}%)")
    if d_p4 >= min_p4_gain or d_dx >= min_dx_gain:
        improved_axes.append(f"P4(P4_dlg {old_p4:.3f}->{new_p4:.3f}, dx {old_dx:+.3f}->{new_dx:+.3f})")
    if old_had_redline and not new_metrics.get("hard_redline_reasons"):
        improved_axes.append("cleared_old_hard_redlines")

    # 3. Non-regression guards
    if new_ax2 < old_ax2 - max_ax2_drop:
        block_reasons.append(f"Axis2退化({old_ax2:.3f}->{new_ax2:.3f}, {d_ax2:+.3f})")
    if new_p4 < old_p4 - max_p4_drop_long:
        block_reasons.append(f"P4_dlg退化({old_p4:.3f}->{new_p4:.3f}, {d_p4:+.3f})")

    # 4. Require at least one meaningful net improvement (noise like +0.001 never qualifies!)
    if not improved_axes:
        block_reasons.append(
            f"无显著净收益(ΔP4={d_p4:+.3f}<+{min_p4_gain:.2f}, Δdx={d_dx:+.3f}<+{min_dx_gain:.2f}, ΔAx2={d_ax2:+.3f}<+{min_ax2_gain:.2f})"
        )

    allowed = len(block_reasons) == 0
    return {
        "replace_allowed": allowed,
        "verdict": "PASS_REPLACE" if allowed else "KEEP_ORIGINAL",
        "mode": "p4_rewrite_pareto",
        "low_confidence": bool(new_metrics.get("low_confidence", False)),
        "improved_axes": improved_axes,
        "block_reasons": block_reasons,
        "deltas": deltas,
    }


def check_static_production_gate(
    metrics: dict,
    *,
    min_p4_dlg: float = 0.45,
    gold_p4_dlg: float = 0.55,
    min_p5: float = 0.0,
    min_ax2: float = 0.50,
) -> dict:
    """P4-primary 3-tier static acceptance gate with explicit refusal & low-confidence tracking (v8.1.1).

    Canonical P4_dlg tiers:
      - 0.35 : Brand-new content pass floor (--min-p4 0.35 / --stage new)
      - 0.45 : Rewrite / optimization pass floor (--min-p4 0.45 / --stage rewrite, default)
      - 0.55 : Excellence / gold tier (--gold-p4 0.55 -> PASS_GOLD, ONLY when evidence_sufficient=True >=250 CJK)
    """
    block_reasons: List[str] = list(metrics.get("hard_redline_reasons", []))
    if metrics.get("p4_refused") or metrics.get("p4_dlg") is None:
        block_reasons.append(f"P4拒评({metrics.get('p4_refusal_reason') or '对白不足30字'})")
        return {
            "passed": False,
            "replace_allowed": False,
            "verdict": "REFUSED_TOO_SHORT",
            "mode": "p4_static_gate",
            "low_confidence": True,
            "thresholds": {"min_p4_dlg": min_p4_dlg, "gold_p4_dlg": gold_p4_dlg, "min_p5": min_p5, "min_ax2": min_ax2},
            "improved_axes": [],
            "block_reasons": block_reasons,
            "deltas": None,
        }

    p4_val = float(metrics["p4_dlg"])
    p5_val = float(metrics.get("p5", 0.0))
    ax2_val = float(metrics.get("axis2_rhythm", 0.0))
    low_conf = bool(metrics.get("low_confidence", False))

    if p4_val < min_p4_dlg:
        block_reasons.append(f"P4_dlg={p4_val:.3f}<{min_p4_dlg:.2f}")
    if ax2_val < min_ax2:
        block_reasons.append(f"Axis2={ax2_val:.3f}<{min_ax2:.2f}")
    if min_p5 > 0.0 and p5_val < min_p5:
        block_reasons.append(f"P5={p5_val:.3f}<{min_p5:.2f}")

    passed = len(block_reasons) == 0
    # P1-02: Never auto-award PASS_GOLD on low-confidence short scenes (<250 dialogue CJK)
    is_gold = passed and (not low_conf) and p4_val >= gold_p4_dlg and ax2_val >= max(0.55, min_ax2)
    if is_gold:
        verdict = "PASS_GOLD"
    elif passed and low_conf:
        verdict = "PASS_LOW_CONF"
    elif passed:
        verdict = "PASS"
    else:
        verdict = "RETRY"
    return {
        "passed": passed,
        "replace_allowed": passed,
        "verdict": verdict,
        "mode": "p4_static_gate",
        "low_confidence": low_conf,
        "thresholds": {
            "min_p4_dlg": min_p4_dlg,
            "gold_p4_dlg": gold_p4_dlg,
            "min_p5": min_p5,
            "min_ax2": min_ax2,
        },
        "improved_axes": [verdict] if passed else [],
        "block_reasons": block_reasons,
        "deltas": None,
    }


def _fmt_summary(label: str, m: dict) -> str:
    p4_s = f"{m['p4_dlg']:.3f}" if m.get("p4_dlg") is not None else "REFUSED"
    conf_s = " [LOW_CONF]" if m.get("low_confidence") and m.get("p4_dlg") is not None else ""
    return (
        f"[{label}] P4_dlg={p4_s}{conf_s} ({m['band']}) | P5={m['p5']:.3f} | Ax2={m['axis2_rhythm']:.3f} | "
        f"dx={m['dx_dlg']:+.3f} | lines={m['lines']} cjk={m['cjk']}(dlg={m.get('dlg_cjk',0)}) | "
        f"AIb={m['aibot_hits']} o32={m['over32']} unparsed={len(m.get('unparsed_lines',[]))} "
        f"sens={len(m['sensitive_hits'])} forb={len(m['forb_hits'])}"
    )


def offline_self_test() -> bool:
    """Zero-API regressions for P0-03 (unparsed/truncated) and P1-02 (short refusal, low_conf, 0.001 pareto)."""
    eng = get_frozen_p4_engine()
    # 1. Malformed line is NOT silently dropped -> unparsed_lines redline triggers
    good = "\n".join(["[埃莉诺|对白|今天风真大，我先靠一会儿。]", "[店主|对白|先喝口水。]"] * 5)
    bad = good + "\n店主：这是一条超过三十二个字的完全不合格式的超长台词啊啊啊啊啊啊啊啊啊啊啊啊啊啊啊\n"
    recs_bad, meta_bad = parse_script_text(bad, "bad")
    assert len(meta_bad["unparsed_lines"]) == 1, meta_bad
    m_bad = score_p5_scene(eng, recs_bad, route="love", mode="window", unparsed_lines=meta_bad["unparsed_lines"])
    assert not m_bad["hard_redlines_ok"] and "unparsed_lines=1" in m_bad["hard_redline_reasons"], m_bad

    # 2. Truncated output triggers hard redline
    recs_ok, meta_ok = parse_script_text(good, "ok")
    m_trunc = score_p5_scene(eng, recs_ok, route="love", mode="window", truncated=True)
    assert not m_trunc["hard_redlines_ok"] and "truncated_output" in m_trunc["hard_redline_reasons"], m_trunc

    # 3. Ultra-short dialogue (<30 CJK) refuses P4_dlg instead of borrowing p4_all
    short_dlg = "[旁白|屋里很静，她慢慢走过来拉住你的手，把灯拧暗了一点，靠在桌边没说话。]\n[旁白|窗外风声很轻，桌子上的旧台灯还亮着暖黄色的光，映在两个人的衣袖上。]\n[埃莉诺|对白|别关灯。]\n[店主|对白|好，留着。]\n"
    r_sh, m_sh_meta = parse_script_text(short_dlg, "short")
    m_sh = score_p5_scene(eng, r_sh, route="love", mode="window")
    assert m_sh["p4_refused"] and m_sh["p4_dlg"] is None, m_sh
    g_sh = check_static_production_gate(m_sh)
    assert not g_sh["passed"] and g_sh["verdict"] == "REFUSED_TOO_SHORT", g_sh

    # 4. Relative Pareto gate rejects +0.001 noise AND enforces Axis2 >= 0.50 floor
    old = dict(p4_dlg=0.50, axis2_rhythm=0.400, dx_dlg=-0.10, cjk=360, comma=70.0, p5=0.46, hard_redline_reasons=[])
    new = dict(old, axis2_rhythm=0.401)
    assert check_pareto_replace_gate(new, old)["verdict"] == "KEEP_ORIGINAL"
    new_noise_hi = dict(old, axis2_rhythm=0.550)
    old_hi = dict(old, axis2_rhythm=0.549)
    assert check_pareto_replace_gate(new_noise_hi, old_hi)["verdict"] == "KEEP_ORIGINAL"
    new_real_gain = dict(old_hi, p4_dlg=0.560, dx_dlg=-0.04)
    assert check_pareto_replace_gate(new_real_gain, old_hi)["verdict"] == "PASS_REPLACE"

    # 5. Low-confidence (<250 CJK) never auto-awards PASS_GOLD
    lc_m = dict(p4_dlg=0.71, p4_refused=False, low_confidence=True, axis2_rhythm=0.80, p5=0.74, hard_redline_reasons=[])
    assert check_static_production_gate(lc_m)["verdict"] == "PASS_LOW_CONF"
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Portable P5 Dual-Axis Screener & Pareto Gate")
    ap.add_argument("--file", type=Path, help="Single script file to evaluate")
    ap.add_argument("--compare", nargs=2, type=Path, metavar=("OLD", "NEW"), help="Compare OLD vs NEW with Pareto gate")
    ap.add_argument("--mode", choices=("window", "cg-theatre"), default="window")
    ap.add_argument("--route", default="generic", help="Route fold: generic|common|love|dual|maid|rev")
    ap.add_argument("--forbidden", default="", help="Comma-separated forbidden words")
    ap.add_argument("--max-lines", type=int, default=48, help="Max total lines (0 = unlimited)")
    ap.add_argument("--stage", choices=("new", "rewrite", "gold"), default=None,
                    help="Preset P4_dlg gate tier: new=0.35, rewrite=0.45, gold=0.55")
    ap.add_argument("--min-p4", type=float, default=None, help="Override P4_dlg pass floor (default: 0.45)")
    ap.add_argument("--gold-p4", type=float, default=0.55, help="P4_dlg excellence tier (default: 0.55)")
    ap.add_argument("--min-p5", type=float, default=0.0, help="Optional secondary P5 floor (default: 0.0, P4-primary)")
    ap.add_argument("--min-ax2", type=float, default=0.50, help="Secondary Axis2 rhythm guard (default: 0.50)")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args()

    stage_p4 = {"new": 0.35, "rewrite": 0.45, "gold": 0.55}
    min_p4 = args.min_p4 if args.min_p4 is not None else stage_p4.get(args.stage or "", 0.45)

    if not args.file and not args.compare:
        ap.error("Provide --file <path> or --compare <old> <new>")

    route = None if args.route == "generic" else args.route
    forb = [w.strip() for w in args.forbidden.split(",") if w.strip()]
    max_lines = None if args.max_lines <= 0 else args.max_lines
    eng = get_frozen_p4_engine()

    if args.file:
        raw = args.file.read_text(encoding="utf-8-sig")
        recs, meta = parse_script_text(raw, args.file.stem)
        m = score_p5_scene(
            eng, recs, route=route, mode=args.mode, forbidden_words=forb,
            max_total_lines=max_lines, choice_labels=meta["choice_labels"],
            unparsed_lines=meta.get("unparsed_lines"),
        )
        gate = check_static_production_gate(
            m, min_p4_dlg=min_p4, gold_p4_dlg=args.gold_p4, min_p5=args.min_p5, min_ax2=args.min_ax2
        )
        payload = {"file": str(args.file), "meta": meta, "metrics": m, "static_gate": gate}
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(_fmt_summary(args.file.name, m))
            print(f"  Redlines: {'OK' if m['hard_redlines_ok'] else m['hard_redline_reasons']}")
            print(f"  Static Gate: {gate['verdict']} (min_p4={min_p4:.2f}, gold_p4={args.gold_p4:.2f}, min_ax2={args.min_ax2:.2f}) | {gate['block_reasons'] or ['OK']}")
        return 0 if gate["passed"] else 2

    old_p, new_p = args.compare
    old_recs, old_meta = parse_script_text(old_p.read_text(encoding="utf-8-sig"), old_p.stem)
    new_recs, new_meta = parse_script_text(new_p.read_text(encoding="utf-8-sig"), new_p.stem)
    m_old = score_p5_scene(
        eng, old_recs, route=route, mode=args.mode, forbidden_words=forb,
        max_total_lines=None, choice_labels=old_meta["choice_labels"],
    )
    m_new = score_p5_scene(
        eng, new_recs, route=route, mode=args.mode, forbidden_words=forb,
        max_total_lines=max_lines, choice_labels=new_meta["choice_labels"],
        unparsed_lines=new_meta.get("unparsed_lines"),
    )
    gate = check_pareto_replace_gate(m_new, m_old, floor_p4_dlg=min_p4, min_ax2=args.min_ax2)
    payload = {"old": m_old, "new": m_new, "gate": gate}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(_fmt_summary(f"OLD:{old_p.name}", m_old))
        print(_fmt_summary(f"NEW:{new_p.name}", m_new))
        print(f"  Pareto Verdict: {gate['verdict']} ({gate['mode']})")
        if gate["improved_axes"]:
            print(f"  Improved: {gate['improved_axes']}")
        if gate["block_reasons"]:
            print(f"  Blockers: {gate['block_reasons']}")
    return 0 if gate["replace_allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
