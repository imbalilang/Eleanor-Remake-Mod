#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sync all 24 independent CG chapter keys (er_cgchap_*) to EN/JA/KO via DeepSeek Flash (temperature=0.1)."""
from __future__ import annotations

import concurrent.futures
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "NovelWorkFlow_Eleanor"))
import build_cg_chapters as bcc  # noqa: E402
import deepseek_qa_guard as dqa  # noqa: E402

MODEL = "deepseek-flash"

EN_GLOSSARY = """- 埃莉诺 = Eleanor
- 莉迪亚 = Lydia
- 索菲娅 = Sophia
- 王尔德 = Joe Wild (or Wilde in dialogue)
- 上层区 = Upper Level
- 下层区 = Lower Level
- 信用点 = credits
- 店主 = shopkeeper
- 主人 = Master
- 沙龙 = salon
- 营养果 = nutrifruit
- 驻地 / 营房 = quarters / barracks
- 卷帘 = shutter"""

JA_GLOSSARY = """- 埃莉诺 = エレノア
- 莉迪亚 = リディア
- 索菲娅 = ソフィア
- 王尔德 = ワイルド
- 上层区 = 上層世界
- 下层区 = 下層世界
- 信用点 = クレジット
- 店主 = 店主
- 主人 = ご主人様
- 沙龙 = サロン
- 驻地 / 营房 = 駐屯地 / 兵舎
- 卷帘 = シャッター"""

KO_GLOSSARY = """- 埃莉诺 = 엘리너
- 莉迪亚 = 리디아
- 索菲娅 = 소피아
- 王尔德 = 와일드
- 上层区 = 상층구역
- 下层区 = 하층구역
- 信用点 = 크레딧
- 店主 = 주인
- 主人 = 주인님
- 沙龙 = 살롱
- 驻地 / 营房 = 주둔지 / 막사
- 卷帘 = 셔터"""


def _translate_one_chunk(chunk_idx: int, payload: dict[str, str], target_lang: str, glossary: str) -> dict[str, str]:
    sys_prompt = (
        f"You are a professional game localization translator for the sci-fi pawnshop visual novel 'Probably Stolen' (《深空当铺》). "
        f"Translate every Simplified Chinese string in the input JSON object into natural, idiomatic, concise {target_lang} game dialogue or title/caption. "
        f"Preserve newline characters (\\n) inside multi-line captions. "
        f"Keep the exact JSON keys and return ONLY a valid JSON object mapping each key to its translated string. "
        f"Preserve speaker tone (Eleanor: proud yet warm/guarded; Lydia: playful Upper Level socialite; Sophia: gentle yet dignified mother; Shopkeeper: terse deadpan). "
        f"Never include commentary or markdown fences.\n"
        f"Glossary:\n{glossary}"
    )
    last_err = None
    for attempt in (1, 2, 3):
        try:
            cli = dqa.load_deepseek_qa_client(timeout=60)
            resp = cli.chat.completions.create(
                model=MODEL,
                temperature=0.1,
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)},
                ],
            )
            raw = (resp.choices[0].message.content or "").strip()
            parsed = dqa.parse_json_object(raw)
            out = {}
            for k in payload:
                if k not in parsed or not str(parsed[k]).strip():
                    raise RuntimeError(f"Missing {target_lang} translation for {k}")
                out[k] = str(parsed[k]).strip()
            print(f"  [{target_lang}] chunk {chunk_idx} ({len(payload)} keys) OK (try {attempt})", flush=True)
            return out
        except Exception as ex:
            last_err = ex
            print(f"  [{target_lang}] chunk {chunk_idx} try {attempt} failed: {ex}", flush=True)
    raise RuntimeError(f"{target_lang} chunk {chunk_idx} failed: {last_err}")


def translate_batch(items: dict[str, str], target_lang: str, glossary: str) -> dict[str, str]:
    out = {}
    keys = list(items.keys())
    chunks = [
        (idx, {k: items[k] for k in keys[start : start + 20]})
        for idx, start in enumerate(range(0, len(keys), 20), 1)
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_translate_one_chunk, idx, pl, target_lang, glossary) for idx, pl in chunks]
        for f in futs:
            out.update(f.result())
    return out


def main():
    # 0. Snapshot current zh.csv before build
    zh_prev = dict(csv.reader((ROOT / "Localization" / "zh.csv").open(encoding="utf-8", newline="")))

    # 1. Extract all 24 CG chapter ZH keys and translate missing/dirty ones to Content/cg_chapters_en.json
    items = [bcc.parse(i, t, s) for i, t, s in bcc.chapters() if i not in bcc.NATIVE]
    cg_zh, _ = bcc.extract_localization(items)
    en_path = ROOT / "Content" / "cg_chapters_en.json"
    en_map = json.loads(en_path.read_text(encoding="utf-8")) if en_path.exists() else {}

    dirty_en = {}
    for k, v in cg_zh.items():
        norm_v = v.replace("\r", "").replace("\n", "\\n")
        if (k not in en_map) or (not en_map[k]) or (zh_prev.get(k) != norm_v):
            dirty_en[k] = v

    print(f"CG chapters: {len(items)}, total keys: {len(cg_zh)}, translating {len(dirty_en)} EN keys...", flush=True)
    if dirty_en:
        en_new = translate_batch(dirty_en, "English", EN_GLOSSARY)
        for k, v in en_new.items():
            if re.search(r"[\u4e00-\u9fff]", v):
                raise RuntimeError(f"CJK leaked into EN translation for {k}: {v}")
        en_map.update(en_new)

    # Write clean ordered Content/cg_chapters_en.json (dropping stale keys)
    ordered_en = {k: en_map[k] for k in cg_zh}
    en_path.write_text(json.dumps(ordered_en, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {en_path} ({len(ordered_en)} keys)", flush=True)

    # 2. Run build_content.py to rebuild ChapterScripts.g.cs, zh.csv, en.csv
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_content.py")], check=True)

    # 3. Sync JA and KO for all new/changed keys vs zh_prev
    zh_rows = list(csv.reader((ROOT / "Localization" / "zh.csv").open(encoding="utf-8", newline="")))
    zh_now = dict(zh_rows)

    ja_json_path = ROOT / "tools" / "ja_translations.json"
    ja_map = json.loads(ja_json_path.read_text(encoding="utf-8"))
    ko_csv_path = ROOT / "Localization" / "ko.csv"
    ko_map = dict(csv.reader(ko_csv_path.open(encoding="utf-8", newline="")))

    dirty_ja = {}
    dirty_ko = {}
    for k, v in zh_now.items():
        changed = (k not in zh_prev) or (zh_prev[k] != v)
        if changed or k not in ja_map:
            dirty_ja[k] = v.replace("\\n", "\n")
        if changed or k not in ko_map:
            dirty_ko[k] = v.replace("\\n", "\n")

    for sk in list(set(ja_map) - set(zh_now)):
        ja_map.pop(sk, None)

    print(f"Translating {len(dirty_ja)} JA keys and {len(dirty_ko)} KO keys via DeepSeek Flash...", flush=True)
    if dirty_ja:
        ja_map.update(translate_batch(dirty_ja, "Japanese", JA_GLOSSARY))
        ja_json_path.write_text(json.dumps(ja_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if dirty_ko:
        ko_map.update(translate_batch(dirty_ko, "Korean", KO_GLOSSARY))

    with ko_csv_path.open("w", encoding="utf-8", newline="") as f:
        for k, _ in zh_rows:
            if k not in ko_map:
                raise RuntimeError(f"Missing KO key: {k}")
            val = str(ko_map[k]).replace("\r", "").replace("\n", "\\n").replace('"', '""')
            f.write(f'{k},"{val}"\n')

    subprocess.run([sys.executable, str(ROOT / "tools" / "apply_ja_translations.py")], check=True)

    # 4. Strict 4-language parity check
    maps = {
        lang: dict(csv.reader((ROOT / "Localization" / f"{lang}.csv").open(encoding="utf-8", newline="")))
        for lang in ("zh", "en", "ja", "ko")
    }
    counts = {l: len(m) for l, m in maps.items()}
    print("Final 4-lang key counts:", counts)
    assert len({tuple(m.keys()) for m in maps.values()}) == 1, "4-lang key set/order mismatch!"
    cjk_in_en = [k for k, v in maps["en"].items() if re.search(r"[\u4e00-\u9fff]", v)]
    assert not cjk_in_en, f"CJK in en.csv: {cjk_in_en[:5]}"
    print("24 CG chapters 4-language DeepSeek Flash sync & parity check 100% PASSED!")


if __name__ == "__main__":
    main()
