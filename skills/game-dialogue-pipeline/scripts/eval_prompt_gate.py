#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prompt Quality Gate (eval_prompt_gate.py v1.1 — "P4 for Prompts").

Deterministic, zero-API pre-flight quality evaluator, actionable diagnostic guide, and release gate
for writer prompt bundles (system_prompt + fewshot + optional worldbook + brief [+ optional old_script]).

v1.1 Calibration & UX Upgrades:
  - Eliminated false positives on high-yield historical briefs (exempts in-world codes/columns/prohibitions,
    non-flirtatious "没人凑近窗", and raises old-draft laundering hard gate to true laundering).
  - Supports --fewshot short presets (heroine | senior_friend | npc_vanilla) alongside file paths.
  - Added Anti-Goodhart archaic/literary brief guard (prevents panicked semi-classical rewrites).
  - Actionable Chinese diagnostic report: explains every redline, exact thresholds, copy-pasteable CLI fixes,
    and plain modern Mandarin rewrite examples so a context-blind agent fixes prompts accurately on try 1.

Release Gate:
  PASS requires BOTH:
    1. Zero hard redlines
    2. Composite PromptScore >= 0.75 (5 continuous axes; no hidden per-axis hard floor)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
PROMPTS_DIR = SKILL_DIR / "prompts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import eval_p5 as p5mod  # noqa: E402

PROMPT_GATE_VERSION = "prompt-gate-v1.3.0-2026-12-30"
DEFAULT_MIN_SCORE = 0.75

# Short preset aliases accepted by both eval_prompt_gate.py and run_writer.py
FEWSHOT_PRESETS: Dict[str, Path] = {
    "heroine": PROMPTS_DIR / "human_fewshot_pack_v54.md",
    "v54": PROMPTS_DIR / "human_fewshot_pack_v54.md",
    "cg_indoor": PROMPTS_DIR / "human_fewshot_pack_cg_indoor_v1.md",
    "senior_friend": PROMPTS_DIR / "human_fewshot_pack_senior_friend_v1.md",
    "senior": PROMPTS_DIR / "human_fewshot_pack_senior_friend_v1.md",
    "npc_vanilla": PROMPTS_DIR / "human_fewshot_pack_npc_vanilla_v1.md",
    "npc": PROMPTS_DIR / "human_fewshot_pack_npc_vanilla_v1.md",
}


def resolve_fewshot_spec(spec: Optional[str]) -> Path:
    """Resolve a preset alias (heroine|senior_friend|npc_vanilla) or file path to a concrete Path."""
    if not spec or not spec.strip():
        return FEWSHOT_PRESETS["heroine"]
    key = spec.strip().lower()
    if key in FEWSHOT_PRESETS:
        return FEWSHOT_PRESETS[key]
    p = Path(spec.strip())
    if p.exists():
        return p
    # Also allow bare filename inside prompts/
    in_prompts = PROMPTS_DIR / p.name
    if in_prompts.exists():
        return in_prompts
    return p


# Frozen calibration thresholds
FEWSHOT_PACK_MIN_P4 = 0.70
FEWSHOT_PACK_MIN_AX2 = 0.65
FEWSHOT_EXEMPLAR_MIN_P4 = 0.55
OLD_OVERLAP_WARN = 0.12
OLD_OVERLAP_COMBO_HARD = 0.18    # hard block when ov4 >= 18% AND cp6 >= 4
OLD_CP6_COMBO_HARD = 4
OLD_OVERLAP_ABS_HARD = 0.25      # hard block when ov4 >= 25% regardless of cp6
BRIEF_MIN_CJK = 50
BRIEF_MAX_CJK = 450
WORLDBOOK_MAX_CJK = 350
PAYLOAD_NON_FEWSHOT_MAX_CJK = 520   # Lock 2: total non-fewshot CJK (worldbook + brief) sweet-spot ceiling
PAYLOAD_MAX_NEG_RULES = 5           # Lock 2: total prohibition words across worldbook + brief combined
MIN_WINDOW_LINE_CAP = 19            # Window brief line ceiling <=18 forces comma-packed bubbles and kills Ax2
ARCHAIC_HARD_MIN = 4

CRAMPED_LINE_CAP_RE = re.compile(
    r"(?:上限|不超过|最多|至多|≤|<=)\s*(\d{1,2})\s*行"
)

CODE_TOKEN_LEAK_RE = re.compile(
    r"(?:==|[A-Za-z_]+State\.[A-Za-z_]+|\b(?:true|false|DIALOGUE|MaidV2State|LoveState|DualState|RevolutionV2State|RomanceState|MaidProjects)\b)"
)

CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
CJK_SEG_RE = re.compile(r"[\u4e00-\u9fff]+")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)

# Lines expressing prohibitions / negative examples / locked CG captions are excluded from positive scanning
NEG_BAN_LINE_RE = re.compile(
    r"(?:^[-*\s]*(?:禁词|禁用词|禁止|避雷|负面示例|图上已锁定|图上配文|固定配文|CG配文)|绝不写|严禁写|请勿重复|不写[「“\"])"
)
INLINE_PROHIBITION_RE = re.compile(r"(?:不要按|不要写|不要用|不要|严禁|绝不写|绝不|禁止|切忌|免写|免用|别写)[^，。；\n）)]*")

# Quoted text inside brief
QUOTE_WITH_CTX_RE = re.compile(r"([^\n]{0,12})[“\"「『]([^”\"」』\n]{2,60})[”\"」』]")
INWORLD_LABEL_CTX_RE = re.compile(r"(?:暗号|暗语|字条|纸条|密语|写着|标着|栏目|记进|填入|配文|标题|署名|称呼|喊|叫)\s*[：:，、]?$")
STAGE_BLOCKING_RE = re.compile(r"(?:跪坐|仰起脸|屈膝|地砖上|站在|靠在|背对)")

# Clipped-truncation triggers inside positive brief prose
BRIEF_CLIP_TRAP_PATTERNS = [
    re.compile(r"(?:我不卖|不漏水|手不酸|没添乱|没意见|死不了|别乱动)"),
    re.compile(r"(?:^|[，。！？、；：“\"「\s])(不放|不想|不走|不卖)(?=$|[，。！？、；”\"」\s])"),
    re.compile(r"(?:一句|直白说|简短答|干脆回|嘴硬说|冷淡回)[：:，、\s]*[“\"「]?(不[\u4e00-\u9fff]|没[\u4e00-\u9fff]{1,2}|别[\u4e00-\u9fff]{1,2}|我[\u4e00-\u9fff])(?=[”\"」，。！？\s]|$)"),
    p5mod.p4mod.CLIPPED_TRUNC_RE,
]

# AI-bot clichés leaking into positive brief text (exempt "没人凑近窗/无人凑近窗")
BRIEF_CLICHE_RE = re.compile(
    r"(?:耳尖(?:微红|泛红|发烫)?|微凉|微颤|指尖(?:勾住|摩挲|微凉)?|唇角(?:微扬|勾起|弯起)|"
    r"呼吸拂过|俯身贴近|(?<!没人)(?<!无人)(?<!外人)(?<!别)(?<!不准)凑近窗|不知过了多久|算你识相|少拿这话)"
)

# Anti-Goodhart detector: semi-classical / archaic literary prose used to artificially dodge overlap
ARCHAIC_PROSE_RE = re.compile(
    r"(?:扰务|延师|翌晨|雀跃成约|私蓄|臂乏|厚颜|匿迹|眷恋此铺|此铺|寻衅|喜讯|羞赧|折让|歌喉|讥嘲|"
    r"寡言|堪登|推托|嗔怪|索吻|另有所图|自报来意|归拢器物|首访采买|回迁|官署|复函|频来|缠布松脱|乏味|透风)"
)

# Trade branching anti-pattern in brief (Iron Law #2: single-axis trade, never ask writer to split 未成交)
TRADE_UNSOLD_BRANCH_RE = re.compile(r"(?:\*\*未成交\*\*|写出?未成交|分别写成交与未成交|两条交易分支)")

# Speech-scripting verbs
SPEECH_VERB_RE = re.compile(
    r"(?:笑说|直白说|追问|打趣|反问|逗他|逗她|怼他|怼她|怪他|怪她|吐槽|叮嘱|交代|透露|"
    r"干脆答应|脱口而出|放话|抱怨|承认|否认|挑明|顺口问|笑着说|回敬|顶嘴|数落|宣称|宣布)"
)
NEG_RULE_RE = re.compile(r"(?:不准|严禁|绝不|不要|禁止|(?<![舍记怨怪说划值])不得|切忌|不可默认)")

# Brief Ghostwriting Detection (v1.2 — 100% general Chinese dialogue-syntax detectors, zero test-set literals)
META_HEADER_RE = re.compile(
    r"^(?:#|[-*]\s*(?:来客|人物|说话人|要求|发生的事|场景|地点|前提|视角|禁词|禁用词|关系|定位|"
    r"阶段与关系|机制与分支契约|本场|标题|出场|时间|服装|立绘|表情|长度|收尾|约束|切图|注意事项)\s*[：:])"
)
BOLD_SPOKEN_RE = re.compile(r"\*\*([^*\n]{8,80})\*\*")
FIRST_PERSON_BEAT_RE = re.compile(
    r"(?<![自忘你敌])(?:我(?:们|可|才|早|又|真|先|还|也|偏|就|不|没|想|要|都|总|是|在|给|把|替|跟|让|带|会|能|得|去|来|看|听|记|留|买|卖|签|住|等|回|走)|咱(?:们)?)"
)
SPOKEN_SYNTAX_RE = re.compile(
    r"(?:"
    r"明明[^，。；\n]{1,14}(?:偏|却|倒|还)|"
    r"轮到[^，。；\n]{1,12}(?:倒|却|就)|"
    r"(?:非要|非得)[^，。；\n]{1,10}才|"
    r"(?:怎么|哪有)(?:这么|那么|还|会|轮到|能)|"
    r"别(?:再|又)[^，。；\n]{2,14}|"
    r"就得[^，。；\n]{2,12}|"
    r"可不(?:替|等|想|让|准|许|会)|"
    r"早就?(?:不是|不把|不用)[^，。；\n]{1,10}|"
    r"倒(?:这么|挺会|利索|糊弄)|"
    r"听见没有|还不快|少逞强|"
    r"反正[^，。；\n]{1,12}(?:也|都|不|没)|"
    r"不准(?:再|又|像)[^，。；\n]{2,12}|"
    r"(?:既然|难道)你[^，。；\n]{1,12}|"
    r"不([\u4e00-\u9fff])就不\1|"
    r"(?:能不能|要不要)[^，。；\n]{2,12}"
    r")"
)
SPEECH_COLON_RE = re.compile(
    r"(?:说|答|回|问|补|提|嘱|立下|定下|报|透底|摊牌|表态|开口|顺口|打趣|讲价|条件|交代|转达|说明|底牌|旧事|规矩|底线|放话|接住|怼|刺)[^。\n]{0,8}[：:]\s*([^\n]+)"
)
COLON_SPOKEN_CUE_RE = re.compile(
    r"(?:别|不准|必须|就得|能不能|要不要|明明|偏|倒|那么|反正|退一步|你|我|？|！|\?|!)"
)
FORBIDDEN_LINE_RE = re.compile(r"(?:禁词|禁用词)\s*[：:]\s*([^\n]+)")
BRIEF_ECHO_WARN_RATE = 0.25
BRIEF_ECHO_MAX_CP_WARN = 10

# Mode & register detection
DAYTIME_PUBLIC_RE = re.compile(r"(?:白天|大白天|逛街|灯廊|商街|营业中?|街坊|巡街|窗口外)")
INTIMATE_INDOOR_RE = re.compile(r"(?:卧室|小屋|屋里|夜里|留缝|木椅|床单|床铺|床垫|床边|浴场|热池|浴巾|熄灯|睡前|门廊|卷帘门落下|帷帘|裸背|褪下|吻住)")

VISITOR_LINE_RE = re.compile(r"(?:来客|主客|人物|说话人|主角与来客)\s*[：:]\s*([^\n]+)")
SENIOR_FRIEND_NAMES = ("索菲娅", "索菲亚", "莉迪亚", "程大爷", "伯母", "老太太", "老街坊")
LOWER_NPC_NAMES = ("革命军", "联络员", "地痞", "混混", "黑市", "线人", "游击", "老拾荒者", "治安官", "送货")
HEROINE_NAME = "埃莉诺"


def _ramp(val: float, lo: float, hi: float) -> float:
    if hi == lo:
        return 0.5
    return max(0.0, min(1.0, (val - lo) / (hi - lo)))


def _cjk_ngrams(text: str, n: int = 4) -> set:
    out = set()
    for seg in CJK_SEG_RE.findall(text):
        for i in range(len(seg) - n + 1):
            out.add(seg[i : i + n])
    return out


def _copied_phrases(brief_text: str, old_text: str, min_len: int = 5) -> List[str]:
    old_joined = "|".join(CJK_SEG_RE.findall(old_text))
    if not old_joined:
        return []
    found = []
    for seg in CJK_SEG_RE.findall(brief_text):
        L = len(seg)
        i = 0
        while i <= L - min_len:
            best = 0
            for j in range(L, i + min_len - 1, -1):
                sub = seg[i:j]
                if sub in old_joined:
                    best = j - i
                    found.append(sub)
                    break
            i += max(1, best)
    uniq = sorted(set(found), key=len, reverse=True)
    kept: List[str] = []
    for p in uniq:
        if not any(p in longer for longer in kept):
            kept.append(p)
    return kept


def _extract_primary_visitor(brief_text: str) -> str:
    m = VISITOR_LINE_RE.search(brief_text)
    if m:
        seg = m.group(1)
        seg_clean = re.sub(r"（[^）]*）|\([^)]*\)", "", seg)
        tokens = re.split(r"[/／、，,。；;\s]+", seg_clean)
        for tok in tokens:
            t = tok.strip("。，、；：: ")
            if not t or t in ("店主", "玩家", "旁白", "主角"):
                continue
            return t
        return seg_clean.strip("。，、；：: ")
    first = brief_text.splitlines()[0] if brief_text.splitlines() else ""
    return first


def _classify_fewshot_pack(fewshot_text: str, fewshot_path: Optional[Path]) -> str:
    fname = fewshot_path.name.lower() if fewshot_path else ""
    if "npc" in fname or "原作下层区" in fewshot_text:
        return "npc_vanilla"
    if "senior" in fname or "friend" in fname or "原作长辈" in fewshot_text:
        return "senior_friend"
    if "v54" in fname or "heroine" in fname or "埃莉诺" in fewshot_text:
        return "heroine"
    return "custom"


def _split_positive_brief_lines(brief_text: str) -> Tuple[List[str], List[str]]:
    stripped = HTML_COMMENT_RE.sub("", brief_text)
    pos, neg = [], []
    for ln in stripped.splitlines():
        s = ln.strip()
        if not s or s.startswith(">"):
            continue
        if NEG_BAN_LINE_RE.search(s):
            neg.append(s)
        else:
            pos.append(s)
    return pos, neg


def _extract_positive_beat_lines(brief_text: str, *, strip_quotes: bool = False) -> List[str]:
    pos_lines, _ = _split_positive_brief_lines(brief_text)
    beats: List[str] = []
    for ln in pos_lines:
        if META_HEADER_RE.match(ln):
            continue
        cleaned = INLINE_PROHIBITION_RE.sub("", ln)
        if strip_quotes:
            cleaned = re.sub(r"[“\"「『][^”\"」』\n]*[”\"」』]", "", cleaned)
        cleaned = cleaned.strip()
        if cleaned:
            beats.append(cleaned)
    return beats


def detect_brief_ghostwriting(brief_text: str) -> dict:
    """Detect unquoted dialogue ghostwriting inside brief beats (Layer-0 pre-flight guard)."""
    beat_lines = _extract_positive_beat_lines(brief_text, strip_quotes=True)
    bold_hits: List[str] = []
    fp_hits: List[str] = []
    spk_hits: List[str] = []
    scol_hits: List[str] = []

    for ln in beat_lines:
        for m in BOLD_SPOKEN_RE.finditer(ln):
            inner = m.group(1).strip()
            if len(CJK_CHAR_RE.findall(inner)) >= 8 and re.search(r"[我你。？！?!]", inner):
                bold_hits.append(inner[:32])
        for m in FIRST_PERSON_BEAT_RE.finditer(ln):
            st = max(0, m.start() - 4)
            ed = min(len(ln), m.end() + 8)
            fp_hits.append(ln[st:ed].strip())
        for m in SPOKEN_SYNTAX_RE.finditer(ln):
            spk_hits.append(m.group(0))
        body = re.sub(r"^\d+[.、]\s*", "", ln)
        for m in SPEECH_COLON_RE.finditer(body):
            tail = m.group(1).strip()
            if len(CJK_CHAR_RE.findall(tail)) >= 12 and COLON_SPOKEN_CUE_RE.search(tail):
                scol_hits.append(tail[:32])

    hard = (
        len(bold_hits) >= 1
        or len(fp_hits) >= 2
        or len(spk_hits) >= 2
        or (len(scol_hits) >= 1 and (len(spk_hits) >= 1 or len(fp_hits) >= 1))
        or len(scol_hits) >= 2
    )
    soft = (not hard) and (len(fp_hits) == 1 or len(spk_hits) == 1 or len(scol_hits) == 1)
    samples = (bold_hits[:2] + spk_hits[:3] + fp_hits[:2] + scol_hits[:2])[:5]
    return {
        "hard": hard,
        "soft": soft,
        "bold_spoken": bold_hits,
        "first_person": fp_hits,
        "spoken_clauses": spk_hits,
        "speech_colons": scol_hits,
        "samples": samples,
    }


def compute_brief_echo(draft_text: str, brief_text: str) -> dict:
    """Measure post-draw brief-to-draft dialogue parroting (Layer-1 anti-ghostwriting audit)."""
    beat_lines = _extract_positive_beat_lines(brief_text, strip_quotes=False)
    pos_lines, _ = _split_positive_brief_lines(brief_text)
    brief_ref = "\n".join(beat_lines) if beat_lines else "\n".join(pos_lines)
    bg = _cjk_ngrams(brief_ref, 4)

    recs, _ = p5mod.parse_script_text(draft_text, "draft")
    dlgs = [tx for _, _, sp, tx in recs if str(sp).lower() not in p5mod.NARRATOR_ALIASES]
    dtxt = "\n".join(dlgs)
    dg = _cjk_ngrams(dtxt, 4)
    echo4 = len(bg & dg) / max(1, len(dg))
    copied = _copied_phrases(dtxt, brief_ref, 6)
    max_len = max((len(p) for p in copied), default=0)
    return {
        "echo_4gram": round(echo4, 4),
        "cp6_count": len(copied),
        "max_copied_len": max_len,
        "copied_clauses": copied[:10],
    }


def evaluate_fewshot_pack(
    eng,
    fewshot_text: Optional[str],
    fewshot_path: Optional[Path],
    *,
    mode: str,
) -> dict:
    if not fewshot_text or not fewshot_text.strip():
        return {
            "present": False,
            "kind": "none",
            "pack_p4": 0.0,
            "pack_dx": -1.0,
            "pack_ax2": 0.0,
            "pack_redlines": ["NO_FEWSHOT"],
            "exemplars": [],
            "hard_failures": ["NO_FEWSHOT_IN_WINDOW"] if mode == "window" else [],
        }

    recs, _ = p5mod.parse_script_text(fewshot_text, "fewshot_pack")
    if len(recs) < 4:
        return {
            "present": True,
            "kind": _classify_fewshot_pack(fewshot_text, fewshot_path),
            "pack_p4": 0.0,
            "pack_dx": -1.0,
            "pack_ax2": 0.0,
            "pack_redlines": ["FEWSHOT_UNPARSEABLE(<4 lines)"],
            "exemplars": [],
            "hard_failures": ["FEWSHOT_UNPARSEABLE(<4 lines)"],
        }

    r = p5mod.score_p5_scene(eng, recs, route=None, mode="window", max_total_lines=None)
    hard: List[str] = []
    if r["p4_dlg"] < FEWSHOT_PACK_MIN_P4:
        hard.append(f"FEWSHOT_P4_FLOOR(pack={r['p4_dlg']:.3f}<{FEWSHOT_PACK_MIN_P4:.2f})")
    if r["axis2_rhythm"] < FEWSHOT_PACK_MIN_AX2:
        hard.append(f"FEWSHOT_AX2_FLOOR(pack={r['axis2_rhythm']:.3f}<{FEWSHOT_PACK_MIN_AX2:.2f})")
    if not r["hard_redlines_ok"]:
        hard.append(f"FEWSHOT_REDLINES({','.join(r['hard_redline_reasons'])})")
    if r["clip"] > 0:
        hard.append(f"FEWSHOT_CLIP_HIT(clip={r['clip']:.3f})")

    ex_reports = []
    parts = re.split(r"\n+范本\s*\d+", fewshot_text)
    if len(parts) > 1:
        for idx, blk in enumerate(parts[1:], 1):
            brecs, _ = p5mod.parse_script_text(blk, f"ex{idx}")
            if len(brecs) < 4:
                continue
            br = p5mod.score_p5_scene(eng, brecs, route=None, mode="window", max_total_lines=None)
            ex_reports.append({
                "index": idx,
                "lines": br["lines"],
                "p4_dlg": br["p4_dlg"],
                "dx_dlg": br["dx_dlg"],
                "ax2": br["axis2_rhythm"],
                "clip": br["clip"],
                "redlines": br["hard_redline_reasons"],
            })
            if br["p4_dlg"] < FEWSHOT_EXEMPLAR_MIN_P4:
                hard.append(f"FEWSHOT_WEAK_EXEMPLAR(范本{idx}={br['p4_dlg']:.3f}<{FEWSHOT_EXEMPLAR_MIN_P4:.2f})")
            if br["clip"] > 0:
                hard.append(f"FEWSHOT_EXEMPLAR_CLIP(范本{idx})")
            if not br["hard_redlines_ok"]:
                hard.append(f"FEWSHOT_EXEMPLAR_REDLINE(范本{idx}:{','.join(br['hard_redline_reasons'])})")

    return {
        "present": True,
        "kind": _classify_fewshot_pack(fewshot_text, fewshot_path),
        "lines": r["lines"],
        "pack_p4": r["p4_dlg"],
        "pack_dx": r["dx_dlg"],
        "pack_ax2": r["axis2_rhythm"],
        "pack_redlines": r["hard_redline_reasons"],
        "exemplars": ex_reports,
        "hard_failures": hard,
    }


def _find_clip_hits(pos_lines: List[str]) -> List[str]:
    hits: List[str] = []
    for ln in pos_lines:
        cleaned_ln = INLINE_PROHIBITION_RE.sub("", ln)
        for pat in BRIEF_CLIP_TRAP_PATTERNS:
            for m in pat.finditer(cleaned_ln):
                raw = m.group(1) if m.lastindex else m.group(0)
                tok = raw.strip(" ，。！？、；：“\"「”」")
                if tok:
                    hits.append(tok)
    uniq = sorted(set(hits))
    filtered = [h for h in uniq if not any(h in longer and h != longer for longer in uniq)]
    return filtered or uniq


def _find_quoted_dialogue(pos_lines: List[str]) -> Tuple[List[str], List[str]]:
    """Return (hard_quotes, soft_quotes). Exempts short noun terms, in-world code/labels, and stage blocking."""
    scripted: List[str] = []
    clipped_quotes: List[str] = []
    for ln in pos_lines:
        cleaned_ln = INLINE_PROHIBITION_RE.sub("", ln)
        for m in QUOTE_WITH_CTX_RE.finditer(cleaned_ln):
            ctx, q = m.group(1), m.group(2).strip()
            q_cjk = len(CJK_CHAR_RE.findall(q))
            if q_cjk < 3:
                continue
            # Exempt explicit in-world codes, notes, ledger columns, labels
            if INWORLD_LABEL_CTX_RE.search(ctx):
                continue
            # Exempt short noun/label phrases (<=6 CJK) with no dialogue punctuation and no personal pronouns
            has_punct = bool(re.search(r"[，。？！…?!]", q))
            has_pron = bool(re.search(r"[我你他她咱]", q))
            if q_cjk <= 6 and not has_punct and not has_pron:
                continue
            # Exempt pure stage-blocking descriptions (e.g. "你站着、她屈膝跪坐...")
            if STAGE_BLOCKING_RE.search(q) and not re.search(r"[？！?!]", q):
                continue
            if any(pat.search(q) for pat in BRIEF_CLIP_TRAP_PATTERNS):
                clipped_quotes.append(q)
            scripted.append(q)
    # Hard block if >=2 scripted dialogue quotes OR any clipped-trap quote; 1 ordinary quote is a soft warning
    if len(scripted) >= 2 or clipped_quotes:
        return scripted, []
    return [], scripted


def evaluate_prompt_bundle(
    *,
    mode: str,
    brief_text: str,
    sys_prompt_text: Optional[str] = None,
    fewshot_text: Optional[str] = None,
    fewshot_path: Optional[Path] = None,
    worldbook_text: Optional[str] = None,
    old_script_text: Optional[str] = None,
    eng=None,
    min_score: float = DEFAULT_MIN_SCORE,
) -> dict:
    if eng is None:
        eng = p5mod.get_frozen_p4_engine()

    hard_redlines: List[str] = []
    issues: List[Dict[str, object]] = []
    warnings: List[str] = []

    def add_issue(code: str, raw_tag: str, summary: str, why: str, fix: str):
        hard_redlines.append(raw_tag)
        issues.append({"code": code, "tag": raw_tag, "summary": summary, "why": why, "fix": fix})

    # --- 1. Few-Shot Pack P4 Floor ---
    fs_eval = evaluate_fewshot_pack(eng, fewshot_text, fewshot_path, mode=mode)
    for hf in fs_eval["hard_failures"]:
        add_issue(
            "FEWSHOT_QUALITY",
            hf,
            f"挂载的范本包未达质量底线：{hf}",
            "主笔会直接模仿范本的句法呼吸；若范本自身人类度(P4)偏低或含红线，生成良率会骤降。",
            "请换用已通过冻结检测的标准范本预设：`--fewshot heroine`（埃莉诺日常/情感）、`--fewshot senior_friend`（索菲娅/莉迪亚/长辈熟客）、或 `--fewshot npc_vanilla`（革命军/下层区 NPC）。",
        )

    # --- 2. Positive Brief Parsing ---
    pos_lines, _ = _split_positive_brief_lines(brief_text)
    pos_text = "\n".join(pos_lines)
    brief_cjk = len(CJK_CHAR_RE.findall(pos_text))

    if brief_cjk < BRIEF_MIN_CJK:
        add_issue(
            "BRIEF_TOO_SHORT",
            f"BRIEF_TOO_SHORT({brief_cjk}<{BRIEF_MIN_CJK} CJK)",
            f"Brief 正文过短（仅 {brief_cjk} 汉字，底线 {BRIEF_MIN_CJK} 汉字）",
            "信息不足会导致主笔自由编造设定或脱离场次意图。",
            "请补足 2–4 个清晰事件节拍（谁来了、发生什么冲突/互动、停在什么收尾边界），建议控制在 120–300 汉字。",
        )
    elif brief_cjk > BRIEF_MAX_CJK:
        add_issue(
            "BRIEF_BLOAT",
            f"BRIEF_BLOAT({brief_cjk}>{BRIEF_MAX_CJK} CJK)",
            f"Brief 正文过长（{brief_cjk} 汉字，上限 {BRIEF_MAX_CJK} 汉字）",
            "Brief 塞入过多细碎条目会逼出连环逗号复句和“项目周报感”。",
            "请删去背景百科和静态外观描写，只保留本场 2–4 个核心事件推进，压缩至 150–320 汉字。",
        )

    wb_cjk = len(CJK_CHAR_RE.findall(worldbook_text)) if worldbook_text else 0
    if wb_cjk > WORLDBOOK_MAX_CJK:
        add_issue(
            "WORLDBOOK_BLOAT",
            f"WORLDBOOK_BLOAT({wb_cjk}>{WORLDBOOK_MAX_CJK} CJK)",
            f"世界书摘录过长（{wb_cjk} 汉字，上限 {WORLDBOOK_MAX_CJK} 汉字）",
            "过长的世界书会稀释范本语感并把 Argon 压回交卷腔（历史实盘验证：总用户载荷超 1,400 字即导致 P4 暴跌 -0.10 以上）。",
            f"请按 Opt-2 精简至 ≤ {WORLDBOOK_MAX_CJK} 汉字，仅留本场出场角色口吻与原生词，不要塞无关角色或状态表全文。",
        )

    # --- 2.5 Lock 2: Final Non-Fewshot Payload Audit (worldbook + brief combined) ---
    non_fewshot_text = ((worldbook_text or "") + "\n" + brief_text).strip()
    non_fewshot_cjk = brief_cjk + wb_cjk
    if non_fewshot_cjk > PAYLOAD_NON_FEWSHOT_MAX_CJK:
        add_issue(
            "PAYLOAD_BLOAT",
            f"PAYLOAD_BLOAT(non_fewshot={non_fewshot_cjk}>{PAYLOAD_NON_FEWSHOT_MAX_CJK} CJK)",
            f"发给主笔的非范本总载荷过长（worldbook {wb_cjk} + brief {brief_cjk} = {non_fewshot_cjk} 汉字，硬顶 {PAYLOAD_NON_FEWSHOT_MAX_CJK}）",
            "历史消融与实盘反复证明：当非范本总载荷超过 ~520 汉字（整包超 ~1,350 字符），Argon 会退回防御式书面句法（delex_np 跌破 -0.22）。",
            f"请删去世界书与 Brief 的重复说明、精简本场无关角色卡，把 worldbook + brief 压缩到 ≤ {PAYLOAD_NON_FEWSHOT_MAX_CJK} 汉字（跨章状态事实表由 Layer-2 QA 把关，切勿直灌主笔）。",
        )

    total_neg_cnt = len(NEG_RULE_RE.findall(non_fewshot_text))
    if total_neg_cnt > PAYLOAD_MAX_NEG_RULES:
        add_issue(
            "PAYLOAD_NEG_OVERLOAD",
            f"PAYLOAD_NEG_OVERLOAD(neg_rules={total_neg_cnt}>{PAYLOAD_MAX_NEG_RULES})",
            f"主笔最终载荷中的负面禁令词超载（worldbook + brief 合计 {total_neg_cnt} 处，硬顶 {PAYLOAD_MAX_NEG_RULES} 处）",
            "历史高分批（P4 0.50–0.71）禁令词稳定在 1–4 处；一旦堆到 7–10 处「严禁/不得/不准/绝不」，主笔进入合规躲雷模式，活人感崩塌。",
            f"请删除重复或冗余的否定句（控制在 ≤ {PAYLOAD_MAX_NEG_RULES} 处），只留正向事件张力；防撞梗与跨章禁忌交给上游架构师和下游 Layer-2 QA 处理。",
        )

    code_leak_hits = sorted(set(CODE_TOKEN_LEAK_RE.findall(non_fewshot_text)))
    if code_leak_hits:
        add_issue(
            "CODE_TOKEN_LEAK",
            f"CODE_TOKEN_LEAK({','.join(code_leak_hits[:5])})",
            f"主笔载荷中泄漏了程序/状态机工程标识符：{code_leak_hits[:5]}",
            "把 C# 变量名、枚举（DIALOGUE/true/==）或状态表字段直接灌给主笔，会严重污染创作语境并推高 AI 味。",
            "请删除一切代码字段与状态机变量名，改用自然人话交代事实（状态机约束请通过 `--state-facts` 仅喂给 Layer-2 QA）。",
        )

    if mode == "window":
        cramped_caps = [int(m.group(1)) for m in CRAMPED_LINE_CAP_RE.finditer(brief_text) if int(m.group(1)) < MIN_WINDOW_LINE_CAP]
        if cramped_caps:
            lo_cap = min(cramped_caps)
            add_issue(
                "CRAMPED_LINE_CAP",
                f"CRAMPED_LINE_CAP(cap={lo_cap}<{MIN_WINDOW_LINE_CAP})",
                f"Brief 行数上限过窄（写了 {lo_cap} 行，窗口戏最低建议 ≥ {MIN_WINDOW_LINE_CAP} 行，推荐 24–28 行）",
                "实盘验证：把 3–4 拍戏硬塞进 12–16 行，主笔被迫把两句话挤进同一条逗号复句，导致逗号率飙到 85%–92%、直接打爆 Axis2 节奏分。",
                "请把行数上限放宽至 `不超过 26 行`（允许主笔自然拆出短句气泡）。",
            )

    # --- 3. Quoted Dialogue, Unquoted Ghostwriting & Unsold-Branch Check ---
    hard_quotes, soft_quotes = _find_quoted_dialogue(pos_lines)
    if hard_quotes:
        tag = f"QUOTED_DIALOGUE_IN_BRIEF({len(hard_quotes)}:{'|'.join(hard_quotes[:4])})"
        add_issue(
            "QUOTED_DIALOGUE_IN_BRIEF",
            tag,
            f"Brief 正文直接写入了带引号的角色台词：{hard_quotes[:4]}",
            "在 Brief 里塞具体台词原句会锁死主笔句式；尤其短否定引号句会直接遗传截断罚分。",
            "请删掉引号与原台词，用自然现代白话概括角色意图（例：不要写『店主一句“我不卖”接住』，改为『店主平静回绝，表示人和铺子都不是商品』）。",
        )
    elif soft_quotes:
        warnings.append(f"Brief 含 1 处引号句 {soft_quotes}，建议改用意图概括避免锁死主笔句式。")

    gw_audit = detect_brief_ghostwriting(brief_text)
    if gw_audit["hard"]:
        parts_tag = []
        if gw_audit["bold_spoken"]:
            parts_tag.append(f"bold={len(gw_audit['bold_spoken'])}")
        if gw_audit["first_person"]:
            parts_tag.append(f"1st={len(gw_audit['first_person'])}")
        if gw_audit["spoken_clauses"]:
            parts_tag.append(f"spk={len(gw_audit['spoken_clauses'])}")
        if gw_audit["speech_colons"]:
            parts_tag.append(f"col={len(gw_audit['speech_colons'])}")
        tag = f"BRIEF_GHOSTWRITING({','.join(parts_tag)}:{'|'.join(gw_audit['samples'][:3])})"
        add_issue(
            "BRIEF_GHOSTWRITING",
            tag,
            f"Brief 越界代写了无引号成品台词/口语从句：{gw_audit['samples'][:4]}",
            "即使去掉引号，把第一人称台词、加粗台词、冒号直出命令句或『明明…偏…/轮到…倒…/别又…』这类半成品对白塞进 Brief，主笔仍会逐句照抄复读，把编排 Agent 自身的 AI 句法天花板焊死在成稿上。",
            "请把这些现成话头全部改写为**第三人称事件前提与情绪意图**，把造句权还给主笔（例：不要写『顺口定下规矩：今晚起凉风前就得拉卷帘，别又守着账本拖到半夜』，改为『她顺口提醒他今晚别太晚收工』；不要写『当时我们钻管廊遇上断电』，改为『他说明队员撤离经过断电管廊时的险情』）。**注意：保持朴素现代白话，严禁改成文言腔！**",
        )
    elif gw_audit["soft"]:
        warnings.append(
            f"Brief 含 1 处轻微代写台词痕迹 {gw_audit['samples'][:2]}，建议改用第三人称意图概括，把造句权留给主笔。"
        )

    forb_m = FORBIDDEN_LINE_RE.search(brief_text)
    if forb_m:
        forb_items = [w.strip() for w in re.split(r"[,，、\s]+", forb_m.group(1)) if w.strip()]
        if len(forb_items) > 10:
            warnings.append(
                f"Brief 禁词表偏长（{len(forb_items)} 个词），打地鼠式堆禁词会挤占主笔语感注意力，建议精简至 ≤8 个核心避雷词。"
            )

    if mode == "cg-theatre":
        if brief_cjk > 250:
            warnings.append(
                f"CG Brief 偏长（{brief_cjk} 汉字 > 250 甜点上限）；20 抽实盘显示 >250 字多图 Brief 易压低 delex_np，建议压缩至 180–235 字纯戏核。"
            )
        cg_alt_hits = sorted(set(re.findall(
            r"红垫|橙垫|紫花|白蕾丝|铭牌规矩|发色|双臂大敞|敞开双臂|一手枕脸|往肩上套外套|抬过头顶",
            brief_text,
        )))
        if cg_alt_hits:
            warnings.append(
                f"CG Brief 含画中装饰物/色号/定格姿势词 {cg_alt_hits}，极易诱发看图说话应试桥段或 alt-text 播报；视觉细节应改放 QA 侧（--cg-image），勿写入主笔 Brief。"
            )

    if TRADE_UNSOLD_BRANCH_RE.search(pos_text):
        add_issue(
            "TRADE_UNSOLD_BRANCH_IN_BRIEF",
            "TRADE_UNSOLD_BRANCH_IN_BRIEF",
            "Brief 要求主笔并行拆分『未成交』交易分支",
            "让主笔同时写成交/未成交四段豆腐块会切碎对话节奏、显著拉低通过率。",
            "请只让主笔按顺畅成交主轴一气呵成写完整场（标 **交易后**），定稿后再拆 1 句极简 **未成交** 汇入共用段。",
        )

    # --- 4. Clipped-Truncation Traps in Positive Brief ---
    clip_hits = _find_clip_hits(pos_lines)
    if clip_hits:
        tag = f"BRIEF_CLIP_TRAP({len(clip_hits)}:{'|'.join(clip_hits[:6])})"
        add_issue(
            "BRIEF_CLIP_TRAP",
            tag,
            f"Brief 正文包含会诱发主笔写出“2–3字光秃否定电报句”的高危口语短语：{clip_hits[:6]}",
            "当 Brief 里出现『我不卖』『手不酸』『不漏水』『没添乱』『不想』『不放』这类 2–3 字光秃否定短语时，主笔极易原样输出成 `[店主|对白|我不卖。]` / `[店主|对白|没有。]` 等短句，触发 P4 电报截断重罚（实盘直接把分数腰斩到 <0.20）。",
            "只需把这几个触发词用**正常现代白话**展开成完整意思即可（例：『不漏水』→『盛水不影响日常使用』；『没添乱』→『在店里干活有没有添麻烦』；『手不酸』→『并不是胳膊累了』；『我不卖』→『婉拒把自己当商品』）。**注意：只改这些触发词，绝不要因此把整篇 Brief 改成文言或书面腔！**",
        )

    # --- 5. AI Cliché Leakage into Positive Brief (strip inline prohibitions first) ---
    cleaned_pos_text = "\n".join(INLINE_PROHIBITION_RE.sub("", ln) for ln in pos_lines)
    cliche_hits = sorted(set(BRIEF_CLICHE_RE.findall(cleaned_pos_text)))
    if cliche_hits:
        tag = f"CLICHE_IN_BRIEF({len(cliche_hits)}:{'|'.join(cliche_hits[:5])})"
        add_issue(
            "CLICHE_IN_BRIEF",
            tag,
            f"Brief 正文混入了会被下游红线直接枪毙的 AI 甜宠套词：{cliche_hits[:5]}",
            "主笔会顺手把 Brief 里的微动作词（如耳尖微红、微凉、指尖、唇角、俯身贴近）写进正文，直接触发下游 AIbot 硬红线判废。",
            "请删除这些套词，用朴实可见的动作替代（例：『俯身贴近』→『往窗边靠了半步』，或留白让主笔自由发挥）。",
        )

    # --- 6. Anti-Goodhart Archaic/Semi-Classical Prose Guard ---
    archaic_hits = sorted(set(ARCHAIC_PROSE_RE.findall(pos_text)))
    if len(archaic_hits) >= ARCHAIC_HARD_MIN:
        tag = f"ARCHAIC_PROSE_IN_BRIEF({len(archaic_hits)}:{'|'.join(archaic_hits[:6])})"
        add_issue(
            "ARCHAIC_PROSE_IN_BRIEF",
            tag,
            f"Brief 正文出现过多半文言/古风书面语（{len(archaic_hits)} 处）：{archaic_hits[:6]}",
            "为躲避旧稿重合而把 Brief 改写成文言/书面腔，会严重污染主笔的现代口语语感（太空站当铺不是古装剧）。",
            "请改回自然朴素的现代大白话描述事件（例如用『零花钱』而非『私蓄』，用『明早』而非『翌晨』，用『添麻烦』而非『扰务』，用『唱歌』而非『歌喉』）。",
        )
    elif len(archaic_hits) >= 2:
        warnings.append(f"Brief 含偏书面/古风词汇 {archaic_hits}，建议换成自然现代大白话，避免污染主笔口语语感。")

    # --- 7. Mode & Register Match ---
    if mode == "cg-theatre" and DAYTIME_PUBLIC_RE.search(pos_text) and not INTIMATE_INDOOR_RE.search(pos_text):
        add_issue(
            "MODE_CONFLICT",
            "MODE_CONFLICT(daytime/street scene routed to intimate cg-theatre; use --mode window)",
            "白天公共/街头场景被派到了亲密夜戏轨道 `--mode cg-theatre`",
            "`cg-theatre` 提示词专供卧室/室内 R18 亲密戏，拿它写白天逛街约会会强行诱发超 32 字言情深吻长旁白和红线报废。",
            "请把命令行改为 **`--mode window`**（它只是对话节奏底座，不会强制把室外改回当铺窗口），并在 Brief 开头写明『地点在灯廊商街室外（非营业窗口），纯线性推进』即可。",
        )

    primary_visitor = _extract_primary_visitor(brief_text)
    fs_kind = fs_eval["kind"]
    if mode == "window" and fs_eval["present"]:
        is_lower_npc = any(k in primary_visitor for k in LOWER_NPC_NAMES) and (HEROINE_NAME not in primary_visitor)
        is_senior_friend = any(k in primary_visitor for k in SENIOR_FRIEND_NAMES) and (HEROINE_NAME not in primary_visitor)
        if is_lower_npc and fs_kind != "npc_vanilla":
            add_issue(
                "REGISTER_MISMATCH",
                f"REGISTER_MISMATCH(visitor='{primary_visitor}' requires --fewshot npc_vanilla, got {fs_kind})",
                f"来客为下层/革命军/硬派 NPC（`{primary_visitor}`），却挂载了 `{fs_kind}` 范本包",
                "拿女主傲娇范本写黑市/革命军/地痞会严重跑偏口吻并拉低通过率。",
                "请直接在命令行改传 **`--fewshot npc_vanilla`**（等价路径 `prompts/human_fewshot_pack_npc_vanilla_v1.md`）；若为纯 NPC 客串场，同时建议配 `--system-prompt skills/game-dialogue-pipeline/prompts/writer_system_prompt_window_npc_v1.md`。",
            )
        elif is_senior_friend and fs_kind != "senior_friend":
            add_issue(
                "REGISTER_MISMATCH",
                f"REGISTER_MISMATCH(visitor='{primary_visitor}' requires --fewshot senior_friend, got {fs_kind})",
                f"来客为长辈/熟客/轻快访客（`{primary_visitor}`），却挂载了 `{fs_kind}` 范本包",
                "拿埃莉诺傲娇范本写索菲娅（母亲）或莉迪亚（轻快上层姑娘）会造成语域错配、拉低通过率。",
                "请直接在命令行改传 **`--fewshot senior_friend`**（等价路径 `prompts/human_fewshot_pack_senior_friend_v1.md`，无需改 Brief 结构）。",
            )

    # --- 8. Anti-Old-Draft Laundering (when old script provided) ---
    old_audit = None
    if old_script_text and old_script_text.strip():
        bg = _cjk_ngrams(pos_text, 4)
        og = _cjk_ngrams(old_script_text, 4)
        ov4 = len(bg & og) / max(1, len(bg))
        cp5 = _copied_phrases(pos_text, old_script_text, 5)
        cp6 = [p for p in cp5 if len(p) >= 6]
        old_audit = {
            "overlap_4gram": round(ov4, 4),
            "cp5_count": len(cp5),
            "cp6_count": len(cp6),
            "copied_samples": cp6[:10] if cp6 else cp5[:8],
        }
        is_laundering = (ov4 >= OLD_OVERLAP_ABS_HARD) or (ov4 >= OLD_OVERLAP_COMBO_HARD and len(cp6) >= OLD_CP6_COMBO_HARD)
        if is_laundering:
            listed = cp6 if cp6 else cp5
            tag = f"OLD_DRAFT_LAUNDERING(4g_ov={100*ov4:.1f}%,cp6={len(cp6)},cp5={len(cp5)})"
            add_issue(
                "OLD_DRAFT_LAUNDERING",
                tag,
                f"Brief 照搬旧低分稿句式过多（4-gram 重合 {100*ov4:.1f}%，≥6 字整段照搬 {len(cp6)} 处）",
                "把旧低分稿的句子骨架搬进 Brief，主笔会 100% 遗传旧稿的低分 AI 句法指纹，导致整批零通过。放行底线：4-gram 重合 < 18%（或 ≥6 字照搬 < 4 处且总重合 < 25%）。",
                f"请用**正常现代白话**按“发生了什么事/角色意图”重新概括下面全部 {len(listed)} 处从旧稿抄来的整句片段：{listed}。**专有名词与核心设定（如埃莉诺、两千信用点、数据盘、配给站、营养果）保留本身即可、只需换掉前后复述旧台词的语序；禁词行不计入洗稿；严禁为了降重合改成文言或生僻书面语！**",
            )
        elif ov4 >= OLD_OVERLAP_WARN:
            warnings.append(
                f"Brief 与旧稿 4-gram 重合 {100*ov4:.1f}%（未超 18% 拦截线，可放行），如首轮良率偏低可再淡化旧句式：{cp6[:5] or cp5[:5]}。"
            )

    # --- 9. System Prompt Sanity Check ---
    if sys_prompt_text and "32" not in sys_prompt_text:
        warnings.append("系统提示词未显式包含 32 字行长上限说明。")

    # --- 10. Five Orthogonal Continuous Quality Axes (0.00 - 1.00; no hidden per-axis floor) ---
    if fs_eval["present"]:
        s_fewshot = _ramp(fs_eval["pack_p4"], 0.45, 0.90)
        if fs_eval["pack_ax2"] < 0.45:
            s_fewshot *= 0.85
    else:
        s_fewshot = 0.70 if mode == "cg-theatre" else 0.0

    if 100 <= brief_cjk <= 320:
        s_len = 1.0
    elif brief_cjk < 100:
        s_len = _ramp(brief_cjk, 40, 100)
    else:
        s_len = 1.0 - _ramp(brief_cjk, 320, 460) * 0.65
    beat_cnt = len(re.findall(r"(?m)^\s*\d+[.、]\s*", brief_text))
    s_beats = 1.0 if beat_cnt <= 5 else max(0.5, 1.0 - (beat_cnt - 5) * 0.15)
    s_compact = round(0.80 * s_len + 0.20 * s_beats, 3)

    sv_cnt = len(SPEECH_VERB_RE.findall(pos_text))
    sv_per_100 = sv_cnt / max(0.5, brief_cjk / 100.0)
    s_intent = 1.0 - _ramp(sv_per_100, 2.5, 5.5) * 0.70
    if soft_quotes:
        s_intent = max(0.0, s_intent - 0.08)
    if gw_audit["hard"]:
        s_intent = max(0.0, s_intent - 0.25)
    elif gw_audit["soft"]:
        s_intent = max(0.0, s_intent - 0.08)
    s_intent = round(s_intent, 3)

    neg_cnt = total_neg_cnt
    s_neg = 1.0 if neg_cnt <= 4 else max(0.30, 1.0 - (neg_cnt - 4) * 0.15)
    if old_audit is not None:
        s_orig = 1.0 - _ramp(old_audit["overlap_4gram"], 0.08, OLD_OVERLAP_ABS_HARD) * 0.70
        s_clean = round(0.50 * s_neg + 0.50 * s_orig, 3)
    else:
        s_clean = round(s_neg, 3)
    if archaic_hits:
        s_clean = round(max(0.0, s_clean - len(archaic_hits) * 0.06), 3)

    has_title = bool(re.search(r"(?m)^(?:#\s+\S|【.+】)", brief_text))
    has_who = bool(re.search(r"(?:来客|人物|说话人|窗外|场景|路线与地点)", brief_text))
    has_beats = bool(beat_cnt >= 2 or re.search(r"(?:发生的事|节拍|推进|戏核|剧情自然走向)", brief_text))
    has_end = bool(re.search(r"(?:要求|收尾|停在|结尾|行数|纯线性|尾声)", brief_text))
    s_struct = round((int(has_title) + int(has_who) + int(has_beats) + int(has_end)) / 4.0, 3)

    score = round(
        0.30 * s_fewshot + 0.20 * s_compact + 0.20 * s_intent + 0.15 * s_clean + 0.15 * s_struct,
        3,
    )

    passed = (len(hard_redlines) == 0) and (score >= min_score)
    verdict = "PASS" if passed else "BLOCKED"
    if not passed and len(hard_redlines) == 0:
        add_issue(
            "PROMPT_SCORE_BELOW_FLOOR",
            f"PROMPT_SCORE_BELOW_FLOOR({score:.3f}<{min_score:.2f})",
            f"综合提示词评分未达放行线（{score:.3f} < {min_score:.2f}）",
            "虽然未踩单项红线，但整体紧凑度、范本质量或结构完整度综合偏低。",
            "请优先提升偏低分项：确保挂高分范本预设（`heroine/senior_friend/npc_vanilla`）、Brief 控制在 120–320 汉字、包含标题/人物/2–4 个事件节拍/收尾要求。",
        )

    return {
        "version": PROMPT_GATE_VERSION,
        "verdict": verdict,
        "passed": passed,
        "score": score,
        "min_score": min_score,
        "mode": mode,
        "primary_visitor": primary_visitor,
        "brief_cjk": brief_cjk,
        "worldbook_cjk": wb_cjk,
        "non_fewshot_cjk": non_fewshot_cjk,
        "beat_count": beat_cnt,
        "speech_verbs": sv_cnt,
        "speech_verbs_per_100cjk": round(sv_per_100, 2),
        "neg_rule_count": neg_cnt,
        "total_neg_rule_count": total_neg_cnt,
        "code_leak_hits": code_leak_hits,
        "archaic_hits": archaic_hits,
        "axes": {
            "fewshot": round(s_fewshot, 3),
            "compact": s_compact,
            "intent": s_intent,
            "clean": s_clean,
            "structure": s_struct,
        },
        "fewshot_eval": fs_eval,
        "old_audit": old_audit,
        "ghostwriting_audit": gw_audit,
        "hard_redlines": hard_redlines,
        "issues": issues,
        "warnings": warnings,
    }


def format_report_md(res: dict) -> str:
    ax = res["axes"]
    fs = res["fewshot_eval"]
    lines = [
        f"# 提示词发前质检报告 — {res['verdict']}",
        "",
        "## 一、总体判定（两道独立门禁，必须同时满足才放行）",
        f"- **门禁 1 · 硬红线**：命中 **`{len(res['hard_redlines'])}`** 项（必须为 `0`）",
        f"- **门禁 2 · 综合评分**：**`{res['score']:.3f}`**（放行线 `≥ {res['min_score']:.2f}`；下方 5 个分项无单独硬底线，仅作诊断参考）",
        f"- 当前参数：`--mode {res['mode']}` | 识别主来客：`{res['primary_visitor']}` | 当前范本：`{fs['kind']}`（范本质量 `P4={fs['pack_p4']:.3f}`，节奏 `Ax2={fs['pack_ax2']:.3f}`）",
        f"- 5 维得分：范本质量 `{ax['fewshot']:.3f}`(30%) | 紧凑度 `{ax['compact']:.3f}`(20%) | 意图导向 `{ax['intent']:.3f}`(20%) | 干净度 `{ax['clean']:.3f}`(15%) | 结构完整 `{ax['structure']:.3f}`(15%)",
        f"- 终态载荷观测：非范本总计 `{res['non_fewshot_cjk']}` 汉字（brief `{res['brief_cjk']}` + worldbook `{res['worldbook_cjk']}`，硬顶 `{PAYLOAD_NON_FEWSHOT_MAX_CJK}`）| 节拍 `{res['beat_count']}` 条 | 说话动词 `{res['speech_verbs']}` 处（`{res['speech_verbs_per_100cjk']}/百字`）| 全载荷禁令词 `{res['total_neg_rule_count']}` 处（硬顶 `{PAYLOAD_MAX_NEG_RULES}`）",
    ]
    if res["old_audit"] is not None:
        oa = res["old_audit"]
        lines.append(
            f"- 防旧稿洗稿检测：4-gram 重合 **`{100*oa['overlap_4gram']:.1f}%`**、≥6 字整段照搬 **`{oa['cp6_count']}`** 处"
            f"（放行标准：重合 `< 18%`，或 `≥6 字照搬 < 4 处` 且重合 `< 25%`；专有名词与禁词行不计入正文洗稿）"
        )
    lines.append("")

    if res["issues"]:
        lines.append("## 二、必须修复的拦截项（逐项改完即可放行）")
        lines.append("")
        for idx, it in enumerate(res["issues"], 1):
            lines.append(f"### {idx}. `{it['code']}` — {it['summary']}")
            lines.append(f"- **为什么拦截**：{it['why']}")
            lines.append(f"- **怎么改（直接照做）**：{it['fix']}")
            lines.append("")
    else:
        lines.append("## 二、拦截项：`0`（已通过全部发前检查，可直接派发主笔）")
        lines.append("")

    if res["warnings"]:
        lines.append("## 三、非拦截提醒（不会阻断放行，按需微调）")
        for w in res["warnings"]:
            lines.append(f"- {w}")
        lines.append("")

    lines.append("## 附：可用 CLI 参数速查（传短名即可，无需找目录路径）")
    lines.append("- **`--mode` 轨道**：`--mode window`（常规窗口对话与白天非 R18 场景底座）| `--mode cg-theatre`（仅限卧室/室内高尺度亲密夜戏）")
    lines.append("- **`--fewshot` 范本预设**：`--fewshot heroine`（埃莉诺日常/情感，默认，P4=0.914/Ax2=0.945）| `--fewshot senior_friend`（索菲娅/莉迪亚/长辈与轻快访客，P4=0.951/Ax2=0.795）| `--fewshot npc_vanilla`（革命军/地痞/黑市/下层硬派 NPC，P4=0.929/Ax2=0.821）")
    return "\n".join(lines).strip() + "\n"


def offline_self_test() -> None:
    """Zero-API regression test verifying bad briefs BLOCK, good briefs PASS, and presets resolve."""
    eng = p5mod.get_frozen_p4_engine()
    v54_p = resolve_fewshot_spec("heroine")
    sen_p = resolve_fewshot_spec("senior_friend")
    npc_p = resolve_fewshot_spec("npc_vanilla")
    assert v54_p.exists() and sen_p.exists() and npc_p.exists()
    v54_t = v54_p.read_text(encoding="utf-8")
    sen_t = sen_p.read_text(encoding="utf-8")
    npc_t = npc_p.read_text(encoding="utf-8")

    # 1. Clean Eleanor brief -> PASS
    good_brief = (
        "# 场景：雨夜热汤（恋爱线日常）\n"
        "- 来客：埃莉诺（窗外，带晚饭过来）。说话人：埃莉诺 / 店主 / 旁白。\n"
        "- 发生的事：\n"
        "  1. 埃莉诺趁热把炖汤递进窗口，抓到店主又顾着看旧账误饭点。\n"
        "  2. 两人斗嘴讨要跑腿费，她借机要店主今晚早点落锁回家陪她。\n"
        "- 要求：纯线性，16–20 行，自然口语，停在约定收工前。\n"
    )
    r_good = evaluate_prompt_bundle(mode="window", brief_text=good_brief, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert r_good["passed"], f"Clean brief should PASS, got {r_good}"

    # 2. In-world code / ledger column / "没人凑近窗" MUST NOT false-positive!
    fp_safe_brief = (
        "# 场景：夜里传信（革命军线）\n"
        "- 来客：提前回来报信的革命军联络员（窗外，确认巷口没人凑近窗口）。说话人：联络员 / 店主 / 旁白。\n"
        "- 发生的事：\n"
        "  1. 联络员递来一张暗语纸条，写着「花园年久失修」，催店主把这笔账记进「旧货整修栏」。\n"
        "  2. 店主不动声色收下，不要按“头一句/第二句/第三句”排比汇报，只自然交接两句后道别。\n"
        "- 要求：纯线性，16–20 行，冷峻干脆，停在来客离开。\n"
    )
    r_fp = evaluate_prompt_bundle(mode="window", brief_text=fp_safe_brief, fewshot_text=npc_t, fewshot_path=npc_p, eng=eng)
    assert r_fp["passed"], f"Legitimate code/column/no-one-approaching brief falsely blocked: {r_fp['hard_redlines']}"

    # 3. Quoted clip trap -> BLOCKED with actionable Chinese fix
    bad_clip = (
        "# 场景：开价\n"
        "- 来客：莉迪亚（窗外）。说话人：莉迪亚 / 店主。\n"
        "- 发生的事：\n"
        "  1. 莉迪亚帮店主换纱布，脱口提出想把店主买下来。\n"
        "  2. 店主一句“我不卖”接住，她退一步出两千包明天歇业。\n"
        "- 要求：纯线性，20 行。\n"
    )
    r_clip = evaluate_prompt_bundle(mode="window", brief_text=bad_clip, fewshot_text=sen_t, fewshot_path=sen_p, eng=eng)
    assert not r_clip["passed"] and any("BRIEF_CLIP_TRAP" in x for x in r_clip["hard_redlines"]), r_clip
    rep = format_report_md(r_clip)
    assert "怎么改（直接照做）" in rep and "--fewshot senior_friend" in rep

    # 4. Panicked archaic/semi-classical prose -> BLOCKED by Anti-Goodhart guard
    archaic_brief = (
        "# 场景：日用品（索菲亚首访采买）\n"
        "- 来客：索菲亚（窗外）。说话人：索菲亚 / 店主。\n"
        "- 发生的事：\n"
        "  1. 她自报来意买杯灯，在意女儿频来是否扰务。\n"
        "  2. 她提起早年延师赞女儿歌喉堪登舞台，如今顾忌讥嘲搁置，最后拒收折让、定于翌晨回迁。\n"
        "- 要求：纯线性，18 行，停在开启交易前。\n"
    )
    r_arch = evaluate_prompt_bundle(mode="window", brief_text=archaic_brief, fewshot_text=sen_t, fewshot_path=sen_p, eng=eng)
    assert not r_arch["passed"] and any("ARCHAIC_PROSE_IN_BRIEF" in x for x in r_arch["hard_redlines"]), r_arch

    # 5. Daytime street routed to cg-theatre -> BLOCKED; indoor night CG mentioning daytime prior item -> PASS
    day_cg = (
        "# 场景：公主抱约会\n"
        "- 人物：埃莉诺 / 店主（大白天逛灯廊商街，街坊围观）。\n"
        "- 发生的事：\n"
        "  1. 店主一路横抱她逛商街，她拿新鞋磨脚当借口不肯落地。\n"
        "  2. 两人拐进灯柱暗影处亲一下，继续看前方展示窗。\n"
        "- 要求：纯线性，20 行。\n"
    )
    r_mode = evaluate_prompt_bundle(mode="cg-theatre", brief_text=day_cg, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert not r_mode["passed"] and any("MODE_CONFLICT" in x for x in r_mode["hard_redlines"]), r_mode

    indoor_night_cg = (
        "# 场景：看书害羞\n"
        "- 舞台与人物：夜里新租的小屋，陈设简单，只有她坐的木椅与旁边一张小桌。说话人：埃莉诺 / 店主 / 旁白。\n"
        "- 前情：店主拎着她母亲白天忘在铺里的布包推开留缝屋门进来，她举着合上的闲书遮挡半张脸。\n"
        "- 推进：被撞破后她嘴硬找借口，店主淡淡戳破又留足台阶，几轮拉扯后她把书放回膝上留他多聊几句。\n"
        "- 要求：纯线性 **CG后**，22 行。\n"
    )
    r_indoor = evaluate_prompt_bundle(mode="cg-theatre", brief_text=indoor_night_cg, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert r_indoor["passed"], f"Indoor night CG referencing daytime prior item falsely blocked: {r_indoor['hard_redlines']}"

    # 6. Unquoted brief ghostwriting (spoken turns + colon-scripted orders) -> BLOCKED
    ghost_brief = (
        "# 场景：送热汤（恋爱线日常）\n"
        "- 来客：埃莉诺（窗外，带热汤顺路经过）。说话人：埃莉诺 / 店主 / 旁白。\n"
        "- 发生的事：\n"
        "  1. 她见店主摊着单据啃干粮，嫌他明明早不缺这口饭钱，偏还顾着算账误点。\n"
        "  2. 她定下规矩：今晚起凉风前就得拉卷帘收工，别又守着账本拖到半夜。\n"
        "- 要求：纯线性，18–22 行，停在店主应下。\n"
    )
    r_gw = evaluate_prompt_bundle(mode="window", brief_text=ghost_brief, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert not r_gw["passed"] and any("BRIEF_GHOSTWRITING" in x for x in r_gw["hard_redlines"]), r_gw

    # 7. Bolded verbatim dialogue smuggling -> BLOCKED
    bold_brief = (
        "# 场景：还约（侍从线）\n"
        "- 来客：埃莉诺（窗外）。说话人：埃莉诺 / 店主。\n"
        "- 发生的事：\n"
        "  1. 店主把旧约当面划掉：**旧约结清了。你不是我拿来变现的货，合约归你。**\n"
        "  2. 她接过单子安静站了一会儿，收进兜里离开。\n"
        "- 要求：纯线性，18 行。\n"
    )
    r_bold = evaluate_prompt_bundle(mode="window", brief_text=bold_brief, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert not r_bold["passed"] and any("BRIEF_GHOSTWRITING" in x for x in r_bold["hard_redlines"]), r_bold

    # 8. Pure third-person factual colon summary MUST NOT false-positive
    fact_colon = (
        "# 场景：报平安（革命军线）\n"
        "- 来客：革命军联络员（窗外）。说话人：联络员 / 店主 / 旁白。\n"
        "- 发生的事：\n"
        "  1. 联络员压低声音说明撤离情况：翻隔舱板时埃莉诺扶了队员一把，左臂被铁皮划伤。\n"
        "  2. 店主拿出一盒药让他带回据点，按规矩算清信用点。\n"
        "- 要求：纯线性，16–20 行，冷峻干脆，停在交易前。\n"
    )
    r_fc = evaluate_prompt_bundle(mode="window", brief_text=fact_colon, fewshot_text=npc_t, fewshot_path=npc_p, eng=eng)
    assert r_fc["passed"], f"Factual colon summary falsely blocked: {r_fc['hard_redlines']}"

    # 9. Post-draw brief echo computation works accurately
    parroted_draft = (
        "[埃莉诺|对白|明明早不缺这口饭钱了，偏要顾着算账误点。]\n"
        "[店主|对白|货刚理完。]\n"
        "[埃莉诺|对白|今晚起凉风前就得拉卷帘收工，别又守着账本拖到半夜。]\n"
        "[店主|对白|知道了。]\n"
    )
    ec = compute_brief_echo(parroted_draft, ghost_brief)
    assert ec["echo_4gram"] >= 0.35 and ec["max_copied_len"] >= 10, ec

    # 10. Low-Ax2 comma-wall fewshot pack -> BLOCKED by FEWSHOT_AX2_FLOOR
    bad_ax2_fs = "\n".join([
        "[埃莉诺|对白|大中午还在翻旧货账本，就拿手边那半包干口粮对付？]",
        "[埃莉诺|对白|行啊，那按你这当铺的规矩，我跟你做笔交易。]",
        "[埃莉诺|对白|配给站刚打的热汤，换你合上账本，安生歇一刻钟。]",
        "[埃莉诺|对白|你这窗口大中午连个人影都没有，还跟我装模作样压价。]",
        "[埃莉诺|对白|再说这是今天限量的浓汤，我去晚一步都买不着。]",
        "[埃莉诺|对白|既然当面验了货，这一刻钟你可不准偷偷翻账本。]",
    ])
    r_bad_fs = evaluate_prompt_bundle(mode="window", brief_text=good_brief, fewshot_text=bad_ax2_fs, eng=eng)
    assert not r_bad_fs["passed"] and any("FEWSHOT_AX2_FLOOR" in x for x in r_bad_fs["hard_redlines"]), r_bad_fs

    # 11. Lock 2 regressions: final non-fewshot payload bloat, combined neg overload, and code token leak
    bloated_wb = "太空站下层区小当铺背景说明与角色口吻详述。" * 25
    r_bloat = evaluate_prompt_bundle(mode="window", brief_text=good_brief, worldbook_text=bloated_wb, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert not r_bloat["passed"] and any("PAYLOAD_BLOAT" in x for x in r_bloat["hard_redlines"]), r_bloat

    neg_wb = "严禁古风，不得写厨房，不可默认前提，禁止油滑，切忌说教，绝不越界。"
    r_neg = evaluate_prompt_bundle(mode="window", brief_text=good_brief, worldbook_text=neg_wb, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert not r_neg["passed"] and any("PAYLOAD_NEG_OVERLOAD" in x for x in r_neg["hard_redlines"]), r_neg

    code_wb = "前情：MaidV2State.Ended==true，类型 DIALOGUE。"
    r_code = evaluate_prompt_bundle(mode="window", brief_text=good_brief, worldbook_text=code_wb, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert not r_code["passed"] and any("CODE_TOKEN_LEAK" in x for x in r_code["hard_redlines"]), r_code

    cramped_b = good_brief + "\n- 约束：上限14行。\n"
    r_cramp = evaluate_prompt_bundle(mode="window", brief_text=cramped_b, fewshot_text=v54_t, fewshot_path=v54_p, eng=eng)
    assert not r_cramp["passed"] and any("CRAMPED_LINE_CAP" in x for x in r_cramp["hard_redlines"]), r_cramp


def main() -> int:
    ap = argparse.ArgumentParser(description="Prompt Quality Gate v1.1 — Pre-Flight P4-style Brief & Few-Shot Evaluator")
    ap.add_argument("--mode", choices=("window", "cg-theatre"), required=True)
    ap.add_argument("--brief", type=Path, required=True)
    ap.add_argument("--system-prompt", type=Path, default=None)
    ap.add_argument("--fewshot", default=None,
                    help="Preset name (heroine | senior_friend | npc_vanilla) or path to few-shot markdown file")
    ap.add_argument("--no-fewshot", action="store_true")
    ap.add_argument("--worldbook", type=Path, default=None)
    ap.add_argument("--source-old", type=Path, default=None, help="Existing old script to check against old-draft laundering")
    ap.add_argument("--min-score", type=float, default=DEFAULT_MIN_SCORE)
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args()

    sys_path = args.system_prompt or (
        PROMPTS_DIR / ("writer_system_prompt_window_steady_v81.md" if args.mode == "window" else "writer_system_prompt_cg_steady_v81.md")
    )
    sys_text = sys_path.read_text(encoding="utf-8-sig") if sys_path.exists() else None

    if args.no_fewshot:
        fs_path, fs_text = None, None
    else:
        fs_path = resolve_fewshot_spec(args.fewshot)
        fs_text = fs_path.read_text(encoding="utf-8-sig") if fs_path.exists() else None

    wb_text = args.worldbook.read_text(encoding="utf-8-sig") if args.worldbook else None
    old_text = args.source_old.read_text(encoding="utf-8-sig") if args.source_old else None
    brief_text = args.brief.read_text(encoding="utf-8-sig")

    res = evaluate_prompt_bundle(
        mode=args.mode,
        brief_text=brief_text,
        sys_prompt_text=sys_text,
        fewshot_text=fs_text,
        fewshot_path=fs_path,
        worldbook_text=wb_text,
        old_script_text=old_text,
        min_score=args.min_score,
    )
    print(format_report_md(res))
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if res["passed"] else 5


if __name__ == "__main__":
    raise SystemExit(main())
