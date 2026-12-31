#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Portable Unified Dual-Lane Dialogue & Intimate CG Theatre Writer Runner (v8.2.1).

Default dual-lane bidding (`--preset-mode dual`, `--draws 2`):
  - Draw 1 (Lane A · steady):  positive-tension + one-breath bubble preset @ temp=0.85
  - Draw 2 (Lane B · coldcut): cold-cut anti-template preset + free-angle brief @ temp=1.0
  Every draw logs its explicit lane, preset_id, temperature, and cross-lane 4-gram Jaccard divergence.

Reads API credentials strictly from environment variables (never hardcoded):
  - WRITER_API_KEY       (preferred; falls back to OPENROUTER_API_KEY)
  - WRITER_BASE_URL      (preferred; falls back to OPENROUTER_BASE_URL -> https://openrouter.ai/api/v1)
                         Supports OpenCode Go (https://opencode.ai/inference/go/openai/v1) and OpenRouter.
  - WRITER_MODEL         (default: gemini-4-argon on OpenCode Go; google/gemini-4-argon on OpenRouter)
  - WRITER_API_STYLE     (default: responses; fallback/override: chat)
  - WRITER_SESSION_ID    (optional stable session ID; auto-generated per run for OpenCode Go x-opencode-session)
  - WRITER_USER_AGENT    (optional custom User-Agent; default: game-dialogue-pipeline/8.2.1)
"""
from __future__ import annotations

import argparse
import concurrent.futures
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
PROMPTS_DIR = SKILL_DIR / "prompts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _llm_client as llm_mod  # noqa: E402
import eval_p5 as p5mod  # noqa: E402
import eval_macro_qa as macro_qa_mod  # noqa: E402
import eval_prompt_gate as prompt_gate_mod  # noqa: E402
import story_state_facts as state_facts_mod  # noqa: E402

DEFAULT_BASE_URL = llm_mod.DEFAULT_OPENROUTER_URL
OPENCODE_GO_BASE_URL = llm_mod.OPENCODE_GO_BASE_URL
DEFAULT_MODEL = "google/gemini-4-argon"
DEFAULT_OPENCODE_MODEL = "gemini-4-argon"
DEFAULT_WRITER_MAX_TOKENS = 16000
PIPELINE_USER_AGENT = llm_mod.PIPELINE_USER_AGENT

# Hard stop-loss / circuit-breaker ceilings (mirrors CG gate discipline; never brute-force re-roll)
MAX_DRAWS_PER_ROUND = 2
MAX_SCENE_ROUNDS = 3
MAX_SCENE_DRAWS = 6
MAX_REQUEST_BYTES = 16_000_000  # P0-02: serialized payload guard (strictly < 20,000,000 B)

# Empirically calibrated dual-lane temperatures (Argon degrades sharply above 1.05)
DEFAULT_TEMP_A = 0.85
DEFAULT_TEMP_B = 1.0

COLDCUT_BRIEF_WRAPPER = (
    "【冷切与自由切口说明】以下情境底账仅用来防穿帮，不必机械按顺序逐句交代；"
    "省掉寒暄与铺垫，直接挑一个最鲜活的物件或小摩擦切入正题，其余背景顺嘴带过或留白。\n\n"
)

PRESET_PROMPT_FILES: Dict[Tuple[str, str], Path] = {
    ("window", "steady"): PROMPTS_DIR / "writer_system_prompt_window_steady_v81.md",
    ("window", "coldcut"): PROMPTS_DIR / "writer_system_prompt_window_coldcut_v81.md",
    ("window", "legacy"): PROMPTS_DIR / "writer_system_prompt_window_v54.md",
    ("cg-theatre", "steady"): PROMPTS_DIR / "writer_system_prompt_cg_steady_v81.md",
    ("cg-theatre", "coldcut"): PROMPTS_DIR / "writer_system_prompt_cg_coldcut_v81.md",
    ("cg-theatre", "legacy"): PROMPTS_DIR / "writer_system_prompt_cg_theatre_v61.md",
}

CJK_SEG_RE = re.compile(r"[\u4e00-\u9fff]+")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def strip_editorial_comments(text: Optional[str]) -> Optional[str]:
    """Remove HTML editorial comments before L0 gate, hashing, archiving, and API dispatch (P0-03)."""
    if text is None:
        return None
    return re.sub(r"\n{3,}", "\n\n", HTML_COMMENT_RE.sub("", text)).strip()

# Lightweight deterministic spot-lexicon cleanup (never rewrites phrasing)
SPOT_LEXICON_REPLACEMENTS: List[Tuple[str, str]] = [
    ("外头", "外面"),
    ("里头", "里面"),
]

SCORE_LOCK = threading.Lock()


def normalize_writer_base_url(raw_url: str) -> str:
    return llm_mod.normalize_base_url(raw_url, DEFAULT_BASE_URL)


def has_dedicated_writer_endpoint() -> bool:
    return bool(os.environ.get("WRITER_BASE_URL", "").strip() or os.environ.get("WRITER_API_KEY", "").strip())


def resolve_writer_config(
    *,
    base_url_override: Optional[str] = None,
    model_override: Optional[str] = None,
    style_override: Optional[str] = None,
) -> Dict[str, object]:
    raw_base = (
        base_url_override
        or os.environ.get("WRITER_BASE_URL", "").strip()
        or os.environ.get("OPENROUTER_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    )
    base_url = normalize_writer_base_url(raw_base)
    is_opencode = "opencode.ai" in base_url.lower()
    is_openrouter = "openrouter.ai" in base_url.lower()
    if is_openrouter and os.environ.get("OPENROUTER_API_KEY", "").strip():
        api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    else:
        api_key = (
            os.environ.get("WRITER_API_KEY", "").strip()
            or os.environ.get("OPENROUTER_API_KEY", "").strip()
        )
    default_model = DEFAULT_OPENCODE_MODEL if is_opencode else DEFAULT_MODEL
    model = (model_override or os.environ.get("WRITER_MODEL", "").strip() or default_model).strip()
    api_style = (style_override or os.environ.get("WRITER_API_STYLE", "").strip() or "responses").strip()
    headers = llm_mod.default_headers_for(
        base_url,
        session_id=os.environ.get("WRITER_SESSION_ID", "").strip() or None,
        user_agent=os.environ.get("WRITER_USER_AGENT", "").strip() or None,
    )
    return {
        "api_key": api_key,
        "base_url": base_url,
        "model": model,
        "api_style": api_style,
        "is_opencode": is_opencode,
        "headers": headers,
    }


def resolve_writer_fallback_config(primary_cfg: Dict[str, object]) -> Optional[Dict[str, object]]:
    if "openrouter.ai" in str(primary_cfg.get("base_url", "")).lower():
        return None
    fb_key = (
        os.environ.get("WRITER_FALLBACK_API_KEY", "").strip()
        or os.environ.get("OPENROUTER_API_KEY", "").strip()
    )
    if not fb_key:
        return None
    fb_base = llm_mod.normalize_base_url(
        os.environ.get("WRITER_FALLBACK_BASE_URL", "").strip()
        or os.environ.get("OPENROUTER_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    )
    fb_model = (
        os.environ.get("WRITER_FALLBACK_MODEL", "").strip()
        or llm_mod.map_model_for_endpoint(str(primary_cfg.get("model", "")), fb_base, DEFAULT_MODEL)
    )
    fb_style = (
        os.environ.get("WRITER_FALLBACK_API_STYLE", "").strip()
        or str(primary_cfg.get("api_style", "responses"))
    )
    return {
        "api_key": fb_key,
        "base_url": fb_base,
        "model": fb_model,
        "api_style": fb_style,
        "is_opencode": False,
        "headers": llm_mod.default_headers_for(fb_base),
    }


def build_client(cfg: Optional[Dict[str, object]] = None):
    from openai import OpenAI

    resolved = cfg or resolve_writer_config()
    api_key = str(resolved["api_key"])
    if not api_key:
        raise RuntimeError(
            "Neither WRITER_API_KEY nor OPENROUTER_API_KEY is set. Export one in your shell before running run_writer.py."
        )
    return OpenAI(
        base_url=str(resolved["base_url"]),
        api_key=api_key,
        timeout=240,
        default_headers=dict(resolved["headers"]),
    )


def call_writer(
    client,
    sys_prompt: str,
    user_prompt: str,
    *,
    model: str,
    api_style: str,
    tag: str,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
    meta_out: Optional[Dict[str, object]] = None,
    fallback_client=None,
    fallback_cfg: Optional[Dict[str, object]] = None,
    fallback_flag: Optional[threading.Event] = None,
) -> Tuple[str, float]:
    token_budget = max_tokens or int(os.environ.get("WRITER_MAX_TOKENS", str(DEFAULT_WRITER_MAX_TOKENS)))
    return llm_mod.stream_writer_with_fallback(
        client,
        sys_prompt,
        user_prompt,
        model=model,
        api_style=api_style,
        tag=tag,
        token_budget=token_budget,
        temperature=temperature,
        meta_out=meta_out,
        fallback_client=fallback_client,
        fallback_cfg=fallback_cfg,
        fallback_flag=fallback_flag,
    )


def build_draw_plan(
    *,
    mode: str,
    preset_mode: str,
    draws: int,
    wb_text: Optional[str],
    fs_text: Optional[str],
    brief_text: str,
    custom_system_prompt: Optional[Path] = None,
    temp_a: float = DEFAULT_TEMP_A,
    temp_b: float = DEFAULT_TEMP_B,
) -> List[Dict[str, object]]:
    """Build explicit per-draw lane assignments so two draws never silently duplicate prompts."""
    prefix_parts: List[str] = []
    if wb_text:
        prefix_parts.append(wb_text)
    if fs_text:
        prefix_parts.append(fs_text)

    def _compose_user(with_coldcut_wrapper: bool) -> str:
        body = (COLDCUT_BRIEF_WRAPPER + brief_text) if with_coldcut_wrapper else brief_text
        return "\n\n".join(prefix_parts + [body])

    def _read_prompt(kind: str) -> Tuple[str, str]:
        if custom_system_prompt is not None:
            return custom_system_prompt.stem, custom_system_prompt.read_text(encoding="utf-8-sig").strip()
        p = PRESET_PROMPT_FILES[(mode, kind)]
        return p.stem, p.read_text(encoding="utf-8-sig").strip()

    plan: List[Dict[str, object]] = []
    for d in range(1, draws + 1):
        if preset_mode == "legacy":
            pid, sp = _read_prompt("legacy")
            plan.append({
                "draw": d,
                "lane": "legacy_custom" if custom_system_prompt else "legacy",
                "preset_id": pid,
                "sys_prompt": sp,
                "user_prompt": _compose_user(False),
                "temperature": None,
            })
        elif preset_mode == "steady":
            pid, sp = _read_prompt("steady")
            plan.append({
                "draw": d,
                "lane": "lane_a_custom_steady" if custom_system_prompt else "lane_a_steady",
                "preset_id": pid,
                "sys_prompt": sp,
                "user_prompt": _compose_user(False),
                "temperature": temp_a,
            })
        elif preset_mode == "coldcut":
            pid, sp = _read_prompt("coldcut")
            plan.append({
                "draw": d,
                "lane": "lane_b_custom_coldcut" if custom_system_prompt else "lane_b_coldcut",
                "preset_id": f"{pid}+coldcut" if custom_system_prompt else pid,
                "sys_prompt": sp,
                "user_prompt": _compose_user(True),
                "temperature": temp_b,
            })
        else:  # dual (default): D1 = Lane A steady @ 0.85, D2 = Lane B coldcut @ 1.0
            if d == 1:
                pid, sp = _read_prompt("steady")
                plan.append({
                    "draw": d,
                    "lane": "lane_a_custom_steady" if custom_system_prompt else "lane_a_steady",
                    "preset_id": pid,
                    "sys_prompt": sp,
                    "user_prompt": _compose_user(False),
                    "temperature": temp_a,
                })
            else:
                pid, sp = _read_prompt("coldcut")
                plan.append({
                    "draw": d,
                    "lane": "lane_b_custom_coldcut" if custom_system_prompt else "lane_b_coldcut",
                    "preset_id": f"{pid}+coldcut" if custom_system_prompt else pid,
                    "sys_prompt": sp,
                    "user_prompt": _compose_user(True),
                    "temperature": temp_b,
                })
    return plan


DIALOGUE_DUAL_PROMPT_FILES: Tuple[Path, Path] = (
    PROMPTS_DIR / "writer_system_prompt_cg_dialogue_steady_v1.md",
    PROMPTS_DIR / "writer_system_prompt_cg_dialogue_coldcut_v1.md",
)


def build_effective_draw_plan(
    *,
    mode: str,
    preset_mode: str,
    draws: int,
    wb_text: Optional[str],
    fs_text: Optional[str],
    brief_text: str,
    custom_system_prompt: Optional[Path] = None,
    custom_system_prompt_b: Optional[Path] = None,
    temp_a: float = DEFAULT_TEMP_A,
    temp_b: float = DEFAULT_TEMP_B,
) -> List[Dict[str, object]]:
    """Wrapper over locked build_draw_plan supporting paired non-R18 CG dialogue dual-lane (P0-04)
    in a single 2-draw round without altering the frozen build_draw_plan surface hash."""
    if preset_mode == "dual-dialogue" or (preset_mode == "dual" and custom_system_prompt_b is not None):
        sp_a = custom_system_prompt or DIALOGUE_DUAL_PROMPT_FILES[0]
        sp_b = custom_system_prompt_b or DIALOGUE_DUAL_PROMPT_FILES[1]
        p1 = build_draw_plan(
            mode=mode, preset_mode="steady", draws=1,
            wb_text=wb_text, fs_text=fs_text, brief_text=brief_text,
            custom_system_prompt=sp_a, temp_a=temp_a, temp_b=temp_b,
        )
        if draws < 2:
            return p1
        p2 = build_draw_plan(
            mode=mode, preset_mode="coldcut", draws=1,
            wb_text=wb_text, fs_text=fs_text, brief_text=brief_text,
            custom_system_prompt=sp_b, temp_a=temp_a, temp_b=temp_b,
        )
        p2[0]["draw"] = 2
        return [p1[0], p2[0]]
    return build_draw_plan(
        mode=mode, preset_mode=preset_mode, draws=draws,
        wb_text=wb_text, fs_text=fs_text, brief_text=brief_text,
        custom_system_prompt=custom_system_prompt, temp_a=temp_a, temp_b=temp_b,
    )


def compute_cross_lane_jaccard(results: List[dict], out_dir: Path) -> Optional[float]:
    """Compute dialogue-only 4-gram Jaccard overlap between D1 and D2 to monitor real diversity."""
    if len(results) < 2:
        return None
    f1 = out_dir / f"D{results[0]['draw']}_clean.txt"
    f2 = out_dir / f"D{results[1]['draw']}_clean.txt"
    if not (f1.exists() and f2.exists()):
        return None

    def _dlg_ngrams(path: Path) -> set:
        recs, _ = p5mod.parse_script_text(path.read_text(encoding="utf-8"), path.stem)
        dlg = "\n".join(tx for _, _, sp, tx in recs if str(sp).lower() not in p5mod.NARRATOR_ALIASES)
        grams = set()
        for seg in CJK_SEG_RE.findall(dlg):
            for i in range(len(seg) - 3):
                grams.add(seg[i : i + 4])
        return grams

    g1, g2 = _dlg_ngrams(f1), _dlg_ngrams(f2)
    if not g1 or not g2:
        return None
    return round(len(g1 & g2) / len(g1 | g2), 4)


def spot_clean(raw: str) -> str:
    txt = raw.replace("<i>", "").replace("</i>", "")
    for src, dst in SPOT_LEXICON_REPLACEMENTS:
        txt = txt.replace(src, dst)
    return txt.strip()


def derive_scene_key(out_dir: Path, explicit_scene_id: Optional[str] = None) -> str:
    if explicit_scene_id and explicit_scene_id.strip():
        raw = explicit_scene_id.strip()
    else:
        raw = out_dir.name
        raw = re.sub(r"^out_", "", raw)
        raw = re.sub(r"(_r\d+|_v\d+|_retry\d+|_round\d+|_try\d+)$", "", raw, flags=re.I)
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw).strip("_")
    if not cleaned:
        # P0-02: never collapse distinct non-ASCII/Chinese scene names into the same "scene" key
        h = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
        return f"scene_{h}"
    if re.search(r"[^\x00-\x7f]", raw):
        h = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:6]
        return f"{cleaned}_{h}"
    return cleaned


def resolve_ledger_path(out_dir: Path, scene_key: str, explicit_ledger: Optional[Path] = None) -> Path:
    if explicit_ledger is not None:
        return explicit_ledger
    return out_dir.parent / f".scene_budget_{scene_key}.json"


def compute_prompt_hash(sys_prompt: str, user_prompt: str, extra: str = "") -> str:
    blob = (sys_prompt.strip() + "\n===USER===\n" + user_prompt.strip() + "\n===PLAN===\n" + extra.strip()).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def load_scene_ledger(ledger_path: Path, scene_key: str) -> dict:
    if ledger_path.exists():
        try:
            data = json.loads(ledger_path.read_text(encoding="utf-8"))
        except Exception as ex:
            raise RuntimeError(
                f"CORRUPT_LEDGER: {ledger_path} cannot be parsed ({ex}). "
                "Refusing to silently reset budget; inspect or archive the corrupt ledger manually."
            ) from ex
        if not isinstance(data, dict) or not isinstance(data.get("rounds"), list):
            raise RuntimeError(
                f"CORRUPT_LEDGER: {ledger_path} has invalid schema (expected dict with 'rounds' list). "
                "Refusing to silently reset budget."
            )
        return data
    return {"scene_key": scene_key, "rounds": []}


def _write_ledger(ledger_path: Path, ledger: dict) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = ledger_path.with_suffix(f".json.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(ledger_path)


@contextmanager
def ledger_lock(ledger_path: Path, *, timeout_s: float = 5.0, stale_s: float = 120.0):
    """Exclusive cross-process lock around ledger check + reserve/finalize (P0-02)."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = ledger_path.with_suffix(".lock")
    deadline = time.monotonic() + timeout_s
    fd = None
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()}|{time.time():.3f}\n".encode("utf-8"))
            os.close(fd)
            fd = None
            break
        except FileExistsError:
            try:
                age = time.time() - lock_path.stat().st_mtime
                if age > stale_s:
                    lock_path.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError(
                    f"LEDGER_LOCK_TIMEOUT: another process holds {lock_path}; refusing duplicate dispatch."
                )
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            pass


def check_request_payload_bytes(draw_plan: List[Dict[str, object]], max_bytes: int = MAX_REQUEST_BYTES) -> Tuple[bool, str, List[int]]:
    """Pre-flight serialized payload size check per draw (P0-02: <=16MB, strictly <20MB)."""
    sizes: List[int] = []
    for item in draw_plan:
        payload = json.dumps(
            {"system": str(item.get("sys_prompt", "")), "user": str(item.get("user_prompt", ""))},
            ensure_ascii=False,
        ).encode("utf-8")
        sz = len(payload)
        sizes.append(sz)
        if sz > max_bytes:
            return (
                False,
                f"PAYLOAD_TOO_LARGE: D{item.get('draw')} serialized request is {sz} bytes (limit {max_bytes} bytes).",
                sizes,
            )
    return True, "OK", sizes


def reserve_ledger_round(
    ledger_path: Path,
    ledger: dict,
    *,
    prompt_hash: str,
    out_dir: Path,
    draws_requested: int,
) -> dict:
    """Pre-reserve budget BEFORE firing any API call so crashes/timeouts never vanish from ledger (P0-02)."""
    rounds = ledger.setdefault("rounds", [])
    round_idx = len(rounds) + 1
    entry = {
        "round": round_idx,
        "status": "IN_FLIGHT",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prompt_hash": prompt_hash,
        "out_dir": str(out_dir),
        "draws": int(draws_requested),
        "draws_completed": 0,
        "passed": False,
        "best_p4": None,
        "failure_summary": "IN_FLIGHT",
    }
    rounds.append(entry)
    _write_ledger(ledger_path, ledger)
    return entry


def finalize_ledger_round(
    ledger_path: Path,
    ledger: dict,
    entry: dict,
    *,
    status: str,
    draws_completed: int,
    passed: bool,
    best_p4: Optional[float],
    failure_summary: str,
) -> dict:
    scene_key = str(ledger.get("scene_key") or "")
    fresh = load_scene_ledger(ledger_path, scene_key) if ledger_path.exists() else ledger
    rounds = fresh.setdefault("rounds", [])
    target = None
    for r in reversed(rounds):
        if (
            r.get("round") == entry.get("round")
            and r.get("started_at") == entry.get("started_at")
            and r.get("prompt_hash") == entry.get("prompt_hash")
        ):
            target = r
            break
    if target is None:
        target = dict(entry)
        rounds.append(target)
    target["status"] = status
    target["completed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    target["draws_completed"] = int(draws_completed)
    target["draws"] = max(int(target.get("draws", 0)), int(draws_completed))
    target["passed"] = bool(passed)
    target["best_p4"] = round(float(best_p4), 3) if best_p4 is not None else None
    target["failure_summary"] = failure_summary
    _write_ledger(ledger_path, fresh)
    return fresh


def check_circuit_breaker(
    ledger_path: Path,
    *,
    scene_key: str,
    prompt_hash: str,
    requested_draws: int,
    max_rounds: int = MAX_SCENE_ROUNDS,
    max_draws: int = MAX_SCENE_DRAWS,
) -> Tuple[bool, str, dict]:
    try:
        ledger = load_scene_ledger(ledger_path, scene_key)
    except RuntimeError as ex:
        return False, str(ex), {"scene_key": scene_key, "rounds": []}
    if requested_draws < 1 or requested_draws > MAX_DRAWS_PER_ROUND:
        return (
            False,
            f"DRAW_CAP_EXCEEDED: requested {requested_draws} draws in one round "
            f"(hard cap = {MAX_DRAWS_PER_ROUND}). Run 2 draws, stop, and diagnose before retrying.",
            ledger,
        )
    rounds = ledger.get("rounds", [])
    total_rounds = len(rounds)
    total_draws = sum(int(r.get("draws", 0)) for r in rounds)
    if total_rounds >= max_rounds or (total_draws + requested_draws) > max_draws:
        hist = "; ".join(
            f"R{r.get('round')}({r.get('draws')}d,p4={r.get('best_p4')},{r.get('prompt_hash')})"
            for r in rounds
        )
        return (
            False,
            f"CIRCUIT_BREAKER_HALT: scene '{scene_key}' exhausted stop-loss budget "
            f"({total_rounds}/{max_rounds} rounds, {total_draws}/{max_draws} draws; history=[{hist}]). "
            f"DO NOT RETRY — stop API calls, run dedicated root-cause analysis, and escalate to the user.",
            ledger,
        )
    prior_failed_hashes = {str(r.get("prompt_hash", "")) for r in rounds if not r.get("passed")}
    if prompt_hash in prior_failed_hashes:
        return (
            False,
            f"DUPLICATE_PROMPT_BLOCKED: prompt_hash={prompt_hash} already failed in an earlier round "
            f"for scene '{scene_key}'. Verbatim re-rolling is forbidden — diagnose FAILURE_DIAGNOSIS.md "
            f"and modify brief/fewshot/prompt before running the next round.",
            ledger,
        )
    return True, "OK", ledger


def record_ledger_round(
    ledger_path: Path,
    ledger: dict,
    *,
    prompt_hash: str,
    out_dir: Path,
    draws_count: int,
    passed: bool,
    best_p4: Optional[float],
    failure_summary: str,
) -> dict:
    entry = reserve_ledger_round(
        ledger_path, ledger, prompt_hash=prompt_hash, out_dir=out_dir, draws_requested=draws_count
    )
    return finalize_ledger_round(
        ledger_path,
        ledger,
        entry,
        status="PASSED" if passed else "FAILED",
        draws_completed=draws_count,
        passed=passed,
        best_p4=best_p4,
        failure_summary=failure_summary,
    )


def compute_shared_brief_echo(results: List[dict]) -> List[str]:
    """Find >=6-CJK clauses copied from the brief into at least 2 distinct draws in the same round."""
    clause_counts: Dict[str, int] = {}
    for r in results:
        ec = r.get("brief_echo") or {}
        seen_in_draw = set(ec.get("copied_clauses") or [])
        for c in seen_in_draw:
            clause_counts[c] = clause_counts.get(c, 0) + 1
    shared = [c for c, cnt in clause_counts.items() if cnt >= 2]
    return sorted(shared, key=len, reverse=True)


def estimate_cost_usd_from_usage(model: str, usage: Optional[dict]) -> Optional[float]:
    """Best-effort local cost estimate when relay omits cost_usd (labeled estimated; never overrides actual cost_usd)."""
    if not isinstance(usage, dict):
        return None
    pt = usage.get("prompt_tokens") or usage.get("input_tokens") or 0
    ct = usage.get("completion_tokens") or usage.get("output_tokens") or 0
    if not (pt or ct):
        return None
    ml = str(model or "").lower()
    # Rough public USD per 1M tokens (input, output)
    if "opus" in ml:
        r_in, r_out = 5.0, 25.0
    elif "sonnet" in ml:
        r_in, r_out = 3.0, 15.0
    elif "argon" in ml or "gemini" in ml:
        r_in, r_out = 0.5, 2.0
    else:
        return None
    return round((pt * r_in + ct * r_out) / 1_000_000.0, 5)


def build_failure_diagnosis(
    results: List[dict],
    out_dir: Path,
    *,
    eng,
    route: Optional[str],
    scene_key: str,
    round_num: int,
    total_draws_after: int,
    max_rounds: int = MAX_SCENE_ROUNDS,
    max_draws: int = MAX_SCENE_DRAWS,
    prompt_gate: Optional[dict] = None,
) -> str:
    lines: List[str] = [
        f"# Round Failure Diagnosis — {scene_key} (Round {round_num}/{max_rounds}, {total_draws_after}/{max_draws} draws)",
        "",
    ]
    # Lock 4: Rolling Prompt Drift / Over-Constraint Alarm
    if results and all(
        (r["metrics"].get("dx_dlg", 0.0) < -0.20)
        and (r["metrics"].get("clip", 0.0) == 0.0)
        and (r["metrics"].get("axis2_rhythm", 0.0) >= 0.65)
        for r in results
    ):
        nf_cjk = (prompt_gate or {}).get("non_fewshot_cjk", "?")
        nf_neg = (prompt_gate or {}).get("total_neg_rule_count", "?")
        lines.append(
            f"## [SUSPECTED_PROMPT_OVERCONSTRAINT] 节奏正常但全抽句法发紧（全抽 delex_np < -0.20, clip=0, Ax2≥0.65）"
        )
        lines.append(
            f"- 当前发给主笔的非范本载荷：`non_fewshot_cjk={nf_cjk}`、`total_neg_rules={nf_neg}`。"
        )
        lines.append(
            "- **止损建议**：切忌再往提示词里叠加新规则或禁词！优先排查是否塞了过长世界书、多步回合编排或过多否定句；"
            "精简回 180–260 字纯戏核 + 单场景角色口吻再抽下一轮。"
        )
        lines.append("")
    echo_rates = [(r.get("brief_echo") or {}).get("echo_4gram", 0.0) for r in results if r.get("brief_echo")]
    max_cp_len = max(((r.get("brief_echo") or {}).get("max_copied_len", 0) for r in results), default=0)
    shared_echo = compute_shared_brief_echo(results)
    mean_echo = (sum(echo_rates) / len(echo_rates)) if echo_rates else 0.0
    if mean_echo >= prompt_gate_mod.BRIEF_ECHO_WARN_RATE or max_cp_len >= prompt_gate_mod.BRIEF_ECHO_MAX_CP_WARN or len(shared_echo) >= 2:
        all_cp = []
        for r in results:
            all_cp.extend((r.get("brief_echo") or {}).get("copied_clauses") or [])
        top_cp = sorted(set(all_cp), key=len, reverse=True)[:6]
        lines.append(
            f"## [BRIEF_GHOSTWRITING_ECHO] 主笔正在复读 Brief（mean_echo={100*mean_echo:.1f}%, "
            f"max_copied_len={max_cp_len}c, cross_draw_shared={len(shared_echo)}）"
        )
        if shared_echo:
            lines.append(f"- 两抽共同照抄 Brief 句段：{shared_echo[:5]}")
        elif top_cp:
            lines.append(f"- 从 Brief 照抄的高重合句段：{top_cp[:5]}")
        lines.append(
            "- **病因与修复**：Brief 写进了过细的半成品话头/从句，导致主笔失去造句自由并遗传编排 Agent 的 AI 句法上限。"
            "下一轮必须删掉上述成品句式，退回纯第三人称事件前提，把说话权还给主笔。"
        )
        lines.append("")
    for r in results:
        d = r["draw"]
        m = r["metrics"]
        g = r["gate"]
        cf = out_dir / f"D{d}_clean.txt"
        raw_txt = cf.read_text(encoding="utf-8") if cf.exists() else ""
        recs, _ = p5mod.parse_script_text(raw_txt, f"D{d}") if raw_txt else ([], {})
        dlg = [x for x in recs if str(x[2]).lower() not in p5mod.NARRATOR_ALIASES]
        t1 = (eng.score_records(dlg, route=route).get("track1") or {}) if len(dlg) >= 4 else {}
        clip_lines = [
            f"L{idx} [{sp}] {tx}"
            for _, idx, sp, tx in dlg
            if p5mod.p4mod.CLIPPED_TRUNC_RE.search(tx)
        ]
        lane_info = f" [{r.get('lane', 'single')}|{r.get('temp_note', 'default')}]" if r.get("lane") else ""
        p4_s = f"{m['p4_dlg']:.3f}" if m.get("p4_dlg") is not None else "REFUSED"
        lines.append(
            f"## D{d}{lane_info} — {g['verdict']} | P4_dlg={p4_s} | P5={m['p5']:.3f} | "
            f"Ax2={m['axis2_rhythm']:.3f} | block={g['block_reasons']}"
        )
        lines.append(
            f"- P4 4-feature breakdown: delex_np={t1.get('delex_np', m['dx_dlg']):+.3f}, "
            f"clipped_trunc={t1.get('clipped_trunc', m['clip']):.3f}, "
            f"disc_glue={t1.get('disc_glue', 0.0):.1f}/1k, redup={t1.get('redup', 0.0):.1f}/1k"
        )
        lines.append(
            f"- Rhythm breakdown: L={m['lines']}, cjk={m['cjk']}, cv={m['cv']:.3f}, "
            f"short12={m['short12']:.1f}%, comma={m['comma']:.1f}%, streak={m['streak']}"
        )
        ec = r.get("brief_echo")
        if ec:
            lines.append(
                f"- Brief-to-Draft echo: 4g_echo={100*ec['echo_4gram']:.1f}%, "
                f"cp6={ec['cp6_count']}, max_copied={ec['max_copied_len']}c, samples={ec['copied_clauses'][:4]}"
            )
        if clip_lines:
            lines.append(f"- CLIPPED_TRUNC offending lines ({len(clip_lines)}): " + " | ".join(clip_lines[:5]))
        if m.get("aibot_detail"):
            hits = [f"L{x['line_idx']}({x['type']}:{x['match']})" for x in m["aibot_detail"][:6]]
            lines.append("- AIbot redlines: " + ", ".join(hits))
        if m.get("over32_detail"):
            hits = [f"L{x['line_idx']}({x['len']}c:{x['text'][:18]}...)" for x in m["over32_detail"][:6]]
            lines.append("- Over-32 redlines: " + ", ".join(hits))
        if m.get("essay_slips"):
            lines.append("- Essay slips: " + ", ".join(m["essay_slips"]))
        if m.get("forb_hits"):
            lines.append("- Forbidden hits: " + ", ".join(m["forb_hits"]))
        if m.get("sensitive_hits"):
            lines.append("- Sensitive hits: " + ", ".join(m["sensitive_hits"]))
        if r.get("macro_qa") and r["macro_qa"].get("verdict") != "PASS":
            tot_f = r["macro_qa"].get("total_flags", 6)
            lines.append(f"- Layer-2 Macro QA: {r['macro_qa'].get('verdict')} (red={r['macro_qa'].get('red_count')}/{tot_f})")
        if not g.get("replace_allowed") and raw_txt and not r.get("truncated") and r.get("finish_reason") != "length":
            try:
                import apply_surgical_fix as sfix_mod  # noqa: E402
                r_ok, r_code, r_msg, _ = sfix_mod.check_l1_rescue_eligibility(
                    eng,
                    raw_txt,
                    mode=str(m.get("mode", "window")),
                    route=route,
                    forbidden=list(m.get("forb_hits") or []),
                    min_p4=float((g.get("thresholds") or {}).get("min_p4_dlg", 0.45)),
                    min_ax2=float((g.get("thresholds") or {}).get("min_ax2", 0.50)),
                    truncated=bool(r.get("truncated", False)),
                )
                if r_ok:
                    lines.append(
                        f"- **[L1_RESCUE_ELIGIBLE]** {r_msg} → 建议优先用 "
                        f"`apply_surgical_fix.py --draft {cf} --allow-l1-rescue` 纯删词/1–2 字微剪后直通 L2，勿盲目重抽！"
                    )
            except Exception:
                pass
        lines.append("")

    if round_num >= max_rounds or total_draws_after >= max_draws:
        lines.append(
            f"**CIRCUIT_BREAKER_HALT**: Scene `{scene_key}` has exhausted {round_num}/{max_rounds} rounds "
            f"({total_draws_after}/{max_draws} draws). STOP all API calls immediately, perform a dedicated "
            f"root-cause analysis (few-shot register mismatch / brief constraint conflict / scene premise), "
            f"and report to the user."
        )
    else:
        lines.append(
            f"**STOP & DIAGNOSE**: Round {round_num}/{max_rounds} failed. Do NOT re-roll verbatim "
            f"(blocked by prompt hash check). Fix the specific failure driver(s) above in the brief, "
            f"few-shot pack, or system prompt before launching Round {round_num + 1}/{max_rounds}."
        )
    return "\n".join(lines).strip() + "\n"


def offline_self_test() -> None:
    """Zero-API unit test of draw cap, duplicate-prompt guard, 3-round circuit breaker & diagnosis."""
    eng = p5mod.get_frozen_p4_engine()
    with tempfile.TemporaryDirectory(prefix="gdp_cb_test_") as td:
        root = Path(td)
        out1 = root / "out_demo_r1"
        out1.mkdir(parents=True, exist_ok=True)
        sk = derive_scene_key(out1)
        assert sk == "demo", f"Expected scene key 'demo', got {sk}"
        lp = resolve_ledger_path(out1, sk)

        # 1. Draws > 2 blocked
        ok, msg, _ = check_circuit_breaker(lp, scene_key=sk, prompt_hash="aaa1", requested_draws=4)
        assert not ok and "DRAW_CAP_EXCEEDED" in msg, msg

        # 2. Round 1 allowed & recorded; verbatim prompt hash blocked on Round 2
        ok, msg, led = check_circuit_breaker(lp, scene_key=sk, prompt_hash="aaa1", requested_draws=2)
        assert ok, msg
        record_ledger_round(lp, led, prompt_hash="aaa1", out_dir=out1, draws_count=2, passed=False, best_p4=0.31, failure_summary="low")
        ok, msg, _ = check_circuit_breaker(lp, scene_key=sk, prompt_hash="aaa1", requested_draws=2)
        assert not ok and "DUPLICATE_PROMPT_BLOCKED" in msg, msg

        # 3. Rounds 2 & 3 with distinct hashes allowed; Round 4 trips CIRCUIT_BREAKER_HALT
        for h in ("bbb2", "ccc3"):
            ok, msg, led = check_circuit_breaker(lp, scene_key=sk, prompt_hash=h, requested_draws=2)
            assert ok, msg
            record_ledger_round(lp, led, prompt_hash=h, out_dir=out1, draws_count=2, passed=False, best_p4=0.38, failure_summary="low")
        ok, msg, _ = check_circuit_breaker(lp, scene_key=sk, prompt_hash="ddd4", requested_draws=2)
        assert not ok and "CIRCUIT_BREAKER_HALT" in msg, msg

        # 4. Diagnosis report identifies clipped_trunc & aibot lines cleanly
        sample = (
            "[埃莉诺|对白|把旧账本合上。]\n"
            "[店主|对白|不想。]\n"
            "[埃莉诺|对白|少拿这话敷衍我。]\n"
            "[店主|对白|明天再说。]\n"
        )
        (out1 / "D1_clean.txt").write_text(sample, encoding="utf-8")
        recs, meta = p5mod.parse_script_text(sample, "D1")
        m = p5mod.score_p5_scene(eng, recs, route=None, mode="window")
        g = p5mod.check_static_production_gate(m, min_p4_dlg=0.45)
        diag = build_failure_diagnosis(
            [{"draw": 1, "metrics": m, "gate": g}],
            out1, eng=eng, route=None, scene_key=sk, round_num=3, total_draws_after=6,
        )
        assert "CLIPPED_TRUNC offending lines" in diag and "不想。" in diag, diag
        assert "AIbot redlines" in diag and "CIRCUIT_BREAKER_HALT" in diag, diag

        # 5. Diagnosis report flags BRIEF_GHOSTWRITING_ECHO when draws parrot brief clauses
        echo_brief = "# 场景：送汤\n- 来客：埃莉诺（窗外）。\n1. 她嫌他明明早不缺饭钱还顾着算账，定下今晚起凉风前就得拉卷帘收工。\n- 要求：16 行。\n"
        echo_d1 = "[埃莉诺|对白|明明早不缺饭钱了，偏要顾着算账。]\n[店主|对白|货刚理完。]\n[埃莉诺|对白|今晚起凉风前就得拉卷帘收工。]\n[店主|对白|知道了。]\n"
        ec1 = prompt_gate_mod.compute_brief_echo(echo_d1, echo_brief)
        diag_echo = build_failure_diagnosis(
            [{"draw": 1, "metrics": m, "gate": g, "brief_echo": ec1}, {"draw": 2, "metrics": m, "gate": g, "brief_echo": ec1}],
            out1, eng=eng, route=None, scene_key=sk, round_num=1, total_draws_after=2,
        )
        assert "BRIEF_GHOSTWRITING_ECHO" in diag_echo and "两抽共同照抄" in diag_echo, diag_echo

        # 6. Dual-lane draw plan produces genuinely orthogonal Lane A (0.85) & Lane B (1.0) for both modes
        for m_name in ("window", "cg-theatre"):
            plan = build_draw_plan(
                mode=m_name, preset_mode="dual", draws=2,
                wb_text="wb", fs_text="fs", brief_text="brief",
            )
            assert len(plan) == 2
            assert plan[0]["lane"] == "lane_a_steady" and plan[0]["temperature"] == DEFAULT_TEMP_A
            assert plan[1]["lane"] == "lane_b_coldcut" and plan[1]["temperature"] == DEFAULT_TEMP_B
            assert plan[0]["sys_prompt"] != plan[1]["sys_prompt"], f"{m_name} lanes must have distinct system prompts"
            assert plan[0]["user_prompt"] != plan[1]["user_prompt"], f"{m_name} Lane B must include cold-cut wrapper"

        # 6b. P0-04: dual-dialogue pairs non-R18 cg_dialogue steady + coldcut into ONE 2-draw round (D1 + D2)
        dplan = build_effective_draw_plan(
            mode="cg-theatre", preset_mode="dual-dialogue", draws=2,
            wb_text="wb", fs_text="fs", brief_text="brief",
        )
        assert len(dplan) == 2 and dplan[0]["draw"] == 1 and dplan[1]["draw"] == 2
        assert dplan[0]["temperature"] == DEFAULT_TEMP_A and dplan[1]["temperature"] == DEFAULT_TEMP_B
        assert dplan[0]["sys_prompt"] != dplan[1]["sys_prompt"]
        assert dplan[0]["user_prompt"] != dplan[1]["user_prompt"]

        # 7. Cross-lane Jaccard computes 0.0 for disjoint valid dialogue, and None when no valid 4-grams exist
        (out1 / "D1_clean.txt").write_text("[埃莉诺|对白|傍晚风大我顺手披出来的。]\n", encoding="utf-8")
        (out1 / "D2_clean.txt").write_text("[埃莉诺|对白|杯底磕掉一块瓷但盛热水没问题。]\n", encoding="utf-8")
        j0 = compute_cross_lane_jaccard([{"draw": 1}, {"draw": 2}], out1)
        assert j0 == 0.0, f"Expected 0.0 Jaccard, got {j0}"
        (out1 / "D2_clean.txt").write_text("[埃莉诺|对白|好。]\n", encoding="utf-8")
        assert compute_cross_lane_jaccard([{"draw": 1}, {"draw": 2}], out1) is None

        # 8. P0-02 regressions: corrupt ledger blocks (never resets) & Chinese scene IDs never collide
        corrupt_lp = root / ".scene_budget_corrupt.json"
        corrupt_lp.write_text("{bad json", encoding="utf-8")
        ok_c, msg_c, _ = check_circuit_breaker(corrupt_lp, scene_key="corrupt", prompt_hash="x", requested_draws=2)
        assert not ok_c and "CORRUPT_LEDGER" in msg_c, msg_c
        k_zh1 = derive_scene_key(root / "out_a", "安顿新住处")
        k_zh2 = derive_scene_key(root / "out_b", "打扫高处")
        assert k_zh1 != k_zh2 and k_zh1.startswith("scene_"), (k_zh1, k_zh2)

        # 9. P0-03 regression: HTML editorial comments stripped BEFORE draw plan assembly
        raw_b = "<!-- 切勿发给主笔 -->\n# 场景：测试\n内容正文。"
        clean_b = strip_editorial_comments(raw_b)
        assert "切勿发给主笔" not in (clean_b or "")
        plan_clean = build_draw_plan(mode="cg-theatre", preset_mode="dual", draws=2, wb_text=None, fs_text=None, brief_text=clean_b or "")
        assert all("<!--" not in str(it["user_prompt"]) for it in plan_clean)

        # 10. P0-02 regression: serialized payload size guard & exclusive cross-process lock contention
        ok_sz, _, szs = check_request_payload_bytes(plan_clean)
        assert ok_sz and len(szs) == 2 and all(s > 0 for s in szs)
        ok_big, big_msg, _ = check_request_payload_bytes([{"draw": 1, "sys_prompt": "x", "user_prompt": "a" * 2048}], max_bytes=1024)
        assert not ok_big and "PAYLOAD_TOO_LARGE" in big_msg, big_msg
        lock_lp = root / ".scene_budget_locktest.json"
        with ledger_lock(lock_lp, timeout_s=1.0):
            blocked = False
            try:
                with ledger_lock(lock_lp, timeout_s=0.15):
                    pass
            except RuntimeError as lex:
                blocked = "LEDGER_LOCK_TIMEOUT" in str(lex)
            assert blocked, "Second concurrent ledger_lock acquisition must block with LEDGER_LOCK_TIMEOUT"


def main() -> int:
    ap = argparse.ArgumentParser(description="Portable Anti-AI Dual-Lane Game Dialogue & CG Theatre Writer (v8.2.1)")
    ap.add_argument("--mode", choices=("window", "cg-theatre"), required=True,
                    help="window = dialogue chassis; cg-theatre = intimate CG theatre")
    ap.add_argument("--brief", type=Path, required=True, help="Scene factual brief markdown/text file")
    ap.add_argument("--worldbook", type=Path, default=None, help="Optional compact Opt-2 worldbook excerpt")
    ap.add_argument("--state-facts", type=Path, default=None,
                    help="Optional cross-chapter story_state_facts.json (feeds Layer-2 QA continuity audit ONLY; never pollutes Writer prompt)")
    ap.add_argument("--old", type=Path, default=None, help="Optional existing script for strict Pareto comparison")
    ap.add_argument("--source-old", type=Path, default=None,
                    help="Optional existing script checked ONLY by Pre-Flight Prompt Gate against old-draft laundering (for REWRITE scenes)")
    ap.add_argument("--min-prompt-score", type=float, default=prompt_gate_mod.DEFAULT_MIN_SCORE,
                    help=f"Minimum Pre-Flight Prompt Quality Gate score (floor >= {prompt_gate_mod.DEFAULT_MIN_SCORE:.2f})")
    ap.add_argument("--route", choices=("common", "love", "dual", "maid", "rev", "generic"), required=True,
                    help="P4 route fold (REQUIRED to match official OOF audit ruler: common|love|dual|maid|rev|generic)")
    ap.add_argument("--forbidden", default="", help="Comma-separated forbidden words")
    ap.add_argument("--draws", type=int, default=MAX_DRAWS_PER_ROUND,
                    help=f"Draws in this single round (default & hard cap: {MAX_DRAWS_PER_ROUND}; stop & diagnose on fail)")
    ap.add_argument("--max-draws", type=int, default=MAX_DRAWS_PER_ROUND,
                    help=f"Hard cap for this invocation (default & max: {MAX_DRAWS_PER_ROUND}; silent auto-retry disabled)")
    ap.add_argument("--scene-id", default=None,
                    help="Canonical scene ID shared across rounds for the stop-loss circuit-breaker ledger")
    ap.add_argument("--ledger", type=Path, default=None,
                    help="Optional explicit path for the scene stop-loss ledger JSON")
    ap.add_argument("--max-scene-rounds", type=int, default=MAX_SCENE_ROUNDS,
                    help=f"Hard stop-loss ceiling on rounds per scene (default & max: {MAX_SCENE_ROUNDS})")
    ap.add_argument("--max-scene-draws", type=int, default=MAX_SCENE_DRAWS,
                    help=f"Hard stop-loss ceiling on total draws per scene (default & max: {MAX_SCENE_DRAWS})")
    ap.add_argument("--stage", choices=("new", "rewrite", "gold"), default=None,
                    help="P4_dlg preset tier: new=0.35 (brand new), rewrite=0.45 (default), gold=0.55")
    ap.add_argument("--min-p4", type=float, default=None,
                    help="Override P4_dlg pass floor (default: 0.45; use --stage new for 0.35)")
    ap.add_argument("--gold-p4", type=float, default=0.55, help="P4_dlg excellence tier (default: 0.55)")
    ap.add_argument("--min-p5", type=float, default=0.0, help="Optional secondary P5 floor (default: 0.0, P4-primary)")
    ap.add_argument("--min-ax2", type=float, default=None,
                    help="Secondary Axis2 rhythm guard (default: 0.50; auto-relaxed to 0.0 for NPC tracks unless explicitly set)")
    ap.add_argument("--concurrency", type=int, default=2, help="Max concurrent requests (default: 2, capped at 2)")
    ap.add_argument("--allow-high-concurrency", action="store_true", help="Override safety cap of concurrency<=2")
    ap.add_argument("--no-fewshot", action="store_true", help="Disable few-shot pack injection")
    ap.add_argument("--fewshot", default=None,
                    help="Few-shot preset (heroine | senior_friend | npc_vanilla) or path to markdown pack")
    ap.add_argument("--base-url", default=None, help="Override WRITER_BASE_URL / OPENROUTER_BASE_URL")
    ap.add_argument("--model", default=None, help="Override WRITER_MODEL")
    ap.add_argument("--api-style", choices=("responses", "chat"), default=None, help="Override WRITER_API_STYLE")
    ap.add_argument("--system-prompt", type=Path, default=None, help="Override default system prompt file (Lane A when paired)")
    ap.add_argument("--system-prompt-b", type=Path, default=None, help="Optional Lane B system prompt file for paired dual-lane (P0-04)")
    ap.add_argument("--preset-mode", choices=("dual", "dual-dialogue", "steady", "coldcut", "legacy"), default="dual",
                    help="Dual-lane engine mode: dual (D1=steady@0.85, D2=coldcut@1.0) | dual-dialogue (non-R18 CG dialogue paired D1/D2 in 1 round) | steady | coldcut | legacy")
    ap.add_argument("--temp-a", type=float, default=DEFAULT_TEMP_A,
                    help=f"Temperature for Lane A steady draw (default: {DEFAULT_TEMP_A})")
    ap.add_argument("--temp-b", type=float, default=DEFAULT_TEMP_B,
                    help=f"Temperature for Lane B coldcut draw (default: {DEFAULT_TEMP_B}; hard cap <=1.05 unless --allow-high-temp)")
    ap.add_argument("--allow-high-temp", action="store_true",
                    help="Explicitly override safety cap temperature<=1.05 (not recommended on Argon)")
    ap.add_argument("--macro-qa", action="store_true",
                    help="Run Layer-2 independent 6-red-flag strict macro QA on passing draws (~$0.01/scene)")
    ap.add_argument("--macro-qa-model",
                    default=os.environ.get("MACRO_QA_MODEL", macro_qa_mod.DEFAULT_MACRO_QA_MODEL),
                    help="Model for Layer-2 macro QA (default: anthropic/claude-sonnet-5.6)")
    ap.add_argument("--qa-context", type=Path, default=None,
                    help="Objective character/worldview/premise file for Layer-2 QA (NEVER feeds Writer brief beats)")
    ap.add_argument("--qa-premise", default="",
                    help="One-sentence objective scene premise for Layer-2 QA (replaces leaking Writer brief)")
    ap.add_argument("--intro-file", type=Path, default=None,
                    help="Verbatim upstream intro & locked CG caption file (fed to Layer-2 QA ONLY; never injected into Writer)")
    ap.add_argument("--cg-image", type=Path, action="append", default=[],
                    help="Real CG image path for native Multimodal Layer-2 QA (repeatable in playback order; QA ONLY)")
    ap.add_argument("--allow-minor-fix", action="store_true",
                    help="Allow MINOR_FIX to stop fallthrough for manual inspection (default: require strict PASS 0/6)")
    ap.add_argument("--out", type=Path, required=True, help="Output directory for draws and summary JSON")
    args = ap.parse_args()

    stage_p4 = {"new": 0.35, "rewrite": 0.45, "gold": 0.55}
    args.min_p4 = args.min_p4 if args.min_p4 is not None else stage_p4.get(args.stage or "", 0.45)
    resolved_fs_name = (
        prompt_gate_mod.resolve_fewshot_spec(args.fewshot).name.lower()
        if not args.no_fewshot
        else ""
    )
    is_npc_track = (
        "npc_vanilla" in resolved_fs_name
        or (args.system_prompt is not None and "npc" in args.system_prompt.name.lower())
    )
    if args.min_ax2 is None:
        args.min_ax2 = 0.0 if is_npc_track else 0.50
        if is_npc_track:
            print("[GATE] NPC track detected: relaxing secondary Axis2 hard floor to 0.0 (advisory only; pass --min-ax2 to override).", flush=True)

    if args.max_scene_rounds > MAX_SCENE_ROUNDS or args.max_scene_draws > MAX_SCENE_DRAWS:
        print(
            f"[STOP-LOSS] Refusing budget above hard ceiling "
            f"(max_scene_rounds<={MAX_SCENE_ROUNDS}, max_scene_draws<={MAX_SCENE_DRAWS}).",
            file=sys.stderr,
            flush=True,
        )
        return 2
    requested_draws = max(args.draws, args.max_draws)
    if args.draws < 1 or requested_draws > MAX_DRAWS_PER_ROUND:
        print(
            f"[STOP-LOSS] DRAW_CAP_EXCEEDED: invalid draws={args.draws} / max_draws={args.max_draws} "
            f"(allowed: 1..{MAX_DRAWS_PER_ROUND}). Run up to 2 draws, stop, and diagnose before retrying.",
            file=sys.stderr,
            flush=True,
        )
        return 2

    if args.concurrency > 2 and not args.allow_high_concurrency:
        print("[WARN] Capping concurrency to 2 (pass --allow-high-concurrency to override).", flush=True)
        args.concurrency = 2

    if args.min_prompt_score < prompt_gate_mod.DEFAULT_MIN_SCORE:
        print(
            f"[PROMPT-GATE] Refusing --min-prompt-score={args.min_prompt_score:.2f} below frozen floor "
            f"{prompt_gate_mod.DEFAULT_MIN_SCORE:.2f}.",
            file=sys.stderr,
            flush=True,
        )
        return 2

    if (args.temp_a > 1.05 or args.temp_b > 1.05) and not args.allow_high_temp:
        print(
            f"[PROMPT-GATE] Refusing temperature > 1.05 (temp_a={args.temp_a}, temp_b={args.temp_b}); "
            "Argon degrades sharply at 1.15+. Pass --allow-high-temp only for explicit ablation.",
            file=sys.stderr,
            flush=True,
        )
        return 2

    # P0-03: strip editorial HTML comments ONCE before draw plan, L0 gate, hashing, archiving, and dispatch
    # Lock 1 (v8.2.1): --state-facts feeds Layer-2 QA ONLY — NEVER inject code/branch lists into Writer user prompt!
    wb_text = strip_editorial_comments(args.worldbook.read_text(encoding="utf-8-sig")) if args.worldbook else None
    sf_qa_block = ""
    sf_meta = None
    if args.state_facts:
        sf_scene_id = (args.scene_id or "").strip() or derive_scene_key(args.out)
        try:
            sf_data = state_facts_mod.load_state_facts(args.state_facts)
            sf_qa_block = state_facts_mod.format_for_qa(sf_data, sf_scene_id, route=args.route)
            sf_sha = state_facts_mod.compute_facts_sha256(sf_data, sf_scene_id, route=args.route)
            sf_downstream = state_facts_mod.find_downstream_scenes(sf_data, sf_scene_id, route=args.route)
        except Exception as sf_ex:
            print(f"[STATE-FACTS] ERROR: {sf_ex}", file=sys.stderr, flush=True)
            return 2
        sf_meta = {
            "path": str(args.state_facts),
            "scene_id": sf_scene_id,
            "route": args.route,
            "sha256": sf_sha,
            "writer_injected": False,
            "downstream_scenes": sf_downstream,
        }
        print(
            f"State Facts: loaded {args.route}/{sf_scene_id} (sha256={sf_sha}, downstream={len(sf_downstream)}; L2 QA guard only, Writer unpolluted)",
            flush=True,
        )
    if args.no_fewshot:
        fs_path, fs_text = None, None
    else:
        fs_path = prompt_gate_mod.resolve_fewshot_spec(args.fewshot)
        if not fs_path.exists():
            print(f"[PROMPT-GATE] Few-shot file not found: {fs_path} (valid presets: heroine | senior_friend | npc_vanilla)", file=sys.stderr, flush=True)
            return 2
        fs_text = strip_editorial_comments(fs_path.read_text(encoding="utf-8-sig"))
    brief_text = strip_editorial_comments(args.brief.read_text(encoding="utf-8-sig")) or ""
    old_check_path = args.old or args.source_old
    old_check_text = old_check_path.read_text(encoding="utf-8-sig") if old_check_path else None

    draw_plan = build_effective_draw_plan(
        mode=args.mode,
        preset_mode=args.preset_mode,
        draws=args.draws,
        wb_text=wb_text,
        fs_text=fs_text,
        brief_text=brief_text,
        custom_system_prompt=args.system_prompt,
        custom_system_prompt_b=args.system_prompt_b,
        temp_a=args.temp_a,
        temp_b=args.temp_b,
    )
    sys_prompt = str(draw_plan[0]["sys_prompt"])

    eng = p5mod.get_frozen_p4_engine()

    # Layer-0 Pre-Flight Prompt Quality Gate — validate EVERY lane in draw_plan before any API call fires (P0-03)
    pg_res = None
    for item in draw_plan:
        lane_pg = prompt_gate_mod.evaluate_prompt_bundle(
            mode=args.mode,
            brief_text=brief_text,
            sys_prompt_text=str(item["sys_prompt"]),
            fewshot_text=fs_text,
            fewshot_path=fs_path,
            worldbook_text=wb_text,
            old_script_text=old_check_text,
            eng=eng,
            min_score=args.min_prompt_score,
        )
        if pg_res is None:
            pg_res = lane_pg
        if not lane_pg["passed"]:
            report_md = prompt_gate_mod.format_report_md(lane_pg)
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / "PROMPT_GATE_REPORT.md").write_text(report_md, encoding="utf-8")
            print(
                f"[PROMPT-GATE] BLOCKED on D{item['draw']} ({item['lane']}) — refusing API dispatch:",
                file=sys.stderr,
                flush=True,
            )
            print(report_md, file=sys.stderr, flush=True)
            return 5
    assert pg_res is not None
    print(
        f"Prompt Quality Gate: PASS ({len(draw_plan)} lane(s) verified) | score={pg_res['score']:.3f} (floor={pg_res['min_score']:.2f}) | "
        f"fewshot={pg_res['fewshot_eval']['kind']}(P4={pg_res['fewshot_eval']['pack_p4']:.3f}) | "
        f"brief={pg_res['brief_cjk']}cjk | 0 redlines",
        flush=True,
    )

    user_prompt = str(draw_plan[0]["user_prompt"])
    plan_sig = "|".join(
        f"D{it['draw']}:{it['lane']}:{it['preset_id']}:t={it['temperature']}:{hashlib.sha256(str(it['sys_prompt']).encode('utf-8')).hexdigest()[:8]}"
        for it in draw_plan
    )

    ok_payload, payload_msg, payload_sizes = check_request_payload_bytes(draw_plan)
    if not ok_payload:
        print(f"[PREFLIGHT] {payload_msg}", file=sys.stderr, flush=True)
        return 2
    for it, sz in zip(draw_plan, payload_sizes):
        it["request_bytes"] = sz

    # P0-02: pre-flight validate --intro-file and --cg-image BEFORE reserving ledger budget or firing Writer API calls!
    if args.intro_file or args.cg_image:
        mm_ok, mm_msg, _ = macro_qa_mod.preflight_multimodal_inputs(
            intro_file=args.intro_file,
            cg_images=args.cg_image,
        )
        if not mm_ok:
            print(f"[PREFLIGHT] {mm_msg}", file=sys.stderr, flush=True)
            return 2

    scene_key = derive_scene_key(args.out, args.scene_id)
    ledger_path = resolve_ledger_path(args.out, scene_key, args.ledger)
    prompt_hash = compute_prompt_hash(sys_prompt, user_prompt, extra=plan_sig)

    try:
        with ledger_lock(ledger_path):
            cb_ok, cb_msg, ledger = check_circuit_breaker(
                ledger_path,
                scene_key=scene_key,
                prompt_hash=prompt_hash,
                requested_draws=args.draws,
                max_rounds=args.max_scene_rounds,
                max_draws=args.max_scene_draws,
            )
            if not cb_ok:
                print(f"[STOP-LOSS] {cb_msg}", file=sys.stderr, flush=True)
                return 3 if "DUPLICATE_PROMPT_BLOCKED" in cb_msg else 4

            prior_rounds = len(ledger.get("rounds", []))
            prior_draws = sum(int(r.get("draws", 0)) for r in ledger.get("rounds", []))
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / "composed_user_prompt.md").write_text(user_prompt, encoding="utf-8")

            # P0-02: pre-reserve this round inside exclusive lock BEFORE firing any API request
            ledger_entry = reserve_ledger_round(
                ledger_path,
                ledger,
                prompt_hash=prompt_hash,
                out_dir=args.out,
                draws_requested=len(draw_plan),
            )
    except RuntimeError as lock_ex:
        print(f"[STOP-LOSS] {lock_ex}", file=sys.stderr, flush=True)
        return 4

    lane_summary = ", ".join(
        f"D{it['draw']}={it['lane']}({it['preset_id']},t={it['temperature']})" for it in draw_plan
    )
    print(
        f"Stop-loss ledger: scene={scene_key} | starting Round {prior_rounds + 1}/{args.max_scene_rounds} "
        f"(prior draws={prior_draws}/{args.max_scene_draws}) | prompt_hash={prompt_hash} | ledger={ledger_path}",
        flush=True,
    )
    print(f"Dual-lane plan ({args.preset_mode}): {lane_summary}", flush=True)

    route = None if args.route == "generic" else args.route
    forb = [w.strip() for w in args.forbidden.split(",") if w.strip()]

    old_metrics = None
    if args.old:
        old_recs, old_meta = p5mod.parse_script_text(args.old.read_text(encoding="utf-8-sig"), args.old.stem)
        old_metrics = p5mod.score_p5_scene(
            eng, old_recs, route=route, mode=args.mode, forbidden_words=forb,
            max_total_lines=None, choice_labels=old_meta["choice_labels"],
        )
        old_p4_s = f"{old_metrics['p4_dlg']:.3f}" if old_metrics.get("p4_dlg") is not None else "REFUSED"
        print(f"Baseline: P5={old_metrics['p5']:.3f} Ax2={old_metrics['axis2_rhythm']:.3f} "
              f"P4_dlg={old_p4_s} dx={old_metrics['dx_dlg']:+.3f}", flush=True)

    writer_cfg = resolve_writer_config(
        base_url_override=args.base_url,
        model_override=args.model,
        style_override=args.api_style,
    )
    resolved_model = str(writer_cfg["model"])
    resolved_style = str(writer_cfg["api_style"])
    resolved_base = str(writer_cfg["base_url"])
    print(f"Writer endpoint: {resolved_base} | model={resolved_model} ({resolved_style})", flush=True)

    client = build_client(writer_cfg)
    fallback_cfg = resolve_writer_fallback_config(writer_cfg)
    fallback_client = build_client(fallback_cfg) if fallback_cfg else None
    fallback_flag = threading.Event()
    if fallback_cfg:
        print(f"Writer fallback: {fallback_cfg['base_url']} | model={fallback_cfg['model']} ({fallback_cfg['api_style']})", flush=True)

    def run_draw(item: Dict[str, object]) -> dict:
        d = int(item["draw"])
        lane = str(item["lane"])
        preset_id = str(item["preset_id"])
        draw_sys = str(item["sys_prompt"])
        draw_user = str(item["user_prompt"])
        draw_temp = item["temperature"]
        tag = f"D{d}:{lane}"
        active_model = str(fallback_cfg["model"]) if (fallback_flag.is_set() and fallback_cfg) else resolved_model
        active_style = str(fallback_cfg["api_style"]) if (fallback_flag.is_set() and fallback_cfg) else resolved_style
        print(f"  -> [{tag}] calling {active_model} ({active_style}, preset={preset_id}, temp={draw_temp})...", flush=True)
        call_meta: Dict[str, object] = {}
        raw, elapsed = call_writer(
            client, draw_sys, draw_user,
            model=resolved_model, api_style=resolved_style, tag=tag,
            temperature=draw_temp if isinstance(draw_temp, (int, float)) else None,
            meta_out=call_meta,
            fallback_client=fallback_client, fallback_cfg=fallback_cfg, fallback_flag=fallback_flag,
        )
        cleaned = spot_clean(raw)
        (args.out / f"D{d}_raw.txt").write_text(raw, encoding="utf-8")
        (args.out / f"D{d}_clean.txt").write_text(cleaned, encoding="utf-8")

        recs, meta = p5mod.parse_script_text(cleaned, f"D{d}")
        brief_echo = prompt_gate_mod.compute_brief_echo(cleaned, brief_text)
        with SCORE_LOCK:
            m = p5mod.score_p5_scene(
                eng, recs, route=route, mode=args.mode, forbidden_words=forb,
                max_total_lines=48, choice_labels=meta["choice_labels"],
                unparsed_lines=meta.get("unparsed_lines"),
                truncated=bool(call_meta.get("truncated", False)),
            )
            if old_metrics is not None:
                gate = p5mod.check_pareto_replace_gate(
                    m, old_metrics, floor_p4_dlg=args.min_p4, min_ax2=args.min_ax2
                )
            else:
                gate = p5mod.check_static_production_gate(
                    m,
                    min_p4_dlg=args.min_p4,
                    gold_p4_dlg=args.gold_p4,
                    min_p5=args.min_p5,
                    min_ax2=args.min_ax2,
                )

        temp_note = str(call_meta.get("temp_note", "default"))
        p4_disp = f"{m['p4_dlg']:.3f}" if m.get("p4_dlg") is not None else "REFUSED"
        print(
            f"  <- [{tag}|{temp_note}] {elapsed}s | {gate['verdict']} | P4_dlg={p4_disp} P5={m['p5']:.3f} "
            f"Ax2={m['axis2_rhythm']:.3f} dx={m['dx_dlg']:+.3f} echo={100*brief_echo['echo_4gram']:.0f}% | "
            f"L={m['lines']} AIb={m['aibot_hits']} o32={m['over32']} unp={len(m.get('unparsed_lines',[]))} "
            f"sens={len(m['sensitive_hits'])} blk={gate['block_reasons']}",
            flush=True,
        )
        return {
            "draw": d,
            "lane": lane,
            "preset_id": preset_id,
            "temp_requested": call_meta.get("temp_requested", draw_temp),
            "temp_applied": call_meta.get("temp_applied", draw_temp),
            "temp_note": temp_note,
            "request_bytes": item.get("request_bytes"),
            "used_model": call_meta.get("used_model", resolved_model),
            "fallback_used": bool(call_meta.get("fallback_used", False)),
            "attempts": call_meta.get("attempts", 1),
            "finish_reason": call_meta.get("finish_reason", "unknown"),
            "truncated": bool(call_meta.get("truncated", False)),
            "usage": call_meta.get("usage") or {},
            "cost_usd": call_meta.get("cost_usd"),
            "estimated_cost_usd": (
                None if call_meta.get("cost_usd") is not None
                else estimate_cost_usd_from_usage(str(call_meta.get("used_model", resolved_model)), call_meta.get("usage"))
            ),
            "elapsed_s": elapsed,
            "meta": meta,
            "metrics": m,
            "gate": gate,
            "brief_echo": brief_echo,
        }

    results: List[dict] = []
    draw_errors: List[str] = []
    # Single-round execution only (max 2 draws). Never auto-retry blindly — stop and diagnose on failure.
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.concurrency, len(draw_plan)))) as pool:
        fut_map = {pool.submit(run_draw, item): item for item in draw_plan}
        for fut in concurrent.futures.as_completed(fut_map):
            item = fut_map[fut]
            try:
                results.append(fut.result())
            except Exception as ex:
                err_msg = f"D{item['draw']}:{item['lane']} failed: {ex}"
                draw_errors.append(err_msg)
                print(f"  [ERROR] {err_msg}", file=sys.stderr, flush=True)

    if not results:
        with ledger_lock(ledger_path):
            finalize_ledger_round(
                ledger_path, ledger, ledger_entry,
                status="ERROR", draws_completed=0, passed=False, best_p4=None,
                failure_summary="; ".join(draw_errors) or "all draws failed",
            )
        print("[ERROR] All draws failed; pre-reserved round finalized in ledger.", file=sys.stderr, flush=True)
        return 6

    results.sort(key=lambda r: r["draw"])
    cross_lane_j = compute_cross_lane_jaccard(results, args.out)
    if cross_lane_j is not None:
        print(f"  [Dual-Lane Divergence] D1↔D2 dialogue 4-gram Jaccard = {100*cross_lane_j:.1f}%", flush=True)
    elif len(results) >= 2:
        print("  [Dual-Lane Divergence] D1↔D2 dialogue 4-gram Jaccard = N/A (insufficient 4-grams)", flush=True)

    def draw_rank_key(r: dict):
        return (
            1 if r["gate"]["verdict"] == "PASS_GOLD" else 0,
            1 if r["gate"]["replace_allowed"] else 0,
            1 if r["metrics"]["hard_redlines_ok"] else 0,
            r["metrics"]["p4_dlg"] if r["metrics"].get("p4_dlg") is not None else -1.0,
            r["metrics"]["p5"],
        )

    ranked_draws = sorted(results, key=draw_rank_key, reverse=True)
    best = ranked_draws[0]

    macro_qa_result = None
    if args.macro_qa:
        l1_passed = [r for r in ranked_draws if r["gate"]["replace_allowed"]]
        if l1_passed:
            # QA Isolation: NEVER feed Writer's numbered Brief beats to Layer-2 QA!
            # Only feed objective character/worldview card + optional --qa-context/--worldbook + 1-line scene premise.
            ctx_parts = []
            if macro_qa_mod.DEFAULT_CHARACTER_CARD_PATH.exists():
                ctx_parts.append(macro_qa_mod.DEFAULT_CHARACTER_CARD_PATH.read_text(encoding="utf-8-sig").strip())
            if args.qa_context:
                ctx_parts.append(args.qa_context.read_text(encoding="utf-8-sig").strip())
            if args.worldbook:
                ctx_parts.append(args.worldbook.read_text(encoding="utf-8-sig").strip())
            if sf_qa_block:
                ctx_parts.append(sf_qa_block)
            if args.qa_premise.strip():
                ctx_parts.append(f"【本场客观前提】\n{args.qa_premise.strip()}")
            else:
                hdr = macro_qa_mod.extract_one_line_premise_from_brief(brief_text)
                if hdr:
                    ctx_parts.append(hdr)
            qa_ctx = "\n\n".join(ctx_parts)
            qa_intro_txt = ""
            if args.intro_file:
                try:
                    qa_intro_txt = args.intro_file.read_text(encoding="utf-8-sig")
                except Exception as intro_ex:
                    with ledger_lock(ledger_path):
                        finalize_ledger_round(
                            ledger_path, ledger, ledger_entry,
                            status="ERROR_ABORTED", draws_completed=len(results), passed=False,
                            best_p4=best["metrics"].get("p4_dlg"),
                            failure_summary=f"intro_file_read_error: {intro_ex}",
                        )
                    raise
            qa_cg_imgs = list(args.cg_image or [])
            # Only share writer client with Layer-2 QA when neither has a dedicated provider endpoint and no images attached
            qa_client = (
                None
                if (qa_cg_imgs or macro_qa_mod.has_dedicated_macro_qa_endpoint() or has_dedicated_writer_endpoint() or writer_cfg["is_opencode"])
                else client
            )

            selected = None
            for idx, cand in enumerate(l1_passed):
                cand_clean = args.out / f"D{cand['draw']}_clean.txt"
                mm_tag = f" [MULTIMODAL:{len(qa_cg_imgs)} CG(s)]" if qa_cg_imgs else ""
                print(
                    f"\n  -> [LAYER-2 MACRO QA v2{mm_tag}] auditing L1-passing draft D{cand['draw']} "
                    f"({idx + 1}/{len(l1_passed)}) via {args.macro_qa_model} (isolated from Writer brief)...",
                    flush=True,
                )
                try:
                    qa_res = macro_qa_mod.run_macro_qa(
                        cand_clean.read_text(encoding="utf-8"),
                        qa_ctx,
                        intro_text=qa_intro_txt,
                        cg_images=qa_cg_imgs,
                        model=args.macro_qa_model,
                        client=qa_client,
                    )
                except Exception as qa_ex:
                    qa_res = {
                        "verdict": "QA_INVALID",
                        "valid_report": False,
                        "invalid_reasons": [f"qa_runtime_error: {qa_ex}"],
                        "model_verdict": "ERROR",
                        "verdict_escalated": True,
                        "red_count": 0,
                        "parsed_flags": 0,
                        "total_flags": len(macro_qa_mod.FLAG_KEYS),
                        "critical_hits": [],
                        "raw_text": f"[QA_ERROR] {qa_ex}",
                        "elapsed_s": 0.0,
                        "cost_usd": None,
                    }
                cand["macro_qa"] = qa_res
                (args.out / f"D{cand['draw']}_macro_qa.txt").write_text(
                    qa_res["raw_text"] + "\n", encoding="utf-8"
                )
                cost_s = f"${qa_res['cost_usd']:.5f}" if isinstance(qa_res.get("cost_usd"), (int, float)) else (
                    f"~${estimate_cost_usd_from_usage(str(qa_res.get('model', args.macro_qa_model)), qa_res.get('usage')):.4f} est"
                    if estimate_cost_usd_from_usage(str(qa_res.get("model", args.macro_qa_model)), qa_res.get("usage")) is not None
                    else "n/a"
                )
                esc = f" [ESCALATED from {qa_res['model_verdict']}]" if qa_res.get("verdict_escalated") else ""
                print(
                    f"  <- [LAYER-2 MACRO QA v2] D{cand['draw']} {qa_res['elapsed_s']}s ({cost_s}) | "
                    f"{qa_res['verdict']}{esc} (parsed={qa_res.get('parsed_flags',0)}/{qa_res['total_flags']}, "
                    f"red={qa_res['red_count']}, crit={qa_res['critical_hits']})",
                    flush=True,
                )
                print(qa_res["raw_text"], flush=True)
                accepted_l2 = (qa_res["verdict"] == "PASS") or (args.allow_minor_fix and qa_res["verdict"] == "MINOR_FIX")
                if accepted_l2:
                    selected = cand
                    macro_qa_result = qa_res
                    break
                if idx + 1 < len(l1_passed):
                    print(
                        f"  [LAYER-2 FALLTHROUGH] D{cand['draw']} received {qa_res['verdict']}; "
                        f"falling through to next Layer-1 passing draft D{l1_passed[idx + 1]['draw']}...",
                        flush=True,
                    )

            if selected is not None:
                best = selected
            else:
                l2_sev = {"PASS": 4, "MINOR_FIX": 3, "QA_INCOMPLETE": 2, "QA_INVALID": 1, "REJECT": 0}
                best = max(
                    l1_passed,
                    key=lambda r: (
                        l2_sev.get(str((r.get("macro_qa") or {}).get("verdict") or ""), -1),
                        -int((r.get("macro_qa") or {}).get("red_count", 99)),
                        draw_rank_key(r),
                    ),
                )
                macro_qa_result = best.get("macro_qa")
        else:
            print(
                f"\n  [LAYER-2 SKIPPED] Best draft D{best['draw']} ({best['gate']['verdict']}) did not clear Layer-1 P5 gate; "
                "skipping Layer-2 macro QA to save cost.",
                flush=True,
            )

    best_verdict = best["gate"]["verdict"]
    if old_metrics is None and not best["gate"]["replace_allowed"]:
        best_verdict = "BEST_OF_BUDGET"
    best_clean = args.out / f"D{best['draw']}_clean.txt"

    combined_gate = macro_qa_mod.combine_with_p5(best["gate"], macro_qa_result)
    # P0-01: strict alignment — MINOR_FIX / QA_INVALID / QA_INCOMPLETE never count as passed!
    l1_passed_best = bool(best["gate"]["replace_allowed"])
    l2_strict_pass = bool(macro_qa_result and macro_qa_result.get("verdict") == "PASS" and macro_qa_result.get("valid_report"))
    round_passed = l1_passed_best and (l2_strict_pass if args.macro_qa else True)
    round_num = prior_rounds + 1
    total_draws_after = prior_draws + len(draw_plan)
    fail_sum = "PASS" if round_passed else "; ".join(
        [
            f"D{r['draw']}:p4={r['metrics'].get('p4_dlg')},blk={','.join(r['gate']['block_reasons'])}"
            for r in results
        ] + draw_errors
    )
    final_status = "PASSED" if round_passed else ("PARTIAL_ERROR" if draw_errors else "FAILED")
    with ledger_lock(ledger_path):
        finalize_ledger_round(
            ledger_path,
            ledger,
            ledger_entry,
            status=final_status,
            draws_completed=len(results),
            passed=round_passed,
            best_p4=best["metrics"].get("p4_dlg"),
            failure_summary=fail_sum,
        )

    for r in results:
        if r.get("macro_qa"):
            r["macro_qa_status"] = str(r["macro_qa"].get("verdict", "QA_INVALID"))
        else:
            r["macro_qa_status"] = "NOT_AUDITED"
    l2_audited_draws = sum(1 for r in results if r["macro_qa_status"] != "NOT_AUDITED")
    l2_passed_draws = sum(1 for r in results if r["macro_qa_status"] == "PASS")

    diagnosis_path = None
    if not round_passed:
        diag_md = build_failure_diagnosis(
            results,
            args.out,
            eng=eng,
            route=route,
            scene_key=scene_key,
            round_num=round_num,
            total_draws_after=total_draws_after,
            max_rounds=args.max_scene_rounds,
            max_draws=args.max_scene_draws,
            prompt_gate=pg_res,
        )
        diagnosis_path = args.out / "FAILURE_DIAGNOSIS.md"
        diagnosis_path.write_text(diag_md, encoding="utf-8")
        print("\n" + diag_md, flush=True)

    best_ec = best.get("brief_echo") or {}
    if best["gate"]["replace_allowed"] and best_ec.get("echo_4gram", 0.0) >= 0.30 and best_ec.get("max_copied_len", 0) >= prompt_gate_mod.BRIEF_ECHO_MAX_CP_WARN:
        print(
            f"  [WARN] [BRIEF-ECHO] Winning draw D{best['draw']} echoed {100*best_ec['echo_4gram']:.1f}% of brief 4-grams "
            f"(max_copied={best_ec['max_copied_len']}c, samples={best_ec.get('copied_clauses', [])[:3]}). "
            "Review whether the brief over-scripted phrasing.",
            flush=True,
        )

    shared_echo = compute_shared_brief_echo(results)
    summary = {
        "mode": args.mode,
        "preset_mode": args.preset_mode,
        "route": args.route,
        "scene_key": scene_key,
        "prompt_hash": prompt_hash,
        "prompt_gate": pg_res,
        "cross_lane_jaccard_4gram": cross_lane_j,
        "shared_brief_echo_clauses": shared_echo,
        "draw_errors": draw_errors,
        "round": round_num,
        "scene_draws_total": total_draws_after,
        "ledger_path": str(ledger_path),
        "failure_diagnosis": str(diagnosis_path) if diagnosis_path else None,
        "gate_kind": "pareto_rewrite" if old_metrics is not None else "static_production",
        "base_url": resolved_base,
        "model": resolved_model,
        "api_style": resolved_style,
        "brief": str(args.brief),
        "state_facts": sf_meta,
        "baseline": old_metrics,
        "best_draw": best["draw"],
        "best_lane": best.get("lane"),
        "best_verdict": best_verdict,
        "l2_audited_draws": l2_audited_draws,
        "l2_passed_draws": l2_passed_draws,
        "macro_qa": macro_qa_result,
        "combined_gate": combined_gate,
        "draws": results,
    }
    (args.out / "SUMMARY.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nBEST = D{best['draw']} ({best.get('lane','single')} | L1={best_verdict} | COMBINED={combined_gate['combined_verdict']} | ship_allowed={combined_gate['ship_allowed']}) -> {best_clean}")
    print(f"NEXT STEP: {combined_gate['action']}")
    # P0-01: return non-zero (6) when not passed so automation never mistakes a rejected round for success
    return 0 if round_passed else 6


if __name__ == "__main__":
    raise SystemExit(main())
