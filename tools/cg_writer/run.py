"""Build one whole scene request. Only --send makes two independent paid calls."""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SKILL = Path(os.getenv("GAME_DIALOGUE_SKILL", Path.home()/".agents/skills/game-dialogue-pipeline"))
sys.path[:0] = [str(HERE.parent), str(SKILL / "scripts")]
import build_cg_chapters as game
import run_writer as writer

MODEL = "google/gemini-4-argon"
CAP = 8000
SLOTS = ("A", "B")
SCENE = "maid_night_costume"


def read(p):
    return p.read_text(encoding="utf-8-sig").strip()


def save(p, text):
    p.write_bytes(text.encode("utf-8"))


def dump(p, value):
    save(p, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def chapter(scene=SCENE):
    cfg = json.loads(read(HERE / "chapters" / (scene + ".json")))
    if cfg["id"] != scene or cfg["route"] != "maid":
        raise ValueError("This adapter requires the maid route and a matching chapter ID")
    [(title, body)] = [(t, v) for k, t, v in game.chapters(ROOT) if k == scene]
    [sleep] = [s.strip() for s in body.splitlines() if s.startswith("**睡前**")]
    [caption] = [s.strip() for s in body.splitlines() if s.startswith("**图上 · 埃莉诺**")]
    first, second, third = cfg["frames"]
    if [second["key"], third["key"]] != [first["key"] + x for x in ("_2", "_3")]:
        raise ValueError("Unexpected frame sequence")
    return dict(cfg, title=title, sleep=sleep, caption=caption), body


def recorded_inputs(reference):
    """Verify a trial snapshot before changing a single part of its writer input."""
    spec = json.loads(read(reference/"request.json"))
    for key, filename in [("system", "system.md"), ("user", "user.md"), ("chapter", "chapter.json")]:
        if spec[key + "_sha256"] != digest(reference/filename):
            raise ValueError(f"Edited reference: {filename}")
    if (spec["model"], spec["max_output_tokens"], spec["api"], spec["writer_sha256"]) != (
            MODEL, CAP, "responses", digest(Path(writer.__file__))):
        raise ValueError("The reference uses other writer settings")
    cfg = json.loads(read(reference/"chapter.json"))
    return cfg, read(reference/"system.md"), read(reference/"user.md")


def current_cast_inputs(reference):
    """Use a day-58 cast card, leaving the stage notes, examples, art and format untouched."""
    cfg, system, user = recorded_inputs(reference)
    boundary = "\n\n【第四幕 · 旧约结清之后，侍从恋人】"
    original, sep, suffix = user.partition(boundary)
    if (not sep or cfg["id"] != SCENE or cfg["cast"] != "maid_cast.md" or
            [f["name"] for f in cfg["frames"]] != ["A6", "B15"] or
            not original.startswith("【出场人物档案")):
        raise ValueError("Expected the original two-frame day-58 cast and act boundary")
    cfg["cast"] = "maid_cast_act4.md"
    cfg["source_request_sha256"] = digest(reference/"request.json")
    card = read(HERE/"context"/cfg["cast"])
    return cfg, system, card + sep + suffix


def reduced_inputs(reference, count):
    """Reduce a recorded three-frame prompt, keeping its cast, act and writer settings."""
    if count not in (1, 2):
        raise ValueError("A reduced prompt needs one or two frames")
    cfg, system, user = recorded_inputs(reference)
    first, second, third = cfg["frames"]
    if (cfg["id"] != SCENE or system.count("**切图**") != 2 or
            "【三张图依次可见的事实，供走位用】" not in user):
        raise ValueError("Expected the three-frame costume trial")
    # Count-dependent wording also appears in the location card and theatre direction.
    user = user.split("【三张图依次可见的事实，供走位用】")[0]
    user = user.replace("打烊后今晚的三张画都在同一间当铺里。", "打烊后两人仍在这间当铺里。")
    cfg["frames"] = [first, second][:count]
    cfg["source_request_sha256"] = digest(reference/"request.json")
    user += "【画面参考，场景不冲突即可，不必逐句对图】\n" + "\n".join(
        f"图{i}　{f['description']}" for i, f in enumerate(cfg["frames"], 1))
    system = system.replace("切入 CG 2 后直接往下演", "合流后直接往下演")
    system = system.replace("任一路径到达图二的位置和情绪都应成立", "任一路径合流时的位置和情绪都应成立")
    start = system.index("两条路径继续同一个现场。")
    tail = system.index("顺序如下", start)
    cue = "合流首行切到图二。" if count == 2 else ""
    system = (system[:start] + "两条路径继续同一个现场。" + cue +
              "合流段写 16–22 行，不计标记，演到自然收尾。给看不见的部分留白，不解说画外动作。\n\n" +
              system[tail:]).split("**合流**\n")[0] + "**合流**\n"
    if count == 2:
        system += "**切图**　" + second["key"] + "\n"
    system += "<合流剧情>"
    stale = ["图三", "图3", "三张", third["key"], third["description"]]
    if count == 1:
        stale.extend(("图二", "图2", "CG 2", second["key"], second["description"]))
    if any(x in system + user for x in stale) or system.count("**切图**") != count - 1:
        raise ValueError("Leftover cue for a removed frame")
    return cfg, system, user


def prepare(out, scene=SCENE):
    cfg, _ = chapter(scene)
    _, second, third = cfg["frames"]
    prompts = HERE / "prompts"
    system = Template(read(prompts / "chapter.md")).substitute(
        window=read(prompts / "window_v54.md"), theatre=read(prompts / "theatre_v61.md"),
        sleep=cfg["sleep"], caption=cfg["caption"], key2=second["key"], key3=third["key"])
    brief = "\n".join(["【本晚】", cfg["brief"], "【三张图依次可见的事实，供走位用】"] +
                      [f"图{i}　{f['description']}" for i, f in enumerate(cfg["frames"], 1)])
    user = "\n\n".join((read(HERE/"context"/cfg["cast"]), read(HERE/"context"/cfg["act"]),
                        read(writer.PROMPTS_DIR/"human_fewshot_pack_v54.md"), brief))
    return store_request(out, cfg, system, user)


def store_request(out, cfg, system, user):
    scene = cfg["id"]
    hashes = {f["name"]: digest(ROOT/f["path"]) for f in cfg["frames"]}
    if "images_sha256" in cfg and any(cfg["images_sha256"][k] != v for k, v in hashes.items()):
        raise ValueError("Artwork changed since the reference run")
    cfg["images_sha256"] = hashes
    out.mkdir(exist_ok=False, parents=True)
    dump(out/"chapter.json", cfg)
    save(out/"system.md", system)
    save(out/"user.md", user)
    spec = dict(model=MODEL, max_output_tokens=CAP, api="responses", skill="game-dialogue-pipeline",
                scene=scene, system_sha256=digest(out/"system.md"), user_sha256=digest(out/"user.md"),
                chapter_sha256=digest(out/"chapter.json"), writer_sha256=digest(Path(writer.__file__)),
                slots=list(SLOTS), retries=0)
    dump(out/"request.json", spec)
    print(scene, MODEL, "chars", len(system), len(user), "request", digest(out/"request.json")[:12])
    return system, user


def draw(out, slot, inputs, client_factory=writer.build_client):
    """Use the skill's Responses parameters directly, avoiding both layers of retries."""
    if slot not in SLOTS:
        raise ValueError(slot)
    dst = out / slot
    dst.mkdir()
    system, user = inputs
    call = dict(slot=slot, request_sha256=digest(out/"request.json"), requests=0, status="prepared")
    start = time.monotonic()
    try:
        with client_factory().with_options(max_retries=0) as client:
            if str(client.base_url).rstrip("/") != writer.DEFAULT_BASE_URL.rstrip("/"):
                raise ValueError("Unexpected provider")
            call.update(requests=1, status="submitted")
            dump(dst/"call.json", call)
            with (dst/"raw.txt").open("xb") as raw, client.responses.create(
                model=MODEL, instructions=system, input=user, max_output_tokens=CAP, stream=True
            ) as events:
                for event in events:
                    if event.type == "response.output_text.delta":
                        raw.write(event.delta.encode("utf-8"))
                        raw.flush()
                    elif event.type in ("response.completed", "response.incomplete", "response.failed"):
                        result = event.response.model_dump()
                        usage = result.get("usage") or {}
                        call.update(status=result.get("status") or event.type.split(".")[-1],
                                    returned_model=result.get("model"),
                                    usage={k: usage[k] for k in ("input_tokens", "output_tokens",
                                           "total_tokens", "cost") if usage.get(k) is not None})
        raw = read(dst/"raw.txt")
        if call["status"] != "completed" or not raw:
            raise ValueError("Incomplete response")
        cleaned = writer.spot_clean(raw)
        save(dst/"clean.txt", cleaned)
        call.update(raw_sha256=digest(dst/"raw.txt"), spot_clean_changed=cleaned != raw)
    except Exception as exc:
        call["error_type"] = type(exc).__name__
        call["http_code"] = getattr(exc, "status_code", None)
    finally:
        call["seconds"] = round(time.monotonic() - start, 2)
        dump(dst/"call.json", call)
        print(json.dumps(call), flush=True)
    return "error_type" not in call


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, type=Path, help="New directory, never reused")
    ap.add_argument("--scene", default=SCENE)
    ap.add_argument("--reference", type=Path, help="Recorded inputs for a controlled comparison")
    variants = ap.add_mutually_exclusive_group()
    variants.add_argument("--anchors", type=int, choices=(1, 2), help="Retain the first N frames of --reference")
    variants.add_argument("--current-cast", action="store_true", help="Update only the cast of the 2-frame trial")
    ap.add_argument("--send", action="store_true", help="Pay for exactly one full draw per slot")
    args = ap.parse_args()
    if bool(args.anchors or args.current_cast) != bool(args.reference) or (args.reference and args.scene != SCENE):
        ap.error("Use --reference with either --anchors or --current-cast for the costume scene")
    if args.current_cast:
        inputs = store_request(args.out, *current_cast_inputs(args.reference))
    elif args.anchors:
        inputs = store_request(args.out, *reduced_inputs(args.reference, args.anchors))
    else:
        inputs = prepare(args.out, args.scene)
    if args.send:
        results = [draw(args.out, slot, inputs) for slot in SLOTS]
        if not all(results):
            raise SystemExit("Incomplete pair. Inspect call.json and any partial text offline.")


if __name__ == "__main__":
    main()
