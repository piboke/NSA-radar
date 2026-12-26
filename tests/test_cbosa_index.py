import gzip, json, pathlib, sqlite3, sys, tempfile, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
from import_cbosa_archive import db_init, add_row, aggregates
from build_cbosa_index import build, signature_key, bucket
from collections import Counter
class IndexTest(unittest.TestCase):
 def test_complete_metadata_shards(self):
  db=sqlite3.connect(":memory:"); db_init(db); counts=Counter()
  for case,signature,filing in [("a","II SAB/Łd 62/26","2026-02-26"),("b","","")]:
   add_row(db,dict(sprawa=case,sygnatura=signature,sad="WSA",data_wplywu=filing,przedmioty="Informacja publiczna",rodzaj_organu="Prezydent Miasta"),counts)
  for id,case,date in [("a1","a","2026-05-21"),("a2","a","2026-06-01"),("b1","b","2025-03-04")]:
   add_row(db,dict(id=id,metadata=dict(sprawa=case,data_orzeczenia=date,sad="WSA",rodzaj_orzeczenia="Wyrok",tresc_wyniku="Oddalono skargę",sedziowie="NIE KOPIOWAĆ"),sections={"uzasadnienie":"NIE KOPIOWAĆ"}),counts)
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp)/"index"; m=build(db,root,aggregates(db,counts,True))
   self.assertEqual(m["rulings"],3); self.assertEqual(m["signatureIndexed"],2);self.assertEqual(m["missing"]["signature"],1)
   rows=json.loads(gzip.decompress((root/m["signatures"][bucket(signature_key("ii sab/łd 62/26"))]["path"]).read_bytes()))
   self.assertEqual({r[0] for r in rows},{"a1","a2"})
   self.assertNotIn("NIE KOPIOWAĆ",str(rows))
 def test_partial_refused(self):
  db=sqlite3.connect(":memory:");db_init(db)
  with tempfile.TemporaryDirectory() as tmp:
   with self.assertRaises(AssertionError):build(db,pathlib.Path(tmp)/"index",{"coverage":"partial_prefix"})
if __name__=="__main__":unittest.main()
