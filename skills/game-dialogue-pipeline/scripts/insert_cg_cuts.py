#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-Rewrite Post-Hoc CG Cut Injector for Multi-CG Intimate Theatre Scripts.

Inserts `**切图**　<cg_key>` directives into a finished, cold-read-approved theatre
script WITHOUT touching a single character of dialogue or narration, preserving
100% of the writer's P4_dlg / Axis2 / P5 score.

Usage:
  python scripts/insert_cg_cuts.py --in D1_clean.txt --out D1_cut.txt \
    --after "**合流**=er_event_maid_encore_cg_2" \
    --before "翻身按进软床里=er_event_maid_encore_cg_3"
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import List, Tuple


def parse_rule(spec: str) -> Tuple[str, str]:
    if "=" not in spec:
        raise ValueError(f"Expected '<anchor>=<cg_key>', got: {spec!r}")
    anchor, key = spec.rsplit("=", 1)
    anchor, key = anchor.strip(), key.strip()
    if not anchor or not re.fullmatch(r"[a-z0-9_]+", key):
        raise ValueError(f"Invalid anchor or cg_key in rule: {spec!r}")
    return anchor, key


def apply_cuts(
    text: str,
    after_rules: List[Tuple[str, str]],
    before_rules: List[Tuple[str, str]],
) -> str:
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]

    # P0-04: require UNIQUE anchor match (never silently hit the first duplicate line!)
    for kind, rules in (("--before", before_rules), ("--after", after_rules)):
        for anchor, key in rules:
            hits = [idx + 1 for idx, ln in enumerate(lines) if anchor in ln]
            if len(hits) == 0:
                raise ValueError(f"Anchor not found in script: {kind} {anchor}={key}")
            if len(hits) > 1:
                raise ValueError(
                    f"Ambiguous anchor matched {len(hits)} lines (lines {hits}): {kind} {anchor}={key}. "
                    "Provide a longer unique anchor substring."
                )

    out: List[str] = []
    in_choice = False
    for ln in lines:
        if ln.startswith("**选"):
            in_choice = True
        elif ln in ("**CG后**", "**合流**"):
            in_choice = False
        for anchor, key in before_rules:
            if anchor in ln:
                if in_choice:
                    raise ValueError(f"Refused to insert **切图** {key} inside a choice branch ({ln}); all CGs must stay in shared sections.")
                out.append(f"**切图**　{key}")
        out.append(ln)
        for anchor, key in after_rules:
            if anchor in ln:
                if in_choice:
                    raise ValueError(f"Refused to insert **切图** {key} inside a choice branch ({ln}); all CGs must stay in shared sections.")
                out.append(f"**切图**　{key}")

    # Verify 0 prose lines were altered or dropped
    non_cut_out = [ln for ln in out if not ln.startswith("**切图**")]
    non_cut_in = [ln for ln in lines if not ln.startswith("**切图**")]
    if non_cut_out != non_cut_in:
        raise RuntimeError("Invariant failed: non-cut prose lines changed during CG cut injection.")

    return "\n\n".join(out) + "\n"


def offline_self_test() -> bool:
    sample = "**CG后**\n埃莉诺　别看了。\n旁白　灯光暖黄。\n埃莉诺　别看了。\n埃莉诺　过来点。\n"
    res = apply_cuts(sample, after_rules=[("灯光暖黄", "er_cg_2")], before_rules=[("过来点", "er_cg_3")])
    assert "**切图**　er_cg_2" in res and "**切图**　er_cg_3" in res
    # Ambiguous anchor must fail!
    try:
        apply_cuts(sample, after_rules=[("别看了", "er_cg_2")], before_rules=[])
        raise AssertionError("Expected ambiguous anchor error")
    except ValueError as ex:
        assert "Ambiguous anchor" in str(ex), ex
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Insert **切图** directives post-hoc without altering prose.")
    ap.add_argument("--in", dest="inp", required=True, type=Path, help="Input clean theatre script")
    ap.add_argument("--out", required=True, type=Path, help="Output script with **切图** directives")
    ap.add_argument("--after", action="append", default=[], help="Insert after first line containing anchor: '<anchor>=<cg_key>'")
    ap.add_argument("--before", action="append", default=[], help="Insert before first line containing anchor: '<anchor>=<cg_key>'")
    args = ap.parse_args()

    after_rules = [parse_rule(x) for x in args.after]
    before_rules = [parse_rule(x) for x in args.before]
    if not after_rules and not before_rules:
        ap.error("Provide at least one --after or --before rule.")

    result = apply_cuts(args.inp.read_text(encoding="utf-8-sig"), after_rules, before_rules)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(result, encoding="utf-8")
    print(f"Wrote {args.out} ({len(after_rules) + len(before_rules)} **切图** directive(s) inserted; 0 prose lines modified).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
