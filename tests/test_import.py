import json, pathlib, tempfile, subprocess, sys, unittest, zipfile, sqlite3
R=pathlib.Path(__file__).resolve().parents[1]
SCRIPT=R/"scripts/import_cbosa.py"
SRC=R/"docs/data/cases.json"
def run(*a,ok=True):
    p=subprocess.run([sys.executable,str(SCRIPT),*map(str,a)],capture_output=True,text=True)
    if ok and p.returncode:raise AssertionError(p.stderr)
    return p
class ImportTest(unittest.TestCase):
    def test_import_export_update_and_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);db=d/"test.db";out=d/"out.json";a=d/"cases.ndjson";data=json.loads(SRC.read_text())["records"]
            a.write_text("\n".join(map(json.dumps,data)),encoding="utf-8")
            common=["--db",db,"--retrieved","2026-12-26"]
            self.assertEqual(json.loads(run("import",a,*common).stdout)["uniqueDatabaseRecords"],36)
            run("import",a,*common)
            run("export","--db",db,"--output",out,"--topic","Informacja publiczna","--limit",5)
            v=json.loads(out.read_text());self.assertEqual(len(v["records"]),5);self.assertEqual(v["meta"]["coverage"],"filtered")
            changed={**data[0],"result":"Zmieniono testowo"};bad={**data[1],"source":"javascript:alert(1)"}
            a.write_text(json.dumps(changed)+"\n"+json.dumps(bad))
            self.assertNotEqual(run("import",a,*common,ok=False).returncode,0)
            with sqlite3.connect(db) as con:self.assertNotEqual(json.loads(con.execute("select payload from cases where id=?",(changed["id"],)).fetchone()[0])["result"],changed["result"])
    def test_json_wrapper_zip(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);db=d/"test.db";z=d/"source.zip"
            with zipfile.ZipFile(z,"w") as f:f.write(SRC,"source.json")
            x=json.loads(run("inspect",z,"--array","records.item").stdout);self.assertIn("signature",x)
            x=json.loads(run("import",z,"--array","records.item","--db",db,"--retrieved","2026-12-26").stdout);self.assertEqual(x["uniqueDatabaseRecords"],36)
if __name__=="__main__":unittest.main()
