#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect optional `expr` fields from Content JSON into ExpressionContent.g.cs."""
from __future__ import annotations

import json
from pathlib import Path

ALLOWED = {
    "neutral", "angry", "sad", "soft", "serious", "determined", "tsun", "smile", "hurt",
}


def _add_story(exprs, data):
    for chapter in data.get("chapters", []):
        for block in chapter.get("blocks", []):
            for index, line in enumerate(block.get("lines", []), 1):
                expr = line.get("expr")
                if expr:
                    key = "er_v06_" + block["id"].replace(".", "_").replace("-", "_") + f"_{index:02d}"
                    exprs[key] = expr


SHARED_MAID_BLOCKS = {
    "m11_b001", "m11_b002", "m11_b003", "m11_b004",
    "m23_b006", "world_b003",
}


def _add_maid(exprs, data):
    for block in data.get("blocks", []):
        if block["id"] not in SHARED_MAID_BLOCKS:
            continue
        for index, line in enumerate(block.get("lines", []), 1):
            expr = line.get("expr")
            if expr:
                exprs[f"er_maid_{block['id']}_{index:02d}"] = expr


def _add_maid_v2(exprs, data):
    for scene in data.get("scenes", []):
        for block_id, block in scene.get("blocks", {}).items():
            for index, line in enumerate(block.get("lines", []), 1):
                expr = line.get("expr")
                if expr:
                    exprs[f"er_maid_v2_{block_id}_{index:02d}"] = expr


def _add_revolution_v2(exprs, data):
    for scene in data.get("scenes", []):
        for block_id, block in scene.get("blocks", {}).items():
            for index, line in enumerate(block.get("lines", []), 1):
                expr = line.get("expr")
                if expr:
                    exprs[f"er_rev_v2_{block_id}_{index:02d}"] = expr


def _add_dual(exprs, data):
    for scene in data.get("scenes", []):
        for block in scene.get("blocks", []):
            for index, line in enumerate(block.get("lines", []), 1):
                expr = line.get("expr")
                if expr:
                    exprs[f"er_dual_{block['id']}_{index:02d}"] = expr


def _add_love(exprs, data):
    for scene in data.get("scenes", []):
        for block in scene.get("blocks", []):
            for index, line in enumerate(block.get("lines", []), 1):
                expr = line.get("expr")
                if expr:
                    exprs[f"er_love_{block['id']}_{index:02d}"] = expr


def _add_post_daily(exprs, data):
    for scene in data.get("scenes", []):
        sid = scene["id"]
        for index, line in enumerate(scene.get("lines", []), 1):
            expr = line.get("expr")
            if expr:
                exprs[f"er_postdaily_{sid}_{index:02d}"] = expr


def _add_cg_expressions(exprs, data, root):
    from build_cg_chapters import chapters, parse

    authored = {scene: parse(scene, title, body) for scene, title, body in chapters(root)}
    for scene_id, sections in data.get("scenes", {}).items():
        chapter = authored.get(scene_id)
        if chapter is None:
            raise ValueError(f"Unknown CG chapter in expression cues: {scene_id}")
        lines = {
            "intro": chapter["intro"], "sold": chapter["sold"], "unsold": chapter["unsold"],
            "after_trade": chapter["after_trade"],
            "bedtime": [chapter["bedtime"]] if chapter["bedtime"] else [],
            "post": chapter["post_cg"], "post_merge": chapter["post_merge"],
        }
        lines.update({f"post_c{i}": choice["reply"] for i, choice in enumerate(chapter["post_choices"], 1)})
        for section, items in sections.items():
            for idx_str, expr in items.items():
                if not expr:
                    continue
                index = int(idx_str)
                key = f"er_cg_{scene_id}_{section}_{index:02d}"
                sequence = lines.get(section, [])
                if not 1 <= index <= len(sequence):
                    raise ValueError(f"Expression cue points outside its CG dialogue: {key}")
                speaker = sequence[index - 1].split("　", 1)[0]
                if speaker in ("旁白", "店主"):
                    raise ValueError(f"Expression cue targets a speaker without a portrait: {key}")
                exprs[key] = expr


def build(root):
    root = Path(root)
    exprs = {}
    for name, fn in (("story_v06.json", _add_story), ("maid_v05.json", _add_maid),
                     ("maid_v2.json", _add_maid_v2),
                     ("revolution_v2.json", _add_revolution_v2),
                     ("dual_romance_v04.json", _add_dual),
                     ("love_romance_v01.json", _add_love), ("love_romance_v02.json", _add_love),
                     ("love_romance_v03.json", _add_love),
                     ("post_ending_daily_v1.json", _add_post_daily)):
        path = root / "Content" / name
        if path.exists():
            fn(exprs, json.loads(path.read_text(encoding="utf-8")))
    cg_path = root / "Content" / "cg_expressions_v1.json"
    if cg_path.exists():
        _add_cg_expressions(exprs, json.loads(cg_path.read_text(encoding="utf-8")), root)
    bad = sorted({v for v in exprs.values() if v not in ALLOWED})
    if bad:
        raise SystemExit("Unknown expression tags: " + ", ".join(bad))
    lines = [
        "// <auto-generated> tools/build_expressions.py </auto-generated>",
        "using System.Collections.Generic;",
        "namespace EleanorRomance {",
        "public static class ExpressionContent {",
        "public static readonly Dictionary<string,string> ByKey = new Dictionary<string,string> {",
    ]
    for key in sorted(exprs):
        lines.append(f'{{"{key}","{exprs[key]}"}},')
    lines += ["};", "}", "}", ""]
    (root / "src" / "ExpressionContent.g.cs").write_text("\n".join(lines), encoding="utf-8")
    print(f"ExpressionContent.g.cs: {len(exprs)} tags")
    return len(exprs)


if __name__ == "__main__":
    import sys
    build(Path(__file__).resolve().parents[1])
