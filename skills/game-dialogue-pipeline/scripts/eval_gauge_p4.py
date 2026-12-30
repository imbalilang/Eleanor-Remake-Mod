#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only Frozen P4 v3.0 Inference Engine (slimmed portable module for game-dialogue-pipeline v8.0.0).

Loads immutable weights & de-lexicalized 4-gram LMs strictly from `../resources/p4_frozen_v3.json`.
Zero workspace dependencies, zero training/refitting code. Produces bit-identical scores to the
full research gauge (`tools/super_qa/eval_gauge_p4.py`).
"""
from __future__ import annotations

import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

FROZEN_DEFAULT_PATH = Path(__file__).resolve().parents[1] / "resources" / "p4_frozen_v3.json"
GAUGE_VERSION = "p4-v3.0-frozen-2026-11-26"
CJK = re.compile(r"[\u4e00-\u9fff]")

MIN_NONEMPTY_CJK = 30
MIN_RELIABLE_CJK = 250
P4_FEATURES = ["delex_np", "clipped_trunc", "disc_glue", "redup"]
ROUTE_LABELS = {
    "common": "共同线",
    "love": "恋爱线",
    "dual": "后宫线",
    "maid": "侍从线",
    "rev": "革命军线",
}

PURE_CLOSED_NO_PUNCT = set(
    "我你他她它咱们的地得了着过是在有不没别要会能可想把被给让叫跟和与或但却就也都还又才只最很太真挺更"
    "吗呢吧啊呀嘛啦哟哦哈嗯哼呵哎喂嘿这那哪谁什怎多几如虽因所既而"
)

GENERIC_DISCOURSE = [
    "不过", "其实", "好像", "大概", "可能", "至少", "反正", "简直", "干脆", "随便",
    "怎么", "为什么", "居然", "竟然", "本来", "毕竟", "而且", "所以", "可是", "但是",
    "结果", "然后", "后来", "要是", "如果", "虽然", "既然", "哪怕", "就算", "明明",
    "偏偏", "干嘛", "好吧", "算了", "行吧", "哎呀", "真是", "真的", "确实", "难不成",
    "是不是", "对吧", "好吗", "行吗", "什么", "多少", "一点", "一下", "一会儿", "一阵",
    "有点", "有些", "一直", "从来", "根本", "完全", "特别",
]

ONOMATOPOEIA_AA = "哈嘿呵嘻呜哇呀啊呃哦嗯哼唉啧嘶嗷咯嘎"
REDUPL_RE = re.compile(
    r"(?![" + ONOMATOPOEIA_AA + r"])([\u4e00-\u9fff])\1|([\u4e00-\u9fff])了\2|([\u4e00-\u9fff])一\3"
)
CLIPPED_TRUNC_RE = re.compile(
    r"(?:^|[。！？，、；])(?:不[\u4e00-\u9fff]|没[\u4e00-\u9fff]{1,2}|别[\u4e00-\u9fff]{1,2}|我[\u4e00-\u9fff]|[\u4e00-\u9fff]不[\u4e00-\u9fff])。"
)
MODAL_END_RE = re.compile(r"[吗呢吧啊呀嘛啦哟哦咯呐哇哈嗯][。！？…~]*$")


def normalize_inline_tags(text: str) -> str:
    return re.sub(r"</?i>", lambda m: "（" if m.group(0) == "<i>" else "）", text).strip()


def strip_paren(text: str) -> str:
    t = normalize_inline_tags(text)
    t = re.sub(r"（[^）]*）|\([^)]*\)|\*[^*]*\*", "", t)
    return t.strip()


def delex_no_punct(lines: List[str]) -> str:
    """Replace open-class CJK characters with length bins 1/2/3; drop punctuation."""
    out = []
    for l in lines:
        s = strip_paren(l)
        if not s:
            continue
        buf = []
        xrun = 0
        for ch in s:
            if ch in PURE_CLOSED_NO_PUNCT:
                if xrun:
                    buf.append("1" if xrun == 1 else ("2" if xrun <= 3 else "3"))
                    xrun = 0
                buf.append(ch)
            elif "\u4e00" <= ch <= "\u9fff":
                xrun += 1
        if xrun:
            buf.append("1" if xrun == 1 else ("2" if xrun <= 3 else "3"))
        if buf:
            out.append("^" + "".join(buf) + "$")
    return "\n".join(out)


class CharNgramLM:
    def __init__(self, n: int = 4, alpha: float = 0.5):
        self.n = n
        self.alpha = alpha
        self.ngrams = Counter()
        self.contexts = Counter()
        self.vocab = set()

    def avg_logprob(self, text: str) -> float:
        n = self.n
        if len(text) < n:
            return 0.0
        V = max(1, len(self.vocab) + 1)
        tot = 0.0
        cnt = 0
        for i in range(len(text) - n + 1):
            g = text[i : i + n]
            c = self.ngrams.get(g, 0)
            ctx = self.contexts.get(g[:-1], 0)
            p = (c + self.alpha) / (ctx + self.alpha * V)
            tot += math.log(p)
            cnt += 1
        return tot / max(1, cnt)

    @classmethod
    def from_dict(cls, d: dict) -> "CharNgramLM":
        lm = cls(n=int(d["n"]), alpha=float(d["alpha"]))
        lm.vocab = set(d["vocab"])
        lm.ngrams = Counter(d["ngrams"])
        lm.contexts = Counter(d["contexts"])
        return lm


def make_line_chunks(lines: List[str], target_cjk: int = 280) -> List[List[str]]:
    chunks, cur, cnt = [], [], 0
    for l in lines:
        c = len(CJK.findall(l))
        if c == 0:
            continue
        cur.append(l)
        cnt += c
        if cnt >= target_cjk:
            chunks.append(cur)
            cur, cnt = [], 0
    if cur and cnt >= 120:
        chunks.append(cur)
    elif cur and chunks:
        chunks[-1].extend(cur)
    elif cur:
        chunks.append(cur)
    return chunks


def predict_logreg(rows: List[dict], model, fnames: List[str]) -> List[float]:
    w, mu, sd = model
    X = np.array([[r[f] for f in fnames] for r in rows], dtype=float)
    Z = (X - mu) / sd
    Z = np.c_[np.ones(len(Z)), Z]
    return (1.0 / (1.0 + np.exp(-np.clip(Z @ w, -30, 30)))).tolist()


def compute_p4_features(lines: List[str], lm_h: CharNgramLM, lm_a: CharNgramLM) -> dict:
    sp_lines = [strip_paren(l) for l in lines]
    sp_lines = [l for l in sp_lines if len(CJK.findall(l)) >= 1]
    sp_text = "\n".join(sp_lines)
    raw = "\n".join(lines)
    n_sp = len(CJK.findall(sp_text))
    n_all = len(CJK.findall(raw))
    sents = [s.strip() for s in re.split(r"(?<=[。！？；])|\n+", sp_text) if len(CJK.findall(s)) >= 1]
    n_s = max(1, len(sents))

    dx = delex_no_punct(lines)
    delex_np = lm_h.avg_logprob(dx) - lm_a.avg_logprob(dx)
    clipped_trunc = sum(len(CLIPPED_TRUNC_RE.findall(l)) for l in sp_lines) / n_s

    sp_chunks = make_line_chunks(sp_lines, 280)
    if sp_chunks:
        c_glues = [
            sum(1 for w in GENERIC_DISCOURSE if w in "\n".join(ch)) / max(1, len(CJK.findall("\n".join(ch)))) * 1000.0
            for ch in sp_chunks
        ]
        disc_glue = statistics.mean(c_glues)
    else:
        disc_glue = 0.0

    raw_chunks = make_line_chunks(lines, 280)
    if raw_chunks:
        c_reds = [
            len({m.group(0) for m in REDUPL_RE.finditer("\n".join(ch))}) / max(1, len(CJK.findall("\n".join(ch)))) * 1000.0
            for ch in raw_chunks
        ]
        redup = statistics.mean(c_reds)
    else:
        redup = 0.0

    n_sp_safe = max(1, n_sp)
    excl_1k = sp_text.count("！") / n_sp_safe * 1000.0
    modal_end = sum(1 for s in sents if MODAL_END_RE.search(s)) / n_s

    glue_counts = Counter({w: sp_text.count(w) for w in GENERIC_DISCOURSE if sp_text.count(w) > 0})
    tot_glue_raw = sum(glue_counts.values())
    top_glue_word, top_glue_cnt = glue_counts.most_common(1)[0] if glue_counts else ("", 0)
    max_glue_share = (top_glue_cnt / tot_glue_raw) if tot_glue_raw >= 4 else 0.0

    prefixes = Counter()
    valid_pref_lines = 0
    for l in sp_lines:
        cjk_chars = CJK.findall(l)
        if len(cjk_chars) >= 2:
            valid_pref_lines += 1
            prefixes["".join(cjk_chars[:2])] += 1
    top_pref, top_pref_cnt = prefixes.most_common(1)[0] if prefixes else ("", 0)
    prefix_repeat_rate = (top_pref_cnt / valid_pref_lines) if valid_pref_lines >= 8 else 0.0

    return {
        "delex_np": delex_np,
        "clipped_trunc": clipped_trunc,
        "disc_glue": disc_glue,
        "redup": redup,
        "n_cjk": n_all,
        "n_sp_cjk": n_sp,
        "n_sents": n_s,
        "excl_1k": excl_1k,
        "modal_end": modal_end,
        "top_glue_word": top_glue_word,
        "top_glue_cnt": top_glue_cnt,
        "max_glue_share": max_glue_share,
        "top_prefix": top_pref,
        "prefix_repeat_rate": prefix_repeat_rate,
    }


def assign_grade(p4: float, clipped: float, clipped_hits: int = 0) -> str:
    if p4 >= 0.55:
        return "B(轻疑)" if (clipped > 0.06 and clipped_hits >= 3) else "A(近人)"
    if p4 >= 0.35:
        return "B(轻疑)"
    if p4 >= 0.20:
        return "C(中AI)"
    return "D(重AI)"


class P4OutOfFoldEngine:
    """Read-only route-isolated OOF screening engine loaded strictly from p4_frozen_v3.json."""

    def __init__(
        self,
        units: Optional[List[dict]] = None,
        use_expanded_vanilla: bool = True,
        frozen_path: Optional[Path] = FROZEN_DEFAULT_PATH,
        rebuild_frozen: bool = False,
    ):
        if rebuild_frozen or not frozen_path or not frozen_path.exists():
            raise FileNotFoundError(
                f"Frozen P4 snapshot required (read-only portable engine): {frozen_path}"
            )
        self.manifest: dict = {}
        self.route_models: Dict[str, Tuple[CharNgramLM, CharNgramLM, tuple]] = {}
        self.generic_model: Tuple[CharNgramLM, CharNgramLM, tuple]
        self.orig_lines_set: set = set()
        self._load_frozen(frozen_path)

    def _load_frozen(self, path: Path) -> None:
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.manifest = payload["manifest"]
        if self.manifest.get("version") != GAUGE_VERSION:
            raise RuntimeError(f"Frozen snapshot version mismatch: {self.manifest.get('version')} != {GAUGE_VERSION}")
        self.orig_lines_set = set(payload.get("orig_lines_set", []))

        def unpack_fold(d: dict):
            lm_h = CharNgramLM.from_dict(d["lm_h"])
            lm_a = CharNgramLM.from_dict(d["lm_a"])
            lr = d["logreg"]
            mdl = (np.array(lr["w"], dtype=float), np.array(lr["mu"], dtype=float), np.array(lr["sd"], dtype=float))
            return lm_h, lm_a, mdl

        self.route_models = {r: unpack_fold(payload["route_models"][r]) for r in ROUTE_LABELS}
        self.generic_model = unpack_fold(payload["generic_model"])

    def get_model(self, route: Optional[str]):
        if route is None or route == "generic":
            return self.generic_model
        if route in self.route_models:
            return self.route_models[route]
        raise ValueError(f"Unknown route fold: {route!r} (valid: {sorted(self.route_models.keys())} or 'generic')")

    def score_records(self, records: List[Tuple[str, int, str, str]], route: Optional[str]) -> dict:
        lm_h, lm_a, mdl = self.get_model(route)
        lines = [t for _, _, _, t in records]
        raw_cjk = sum(len(CJK.findall(t)) for t in lines)

        if not records or raw_cjk < MIN_NONEMPTY_CJK:
            return {
                "status": "refused",
                "evidence_sufficient": False,
                "reason": f"输入为空或有效汉字过少（{raw_cjk} < {MIN_NONEMPTY_CJK}），拒评",
                "p4": None,
                "p4_whole": None,
                "grade": "拒评(空/极短)",
                "low_conf": True,
                "n_chunks": 0,
                "track1": {
                    "delex_np": 0.0, "clipped_trunc": 0.0, "disc_glue": 0.0, "redup": 0.0,
                    "n_cjk": raw_cjk, "n_sents": 0, "excl_1k": 0.0, "modal_end": 0.0,
                    "top_glue_word": "", "top_glue_cnt": 0, "max_glue_share": 0.0,
                    "top_prefix": "", "prefix_repeat_rate": 0.0,
                },
            }

        f_whole = compute_p4_features(lines, lm_h, lm_a)
        p4_whole = predict_logreg([f_whole], mdl, P4_FEATURES)[0]

        chunks = make_line_chunks(lines, 280)
        chunk_feats = [compute_p4_features(c, lm_h, lm_a) for c in chunks]
        chunk_scores = predict_logreg(chunk_feats, mdl, P4_FEATURES) if chunk_feats else [p4_whole]
        p4_chunk_mean = statistics.mean(chunk_scores)

        low_conf = f_whole["n_cjk"] < MIN_RELIABLE_CJK
        clipped_hits = sum(1 for l in lines if CLIPPED_TRUNC_RE.search(strip_paren(l)))
        grade = "证据不足(过短)" if low_conf else assign_grade(p4_chunk_mean, f_whole["clipped_trunc"], clipped_hits)

        return {
            "status": "ok",
            "evidence_sufficient": not low_conf,
            "p4": round(p4_chunk_mean, 3),
            "p4_whole": round(p4_whole, 3),
            "grade": grade,
            "low_conf": low_conf,
            "n_chunks": len(chunk_scores),
            "track1": {
                "delex_np": round(f_whole["delex_np"], 3),
                "clipped_trunc": round(f_whole["clipped_trunc"], 3),
                "disc_glue": round(f_whole["disc_glue"], 1),
                "redup": round(f_whole["redup"], 1),
                "n_cjk": f_whole["n_cjk"],
                "n_sents": f_whole["n_sents"],
                "excl_1k": round(f_whole["excl_1k"], 2),
                "modal_end": round(f_whole["modal_end"], 3),
                "top_glue_word": f_whole["top_glue_word"],
                "top_glue_cnt": f_whole["top_glue_cnt"],
                "max_glue_share": round(f_whole["max_glue_share"], 3),
                "top_prefix": f_whole["top_prefix"],
                "prefix_repeat_rate": round(f_whole["prefix_repeat_rate"], 3),
            },
        }
