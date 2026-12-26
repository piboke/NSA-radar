import gzip, io, json, pathlib, sqlite3, sys, tarfile, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
from import_cbosa_archive import db_init,parse,aggregates

class TestArchive(unittest.TestCase):
 def test_nested_archive_join_and_privacy(self):
  records=[{"sprawa":"lu1","sygnatura":"III SA/Lu 1/18","sad":"WSA w Lublinie","data_wplywu":"2018-02-02","przedmioty":"Podatki","rodzaj_organu":"Organ"},{"id":"orzeczenie:lu1-01","metadata":{"sprawa":"lu1","data_orzeczenia":"2018-03-02","sad":"WSA w Lublinie","rodzaj_orzeczenia":"Wyrok","tresc_wyniku":"Oddalono skargę","sedziowie":"NIE KOPIOWAĆ"},"sections":{"uzasadnienie":"NIE KOPIOWAĆ"}}]
  buf=io.BytesIO()
  with tarfile.open(fileobj=buf,mode="w:gz") as t:
   for i,rec in enumerate([records[1],records[0],records[1]]):
    b=gzip.compress((json.dumps(rec)+"\n").encode())
    inf=tarfile.TarInfo(f"data-{i}.jsonl.gz");inf.size=len(b);t.addfile(inf,io.BytesIO(b))
  buf.seek(0)
  db=sqlite3.connect(":memory:");db_init(db);counts,complete=parse(buf,db)
  a=aggregates(db,counts,complete)
  self.assertEqual((a["cases"],a["rulings"],a["joined_rulings"]),(1,1,1))
  self.assertEqual(a["coverage"],"full_archive")
  self.assertEqual(counts["duplicate_ruling_ids"],1)
  self.assertNotIn("NIE KOPIOWAĆ"," ".join(db.iterdump()))
  self.assertEqual(a["case_filings_by_year"],[["2018",1]])
if __name__=="__main__":unittest.main()
