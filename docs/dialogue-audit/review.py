"""离线通读样本，按中文键复现审稿窗口。只读，不连接模型，不改稿。
这是人工维护的常规分支顺序，不模拟 Unity 的客队、好感、经济、读档或动态改期。
前段固定走满手镯前置，普通世界状态。--deal 只替换入线后的交易结果。
"""
import argparse
import csv
import json
import re
from pathlib import Path
import sys
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[2]
ROUTES = ("E1", "E3", "E4", "E9")
DEALS = ("fair", "favor", "hard", "none")

# 这里只挑几种可能的同义表达做召回。命中不扣分，缺席也不代表没有复用。
LENSES = {
    "交代价钱": r"实价|实算|照实.{0,4}算|抹.{0,3}零|别.{0,13}少收|照买照算|老价钱|算清楚点|按平常的价|数目?不对|明显少收|不准凑整|故意多给|不用你让",
    "给独处找理由": r"母亲今晚.{0,18}(?:不在|走廊|隔壁|街坊)",
    "替人揭短": r"也不知|那上回是谁|刚才在路上是谁|嘴上.{1,18}(?:自己|刚才)|在镜子前练",
    "先找旁人": r"巷口没人|巷子两头.{0,6}没人|没外人|人走远了|确认.{0,5}没人|也没旁人|街上没什么人影|熟客拐过街角",
    "让人伸手": r"(?:胳膊|左手|手腕|手)伸|胳膊.*布条|看你这纱布",
    "声明空手": r"不买|没带单子|没单子|没.*货。|不谈补给",
    "亲密场收尾": r"抱我进去|散架|散了架|抬手.{0,3}力气|一点力气都没",
}


def catalog():
    with (ROOT / "Localization/zh.csv").open(encoding="utf-8-sig", newline="") as src:
        result = {}
        reader = csv.reader(src)
        for key, text in reader:
            if key in result:
                raise ValueError("中文键重复 " + key)
            result[key] = (reader.line_num, text)
    return result


def sample(data, route, deal="fair", small=False, extra=True):
    """返回按序的 (场次, 键列表)。没有出现在样本的条件分支需单独核查。"""
    path = []
    n = DEALS.index(deal)
    un = deal == "none"

    @lru_cache(maxsize=None)
    def block(stem):
        # 只取直接子行，例如 _s0 和 _s0_sec 永远分开。切片按行号从零起算。
        pat = re.compile("er_" + re.escape(stem) + r"_(\d+)$")
        hits = sorted((int(m[1]), k) for k in data if (m := pat.fullmatch(k)))
        if not hits or [x for x, _ in hits] != list(range(1, len(hits) + 1)):
            raise ValueError("请核对缺失或不连续的台词块 " + stem)
        return [k for _, k in hits]

    def add(scene, *pieces):
        keys = []
        for item in pieces:
            if isinstance(item, list):
                keys.extend(item)
            elif item.startswith("="):
                keys.append("er_" + item[1:])
            else:
                keys.extend(block(item))
        if not keys or any(k not in data for k in keys):
            raise ValueError((scene, [k for k in keys if k not in data]))
        path.append((scene, keys))

    def cg(name):
        if not extra:
            return
        base = "cgchap_" + name + "_"
        items = []
        if "er_" + base + "bedtime" in data:
            items.append("=" + base + "bedtime")
        items.append(base + "intro")
        if "_trade_" in name:
            items.append(base + ("unsold" if un else "sold"))
            if "er_" + base + "after_trade_01" in data:
                items.append(base + "after_trade")
        items.extend(["=" + base + "caption", base + "post"])
        if name == "love_night_bathhouse":
            items.append(base + "post_c1")
        add(name, *items)

    def v2(name, *parts, trade=False, after=()):
        prefix = ("rev" if name.startswith("r") else "maid") + "_v2_v2_" + name + "_"
        selected = [prefix + part for part in parts]
        if trade:
            selected.append(prefix + "trade_" + str(n + 1))
        add("v2_" + name, *selected, *after)

    def d(num, *parts):
        name = f"dv{num:02}"
        add(name, *[p if p.startswith("=") else "dual_" + name + "_" + p for p in parts])

    # 共同章。举报后告知，给食物，公道交易。侍从补差，其他只按实价收。
    add("01", "v06_c01_n001", block("v06_c01_n003")[:3], "v06_c01_b003", "v06_c01_n004")
    add("02", "v06_c02_n001", "v06_c02_b003", block("v06_c02_n002")[1:6])
    add("03", "v06_c03_n001", "v06_c03_b003", block("v06_c03_n002")[:4],
        "v06_c03_n003", "v06_c03_n005")
    officer = block("v06_c04_n005")
    add("04", "v06_c04_n001", "v06_c04_n003", officer[:3], block("v06_c04_b003")[1:], officer[3:])
    add("05", "=line_warning_prompt", "v06_c04_n006", "v06_c04_n007", "v06_c04_n008")
    add("06", "v06_c05_n001", "v06_c05_n005", block("v06_c05_n002")[1:])
    add("07", "v06_c06_b101", "v06_c06_b003")
    if route == "E3":
        v2("a0c1", "s0", "s1", "trade_1")
    else:
        v2("a0c1", "s0", "c1_o2", after=("v06_c07_b006",))
    add("09", "v06_c08_b101", "v06_c08_b102")
    add("10", "v06_c09_n101", "v06_c09_n102", "v06_c09_n106")
    add("11a", "v06_c10_n201", "v06_c10_n202", "v06_c10_n205")
    add("11b", "v06_c10_n206", "v06_c10_n207")
    add("11c", "v06_c10_n209", "=prelude_buyback_wait", "v06_c10_n210", "v06_c10_n213")
    if route != "E3":
        add("12", "v06_c11_b001")
        add("13", "v06_c12_b001", "v06_c12_b003")
        add("14", "v06_c13_b001", "v06_c13_b003")
        if route == "E9":
            add("15", "v06_c14_b001", "v06_c14_b004")
        else:
            plan = block("v06_c14_b003")
            add("15", "v06_c14_b001", plan[:4], plan[5:], "v06_c14_b005", "v06_c14_b007", "v06_c14_b008")
            add("18", [k for i,k in enumerate(block("v06_c17_b101")) if i not in (7,10,18)])
            add("19", "v06_c18_b101")
            add("d01", *["dual_d01_b%03d" % i for i in (1,2,3,6,7,10,11 if route == "E4" else 12)])
    if route == "E1":
        add("20", "v06_c19_b101", "v06_c19_b102")
        suffix = ("discount" if n == 1 else "over" if n == 2 else deal)

        def love(act, visit, *parts, trade=True, after=()):
            seq = [f"love_la{act}_s{visit}_{part}" for part in parts]
            if trade:
                seq.append(f"love_la{act}_t{visit}_{suffix}")
            add(f"love_a{act}_0{visit}", *seq, *after)

        love(1,1,"pre","post_main","common")
        cg("love_night_book")
        love(1,2,"pre","post_main","common","research","handoff")
        add("love_a1_03","love_la1_s3")
        love(2,1,"pre","post_main",after=("love_la2_s1_common","=story_cg_love_water_cut_text"))
        love(2,2,"pre","post_main","common")
        cg("love_trade_wall")
        love(2,3,"pre","post_main","common")
        cg("love_night_supper")
        add("love_a3_01","love_la3_s1","love_la3_t1_"+suffix)
        cg("love_day_promenade")
        love(3,2,"pre","post")
        cg("love_trade_kiss")
        love(3,3,"pre",*(("c2_2","small_handoff") if small else ("post_main","common")))
        cg("love_night_stay")
        cg("love_night_bathhouse")
        add("love_a3_04","love_la3_s4_small" if small else "love_la3_s4","=cg_wedding_caption",
            "=ending_love_01","=ending_love_02_research_public","=ending_love_03")
    elif route == "E3":
        v2("a0c2","s0","s1",after=("=cg_signature_text","maid_v2_v2_a0c2_post_s0","maid_v2_v2_a0c2_post_s1"))
        for num in (1,2,3,4,5):
            v2(f"a1c{num}","s0",*(["s1"] if num == 3 else []),trade=num == 5)
        v2("apron_prep","s0",trade=True,after=("=cg_apron_text",))
        v2("a2c1","s0","c1_o1","s1",trade=True)
        cg("maid_trade_shopkeeper")
        v2("a2c2","s0","c2_o1","s1")
        cg("maid_stage_soundcheck")
        v2("wilde_intro","s0","c1_o1","s1")
        v2("p1_settled","s0",trade=True)
        cg("maid_trade_shutters")
        v2("a3c1","s0","s1",trade=True)
        v2("a3c2","s0","c2_o1","s1")
        v2("a3c3","s0")
        cg("maid_night_steps")
        v2("salon_buzz","s0","c1_o1","s1",trade=True)
        v2("a4c1","s0","s1")
        v2("a4c2","s0","s1")
        cg("maid_night_costume")
        v2("a4c3","reveal","s0","s1",after=("=story_cg_gala_text",))
        cg("maid_night_encore")
        v2("a4c4","s0",after=("=ending_maid_04","=ending_maid_01","=ending_maid_02","=ending_maid_03"))
    elif route == "E4":
        buy = ("t_fair","t_disc","t_over","t_none")[n]
        d(1,"b001","b004","shop",buy)
        cg("dual_trade_dice")
        d(2,"b001","b003")
        d(3,"b001","b003","snack",f"b00{4+n}")
        d(4,"b001","b004")
        d(5,"b001")
        d(6,"b001","b003")
        d(7,"b001")
        d(8,"b001","b004","=cg_dv08_text","b005",("t_fair","t_over","t_low","t_none")[n])
        d(9,"b001","b004")
        d(10,"b001","b004","=story_cg_date_text")
        d(11,"b001","b004","shop",buy)
        d(12,"b001","b004")
        d(13,"b001","b004","=cg_dv13_text","b005")
        for name in ("night_bath","trade_brooch","night_pool","night_fireworks","night_hotel"):
            cg("dual_" + name)
        add("dual_final_shop","=cg_shop_sign","=cg_shop_inside","=cg_shop_out","=cg_shop_caption")
        add("dr_daily_1","dual_dr_daily_1_open")
        add("dr_daily_2","dual_dr_daily_2_open","dual_dr_daily_2_shop","=dual_trade_close_"+("none" if un else "bought"))
        add("dr_daily_3","dual_dr_daily_3_open")
    elif route == "E9":
        v2("r1c1","s0","s1",trade=True)
        v2("r1c2","s0","s1",trade=True)
        v2("r2c1","s0",trade=True)
        v2("r2c2","s0","s1")
        cg("rev_trade_sill")
        cg("rev_trade_wrist")
        v2("r2c3","s0","s1")
        cg("rev_ride")
        v2("r3c1","s0","c1_o3","s1",after=("=story_cg_revolution_embrace_text","rev_v2_v2_r3c1_post_cg"))
        v2("r3c2","s0")
        cg("rev_night_departure")
        v2("r4c1","s0",trade=True)
        v2("r4c2","s0","s1",trade=True)
        v2("r4c3","s0","c1_o1","s1",trade=True)
        v2("r4c4","s0","s1",after=("=cg_reunion_text","rev_v2_v2_r4c4_post_cg"))
        cg("rev_night_jacket")
        cg("rev_night_barracks")
        add("rev_final_second_knock","=cg_knock_cue","=cg_knock_intro","=cg_knock_rail",
            "=cg_knock_farewell","=cg_knock_caption")
    if route != "E4":
        for i in range(1,5):
            name = {"E1":"love","E3":"maid","E9":"rev"}[route] + f"_daily_{i}"
            add(name,"postdaily_" + name)
    return path


def check(data):
    def require(cond, note):
        if not cond:
            raise ValueError(note)

    def source(file):
        return (ROOT / file).read_text(encoding="utf-8-sig")

    cg_ids = set(re.findall(r'new CgChapter\("(\w+)"', source("src/ChapterScripts.g.cs")))
    main = set()
    for name in ("love_romance_v01","love_romance_v02","love_romance_v03",
                 "maid_v2","revolution_v2","dual_romance_v04"):
        scenes = json.loads(source("Content/" + name + ".json"))["scenes"]
        main.update(s["id"] for s in scenes if not s["id"].startswith("dr_daily_"))
    seen, selected = set(), set()
    count = 0
    for route in ROUTES:
        for price in DEALS:
            for small in ((True,False) if route == "E1" else (False,)):
                path = sample(data, route, price, small)
                names = [s for s, _ in path]
                keys = [k for _, block in path for k in block]
                require(len(keys) == len(set(keys)), "样本内重取同一个键 " + route)
                require(("v2_r1c1" in names) == (route == "E9"), "革命军分线")
                require(("20" in names) == (route == "E1"), "告白分线")
                if route == "E1":
                    require(names.index("love_a1_01") < names.index("love_night_book")
                            < names.index("love_a1_03"), "看书窗口")
                    require(names.index("love_a3_03") < names.index("love_night_stay"), "留宿窗口")
                    require(("er_love_la3_s3_common_08" in keys) != small, "名单互斥")
                    require(("er_love_la3_s3_small_handoff_02" in keys) == small, "小婚礼")
                    require(sum(bool(re.fullmatch(r"er_love_la\d_t\d_\w+_01", k)) for k in keys) == 8, "八笔交易")
                if route == "E4":
                    require(names.index("dv05") == names.index("dv04") + 1, "当日追访")
                    require(names.index("dual_night_bath") < names.index("dual_night_pool")
                            < names.index("dual_night_fireworks"), "水疗池")
                if route == "E9":
                    require(names.index("v2_r2c3") < names.index("rev_ride"), "试车前置")
                    require(names.index("v2_r3c2") < names.index("rev_night_departure"), "出发前夜")
                if route == "E3":
                    require(names.index("v2_a3c3") < names.index("maid_night_steps"), "演出后")
                seen.update(names)
                selected.update(keys)
                count += 1
    require(not main - seen, "未放入样本的主线场次 " + str(main - seen))
    require(not cg_ids - seen, "未放入样本的插章 " + str(cg_ids - seen))
    scripts = "\n".join(source("src/" + f + ".g.cs") for f in
                        ("StoryV06Content","LoveContent","MaidV2Content","RevolutionV2Content",
                         "DualContent","ChapterScripts","PostEndingDailyContent"))
    generated = set(re.findall(r'\ber_\w+', scripts))
    missing = [k for k in selected if k.startswith(("er_v06_", "er_love_", "er_maid_v2_",
               "er_rev_v2_", "er_dual_d", "er_postdaily_", "er_cgchap_")) and k not in generated]
    require(not missing, "生成表无对应键 " + str(missing))
    print(f"样本结构通过 · {count} 组 · 分线场次 {len(main)} · 独立插章 {len(cg_ids)}"
          f" · 共引用 {len(selected)} 个不同中文键。仅查映射，不裁定文案或运行时可达性。")


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="核对样本结构与中文键")
    parser.add_argument("--route", choices=ROUTES)
    parser.add_argument("--deal", choices=DEALS, default="fair", help="分线交易按公道、让利、抬价或压价、未成交取样")
    parser.add_argument("--small", action="store_true", help="E1 只请家人与莉迪亚")
    parser.add_argument("--no-extra", action="store_true", help="对照阅读时拿掉独立插章")
    parser.add_argument("--text", action="store_true", help="输出样本正文和键")
    parser.add_argument("--grep", help="按正则找台词，保留场次顺序")
    args = parser.parse_args()
    if args.small and args.route != "E1":
        parser.error("--small 仅适用 --route E1")
    data = catalog()
    if args.check:
        check(data)
        if not args.route and not args.text and not args.grep:
            return
    pattern = re.compile(args.grep) if args.grep else None
    for route in ([args.route] if args.route else ROUTES):
        path = sample(data, route, args.deal, args.small, not args.no_extra)
        print(f"\n{route} / {args.deal} · 只读编辑样本，阶段内可变插章取一种排法")
        if args.text or pattern:
            for name, keys in path:
                for k in keys:
                    line, body = data[k]
                    if not pattern or pattern.search(body):
                        print(f"{name}  L{line}  {k}  {body}")
        else:
            for title, regex in LENSES.items():
                matches = []
                for name, keys in path:
                    lines = [str(data[k][0]) for k in keys if re.search(regex, data[k][1])]
                    if lines:
                        matches.append(name + " [" + ",".join(lines) + "]")
                if len(matches) >= 2:
                    print(title, " → ".join(matches))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cli()
