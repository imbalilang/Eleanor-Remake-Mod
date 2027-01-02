"""Auto-generated actionable FAILURE_DIAGNOSIS.md for failed dispatches or stopped rounds.

Zero API calls. Keeps the troubleshooting summary in one human- and agent-readable file
inside the shot ledger (without polluting sealed inputs or historical hashes).
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


NEXT_ACTIONS = {
    "CONTENT_BLOCK_INPUT": "输入参考图触发上游审核：核查 pose/outfit 切片是否过度裸露，优先切至 alternate（Seedream 5.5 + Grok 1K）或更换更安全构图，切勿原样重试。",
    "CONTENT_BLOCK_GENERATION": "生成阶段触发审核：检查 direction 是否含露骨词或半脱状态冲突；若为极致擦边优先改用 garment_state='pulled_down_covered' 并确认 alternate 路由。",
    "HTTP_429": "上游限流（429）：稍作等待后按正规新轮或备用窗口执行，禁止静默循环重试。",
    "TIMEOUT": "网络/推理超时：先查本地中转日志与出图文件是否已落盘，再决定是否停轮。",
    "WRONG_SIZE": "返回分辨率不符（OpenAI/Seedream 需 1536x864，Grok 需 1280x720）：检查模型路由选项与 resolution 参数。",
    "SHOULDER_TILT_DRIFT": "肩线倾角漂移超 14°：严禁用长提示词硬修骨架！若为 style 校准触发，直接通过 reassess 回查原胜稿；若为首稿触发，换更清晰的图 1。",
    "NECK_COLLAPSE": "头颈塌陷硬伤：严禁文字硬修！立即 stop 本轮，换双肩清晰的图 1 重开。",
    "HARD_STOP_LOSS_POSE_DRIFT": "姿态位移超 15%：检查是否因图 1 裁切/宽幅服装切片磁吸或半截配角导致模型拉远机位。",
}


def classify_error(err: str) -> str:
    text = (err or "").upper()
    for code in ("CONTENT_BLOCK_INPUT", "CONTENT_BLOCK_GENERATION", "WRONG_SIZE", "INPUT ECHOED"):
        if code in text:
            return "INPUT_ECHO" if code == "INPUT ECHOED" else code
    if "429" in text or "RATE_LIMIT" in text:
        return "HTTP_429"
    if "TIMEOUT" in text or "TIMED OUT" in text:
        return "TIMEOUT"
    if "WRONG NATIVE SIZE" in text:
        return "WRONG_SIZE"
    if "CONTENT_BLOCK" in text or "MODERATION" in text or "SAFETY" in text:
        return "CONTENT_BLOCK_GENERATION"
    return "PROVIDER_ERROR"


def write_diagnosis(
    ledger_dir: Path,
    *,
    event: str,
    slot: str,
    campaign: str,
    step: str,
    results: dict[str, Any] | None = None,
    stop_info: dict[str, Any] | None = None,
    prompt_gate: dict[str, Any] | None = None,
) -> Path:
    """Write or refresh cg-gate/FAILURE_DIAGNOSIS.md with concrete root causes & next actions."""
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [
        f"# FAILURE_DIAGNOSIS ({event} / CG{str(slot).zfill(2)} / {campaign})",
        "",
        f"- **Updated (UTC)**: `{ts}`",
        f"- **Stage / Trigger**: `{step}`",
        "",
    ]

    triggered_keys: list[str] = []

    if stop_info:
        lines.extend([
            "## 停轮记录（Stopped Round）",
            f"- **Cause**: `{stop_info.get('cause', 'other')}`",
            f"- **Reason**: {stop_info.get('reason', '')}",
            "",
        ])

    if results:
        lines.append("## 本步各路执行与初检回执")
        for branch, rec in results.items():
            status = rec.get("status", "unknown")
            model = rec.get("model", "?")
            err = rec.get("error", "")
            err_code = rec.get("error_code") or (classify_error(err) if err else "")
            qa_err = rec.get("qa_error", "")
            lat = rec.get("latency_ms")
            req_b = rec.get("request_bytes")
            meta = []
            if lat is not None:
                meta.append(f"latency={lat}ms")
            if req_b is not None:
                meta.append(f"payload={req_b/1024/1024:.2f}MB")
            meta_s = f" ({', '.join(meta)})" if meta else ""
            lines.append(f"- **Branch `{branch}`** (`{model}`): status=`{status}`{meta_s}")
            if err:
                lines.append(f"  - Error [`{err_code}`]: `{err}`")
                if err_code in NEXT_ACTIONS:
                    triggered_keys.append(err_code)
            if qa_err:
                lines.append(f"  - Mechanical Triage Block: `{qa_err}`")
                for k in NEXT_ACTIONS:
                    if k in qa_err:
                        triggered_keys.append(k)
        lines.append("")

    if prompt_gate and (prompt_gate.get("hard_redlines") or prompt_gate.get("advisories")):
        lines.append("## Layer-0 发前提示词与参考切片提示")
        for item in prompt_gate.get("hard_redlines", []):
            lines.append(f"- **[HARD:{item['code']}]** {item['detail']} → {item['fix']}")
        for item in prompt_gate.get("advisories", []):
            lines.append(f"- **[WARN:{item['code']}]** {item['detail']} → {item['fix']}")
        lines.append("")

    lines.append("## 建议最小下一步动作（严禁静默重抽）")
    seen: set[str] = set()
    for k in triggered_keys:
        if k not in seen:
            lines.append(f"1. **`{k}`**：{NEXT_ACTIONS[k]}")
            seen.add(k)
    if not seen:
        lines.append("1. 先核查失败回执、冷看观察与图 1/服装真源切片，明确单一根因后再决定 `reassess`、换图 1 启二轮或停产。")
    lines.append("")

    out = ledger_dir / "FAILURE_DIAGNOSIS.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
