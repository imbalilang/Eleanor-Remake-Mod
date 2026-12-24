import argparse
import sqlite3
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from cg_hub import build, find, readonly


class ReferenceTest(unittest.TestCase):
    def test_read_only_lookup_and_stale_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db, cache = root/'catalog.db', root/'local.db'
            source = sqlite3.connect(db)
            source.executescript("""
                CREATE TABLE works(id,uid,subtype,title,creator,artist,category,status);
                CREATE TABLE files(id,work_id,path,size,kind,status,protected,ext);
                CREATE TABLE tags(id,name);
                CREATE TABLE work_tags(work_id,tag_id);
                INSERT INTO works VALUES(1,'uid','gallery','album','artist','','image','cataloged');
                INSERT INTO tags VALUES(1,'night');
                INSERT INTO work_tags VALUES(1,1);
            """)
            for i,name in enumerate(['bunny','bunny2','bunny3','cosplay','bunny5']):
                path = root/(name+'.png')
                Image.new('RGB',(32,18)).save(path)
                source.execute("INSERT INTO files VALUES(?,?,?,?,?,?,?,?)",
                               (i,1,str(path),path.stat().st_size,'image','deleted' if i==4 else 'active',int(i==2),'png'))
            source.commit()
            ro = readonly(db)
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    ro.execute("DELETE FROM works")
                ro.rollback()
                self.assertEqual(build(ro,db,cache),[('gallery',1,2)])
                idx = readonly(cache)
                try:
                    args = argparse.Namespace(words=['兔女郎','night'],work=None,file=None,kind=None,
                                              aspect=1.2,min_width=30,limit=5,budget=10,offset=0,variants=False)
                    def rows():
                        return find(ro,idx,args)['candidates']
                    self.assertEqual(len(rows()),1)
                    args.variants = True
                    self.assertEqual(len(rows()),2)
                    args.aspect = 2
                    self.assertEqual(rows(),[])
                    args.aspect,args.file = 1,1
                    self.assertEqual(len(rows()[0]['sha256']),64)
                    source.execute("UPDATE files SET protected=1 WHERE id=1")
                    source.commit()
                    self.assertEqual(rows(),[])
                finally:
                    idx.close()
            finally:
                ro.close()
                source.close()

