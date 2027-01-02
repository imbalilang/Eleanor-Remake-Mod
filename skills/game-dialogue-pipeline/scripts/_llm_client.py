#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared OpenAI-compatible LLM routing, streaming & primary->OpenRouter fallback (v8.2.1).

Used uniformly by run_writer.py, run_architect.py, eval_macro_qa.py, and probe_writer.py.
Never hardcodes credentials; reads strictly from environment variables.
"""
from __future__ import annotations

import os
import re
import threading
import time
import uuid
from typing import Any, Dict, Optional, Tuple

PIPELINE_VERSION = "8.2.1"
PIPELINE_USER_AGENT = f"game-dialogue-pipeline/{PIPELINE_VERSION}"
DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1"
OPENCODE_GO_BASE_URL = "https://opencode.ai/inference/go/openai/v1"

_PROCESS_SESSION_ID = f"gdp_{uuid.uuid4().hex[:16]}"


def normalize_base_url(raw_url: str, default: str = DEFAULT_OPENROUTER_URL) -> str:
    url = (raw_url or "").strip().rstrip("/")
    if not url:
        return default
    low = url.lower()
    if low in ("https://opencode.ai/go", "https://opencode.ai/inference/go"):
        return OPENCODE_GO_BASE_URL
    # Auto-append /v1 for bare relay origins (e.g. https://api.ccodezh.com -> https://api.ccodezh.com/v1)
    if re.fullmatch(r"https?://[^/]+", url):
        return url + "/v1"
    return url


_REFUSAL_RE = re.compile(
    r"(?:"
    r"i\s+(?:cannot|can't|am\s+unable\s+to)\s+(?:fulfill|assist|help|complete|process|review|evaluate|generate|write)|"
    r"i['’]m\s+sorry,?\s+(?:but\s+)?i\s+(?:cannot|can't)|"
    r"i\s+apologize,?\s+(?:but\s+)?i\s+(?:cannot|can't)|"
    r"as\s+an\s+ai\b.{0,40}\b(?:cannot|can't|unable)|"
    r"抱歉[，,]?\s*我(?:无法|不能|不便)(?:处理|协助|满足|审核|生成|撰写|继续)|"
    r"对不起[，,]?\s*我(?:无法|不能)(?:处理|协助|满足|审核|生成|撰写)|"
    r"由于(?:安全|内容|政策|合规)限制.{0,20}(?:无法|不能|拒绝)"
    r")",
    re.I | re.S,
)


def is_refusal_text(text: str) -> bool:
    """Detect HTTP 200 safety/policy refusals from third-party relays so callers fail over to OpenRouter."""
    s = (text or "").strip()
    if not s or len(s) > 1200:
        return False
    # Never misclassify structured 6-red-flag QA reports as refusals
    if "红灯1_" in s or "质检结论" in s:
        return False
    return bool(_REFUSAL_RE.search(s))


def map_model_for_endpoint(model_name: str, target_base_url: str, default_model: str = "") -> str:
    """Translate relay slugs (e.g. claude-opus-5-6 / gemini-4-argon) to OpenRouter slugs when targeting OpenRouter."""
    m = (model_name or "").strip() or default_model
    if not m:
        return m
    if "openrouter.ai" in (target_base_url or "").lower() and "/" not in m:
        low = m.lower()
        if low.startswith("claude-"):
            return "anthropic/" + re.sub(r"(\d+)-(\d+)$", r"\1.\2", m)
        if low.startswith("gemini"):
            return f"google/{m}"
    return m


def is_instant_fallback_error(ex: Exception) -> bool:
    msg = str(ex).lower()
    return any(
        tok in msg
        for tok in (
            "429",
            "gousagelimiterror",
            "usage limit",
            "rate limit",
            "quota",
            "503",
            "distributor",
            "model_not_found",
            "403",
        )
    )


def default_headers_for(url: str, *, session_id: Optional[str] = None, user_agent: Optional[str] = None) -> Dict[str, str]:
    low = (url or "").lower()
    is_opencode = "opencode.ai" in low
    is_openrouter = "openrouter.ai" in low
    headers: Dict[str, str] = {}
    if user_agent:
        headers["User-Agent"] = user_agent
    elif is_opencode or is_openrouter:
        headers["User-Agent"] = PIPELINE_USER_AGENT
    if is_opencode or session_id:
        headers["x-opencode-session"] = (session_id or "").strip() or _PROCESS_SESSION_ID
    return headers


def _fold_system_into_user(sys_prompt: str, user_prompt: Any) -> Any:
    prefix = f"【系统指令（严格遵守）】\n{sys_prompt}\n\n---\n\n"
    if isinstance(user_prompt, list):
        return [{"type": "text", "text": prefix}] + list(user_prompt)
    return f"{prefix}{user_prompt}"


def _chat_once(
    client,
    model_name: str,
    sys_prompt: str,
    user_prompt: Any,
    max_tokens: int,
    temperature: Optional[float] = None,
):
    def _create(messages, temp):
        kw: Dict[str, Any] = dict(model=model_name, messages=messages, max_tokens=max_tokens)
        if temp is not None:
            kw["temperature"] = temp
        return client.chat.completions.create(**kw)

    msgs = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt},
    ]
    try:
        return _create(msgs, temperature)
    except Exception as ex:
        if temperature is not None and is_temperature_unsupported_error(ex):
            return _chat_once(client, model_name, sys_prompt, user_prompt, max_tokens, temperature=None)
        msg = str(ex)
        if "top-level 'system'" in msg or ("system" in msg.lower() and "400" in msg):
            folded = [{"role": "user", "content": _fold_system_into_user(sys_prompt, user_prompt)}]
            try:
                return _create(folded, temperature)
            except Exception as ex2:
                if temperature is not None and is_temperature_unsupported_error(ex2):
                    return _create(folded, None)
                raise
        raise


def chat_complete_with_fallback(
    *,
    sys_prompt: str,
    user_prompt: Any,
    model: str,
    base_url: str,
    api_key: str,
    max_tokens: int,
    temperature: Optional[float] = None,
    timeout: int = 180,
    fallback_base_url: Optional[str] = None,
    fallback_api_key: Optional[str] = None,
    fallback_model: Optional[str] = None,
    label: str = "LLM",
    client=None,
) -> Dict[str, Any]:
    """Non-streaming chat completion with automatic system-fold & primary->fallback channel failover."""
    from openai import OpenAI

    resolved_base = normalize_base_url(base_url)
    used_model = map_model_for_endpoint(model, resolved_base)
    used_base = resolved_base
    fb_base = normalize_base_url(fallback_base_url or "") if fallback_base_url else DEFAULT_OPENROUTER_URL
    fb_key = (fallback_api_key or "").strip()
    fb_model = (fallback_model or "").strip() or map_model_for_endpoint(model, fb_base)

    own_client = client is None
    if own_client:
        if not api_key:
            raise RuntimeError(f"[{label}] No API key provided.")
        client = OpenAI(
            base_url=resolved_base,
            api_key=api_key,
            timeout=timeout,
            max_retries=1,
            default_headers=default_headers_for(resolved_base) or None,
        )

    fallback_used = False
    fallback_reason = None
    t0 = time.time()
    try:
        try:
            resp = _chat_once(client, used_model, sys_prompt, user_prompt, max_tokens, temperature=temperature)
            raw_primary = (resp.choices[0].message.content or "").strip() if resp.choices else ""
            if not raw_primary:
                raise RuntimeError(f"Empty response from {label} model {used_model}.")
            if is_refusal_text(raw_primary):
                raise RuntimeError(f"Refusal response from {label} model {used_model}: {raw_primary[:120]}")
        except Exception as primary_err:
            can_fallback = bool(fb_key) and (fb_base.rstrip("/") != resolved_base.rstrip("/"))
            if not can_fallback:
                raise
            fallback_used = True
            fallback_reason = str(primary_err)[:200]
            used_model = fb_model
            used_base = fb_base
            print(
                f"  [{label} FALLBACK] primary ({resolved_base}) failed ({fallback_reason}); "
                f"retrying on {fb_base} ({fb_model})...",
                flush=True,
            )
            with OpenAI(
                base_url=fb_base,
                api_key=fb_key,
                timeout=timeout,
                max_retries=1,
                default_headers=default_headers_for(fb_base) or None,
            ) as fb_client:
                resp = _chat_once(fb_client, fb_model, sys_prompt, user_prompt, max_tokens, temperature=temperature)
    finally:
        if own_client:
            client.close()

    finish_reason = resp.choices[0].finish_reason if resp.choices else None
    raw = (resp.choices[0].message.content or "").strip() if resp.choices else ""
    if not raw:
        raise RuntimeError(f"Empty response from {label} model {used_model}.")
    if finish_reason == "length":
        print(f"  [WARN] [{label}] output truncated at max_tokens={max_tokens}!", flush=True)

    usage = resp.usage.model_dump() if resp.usage else {}
    return {
        "text": raw,
        "model": used_model,
        "base_url": used_base,
        "fallback_used": fallback_used,
        "fallback_reason": fallback_reason,
        "finish_reason": finish_reason,
        "elapsed_s": round(time.time() - t0, 1),
        "cost_usd": usage.get("cost"),
        "usage": usage,
    }


def is_temperature_unsupported_error(ex: Exception) -> bool:
    msg = str(ex).lower()
    return "temperature" in msg and any(
        tok in msg for tok in ("unsupported", "not supported", "invalid", "not allowed", "400", "unknown parameter")
    )


def _stream_once(
    client,
    sys_prompt: str,
    user_prompt: str,
    *,
    model: str,
    api_style: str,
    tag: str,
    token_budget: int,
    temperature: Optional[float] = None,
) -> Dict[str, Any]:
    raw = ""
    truncated = False
    finish_reason: Optional[str] = None
    usage_dict: Dict[str, Any] = {}
    if api_style == "responses":
        kw: Dict[str, Any] = dict(
            model=model,
            instructions=sys_prompt,
            input=user_prompt,
            max_output_tokens=token_budget,
            stream=True,
        )
        if temperature is not None:
            kw["temperature"] = temperature
        stream = client.responses.create(**kw)
        for ev in stream:
            et = getattr(ev, "type", "")
            if et == "response.output_text.delta":
                raw += ev.delta
            elif et == "response.completed":
                finish_reason = "completed"
                ro = getattr(ev, "response", None)
                u = getattr(ro, "usage", None) if ro is not None else None
                if u is not None:
                    usage_dict = u.model_dump() if hasattr(u, "model_dump") else {
                        "input_tokens": getattr(u, "input_tokens", None),
                        "output_tokens": getattr(u, "output_tokens", None),
                    }
            elif et == "response.incomplete":
                truncated = True
                finish_reason = "incomplete"
            elif et in ("response.failed", "response.cancelled", "error"):
                raise RuntimeError(f"Responses stream terminated with event={et}")
        if finish_reason is None:
            truncated = True
            finish_reason = "stream_interrupted"
    else:
        kw = dict(
            model=model,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=token_budget,
            stream=True,
        )
        if temperature is not None:
            kw["temperature"] = temperature
        stream = client.chat.completions.create(**kw)
        for chunk in stream:
            if getattr(chunk, "usage", None) is not None:
                u = chunk.usage
                usage_dict = u.model_dump() if hasattr(u, "model_dump") else {}
            if chunk.choices:
                fr = chunk.choices[0].finish_reason
                if fr:
                    finish_reason = fr
                    if fr == "length":
                        truncated = True
                delta = chunk.choices[0].delta.content
                if delta:
                    raw += delta
        if finish_reason is None:
            truncated = True
            finish_reason = "stream_interrupted"
    if not raw.strip():
        raise RuntimeError("Empty response text from writer model.")
    if truncated:
        print(f"  [WARN] [{tag}] response hit max_tokens={token_budget} (finish_reason={finish_reason}) and is truncated!", flush=True)
    cost_usd = usage_dict.get("cost") if isinstance(usage_dict.get("cost"), (int, float)) else None
    return {
        "text": raw.strip(),
        "truncated": truncated,
        "finish_reason": finish_reason or "unknown",
        "usage": usage_dict,
        "cost_usd": cost_usd,
    }


def stream_writer_with_fallback(
    client,
    sys_prompt: str,
    user_prompt: str,
    *,
    model: str,
    api_style: str,
    tag: str,
    token_budget: int,
    temperature: Optional[float] = None,
    meta_out: Optional[Dict[str, Any]] = None,
    fallback_client=None,
    fallback_cfg: Optional[Dict[str, object]] = None,
    fallback_flag: Optional[threading.Event] = None,
) -> Tuple[str, float]:
    """Streaming writer call with retry, temperature auto-degrade, telemetry & instant quota failover."""
    t0 = time.time()
    last_err: Optional[Exception] = None
    active_temp = temperature
    temp_note = f"temp={temperature}" if temperature is not None else "default"
    use_fb = bool(fallback_client and fallback_cfg and fallback_flag and fallback_flag.is_set())
    attempts_made = 0

    def _record_meta(res: Dict[str, Any], *, used_model: str, fb_used: bool) -> None:
        if meta_out is not None:
            meta_out["temp_requested"] = temperature
            meta_out["temp_applied"] = active_temp
            meta_out["temp_note"] = temp_note
            meta_out["truncated"] = bool(res.get("truncated", False))
            meta_out["finish_reason"] = res.get("finish_reason", "unknown")
            meta_out["usage"] = res.get("usage") or {}
            meta_out["cost_usd"] = res.get("cost_usd")
            meta_out["used_model"] = used_model
            meta_out["fallback_used"] = fb_used
            meta_out["attempts"] = attempts_made

    if not use_fb:
        for attempt in (1, 2, 3):
            attempts_made += 1
            try:
                res = _stream_once(
                    client, sys_prompt, user_prompt,
                    model=model, api_style=api_style, tag=tag,
                    token_budget=token_budget, temperature=active_temp,
                )
                _record_meta(res, used_model=model, fb_used=False)
                return str(res["text"]), round(time.time() - t0, 1)
            except Exception as ex:
                last_err = ex
                if active_temp is not None and is_temperature_unsupported_error(ex):
                    print(
                        f"  [{tag}] endpoint rejected temperature={active_temp}; retrying with default temperature...",
                        flush=True,
                    )
                    temp_note = f"fallback_default(rejected:{active_temp})"
                    active_temp = None
                    attempts_made += 1
                    try:
                        res = _stream_once(
                            client, sys_prompt, user_prompt,
                            model=model, api_style=api_style, tag=tag,
                            token_budget=token_budget, temperature=None,
                        )
                        _record_meta(res, used_model=model, fb_used=False)
                        return str(res["text"]), round(time.time() - t0, 1)
                    except Exception as ex2:
                        last_err = ex2
                        ex = ex2
                print(f"  [{tag}] attempt {attempt} failed: {ex}", flush=True)
                if fallback_client and fallback_cfg and is_instant_fallback_error(ex):
                    if fallback_flag is not None:
                        fallback_flag.set()
                    print(
                        f"  [{tag}] primary quota/channel error -> switching to fallback "
                        f"{fallback_cfg['base_url']} | model={fallback_cfg['model']}",
                        flush=True,
                    )
                    use_fb = True
                    break
                time.sleep(3 * attempt)
        if not use_fb and fallback_client and fallback_cfg:
            print(
                f"  [{tag}] primary exhausted retries -> falling back to "
                f"{fallback_cfg['base_url']} | model={fallback_cfg['model']}",
                flush=True,
            )
            use_fb = True

    if use_fb and fallback_client and fallback_cfg:
        fb_model = str(fallback_cfg["model"])
        fb_style = str(fallback_cfg["api_style"])
        fb_temp = active_temp
        for attempt in (1, 2, 3):
            attempts_made += 1
            try:
                res = _stream_once(
                    fallback_client, sys_prompt, user_prompt,
                    model=fb_model, api_style=fb_style, tag=f"{tag}:FB",
                    token_budget=token_budget, temperature=fb_temp,
                )
                active_temp = fb_temp
                _record_meta(res, used_model=fb_model, fb_used=True)
                return str(res["text"]), round(time.time() - t0, 1)
            except Exception as ex:
                last_err = ex
                if fb_temp is not None and is_temperature_unsupported_error(ex):
                    temp_note = f"fallback_default(rejected:{fb_temp})"
                    fb_temp = None
                    active_temp = None
                    continue
                print(f"  [{tag}:FB] attempt {attempt} failed: {ex}", flush=True)
                time.sleep(3 * attempt)

    raise RuntimeError(f"[{tag}] failed after {attempts_made} attempts: {last_err}")


def offline_self_test() -> bool:
    assert normalize_base_url("https://opencode.ai/go") == OPENCODE_GO_BASE_URL
    assert normalize_base_url("https://api.ccodezh.com") == "https://api.ccodezh.com/v1"
    assert map_model_for_endpoint("claude-opus-5-6", DEFAULT_OPENROUTER_URL) == "anthropic/claude-opus-5.6"
    assert map_model_for_endpoint("claude-sonnet-5-6", DEFAULT_OPENROUTER_URL) == "anthropic/claude-sonnet-5.6"
    assert map_model_for_endpoint("gemini-4-argon", DEFAULT_OPENROUTER_URL) == "google/gemini-4-argon"
    assert map_model_for_endpoint("claude-opus-5-6", "https://api.example.com/v1") == "claude-opus-5-6"
    assert is_instant_fallback_error(RuntimeError("Error code: 429 GoUsageLimitError"))
    assert is_temperature_unsupported_error(RuntimeError("Error code: 400 - temperature is not supported"))
    assert is_refusal_text("I'm sorry, I can't assist with this request.")
    assert is_refusal_text("抱歉，我无法处理此类敏感内容。")
    assert not is_refusal_text("- 红灯1_生造设定与世界观失焦：无\n- 质检结论：PASS")
    assert "x-opencode-session" in default_headers_for(OPENCODE_GO_BASE_URL)
    return True
