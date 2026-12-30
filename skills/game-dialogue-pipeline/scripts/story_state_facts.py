#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cross-Chapter Story State & Continuity Facts Engine (v8.2.0 · Zero-Project-Coupling).

Provides a single, deterministic source of truth for cross-chapter player states,
coexisting upstream branches, forbidden assumptions, and valid callbacks, projected
differently for each pipeline role:
  - Writer:    compact factual guardrails (must_be_true + forbidden_assumptions + callbacks),
               injected at user-context level (NEVER mutating frozen Writer system prompts).
  - Layer-2 QA: explicit multi-branch continuity boundaries so QA catches cross-chapter
               contradictions (e.g., ST-01/ST-02) while protecting valid subtle callbacks.
  - Architect: single-scene or route-wide continuity map for blueprint/refactor/brief tasks.

Also provides schema validation (cycle + dangling reference checks) and downstream
impact analysis (`find_downstream_scenes`) when an upstream scene is modified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

SUPPORTED_SCHEMA_VERSIONS = {"1.0"}
SCENE_LIST_FIELDS = (
    "depends_on",
    "allowed_speakers",
    "must_be_true",
    "possible_branch_states",
    "forbidden_assumptions",
    "active_callbacks",
)


def load_state_facts(path: Path) -> Dict[str, Any]:
    raw = path.read_text(encoding="utf-8-sig")
    data = json.loads(raw)
    errs = validate_state_facts(data)
    if errs:
        raise ValueError(f"Invalid state_facts file {path}: " + "; ".join(errs[:6]))
    return data


def validate_state_facts(data: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(data, dict):
        return ["root must be a JSON object"]
    ver = str(data.get("schema_version", "")).strip()
    if ver not in SUPPORTED_SCHEMA_VERSIONS:
        errors.append(f"unsupported schema_version={ver!r} (expected one of {sorted(SUPPORTED_SCHEMA_VERSIONS)})")
    routes = data.get("routes")
    if not isinstance(routes, dict) or not routes:
        errors.append("'routes' must be a non-empty object")
        return errors

    all_qualified: Set[str] = set()
    for rkey, robj in routes.items():
        if not isinstance(robj, dict):
            errors.append(f"route {rkey!r} must be an object")
            continue
        gf = robj.get("global_facts", [])
        if not isinstance(gf, list) or not all(isinstance(x, str) for x in gf):
            errors.append(f"route {rkey!r}.global_facts must be a list of strings")
        scenes = robj.get("scenes")
        if not isinstance(scenes, dict):
            errors.append(f"route {rkey!r}.scenes must be an object")
            continue
        for sid, sobj in scenes.items():
            all_qualified.add(f"{rkey}:{sid}")
            if not isinstance(sobj, dict):
                errors.append(f"scene {rkey}:{sid} must be an object")
                continue
            for field in SCENE_LIST_FIELDS:
                val = sobj.get(field, [])
                if val is not None and (not isinstance(val, list) or not all(isinstance(x, str) for x in val)):
                    errors.append(f"scene {rkey}:{sid}.{field} must be a list of strings")
            tc = sobj.get("trade_contract")
            if tc is not None and not isinstance(tc, str):
                errors.append(f"scene {rkey}:{sid}.trade_contract must be a string")

    if errors:
        return errors

    # Verify depends_on targets exist and graph is acyclic (DAG)
    adj: Dict[str, List[str]] = {}
    for rkey, robj in routes.items():
        scenes = robj.get("scenes", {})
        for sid, sobj in scenes.items():
            node = f"{rkey}:{sid}"
            deps: List[str] = []
            for dep in sobj.get("depends_on") or []:
                target = dep if ":" in dep else f"{rkey}:{dep}"
                if target not in all_qualified:
                    errors.append(f"scene {node} depends_on missing target {dep!r}")
                elif target == node:
                    errors.append(f"scene {node} cannot depend on itself")
                else:
                    deps.append(target)
            adj[node] = deps

    state: Dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def _dfs(u: str, path: List[str]) -> None:
        state[u] = 1
        for v in adj.get(u, []):
            st = state.get(v, 0)
            if st == 1:
                errors.append(f"dependency cycle detected: {' -> '.join(path + [v])}")
            elif st == 0:
                _dfs(v, path + [v])
        state[u] = 2

    for n in sorted(adj.keys()):
        if state.get(n, 0) == 0:
            _dfs(n, [n])

    return errors


def resolve_scene_entry(
    data: Dict[str, Any],
    scene_id: str,
    route: Optional[str] = None,
) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    """Resolve (route_key, route_obj, scene_obj) for scene_id. Fails fast on missing/ambiguous IDs."""
    sid = str(scene_id or "").strip()
    if not sid:
        raise KeyError("scene_id must be non-empty when using --state-facts")
    routes = data.get("routes", {})
    if ":" in sid and not route:
        route, sid = sid.split(":", 1)
    if route and route != "generic":
        robj = routes.get(route)
        if not isinstance(robj, dict):
            raise KeyError(f"route {route!r} not found in state_facts (available: {sorted(routes.keys())})")
        scenes = robj.get("scenes", {})
        if sid not in scenes:
            raise KeyError(f"scene {sid!r} not found in route {route!r} (available: {sorted(scenes.keys())})")
        return route, robj, scenes[sid]

    hits: List[Tuple[str, Dict[str, Any], Dict[str, Any]]] = []
    for rkey, robj in routes.items():
        scenes = robj.get("scenes", {})
        if sid in scenes:
            hits.append((rkey, robj, scenes[sid]))
    if not hits:
        raise KeyError(f"scene {sid!r} not found in any route of state_facts (routes: {sorted(routes.keys())})")
    if len(hits) > 1:
        hit_routes = [h[0] for h in hits]
        raise KeyError(f"scene {sid!r} is ambiguous across routes {hit_routes}; pass --route explicitly")
    return hits[0]


def compute_facts_sha256(data: Dict[str, Any], scene_id: str, route: Optional[str] = None) -> str:
    rkey, robj, sobj = resolve_scene_entry(data, scene_id, route=route)
    payload = {
        "schema_version": data.get("schema_version"),
        "route": rkey,
        "global_facts": robj.get("global_facts", []),
        "scene_id": scene_id,
        "scene": sobj,
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def format_for_writer(data: Dict[str, Any], scene_id: str, route: Optional[str] = None) -> str:
    """Compact factual continuity guardrails for Writer user context (never touches system prompt)."""
    rkey, robj, sobj = resolve_scene_entry(data, scene_id, route=route)
    title = sobj.get("title") or scene_id
    lines = [f"【跨章状态事实边界 · {rkey}/{scene_id}（{title}）】"]
    must = [s.strip() for s in (sobj.get("must_be_true") or []) if s.strip()]
    if must:
        lines.append("- 本场已成立前情：" + "；".join(must))
    forb = [s.strip() for s in (sobj.get("forbidden_assumptions") or []) if s.strip()]
    if forb:
        lines.append("- 不可默认的分支前提（严禁写成既成事实）：" + "；".join(forb))
    cb = [s.strip() for s in (sobj.get("active_callbacks") or []) if s.strip()]
    if cb:
        lines.append("- 可自然承接的已埋伏笔：" + "；".join(cb))
    tc = str(sobj.get("trade_contract") or "").strip()
    if tc:
        lines.append(f"- 玩法/交易边界：{tc}")
    return "\n".join(lines)


def format_for_qa(data: Dict[str, Any], scene_id: str, route: Optional[str] = None) -> str:
    """Rich multi-branch continuity specification for Layer-2 independent QA audit."""
    rkey, robj, sobj = resolve_scene_entry(data, scene_id, route=route)
    title = sobj.get("title") or scene_id
    rlabel = robj.get("label") or rkey
    lines = [f"【跨章客观状态与多分支连续性边界 · {rlabel} / {scene_id}（{title}）】"]
    gf = [s.strip() for s in (robj.get("global_facts") or []) if s.strip()]
    if gf:
        lines.append("1. 路线全局不可违背事实：")
        for x in gf:
            lines.append(f"   - {x}")
    must = [s.strip() for s in (sobj.get("must_be_true") or []) if s.strip()]
    if must:
        lines.append("2. 本场入场必真前情：")
        for x in must:
            lines.append(f"   - {x}")
    branches = [s.strip() for s in (sobj.get("possible_branch_states") or []) if s.strip()]
    if branches:
        lines.append("3. 上游并存分支状态（本场共用段必须同时兼容下列全部合法路径，不得假定其中某一条）：")
        for x in branches:
            lines.append(f"   - {x}")
    forb = [s.strip() for s in (sobj.get("forbidden_assumptions") or []) if s.strip()]
    if forb:
        lines.append("4. 硬禁假设（正文命中任一条即判定前情矛盾，亮红灯4或红灯1）：")
        for x in forb:
            lines.append(f"   - {x}")
    cb = [s.strip() for s in (sobj.get("active_callbacks") or []) if s.strip()]
    if cb:
        lines.append("5. 已埋伏笔与合法自然回收（靠动作或暗指成立，切勿因克制留白而误杀）：")
        for x in cb:
            lines.append(f"   - {x}")
    tc = str(sobj.get("trade_contract") or "").strip()
    if tc:
        lines.append(f"6. 本场交易/分支运行时契约：{tc}")
    spks = [s.strip() for s in (sobj.get("allowed_speakers") or []) if s.strip()]
    if spks:
        lines.append("7. 引擎允许的出场说话人白名单（严禁编造此列表之外的第三方现场搭话或隐形路人）：" + "、".join(spks))
    return "\n".join(lines)


def format_for_architect(
    data: Dict[str, Any],
    *,
    route: Optional[str] = None,
    scene_id: Optional[str] = None,
) -> str:
    """Continuity boundary digest for Architect Meta-Worldbook (single scene or whole route)."""
    if scene_id:
        return format_for_qa(data, scene_id, route=route)
    routes = data.get("routes", {})
    target_keys = [route] if (route and route in routes) else sorted(routes.keys())
    chunks: List[str] = ["【跨章状态事实总览（架构规划不可违背的分支边界）】"]
    for rkey in target_keys:
        robj = routes[rkey]
        chunks.append(f"\n### 路线：{robj.get('label') or rkey} (`{rkey}`)")
        for x in robj.get("global_facts") or []:
            chunks.append(f"- 全局硬事实：{x}")
        scenes = robj.get("scenes", {})
        ordered = sorted(scenes.items(), key=lambda kv: (kv[1].get("order", 9999), kv[0]))
        for sid, sobj in ordered:
            title = sobj.get("title") or sid
            parts: List[str] = []
            if sobj.get("must_be_true"):
                parts.append("必真=" + "；".join(sobj["must_be_true"]))
            if sobj.get("possible_branch_states"):
                parts.append("并存分支=" + " / ".join(sobj["possible_branch_states"]))
            if sobj.get("forbidden_assumptions"):
                parts.append("禁假设=" + "；".join(sobj["forbidden_assumptions"]))
            if sobj.get("active_callbacks"):
                parts.append("伏笔=" + "；".join(sobj["active_callbacks"]))
            if sobj.get("allowed_speakers"):
                parts.append("可用说话人=" + "/".join(sobj["allowed_speakers"]))
            if sobj.get("trade_contract"):
                parts.append("机制=" + str(sobj["trade_contract"]))
            summary = " | ".join(parts)
            chunks.append(f"- `{sid}`《{title}》：{summary}")
    return "\n".join(chunks)


def find_downstream_scenes(
    data: Dict[str, Any],
    scene_id: str,
    route: Optional[str] = None,
) -> List[str]:
    """Return all downstream scenes (qualified as route:scene_id) directly or transitively depending on scene_id."""
    rkey, _, _ = resolve_scene_entry(data, scene_id, route=route)
    start = f"{rkey}:{scene_id.split(':', 1)[-1]}"
    reverse_adj: Dict[str, List[str]] = {}
    for rk, robj in data.get("routes", {}).items():
        for sid, sobj in (robj.get("scenes") or {}).items():
            node = f"{rk}:{sid}"
            for dep in sobj.get("depends_on") or []:
                target = dep if ":" in dep else f"{rk}:{dep}"
                reverse_adj.setdefault(target, []).append(node)

    visited: Set[str] = set()
    ordered: List[str] = []
    q: deque[str] = deque(sorted(reverse_adj.get(start, [])))
    while q:
        cur = q.popleft()
        if cur in visited:
            continue
        visited.add(cur)
        ordered.append(cur)
        for nxt in sorted(reverse_adj.get(cur, [])):
            if nxt not in visited:
                q.append(nxt)
    return ordered


def offline_self_test() -> bool:
    sample = {
        "schema_version": "1.0",
        "project": "unit_test",
        "routes": {
            "maid": {
                "label": "侍从线",
                "global_facts": ["主线仅在当铺窗口发生"],
                "scenes": {
                    "s1": {
                        "title": "买灯夜",
                        "order": 1,
                        "depends_on": [],
                        "must_be_true": ["母亲来过窗口"],
                        "possible_branch_states": ["trade_result ∈ {bought_lamp, bought_other, no_sale}"],
                        "forbidden_assumptions": [],
                        "active_callbacks": ["挑灯试拧底座"],
                        "trade_contract": "BUY(HOUSEHOLD_GOOD)",
                    },
                    "s2": {
                        "title": "次日回访",
                        "order": 2,
                        "depends_on": ["s1"],
                        "must_be_true": ["母亲昨日来过当铺"],
                        "possible_branch_states": ["upstream_s1 ∈ {bought_lamp, no_sale}"],
                        "forbidden_assumptions": ["不得默认母亲已买走台灯"],
                        "active_callbacks": ["底座拧紧细节"],
                    },
                    "s3": {
                        "title": "安顿新居",
                        "order": 3,
                        "depends_on": ["s2"],
                        "must_be_true": ["她搬进新住处"],
                        "possible_branch_states": ["mother_status ∈ {released, supervised}"],
                        "forbidden_assumptions": ["不得在共用段写「等我母亲出来」"],
                    },
                },
            }
        },
    }
    assert validate_state_facts(sample) == [], validate_state_facts(sample)

    w_txt = format_for_writer(sample, "s2", route="maid")
    q_txt = format_for_qa(sample, "s2", route="maid")
    a_txt = format_for_architect(sample, route="maid")
    assert "不得默认母亲已买走台灯" in w_txt and "并存分支状态" not in w_txt, w_txt
    assert "上游并存分支状态" in q_txt and "no_sale" in q_txt, q_txt
    assert "`s1`" in a_txt and "`s3`" in a_txt, a_txt

    downstream = find_downstream_scenes(sample, "s1", route="maid")
    assert downstream == ["maid:s2", "maid:s3"], downstream

    # Dangling dependency detection
    bad_dangling = json.loads(json.dumps(sample))
    bad_dangling["routes"]["maid"]["scenes"]["s2"]["depends_on"] = ["nonexistent"]
    assert any("missing target" in e for e in validate_state_facts(bad_dangling))

    # Cycle detection
    bad_cycle = json.loads(json.dumps(sample))
    bad_cycle["routes"]["maid"]["scenes"]["s1"]["depends_on"] = ["s3"]
    assert any("cycle" in e for e in validate_state_facts(bad_cycle))

    # Missing scene fails fast
    missing_raised = False
    try:
        resolve_scene_entry(sample, "unknown_scene", route="maid")
    except KeyError:
        missing_raised = True
    assert missing_raised
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Cross-Chapter Story State & Continuity Facts CLI (v8.2.0)")
    ap.add_argument("--file", type=Path, help="Path to story_state_facts.json")
    ap.add_argument("--validate", action="store_true", help="Validate schema, references, and acyclicity")
    ap.add_argument("--scene-id", default="", help="Scene ID to inspect or project")
    ap.add_argument("--route", default=None, help="Route key (e.g. maid | rev | love | dual)")
    ap.add_argument("--view", choices=("writer", "qa", "architect"), default="qa", help="Projection format")
    ap.add_argument("--impact", default="", help="List downstream scenes affected by changing this scene_id")
    ap.add_argument("--offline-self-test", action="store_true", help="Run zero-API unit self-test")
    args = ap.parse_args()

    if args.offline_self_test:
        offline_self_test()
        print("OK story_state_facts offline self-test passed.")
        return 0

    if not args.file:
        ap.error("--file is required unless --offline-self-test is set.")

    data = load_state_facts(args.file)
    if args.validate:
        total_scenes = sum(len((r.get("scenes") or {})) for r in data["routes"].values())
        print(f"OK state_facts valid: project={data.get('project')} routes={len(data['routes'])} scenes={total_scenes}")
    if args.impact:
        ds = find_downstream_scenes(data, args.impact, route=args.route)
        print(f"Downstream scenes impacted by {args.impact}: {ds if ds else '[] (terminal scene)'}")
    if args.scene_id or args.view == "architect":
        if args.view == "writer":
            print(format_for_writer(data, args.scene_id, route=args.route))
        elif args.view == "qa":
            print(format_for_qa(data, args.scene_id, route=args.route))
        else:
            print(format_for_architect(data, route=args.route, scene_id=args.scene_id or None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
