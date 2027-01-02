"""Layer-0 Art Prompt & Reference Sheet Quality Gate ($0 deterministic offline check).

Migrated engineering discipline from game-dialogue-pipeline (eval_prompt_gate.py) and
novel-illustration-pipeline (novel_art_gate.py):
  - Hard redlines block before paid dispatch with actionable Chinese fix instructions.
  - Non-blocking advisories surface recurring reference-sheet / routing pitfalls early
    (A-pose arm magnet wide swatch, multi-character face master luminance asymmetry,
    eye-shrinking cues, section bloat, hunyuan quality downgrade).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from PIL import Image

if __package__:
    from . import cg_recipe as r
else:
    import cg_recipe as r

GATE_VERSION = "art-prompt-gate-v1.1.0"

MIN_WORDS = 80
MAX_WORDS = 300
MAX_DIRECTION_NEG_RULES = 4
MAX_SWATCH_WIDTH = 0.56
MAX_IDENTITY_TRIM_TOP = 0.10
FACE_ASYM_LUMA_DIFF = 16.0
FACE_ASYM_DYN_DIFF = 28.0

NEG_TOKEN_RE = re.compile(r"(?i)\b(?:no|never|without|avoid|don't|do\s+not|refrain|forbid|not)\b")
EXPLICIT_NO_RE = re.compile(r"(?i)\bno\b")
REF_ECHO_RE = re.compile(r"(?i)\bimage\s*\d\b")
PHOTOREAL_RE = re.compile(
    r"(?i)(?:shojo[- ]manga|sh[oō]jo[- ]manga|negative\s+prompt|\b(?:photoreal|photorealistic|kodak|35mm|dslr|vogue|hyperrealistic|skin\s+pores|raw\s+photo)\b)"
)
FACE_AGING_RE = re.compile(
    r"(?i)\b(?:mature|statuesque|milf|middle-aged|older\s+woman|30s|40s)\b"
)
EYE_SHRINK_RE = re.compile(r"(?i)\bhalf-lidded\b")


def tile_inner_luma_dyn(tile: Image.Image) -> tuple[float, float]:
    """Return (mean_luma, p90-p10 dynamic range) on the inner 50% of a face crop (pure PIL)."""
    g = tile.convert("L")
    w, h = g.size
    inner = g.crop((w // 4, h // 4, max(w // 4 + 1, 3 * w // 4), max(h // 4 + 1, 3 * h // 4)))
    raw_vals = inner.get_flattened_data() if hasattr(inner, "get_flattened_data") else inner.getdata()
    vals = sorted(raw_vals)
    if not vals:
        return 0.0, 0.0
    n = len(vals)
    mean_v = sum(vals) / n
    dyn_v = vals[min(n - 1, int(0.9 * n))] - vals[int(0.1 * n)]
    return round(mean_v, 1), round(float(dyn_v), 1)


def _direction_text(spec: dict[str, Any]) -> tuple[str, dict[str, int]]:
    raw = spec.get("direction")
    if isinstance(raw, dict):
        counts = {k: len(str(v).split()) for k, v in raw.items()}
        joined = "\n\n".join(f"{k.title()}. {str(v).strip()}" for k, v in raw.items() if str(v).strip())
        return joined, counts
    if isinstance(raw, str):
        return raw.strip(), {}
    target = str(spec.get("target") or "").strip()
    return target, {}


def _issue(code: str, severity: str, detail: str, fix: str, hits: list[str] | None = None) -> dict[str, Any]:
    out = dict(code=code, severity=severity, detail=detail, fix=fix)
    if hits:
        out["hits"] = hits[:8]
    return out


def evaluate_spec_and_prompt(
    spec: dict[str, Any],
    final_prompt: str,
    *,
    face_tiles: list[tuple[str, Image.Image]] | None = None,
    route: str = "",
    pack: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate final prompt + shot spec + optional cropped face tiles. Zero API calls."""
    redlines: list[dict[str, Any]] = []
    advisories: list[dict[str, Any]] = []

    words = len(final_prompt.split())
    if words < MIN_WORDS or words > MAX_WORDS:
        redlines.append(
            _issue(
                "PROMPT_WORD_RANGE",
                "HARD",
                f"终态英文提示词长度 {words} 词，超出允许区间 [{MIN_WORDS}, {MAX_WORDS}]。",
                f"压缩或补齐 direction，使完整组装提示落在 {MIN_WORDS}-{MAX_WORDS} 词（建议复杂镜 140-260 词）。",
            )
        )

    dir_text, section_counts = _direction_text(spec)
    if dir_text:
        ref_hits = REF_ECHO_RE.findall(dir_text)
        if ref_hits:
            redlines.append(
                _issue(
                    "REFERENCE_ECHO_TOKEN",
                    "HARD",
                    f"direction/target 内禁止直接引用编号图（命中 {ref_hits}），参考分工由管线自动拼接。",
                    "删掉 'Image 1/2/3' 字样，只正面描写画面本身的光影、表演、服饰与场景。",
                    ref_hits,
                )
            )

        photo_hits = PHOTOREAL_RE.findall(dir_text)
        if photo_hits:
            redlines.append(
                _issue(
                    "PHOTOREAL_OR_TOXIC_STYLE",
                    "HARD",
                    f"检测到画风毒词或写实摄影漂移词：{sorted(set(h.lower() for h in photo_hits))}。",
                    "移除写实摄影/旧毒词，改用项目暖棕像素赛璐璐正向描述。",
                    sorted(set(h.lower() for h in photo_hits)),
                )
            )

        explicit_nos = EXPLICIT_NO_RE.findall(dir_text)
        neg_hits = NEG_TOKEN_RE.findall(dir_text)
        if len(explicit_nos) >= 2 or len(neg_hits) > MAX_DIRECTION_NEG_RULES:
            redlines.append(
                _issue(
                    "NEG_RULE_DENSITY",
                    "HARD",
                    f"direction 负向禁令词过多（no={len(explicit_nos)}, 总负向词={len(neg_hits)} > 上限 {MAX_DIRECTION_NEG_RULES}），易触发粉色大象泄漏。",
                    "把 'no skirt / without jewelry / never ...' 改写为正向可见描述（如 'bare neck', 'plain smooth white headband', 'unbroken full-leg bodysuit'）。",
                    [h.lower() for h in neg_hits],
                )
            )

        if not spec.get("allow_aging_words"):
            aging_hits = FACE_AGING_RE.findall(dir_text)
            if aging_hits:
                redlines.append(
                    _issue(
                        "FACE_AGING_POLLUTION",
                        "HARD",
                        f"检测到二次元脸龄拉老污染词：{sorted(set(h.lower() for h in aging_hits))}（易导致 Grok 拉长中庭与缩眼）。",
                        "改用纯几何体型描述（如 'slender waist, soft rounded curves'），或对确需年长角色显式设 allow_aging_words=true。",
                        sorted(set(h.lower() for h in aging_hits)),
                    )
                )

        if EYE_SHRINK_RE.search(dir_text):
            advisories.append(
                _issue(
                    "EYE_SHRINK_ADVISORY",
                    "WARN",
                    "direction 含 'half-lidded'，可能使二次元大眼高度缩小约 30%。",
                    "若非刻意困倦/迷离半闭眼，建议改用 'upturned misty eyes / softened gaze'。",
                    ["half-lidded"],
                )
            )

        if section_counts:
            total_dir = sum(section_counts.values())
            w_cnt = section_counts.get("wardrobe", 0)
            if total_dir >= 80 and w_cnt > 70 and (w_cnt / max(1, total_dir)) > 0.55:
                advisories.append(
                    _issue(
                        "SECTION_IMBALANCE_ADVISORY",
                        "WARN",
                        f"wardrobe 段落占 direction {w_cnt}/{total_dir} 词（>{55}%），过度文本描衣会稀释 Image 3 立绘真源权重。",
                        "将服装描写精简至 35-55 词核心结构件，其余细节交由 Image 3 服装立绘真源负责。",
                    )
                )

    # Reference sheet geometry + per-character color/hairstyle anchor checks (v1.1.0)
    mode = str(spec.get("mode") or "new")
    cast = spec.get("cast") or []
    is_solo = len(cast) == 1
    pack_chars = (pack or {}).get("characters") or {}
    dir_lower = (dir_text or "").lower()
    for p in cast:
        ck = str(p.get("char") or "")
        obox = p.get("outfit_box")
        if isinstance(obox, (list, tuple)) and len(obox) == 4 and not spec.get("allow_wide_swatch"):
            width = float(obox[2]) - float(obox[0])
            if width > MAX_SWATCH_WIDTH:
                advisories.append(
                    _issue(
                        "SWATCH_ARM_MAGNET_WARN",
                        "WARN",
                        f"{ck or '?'}.outfit_box 宽度={width:.2f} (> {MAX_SWATCH_WIDTH})，带入立绘垂臂易对动态图 1 产生 A-pose 磁吸僵化。",
                        "如目标为动态姿态，建议将 outfit_box 横向收窄至纯躯干列（约 0.25-0.75）；若服装需保留完整双袖/腕袖可忽略或设 allow_wide_swatch=true。",
                    )
                )

        itrim = p.get("identity_trim")
        if (
            isinstance(itrim, (list, tuple))
            and len(itrim) == 4
            and float(itrim[1]) > MAX_IDENTITY_TRIM_TOP
            and not spec.get("allow_tight_identity_trim")
        ):
            redlines.append(
                _issue(
                    "IDENTITY_TRIM_CHOPS_CROWN",
                    "HARD",
                    f"{ck or '?'}.identity_trim 顶部裁切 t={float(itrim[1]):.2f} (> {MAX_IDENTITY_TRIM_TOP:.2f})，会裁掉发顶与标志性刘海轮廓（如莉迪亚中分双拱刘海）。",
                    "将 identity_trim 顶边 t 调回 <= 0.08 以保留完整发顶、刘海分缕与发色锚点，或省略 identity_trim 使用完整立绘头肩裁切。",
                )
            )

        anchors = (pack_chars.get(ck) or {}).get("color_anchors") if ck else None
        if isinstance(anchors, dict) and mode in ("new", "redesign") and dir_text:
            forb_list = list(anchors.get("hair_forbidden") or []) + list(anchors.get("skin_forbidden") or [])
            if is_solo:
                forb_list += list(anchors.get("hair_forbidden_solo_only") or [])
            bad_hits = [
                tok for tok in forb_list
                if re.search(r"(?i)(?<![a-z])" + re.escape(str(tok)) + r"(?![a-z])", dir_lower)
            ]
            if bad_hits:
                redlines.append(
                    _issue(
                        "CHAR_COLOR_CONTRADICTION",
                        "HARD",
                        f"角色 {ck} 提示词命中发色/肤色漂移冲突词：{bad_hits}（直接违背该角色资产包权威色板）。",
                        f"立即删掉冲突词，改用角色权威发色词（如 {(anchors.get('hair_required_any') or ['canonical hair color'])[:3]}）与清晰冷/粉白肤色描述。",
                        bad_hits,
                    )
                )

            req_hair = [str(x).lower() for x in (anchors.get("hair_required_any") or [])]
            if req_hair and not any(tok in dir_lower for tok in req_hair):
                redlines.append(
                    _issue(
                        "CHAR_HAIR_ANCHOR_MISSING",
                        "HARD",
                        f"角色 {ck} 的 direction 未显式锚定权威发色（如 {req_hair[:3]}），易被 Image 1 原图发色污染。",
                        f"在 direction 中显式写明 {ck} 的权威发色词（如 '{req_hair[0]}'）以压过 Image 1 原角色发色。",
                    )
                )

            rec_skin = [str(x).lower() for x in (anchors.get("skin_recommended_any") or [])]
            if rec_skin and not any(tok in dir_lower for tok in rec_skin):
                advisories.append(
                    _issue(
                        "CHAR_SKIN_ANCHOR_ADVISORY",
                        "WARN",
                        f"角色 {ck} 的 direction 未显式锚定肤色明度/冷暖（建议含 {rec_skin[:3]}），在暖灯场景下易被 Grok 烤黄发暗。",
                        f"在 performance/setting 中加入明确的肤色锚词（如 '{rec_skin[0]} skin'）。",
                    )
                )

            rec_style = [str(x).lower() for x in (anchors.get("hairstyle_recommended_any") or [])]
            if rec_style and not any(tok in dir_lower for tok in rec_style):
                advisories.append(
                    _issue(
                        "CHAR_HAIRSTYLE_ANCHOR_ADVISORY",
                        "WARN",
                        f"角色 {ck} 的 direction 未显式写出标志发型特征（如 {rec_style[:3]}），易套用 Image 1 碎刘海导致换脸感。",
                        f"在 composition/performance 中显式补写 {ck} 的标志发型锚词（如 '{rec_style[0]}'）。",
                    )
                )

    # Multi-character face master luminance/dynamic-range symmetry check
    if face_tiles and len(face_tiles) >= 2:
        stats = [(name, *tile_inner_luma_dyn(tile)) for name, tile in face_tiles]
        lumas = [s[1] for s in stats]
        dyns = [s[2] for s in stats]
        if (max(lumas) - min(lumas)) > FACE_ASYM_LUMA_DIFF or (max(dyns) - min(dyns)) > FACE_ASYM_DYN_DIFF:
            desc = ", ".join(f"{n}(luma={lv:.0f}, dyn={dv:.0f})" for n, lv, dv in stats)
            advisories.append(
                _issue(
                    "FACE_MASTER_ASYMMETRY_WARN",
                    "WARN",
                    f"多人身份切片亮度/对比度明显不对称：{desc}，双人同框易在 Seedream/Grok 出现贴纸割裂感。",
                    "尽量为同框双人选用同光影规格的立绘/表情真源，并在 inspection.json 确认双人画法对等。",
                )
            )

    # Route quality vs moderation advisory
    gs = str(spec.get("garment_state") or "").strip()
    if (route == "hunyuan" or spec.get("hunyuan")) and gs in ("", "intact", "pulled_down_covered"):
        advisories.append(
            _issue(
                "QUALITY_ADVISORY",
                "WARN",
                "对非露点/常规或临界遮挡镜头显式选用了 hunyuan 路由，其审美与像素还原通常低于 Seedream 5.5 / OpenAI + Grok 1K。",
                "如无需突破露点审核线，建议优先改用 standard 或 alternate（Seedream 5.5 + Grok 1K）。",
            )
        )

    return dict(
        version=GATE_VERSION,
        passed=not redlines,
        words=words,
        hard_redlines=redlines,
        advisories=advisories,
    )


def format_report(result: dict[str, Any]) -> str:
    """Human & context-blind-agent readable Chinese diagnostic summary."""
    lines = [
        f"[Layer-0 Art Prompt Gate {result['version']}] passed={result['passed']} words={result['words']} "
        f"redlines={len(result['hard_redlines'])} advisories={len(result['advisories'])}"
    ]
    for item in result["hard_redlines"]:
        lines.append(f"  [HARD:{item['code']}] {item['detail']} -> 修复：{item['fix']}")
    for item in result["advisories"]:
        lines.append(f"  [WARN:{item['code']}] {item['detail']} -> 建议：{item['fix']}")
    return "\n".join(lines)


def offline_self_test() -> bool:
    good_spec = {
        "cast": [{"char": "eleanor", "outfit": "eleanor_maid", "outfit_box": [0.26, 0.22, 0.74, 0.96]}],
        "direction": "Warm cabin lamp glow falls across her shoulders as she smiles softly at the viewer.",
    }
    good_prompt = " ".join(["word"] * 120)
    res_ok = evaluate_spec_and_prompt(good_spec, good_prompt)
    assert res_ok["passed"] and not res_ok["advisories"], res_ok

    bad_aging = dict(good_spec, direction="A mature statuesque woman in a dimly lit room smiling warmly.")
    res_age = evaluate_spec_and_prompt(bad_aging, good_prompt)
    assert not res_age["passed"] and any(x["code"] == "FACE_AGING_POLLUTION" for x in res_age["hard_redlines"]), res_age

    bad_neg = dict(good_spec, direction="Warm room, avoid lace, never add bows, without earrings, not smiling, don't blur.")
    res_neg = evaluate_spec_and_prompt(bad_neg, good_prompt)
    assert not res_neg["passed"] and any(x["code"] == "NEG_RULE_DENSITY" for x in res_neg["hard_redlines"]), res_neg

    wide_swatch = {
        "cast": [{"char": "eleanor", "outfit": "eleanor_maid", "outfit_box": [0.05, 0.22, 0.95, 0.96]}],
        "direction": "Warm cabin lamp glow falls across her shoulders with half-lidded gentle eyes.",
        "hunyuan": True,
    }
    t_bright = Image.new("RGB", (128, 128), (235, 235, 235))
    t_dark = Image.new("RGB", (128, 128), (45, 45, 45))
    res_warn = evaluate_spec_and_prompt(wide_swatch, good_prompt, face_tiles=[("eleanor", t_bright), ("lydia", t_dark)], route="hunyuan")
    codes = {x["code"] for x in res_warn["advisories"]}
    assert res_warn["passed"] and {"SWATCH_ARM_MAGNET_WARN", "FACE_MASTER_ASYMMETRY_WARN", "EYE_SHRINK_ADVISORY", "QUALITY_ADVISORY"} <= codes, res_warn
    assert "FACE_AGING_POLLUTION" in format_report(res_age)
    return True


if __name__ == "__main__":
    offline_self_test()
    print("OK cg_prompt_gate offline self-test passed.")
