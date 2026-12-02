#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static checks that do not require launching the game."""

from __future__ import annotations

import csv
import glob
import json
import os
import re
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_csv(name: str) -> dict:
    path = os.path.join(ROOT, "Localization", name + ".csv")
    out = {}
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.reader(f):
            if len(row) >= 2:
                out[row[0]] = row[1]
    return out


def main() -> int:
    errors = []
    zh = read_csv("zh")
    en = read_csv("en")

    source = ""
    for path in glob.glob(os.path.join(ROOT, "src", "*.cs")):
        with open(path, encoding="utf-8") as f:
            source += f.read()

    keys = set(re.findall(r'L\.Get\("([^"]+)"', source))
    keys.update(re.findall(r'Prompt\("([^"]+)"', source))
    # Prefixes concatenated with project numbers are verified through maid_ui.
    keys={k for k in keys if not k.endswith('_')}
    missing_zh = sorted(k for k in keys if k not in zh)
    if missing_zh:
        errors.append("Missing zh keys: " + ", ".join(missing_zh))

    with open(os.path.join(ROOT, "Content", "story_v06.json"), encoding="utf-8") as f:
        content = json.load(f)
    content_keys = []
    content_blocks = set()
    for ch in content["chapters"]:
        for b in ch["blocks"]:
            content_blocks.add(b["id"])
            for i in range(1, len(b["lines"]) + 1):
                content_keys.append("er_v06_" + b["id"].replace(".", "_") + f"_{i:02d}")

    missing_content = sorted(k for k in content_keys if k not in zh)
    if missing_content:
        errors.append("Missing zh content keys: " + ", ".join(missing_content[:20]))

    used_blocks = set(re.findall(r'StoryV06Content\.B_[A-Z0-9_]+', source))
    # Constants are declared in the generated file; check that each used constant
    # maps to a block in the parsed source.
    gen = open(os.path.join(ROOT, "src", "StoryV06Content.g.cs"), encoding="utf-8").read()
    const_map = dict(re.findall(r'public const string (B_[A-Z0-9_]+) = "([^"]+)";', gen))
    for const in re.findall(r'StoryV06Content\.(B_[A-Z0-9_]+)', source):
        block = const_map.get(const)
        if block is None:
            errors.append("Unknown block constant used: " + const)
        elif block not in content_blocks:
            errors.append("Block constant has no source block: " + const + " -> " + block)

    missing_en_content = sorted(k for k in content_keys if k not in en)
    missing_en_code = sorted(k for k in keys if k not in en)
    if missing_en_content:
        errors.append("Missing en content keys: " + ", ".join(missing_en_content[:20]))
    if missing_en_code:
        errors.append("Missing en code keys: " + ", ".join(missing_en_code[:20]))
    maid_path=os.path.join(ROOT,'Content','maid_v05.json')
    if os.path.exists(maid_path):
        shared={'m11_b001','m11_b002','m11_b003','m11_b004','m23_b006','world_b003'}
        maid=json.load(open(maid_path,encoding='utf-8'))
        maid['blocks']=[b for b in maid['blocks'] if b['id'] in shared]
        blocks={b['id']:b for b in maid['blocks']}
        translations={}
        for path in glob.glob(os.path.join(ROOT,'Content','maid_v05_en_part*.json')):
            translations.update(json.load(open(path,encoding='utf-8')))
        for bid,b in blocks.items():
            if len(translations.get(bid,[]))!=len(b['lines']):errors.append('Maid translation mismatch: '+bid)
            for i,line in enumerate(b['lines'],1):
                key=f'er_maid_{bid}_{i:02d}'
                if not zh.get(key) or not en.get(key):errors.append('Missing maid line: '+key)
                elif re.search(r'[\u4e00-\u9fff]',en[key]):errors.append('Untranslated English: '+key)
        for bid in set(re.findall(r'"((?:m\d+|legacy|wait|daily|tragic|exit|ending|world|interaction|gala|choicefix)_b\d{3})"',source)):
            if bid not in blocks:errors.append('Unknown maid block: '+bid)
        ui=json.load(open(os.path.join(ROOT,'Content','maid_ui.json'),encoding='utf-8'))
        business_path=os.path.join(ROOT,'Content','business_ui.json')
        if os.path.exists(business_path):ui.update(json.load(open(business_path,encoding='utf-8')))
        dividend_path=os.path.join(ROOT,'Content','dividend_ui.json')
        if os.path.exists(dividend_path):ui.update(json.load(open(dividend_path,encoding='utf-8')))
        scav_path=os.path.join(ROOT,'Content','scav_ui.json')
        if os.path.exists(scav_path):ui.update(json.load(open(scav_path,encoding='utf-8')))
        discount_path=os.path.join(ROOT,'Content','project_discount_ui.json')
        if os.path.exists(discount_path):ui.update(json.load(open(discount_path,encoding='utf-8')))
        interaction_ui_path=os.path.join(ROOT,'Content','interaction_ui.json')
        if os.path.exists(interaction_ui_path):ui.update(json.load(open(interaction_ui_path,encoding='utf-8')))
        choice_ui_path=os.path.join(ROOT,'Content','relationship_choice_ui.json')
        if os.path.exists(choice_ui_path):ui.update(json.load(open(choice_ui_path,encoding='utf-8')))
        for key,pair in ui.items():
            if set(re.findall(r'\{\d+\}',pair[0]))!=set(re.findall(r'\{\d+\}',pair[1])):errors.append('Placeholder mismatch: '+key)
        print(f"maid blocks: {len(blocks)}, lines: {sum(len(b['lines']) for b in blocks.values())}, UI: {len(ui)}")
    # Dual source, generated table and every literal/dynamic runtime reference.
    dual=json.load(open(os.path.join(ROOT,'Content','dual_romance_v04.json'),encoding='utf-8'))
    dual_blocks={}
    choices={}
    speakers={'Player','Eleanor','Lydia','Mother','Uncle','Thug','Officer','News','SecurityNotice','UpperBuyer','Narrator','SEC'}
    for scene in dual['scenes']:
        for b in scene['blocks']:
            if b['id'] in dual_blocks:errors.append('Duplicate dual block: '+b['id'])
            dual_blocks[b['id']]=b
            for i,line in enumerate(b['lines'],1):
                key=f"er_dual_{b['id']}_{i:02d}"
                if line.get('speaker') not in speakers:errors.append('Unknown dual speaker: '+key)
                if not line.get('text') or not line.get('en'):errors.append('Incomplete dual translation: '+key)
                if zh.get(key)!=line.get('text') or en.get(key)!=line.get('en'):errors.append('Stale dual generation: '+key)
                if re.search(r'[\u4e00-\u9fff]',line.get('en','')):errors.append('Untranslated dual English: '+key)
        for c in scene.get('choices',[]):choices[c['id']]=c
    # Match literals inside calls rather than assuming a particular block prefix.
    for call in re.findall(r'DualText\.(?:Build|Append|Plain|BuildBackup)\((.*?)\)',source,re.S):
        for bid in re.findall(r'"([^"\n]+)"',call):
            if bid in {'dr_daily_','_open'}:continue  # complete dynamic set checked below
            if bid not in dual_blocks:errors.append('Unknown dual block reference: '+bid)
    for cid in re.findall(r'DualText\.Choice\("([^"\n]+)"',source):
        if cid not in choices:errors.append('Unknown dual choice: '+cid)
    v2_ids=[f"dv{i:02d}" for i in range(1,14)]
    if [s.get('id') for s in dual['scenes'] if str(s.get('id','')).startswith('dv')] != v2_ids:
        errors.append('Harem v2 scenes must be present in dv01-dv13 order')
    for bid in set(re.findall(r'"(dv\d+_b\d+)"',source)):
        if bid not in dual_blocks:errors.append('Unknown harem v2 block: '+bid)
    for i in range(1,8):
        if f'dr_daily_{i}_open' not in dual_blocks:errors.append('Missing confirmed daily')
    dualgen=open(os.path.join(ROOT,'src','DualContent.g.cs'),encoding='utf8').read()
    generated=set(re.findall(r'\{"([^"\n]+)",new\[\]',dualgen))
    if generated!=set(dual_blocks):errors.append('Dual generated block set differs from source')
    dualui=json.load(open(os.path.join(ROOT,'Content','dual_ui.json'),encoding='utf8'))
    for k,pair in dualui.items():
        if not all(pair) or zh.get(k)!=pair[0] or en.get(k)!=pair[1]:errors.append('Stale dual UI: '+k)
        if set(re.findall(r'\{\d+\}',pair[0]))!=set(re.findall(r'\{\d+\}',pair[1])):errors.append('Dual placeholder mismatch: '+k)
    items=open(os.path.join(ROOT,'src','Items.cs'),encoding='utf8').read()
    for const in ('PlaqueItemId','PatronItemId','GratitudeItemId'):
        if not re.search(r'directory\.Add\(ModConstants\.'+const,items):errors.append('Missing ornament factory: '+const)
    for forbidden in ('dr05_defer','dr02_hold_plaque','dr07_book','dr07_decline'):
        if forbidden in choices:errors.append('Retired dual choice registered: '+forbidden)
    print(f"dual blocks: {len(dual_blocks)}, choices: {len(choices)} (source/generated/bilingual checked)")

    # Solo-romance source, generated table and runtime references.
    love_blocks = {}
    love_choices = {}
    love_speakers = {'Player', 'Eleanor', 'Sophia', 'Lydia', 'Resident', 'Narrator', 'SEC'}
    love_files = ('love_romance_v01.json', 'love_romance_v02.json', 'love_romance_v03.json')
    for love_name in love_files:
        love_path = os.path.join(ROOT, 'Content', love_name)
        if not os.path.exists(love_path):
            continue
        love = json.load(open(love_path, encoding='utf-8'))
        for scene in love['scenes']:
            for b in scene['blocks']:
                if b['id'] in love_blocks:
                    errors.append('Duplicate love block: ' + b['id'])
                love_blocks[b['id']] = b
                for i, line in enumerate(b['lines'], 1):
                    key = f"er_love_{b['id']}_{i:02d}"
                    if line.get('speaker') not in love_speakers:
                        errors.append('Unknown love speaker: ' + key)
                    if not line.get('text') or not line.get('en'):
                        errors.append('Incomplete love translation: ' + key)
                    if zh.get(key) != line.get('text') or en.get(key) != line.get('en'):
                        errors.append('Stale love generation: ' + key)
                    if re.search(r'[\u4e00-\u9fff]', line.get('en', '')):
                        errors.append('Untranslated love English: ' + key)
            for c in scene.get('choices', []):
                love_choices[c['id']] = c
    if love_blocks:
        for call in re.findall(r'LoveText\.(?:Build|Append)\((.*?)\)', source, re.S):
            for bid in re.findall(r'"([^"\n]+)"', call):
                if bid not in love_blocks:
                    errors.append('Unknown love block reference: ' + bid)
        for cid in re.findall(r'(?<!For)Choice\("([^"\n]+)"', source):
            if cid.startswith(('la1_', 'la2_', 'la3_')) and cid not in love_choices:
                errors.append('Unknown love choice: ' + cid)
        lovegen = open(os.path.join(ROOT, 'src', 'LoveContent.g.cs'), encoding='utf8').read()
        generated = set(re.findall(r'\{"([^"\n]+)",new\[\]', lovegen))
        if generated != set(love_blocks):
            errors.append('Love generated block set differs from source')
        loveui = json.load(open(os.path.join(ROOT, 'Content', 'love_ui.json'), encoding='utf8'))
        for k, pair in loveui.items():
            if not all(pair) or zh.get(k) != pair[0] or en.get(k) != pair[1]:
                errors.append('Stale love UI: ' + k)
        print(f"love blocks: {len(love_blocks)}, choices: {len(love_choices)} (source/generated/bilingual checked)")

    post_daily_path = os.path.join(ROOT, 'Content', 'post_ending_daily_v1.json')
    if os.path.exists(post_daily_path):
        pd = json.load(open(post_daily_path, encoding='utf-8'))
        pd_ids = []
        pd_speakers = {'Player', 'Eleanor', 'Narrator'}
        for sc in pd.get('scenes', []):
            sid = sc['id']
            pd_ids.append(sid)
            for i, line in enumerate(sc.get('lines', []), 1):
                key = f"er_postdaily_{sid}_{i:02d}"
                if line.get('speaker') not in pd_speakers:
                    errors.append('Unknown post-daily speaker: ' + key)
                if not line.get('text') or not line.get('en'):
                    errors.append('Incomplete post-daily translation: ' + key)
                if zh.get(key) != line.get('text') or en.get(key) != line.get('en'):
                    errors.append('Stale post-daily generation: ' + key)
                if re.search(r'[\u4e00-\u9fff]', line.get('en', '')):
                    errors.append('Untranslated post-daily English: ' + key)
        pdgen = open(os.path.join(ROOT, 'src', 'PostEndingDailyContent.g.cs'), encoding='utf-8').read()
        pd_gen_ids = set(re.findall(r'\{"([^"\n]+)", new\[\] \{new Line', pdgen))
        if pd_gen_ids != set(pd_ids):
            errors.append('Post-ending daily generated scene set differs from source')
        print(f"post-ending daily scenes: {len(pd_ids)} (source/generated/bilingual checked)")

    from build_cg_chapters import chapters as cg_chapters, parse as cg_parse, NATIVE as cg_native, extract_localization as cg_extract
    cg_items = [cg_parse(i, t, s) for i, t, s in cg_chapters() if i not in cg_native]
    cg_zh, _ = cg_extract(cg_items)
    cg_en_path = os.path.join(ROOT, 'Content', 'cg_chapters_en.json')
    if not os.path.exists(cg_en_path):
        errors.append('Missing Content/cg_chapters_en.json')
    else:
        cg_en = json.load(open(cg_en_path, encoding='utf-8'))
        for key, text_zh in cg_zh.items():
            norm_zh = text_zh.replace('\r', '').replace('\n', '\\n')
            if zh.get(key) != norm_zh:
                errors.append('Stale CG chapter zh: ' + key)
            text_en = cg_en.get(key, '')
            if not text_en:
                errors.append('Missing CG chapter en: ' + key)
            else:
                norm_en = text_en.replace('\r', '').replace('\n', '\\n')
                if en.get(key) != norm_en:
                    errors.append('Stale CG chapter en: ' + key)
                if re.search(r'[\u4e00-\u9fff]', text_en):
                    errors.append('Untranslated CG chapter English: ' + key)
        print(f"cg chapters: {len(cg_items)}, keys: {len(cg_zh)} (source/generated/bilingual checked)")

    # Manifest TMP font safety: ModUIManager passes Name/Description to ScriptFontSwap.FontForText,
    # where any Hangul/Kana switches the whole box to koreanFont/japaneseFont and turns Simplified Chinese into □.
    manifest_path = os.path.join(ROOT, "manifest.xml")
    if os.path.exists(manifest_path):
        manifest_text = open(manifest_path, encoding="utf-8").read()
        for tag in ("Name", "Description"):
            m = re.search(rf"<{tag}>(.*?)</{tag}>", manifest_text, re.S)
            if not m:
                continue
            body = m.group(1)
            bad_chars = []
            for ch in body:
                if ("\uac00" <= ch <= "\ud7af") or ("\u1100" <= ch <= "\u11ff") or ("\u3130" <= ch <= "\u318f"):
                    bad_chars.append(f"{ch}(Hangul)")
                elif ("\u3040" <= ch <= "\u30ff") or ("\u31f0" <= ch <= "\u31ff"):
                    bad_chars.append(f"{ch}(Kana)")
                elif ord(ch) > 127:
                    try:
                        ch.encode("gb2312")
                    except UnicodeEncodeError:
                        bad_chars.append(f"{ch}(non-GB2312)")
            if bad_chars:
                errors.append(f"manifest.xml <{tag}> contains characters that break ScriptFontSwap/TMP font: " + ", ".join(dict.fromkeys(bad_chars)))

    print(f"zh keys: {len(zh)}")
    print(f"en keys: {len(en)} (missing {len(missing_en_content)} content keys, {len(missing_en_code)} code keys)")
    print(f"content blocks: {len(content_blocks)}")
    print(f"content lines: {len(content_keys)}")
    print(f"code L.Get keys: {len(keys)}")

    from check_maid_v2 import main as check_maid_v2
    if check_maid_v2(Path(ROOT)) != 0:
        errors.append("maid v2 scene graph check failed")
    from check_revolution_v2 import main as check_revolution_v2
    if check_revolution_v2(Path(ROOT)) != 0:
        errors.append("revolution v2 scene graph check failed")

    if errors:
        for e in errors:
            print("ERROR:", e)
        return 1
    print("OK: no missing zh/en keys or invalid block references.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
