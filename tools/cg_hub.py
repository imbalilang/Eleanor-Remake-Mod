"""Read-only R18Hub -> local CG composition shortlist. Never copies media."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import sqlite3
import tempfile
import time

from PIL import Image

CONFIG = Path("J:/R18Hub/config/config.json")
CACHE = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "EleanorCG" / "references.sqlite"
# A conservative text filter only. Eligibility still requires visual review.
SKIP = re.compile(r"同人誌|同人志|漫画|マンガ|コミック|写真|真人|cosplay|コスプレ|3dcg|"
                  r"未成年|幼女|幼児|小学生|中学生|高校生|女子校|学園|校园|学生服|"
                  r"ロリ|ショタ|萝莉|正太|loli|shota|schoolgirl|underage|to love.ru|"
                  r"ブルアカ|blue.archive|シロコ|(?<![a-z])(?:jk|jc|js)(?![a-z])")
SOURCE = """
FROM works w CROSS JOIN files f ON f.work_id=w.id
WHERE w.category='image' AND w.subtype IN ('gallery','cg','illustration')
AND w.status IN ('inbox','cataloged') AND f.status='active'
AND f.kind='image' AND f.protected=0 AND f.ext IN ('jpg','jpeg','png','webp')
"""
FIELDS = "w.id,w.uid,w.subtype,w.title,coalesce(nullif(w.creator,''),w.artist,''),f.id,f.path,f.size"


def readonly(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("PRAGMA query_only=ON")
    return db


def build(db, source, cache):
    cache.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=cache.parent)
    os.close(fd)
    try:
        out = sqlite3.connect(name)
        try:
            with out:
                out.execute("CREATE TABLE origin(path, built)")
                out.execute("INSERT INTO origin VALUES (?,?)", (str(source), time.time()))
                out.execute("CREATE TABLE pictures(fid INTEGER PRIMARY KEY,wid,uid,kind,title,creator,path,bytes,terms)")
                db.execute("BEGIN")
                tags = dict(db.execute("SELECT work_id,group_concat(t.name,' ') FROM work_tags wt JOIN tags t ON t.id=wt.tag_id GROUP BY work_id"))
                def rows():
                    for wid, uid, kind, title, creator, fid, path, size in db.execute("SELECT " + FIELDS + SOURCE):
                        terms = ' '.join((path, title or '', creator, tags.get(wid,' '))).casefold()
                        if not SKIP.search(terms):
                            yield fid, wid, uid, kind, title, creator, path, size, terms
                out.executemany("INSERT INTO pictures VALUES (?,?,?,?,?,?,?,?,?)", rows())
                db.rollback()
                out.execute("CREATE INDEX by_work ON pictures(wid)")
                stats = list(out.execute("SELECT kind,count(distinct wid),count(*) FROM pictures GROUP BY kind"))
        finally:
            out.close()
        os.replace(name, cache)
        return stats
    finally:
        Path(name).unlink(missing_ok=True)



KEYWORDS = {
    "兔女郎": "兔女郎|バニー|bunny",
    "女仆": "女仆|女僕|メイド|maid",
    "共浴": "温泉|風呂|浴室|入浴|バスタブ|bathtub|bathroom",
    "接吻": "接吻|キス|kiss|親吻",
    "床": "ベッド|bedroom|寝室|床上",
    "按摩": "按摩|マッサージ|massage",
    "礼服": "礼服|ドレス|evening gown",
}


def inspect_file(path, width, aspect, digest=False):
    try:
        with Image.open(path) as image:
            if image.format not in ("JPEG","PNG","WEBP") or getattr(image,"is_animated",False):
                return
            w,h = image.size
            if image.getexif().get(274,1) in (5,6,7,8):
                w,h = h,w
            if w < width or w < aspect*h:
                return
            if digest:
                image.load()
        result = dict(path=path, width=w, height=h)
        if digest:
            with open(path,"rb") as stream:
                result["sha256"] = hashlib.file_digest(stream,"sha256").hexdigest()
        return result
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        return


def find(db, idx, args):
    conditions, params = [], []
    for key in args.words:
        words = [x.casefold() for x in KEYWORDS.get(key,key).split('|') if x.strip()]
        if not words:
            raise ValueError("Empty keyword")
        conditions.append("(" + " OR ".join(["instr(terms,?)"]*len(words)) + ")")
        params.extend(words)
    for col, value in [('wid',args.work), ('fid',args.file), ('kind',args.kind)]:
        if value is not None:
            conditions.append(col+"=?")
            params.append(value)
    if not conditions:
        raise ValueError("Specify a keyword, --work, --file or --kind")
    sql = """WITH hits AS (
      SELECT fid,wid,uid,path,bytes, row_number() OVER (PARTITION BY wid ORDER BY fid) AS seq
      FROM pictures WHERE """ + " AND ".join(conditions) + """
    ) SELECT fid,wid,uid,path,bytes FROM hits ORDER BY seq,wid LIMIT ? OFFSET ?"""
    results, checked, folders = [], 0, set()
    for fid,wid,uid,path,size in idx.execute(sql, [*params,args.budget,args.offset]):
        checked += 1
        folder = Path(path).parent
        if not args.variants and folder in folders:
            continue
        # Check current catalog, not just a cached path, even on direct ID lookup.
        live = db.execute("SELECT " + FIELDS + SOURCE + " AND w.id=? AND f.id=?", (wid,fid)).fetchone()
        if not live or (live[1],live[6],live[7]) != (uid,path,size):
            continue
        try:
            if not Path(path).is_absolute() or Path(path).stat().st_size != size:
                continue
        except OSError:
            continue
        meta = inspect_file(path,args.min_width,args.aspect,args.file is not None)
        if not meta:
            continue
        folders.add(folder)
        sources = {}
        for key in args.words:
            tokens = KEYWORDS.get(key,key).casefold().split('|')
            for label, field in [('filename',Path(path).name), ('folder',str(Path(path).parent)),
                                 ('work',live[3] or ''), ('creator',live[4])]:
                if any(t and t in field.casefold() for t in tokens):
                    sources[key] = label
                    break
            else:
                sources[key] = 'catalog tag'
        results.append(dict(file_id=fid,work_id=wid,work_uid=uid,creator=live[4],
                            subtype=live[2], matched_in=sources, **meta))
        if len(results) >= args.limit:
            break
    return dict(checked=checked, next_offset=args.offset+checked, candidates=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,default=CONFIG)
    sub = parser.add_subparsers(dest="cmd",required=True)
    sub.add_parser("refresh")
    search = sub.add_parser("find")
    search.add_argument("words",nargs="*",help="AND groups, | for alternatives")
    search.add_argument("--kind",choices=["gallery","illustration","cg"])
    search.add_argument("--work",type=int)
    search.add_argument("--file",type=int,help="verify full decode and compute SHA256")
    search.add_argument("--min-width",type=int,default=0)
    search.add_argument("--aspect",type=float,default=0,help="minimum width/height")
    search.add_argument("--limit",type=int,default=8)
    search.add_argument("--budget",type=int,default=80,help="max file probes")
    search.add_argument("--offset",type=int,default=0)
    search.add_argument("--variants",action="store_true",help="allow multiple hits per directory")
    a=parser.parse_args()
    source=Path(json.loads(a.config.read_text(encoding="utf-8-sig"))["db_path"])
    if not source.is_absolute():
        source=a.config.resolve().parents[1]/source
    source=source.resolve()
    db=readonly(source)
    if a.cmd=="refresh":
        result=build(db,source,CACHE)
    else:
        if min(a.limit,a.budget)<1 or min(a.offset,a.min_width,a.aspect)<0:
            parser.error("Invalid limits")
        if not CACHE.exists():
            parser.error("Run refresh first")
        idx=readonly(CACHE)
        origin,built=idx.execute("SELECT * FROM origin").fetchone()
        if Path(origin)!=source:
            parser.error("Catalog moved, run refresh")
        result=find(db,idx,a)
        result["cache_age_hours"]=round((time.time()-built)/3600,2)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
