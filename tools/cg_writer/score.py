"""Offline evaluation. Scores reflect the script as written, including both player choices."""
import argparse
import json
import re
from pathlib import Path

from run import SKILL, ROOT, SLOTS, game, chapter, read, save, digest, dump, writer
import eval_p5 as ep
import eval_gauge_p4 as p4

P4_HASH = "c0651b5cfd3f501b61ad726961d339022411b626f709fb5e760a05578c250fff"
VIEWS = ("window", "theatre", "pathA", "pathB")
SEP = "　"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def game_lines(source):
    """Wrap overlong spoken rows in a separate game copy. Do not change the scored input."""
    result, changes = [], []
    for line_no, line in enumerate(source.splitlines(), 1):
        who, sep, speech = line.partition(SEP)
        if sep and who in {"旁白", "埃莉诺", "店主"} and len(speech) > 32:
            parts = []
            while len(speech) > 32:
                cut = max((i+1 for i, ch in enumerate(speech[:32]) if ch in "，。！？、…；"), default=0)
                require(cut, f"cannot wrap line {line_no} safely")
                parts.append(speech[:cut])
                speech = speech[cut:]
            parts.append(speech)
            changes.append({"source_line": line_no, "parts": list(map(len, parts))})
            result.extend(who + SEP + part for part in parts)
        else:
            result.append(line)
    return "\n".join(result), changes


def normalize(text, cfg, official=False):
    lines = [s.strip() for s in text.splitlines() if s.strip() and not (official and s.startswith(">"))]
    require(lines and lines[0] == cfg["sleep"], "missing or changed bedtime")
    require(lines.count(cfg["caption"]) == 1, "missing or changed caption")
    marks = [s.split("**")[1] for s in lines if s.startswith("**")]
    expect = ["睡前", "图上 · 埃莉诺", "CG后", "选1", "选2", "合流"]
    frames = len(cfg["frames"])
    require(1 <= frames <= 3, "unsupported frame count")
    allowed = range(3) if official else (frames - 1,)
    require(any(marks == expect + ["切图"] * n for n in allowed), "incorrect markers " + repr(marks))
    pos = lines.index(cfg["caption"])
    require(lines[pos+1] == "**CG后**" and "**合流**" in lines, "missing section")
    require(all(s.startswith(("**", "店主　", "埃莉诺　", "旁白　")) for s in lines), "unrecognized line")
    normalized = "\n\n".join(lines)
    scene = game.parse(cfg["id"], cfg["title"], normalized)
    post = scene["post_merge"]
    choices = scene["post_choices"]
    require(len(choices) == 2 and choices[0]["label"] != choices[1]["label"], "invalid choices")
    require(scene["caption"] == cfg["caption"].split(SEP, 1)[1], "caption mismatch")
    require(len(lines) == 4 + len(scene["intro"]) + len(scene["post_cg"]) +
            sum(1 + len(x["reply"]) for x in choices) + len(post), "game parser lost a line")
    if not official:
        keys = ["切图　" + f["key"] for f in cfg["frames"][1:]]
        require(post and [l for l in post if l.startswith("切图　")] == keys, "wrong frame order")
        cuts = [post.index(k) for k in keys]
        require(not cuts or (cuts[0] == 0 and all(b-a > 1 for a, b in zip(cuts, cuts[1:] + [len(post)]))),
                "misplaced cue or empty shot")
    return normalized, scene


def views(text, cfg):
    pre, post = text.split(cfg["caption"])
    w = pre.strip().split("\n", 1)[1].strip()
    t = post.strip()
    common, rest = t.split("**选1**")
    first, rest = rest.split("**选2**")
    second, merge = rest.split("**合流**")
    result = dict(window=w, theatre=t)
    for field, branch in zip(VIEWS[2:], [first, second]):
        result[field] = (w + "\n埃莉诺　" + cfg["caption"].split(SEP, 1)[1] + "\n" + common +
                         "店主　" + branch.strip() + "\n**合流**\n" + merge)
    return result


def metrics(engine, cfg, texts):
    result = {}
    for key, text in texts.items():
        records, meta = ep.parse_script_text(text)
        count = sum(1 for s in text.splitlines() if s.strip() and not
                    s.startswith(("**CG后**", "**合流**", "**切图**")))
        require(len(records) == count, f"evaluator lost a line in {key}")
        dialogue = [r for r in records if r[2].lower() not in ep.NARRATOR_ALIASES]
        parts = engine.score_records(dialogue, route=cfg["route"])
        m = ep.score_p5_scene(engine, records, route=cfg["route"],
                              mode="window" if key == "window" else "cg-theatre",
                              forbidden_words=cfg["forbidden"], max_total_lines=48 if key in VIEWS[:2] else None,
                              choice_labels=meta["choice_labels"])
        m.update(dlg_cjk=parts["track1"]["n_cjk"], dlg_low_confidence=parts["low_conf"],
                 dialogue_lines=len(dialogue), questions=sum("？" in t for _, _, _, t in dialogue),
                 at_most_5=sum(len(ep.CJK.findall(t)) <= 5 for _, _, _, t in dialogue))
        result[key] = m
    return result


def review(scene, cfg):
    """Prompt compliance and visible details are separate from the frozen score."""
    checks = {}
    parts = scene["post_merge"]
    cuts = [i for i, line in enumerate(parts) if line.startswith("切图　")]
    lengths = [len(scene["intro"]), len(scene["post_cg"]),
               *(len(c["reply"]) for c in scene["post_choices"]), len(parts)-len(cuts)]
    checks["counts"] = dict(zip(("window", "cg1", "choice1", "choice2", "merge"), lengths))
    for i, (a, b) in enumerate(zip(cuts, cuts[1:] + [len(parts)]), 2):
        checks["counts"][f"cg{i}"] = b-a-1
    checks["length_warnings"] = [f"{key}={value} outside {lo}..{hi}"
        for (key, value), (lo, hi) in zip(checks["counts"].items(), [(26,34),(5,8),(3,5),(3,5),(16,22)])
        if not lo <= value <= hi]
    checks["look_again"] = []
    for n, c in enumerate(scene["post_choices"], 1):
        early = scene["post_cg"] + [c["label"]] + c["reply"]
        if cuts and any(re.search(r"耳|头箍|发箍", s) and re.search(r"摘|取下|拿掉|抽了出来|取了下来|放好", s)
                        for s in early):
            checks["look_again"].append(f"选{n}在图二之前疑似摘除配件，核对兔耳是否仍在")
        if re.search(r"替她|帮她|让她|把她|扶住她|走到她|捏住她|摸她", c["label"]):
            checks["look_again"].append(f"选{n}疑似动作指令，核对是否为店主口语")
        for line in scene["intro"] + early + parts:
            if any(w in line for w in cfg["review_terms"]):
                if line not in checks["look_again"]:
                    checks["look_again"].append(line)
    if cuts:
        if any(re.search(r"耳|头箍|发箍", s) and re.search(r"摘|取下|拿掉|取了下来", s)
               for s in parts[1:4]):
            checks["look_again"].append("图二刚切入就摘了发箍，核对画面与动作的先后")
        checks["branch_to_b15_review"] = "逐支对照图二，留意头饰、站姿和转身时机"
    if len(cuts) == 2:
        checks["c1_review"] = "人工核对图三画外留白，台词与旁白是否提前揭示结果"
    return checks


def compare(sample, old):
    delta = {v: round(sample[v]["p4_dlg"] - old[v]["p4_dlg"], 3) for v in VIEWS}
    return {"p4_deltas": delta, "p4_veto": [v for v in VIEWS if delta[v] <= -0.100],
            "pareto": {v: ep.check_pareto_replace_gate(sample[v], old[v]) for v in VIEWS[:2]},
            "failed_p5": [v for v in VIEWS if not sample[v]["passed_gate"]]}


def score(out, verify_archive=False):
    inputs = out/"inputs" if verify_archive else out
    cfg = json.loads(read(inputs/"chapter.json"))
    request = json.loads(read(inputs/"request.json"))
    for key, filename in [("chapter", "chapter.json"), ("system", "system.md"), ("user", "user.md")]:
        require(digest(inputs/filename) == request[key+"_sha256"], f"changed {filename}")
    for f in cfg["frames"]:
        files = ([out/k/"Textures/Items"/(f["key"]+".png") for k in SLOTS]
                 if verify_archive and "source_request_sha256" not in cfg
                 else [ROOT/f["path"]])
        require(all(digest(p) == cfg["images_sha256"][f["name"]] for p in files), "changed artwork")
    resource = SKILL/"resources/p4_frozen_v3.json"
    require(digest(resource) == P4_HASH, "unexpected frozen P4 weights")
    engine = ep.get_frozen_p4_engine()
    original = read(inputs/"old.md") if verify_archive else chapter(cfg["id"])[1]
    old, _ = normalize(original, cfg, True)
    report = {"request": request, "calls": {}, "frozen_p4": P4_HASH, "route": cfg["route"],
              "scripts": {p.name: digest(p) for p in (Path(ep.__file__), Path(p4.__file__))},
              "metrics": {"old": metrics(engine, cfg, views(old, cfg))}, "compare": {}, "review": {}}
    if not verify_archive:
        save(out/"old.md", old)
    errors = {}
    for slot in SLOTS:
        d = out / slot
        try:
            call = json.loads(read(d/"call.json"))
            report["calls"][slot] = call
            raw = d/("主笔原稿.txt" if verify_archive else "raw.txt")
            require(call["requests"] == 1 and call["status"] == "completed" and call["slot"] == slot
                    and call["request_sha256"] == digest(inputs/"request.json")
                    and call["raw_sha256"] == digest(raw), f"invalid draw {slot}")
            clean = writer.spot_clean(read(raw))
            if not verify_archive:
                require(read(d/"clean.txt") == clean, "unexpected edits after draw")
            for tag, source in [(slot, read(raw)), (slot+"_clean", clean)]:
                game_text, wrapped = game_lines(source)
                text, scene = normalize(game_text, cfg)
                if tag == slot:
                    if not verify_archive:
                        save(d/"script.md", text+"\n")
                    report["review"][slot] = review(scene, cfg)
                    if wrapped:
                        report["review"][slot]["game_only_wraps"] = wrapped
                        report["review"][slot]["counts_basis"] = "game_copy"
                m = metrics(engine, cfg, views(source, cfg))
                report["metrics"][tag] = m
                report["compare"][tag] = compare(m, report["metrics"]["old"])
        except (AssertionError, KeyError, ValueError, OSError, IndexError) as exc:
            errors[slot] = repr(exc)
    report["errors"] = errors
    if not verify_archive:
        dump(out/"scores.json", report)
    for slot, sample in report["metrics"].items():
        print(slot, "  ".join(f"{v} {m['p4_dlg']:.3f}/{m['p5']:.3f} ({m['dlg_cjk']})" for v,m in sample.items()))
    if errors:
        raise ValueError(errors)
    if verify_archive:
        expected = json.loads(read(out/"scores.json"))
        for key in ("scripts", "request", "calls", "metrics", "compare", "frozen_p4", "route"):
            require(report[key] == expected[key], "archive differs in " + key)
        print("PASS: frozen scripts, both requests, raw texts, images, metrics and gates match")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--verify-archive", action="store_true",
                        help="Read only and re-score a packaged trial using its recorded baseline")
    args = parser.parse_args()
    score(args.out, args.verify_archive)
