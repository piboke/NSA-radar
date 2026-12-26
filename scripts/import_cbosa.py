#!/usr/bin/env python3
"""Memory-bounded adapter for JSON/JSONL CBOSA exports. No live schema assumed."""
import argparse, contextlib, datetime as dt, gzip, io, json, pathlib, re, sqlite3, sys, zipfile

FIELDS=("id","signature","kind","court","judgmentDate","filingDate","finality","symbols","topicRaw","organ","result","source","topic","procedure")
REQUIRED=("id","signature","court","judgmentDate","organ","result")
ID=re.compile(r"^[A-Za-z0-9._-]{1,128}$")
SOURCE=re.compile(r"^https://orzeczenia\.nsa\.gov\.pl/doc/[A-Za-z0-9._-]+$")
MAX_SMALL=32*1024*1024

@contextlib.contextmanager
def open_input(path,member=None):
    path=pathlib.Path(path)
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names=[a.filename for a in z.infolist() if not a.is_dir() and a.filename.lower().endswith((".json",".jsonl",".ndjson"))]
            if not member:
                if len(names)!=1: raise ValueError("ZIP ma wiele plików JSON; podaj --member. Dostępne: "+", ".join(names[:30]))
                member=names[0]
            if member not in names: raise ValueError("Nieznany plik JSON wewnątrz ZIP")
            with z.open(member) as f: yield f,member
    elif path.suffix==".gz":
        with gzip.open(path,"rb") as f: yield f,path.stem
    else:
        with path.open("rb") as f: yield f,path.name

def get_path(o,path):
    if not path: return None
    if isinstance(o,dict) and path in o: return o[path]
    for part in path.split("."):
        if not isinstance(o,dict): return None
        o=o.get(part)
    return o

def records(path,member=None,array="item",format="auto"):
    # ijson is optional for JSON document streaming; NDJSON uses stdlib only.
    with open_input(path,member) as (f,name):
        if format=="ndjson" or (format=="auto" and name.lower().endswith((".ndjson",".jsonl"))):
            for i,line in enumerate(f,1):
                if not line.strip(): continue
                try: yield json.loads(line.decode("utf-8-sig"))
                except (ValueError,UnicodeError) as e: raise ValueError(f"Niepoprawny JSONL w wierszu {i}") from e
            return
        try: import ijson
        except ImportError:
            raw=f.read(MAX_SMALL+1)
            if len(raw)>MAX_SMALL: raise RuntimeError("Dokument JSON przekracza 32 MB. Zainstaluj ijson: pip install -r requirements.txt")
            value=json.loads(raw)
            for part in array.split("."):
                if part!="item": value=get_path(value,part)
            if not isinstance(value,list): raise ValueError("Nie odnaleziono tablicy rekordów; ustaw --array, np. records.item")
            yield from value
        else:
            found=False
            for v in ijson.items(f,array):
                found=True
                yield v
            if not found: raise ValueError("Ścieżka --array nie zwróciła rekordów; sprawdź strukturę eksportu.")

def string(v):
    if v is None:return ""
    if isinstance(v,list):return "; ".join(string(x) for x in v)
    if isinstance(v,(dict,bool)):raise ValueError("Pole nie jest tekstem lub prostą wartością")
    return str(v).strip()

def date(v,allow_empty=False):
    if allow_empty and not v: return None
    s=string(v)
    # Accept only explicitly ISO date; don't guess locale format.
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",s):raise ValueError("Niepoprawna data ISO: "+s[:30])
    return dt.date.fromisoformat(s).isoformat()

def normalize(obj,mapping,retrieved):
    if not isinstance(obj,dict):raise ValueError("Rekord nie jest obiektem")
    out={k:string(get_path(obj,mapping.get(k,k))) for k in FIELDS}
    for k in REQUIRED:
        if not out[k]:raise ValueError("Brak pola "+k)
    out["judgmentDate"]=date(out["judgmentDate"])
    out["filingDate"]=date(out["filingDate"],True)
    if out["filingDate"] and out["filingDate"]>out["judgmentDate"]:raise ValueError("Data wpływu późniejsza niż orzeczenie")
    if not ID.fullmatch(out["id"]):raise ValueError("Niepoprawny identyfikator")
    if not SOURCE.fullmatch(out["source"]):raise ValueError("Brak poprawnego źródłowego URL orzeczenia (nie zgadujemy ID)")
    out["retrieved"]=date(retrieved)
    text=out["finality"].lower()
    out["finality"]="nieprawomocne" if "nieprawomocne" in text else "prawomocne" if "prawomocne" in text else "nieustalona"
    if not out["topic"]:
        s=out["symbols"]
        out["topic"]="Informacja publiczna" if "6480" in s else "Planowanie przestrzenne" if "6153" in s else "Podatki" if re.search(r"\b611\d",s) else "Inne"
    if not out["procedure"]:
        out["procedure"]="Bezczynność / przewlekłość" if "SAB/" in out["signature"] else "Kasacja" if ("Naczelny Sąd" in out["court"] or out["court"]=="NSA") else "Nieustalony"
    out["kind"]=out["kind"] or "Orzeczenie"
    out["dataQuality"]="Import metadanych"
    # No names of parties, judges, raw reasoning or addresses copied.
    return out

def connect(path):
    con=sqlite3.connect(path)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, judgment_date TEXT NOT NULL, court TEXT NOT NULL, topic TEXT NOT NULL, organ TEXT NOT NULL, payload TEXT NOT NULL)")
    con.execute("CREATE INDEX IF NOT EXISTS ix_cases_date ON cases(judgment_date)")
    con.execute("CREATE INDEX IF NOT EXISTS ix_cases_topic ON cases(topic)")
    con.execute("CREATE INDEX IF NOT EXISTS ix_cases_organ ON cases(organ)")
    return con

def run_import(a):
    mapping=json.loads(pathlib.Path(a.mapping).read_text()) if a.mapping else {}
    if set(mapping)-set(FIELDS) or not all(isinstance(v,str) for v in mapping.values()):raise ValueError("Nieznane pole w mapowaniu")
    dt.date.fromisoformat(a.retrieved)
    count,reject=0,0
    with contextlib.closing(connect(a.db)) as con:
        with con:
            if a.replace: con.execute("DELETE FROM cases")
            for v in records(a.file,a.member,a.array,a.format):
                try:out=normalize(v,mapping,a.retrieved)
                except (ValueError,TypeError) as e:
                    reject+=1
                    if reject<=10: print(f"Odrzucony rekord {count+reject}: {e}",file=sys.stderr)
                    if not a.allow_rejects:raise ValueError("Import cofnięty; popraw mapowanie albo użyj --allow-rejects.") from e
                    continue
                con.execute("INSERT INTO cases VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET judgment_date=excluded.judgment_date,court=excluded.court,topic=excluded.topic,organ=excluded.organ,payload=excluded.payload",(out["id"],out["judgmentDate"],out["court"],out["topic"],out["organ"],json.dumps(out,ensure_ascii=False)))
                count+=1
            if not count:raise ValueError("Żaden rekord nie został zaakceptowany; import cofnięty.")
            total=con.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    print(json.dumps({"accepted":count,"rejected":reject,"uniqueDatabaseRecords":total},ensure_ascii=False))

def run_export(a):
    if a.limit<1:raise ValueError("Podaj dodatni limit.")
    con=sqlite3.connect(f"file:{pathlib.Path(a.db).resolve()}?mode=ro",uri=True)
    with contextlib.closing(con):
        clauses,params=[],[]
        for col,val in [("topic",a.topic),("court",a.court),("organ",a.organ)]:
            if val:clauses.append(col+"=?");params.append(val)
        if a.since:clauses.append("judgment_date>=?");params.append(date(a.since))
        q=" FROM cases"+(" WHERE "+" AND ".join(clauses) if clauses else "")
        total=con.execute("SELECT COUNT(*)"+q,params).fetchone()[0]
        if not total:raise ValueError("Brak rekordów spełniających filtry.")
        rows=con.execute("SELECT payload"+q+" ORDER BY judgment_date DESC,id LIMIT ?",[*params,a.limit])
        dest=pathlib.Path(a.output);tmp=dest.with_name(dest.name+".tmp")
        meta={"title":"Lokalny eksport Radaru","coverage":"filtered" if clauses or total>a.limit else "unknown","description":f"Wyeksportowano {min(total,a.limit)} z {total} rekordów spełniających filtry bazy lokalnej. Kompletność względem CBOSA nie jest automatycznie potwierdzana.","retrieved":"zob. daty w rekordach"}
        try:
            with tmp.open("w",encoding="utf-8") as f:
                f.write('{"meta":'+json.dumps(meta,ensure_ascii=False)+',"records":[')
                for i,(payload,) in enumerate(rows):
                    if i:f.write(",")
                    f.write(payload)
                f.write("]}\n")
            tmp.replace(dest)
        finally:
            if tmp.exists():tmp.unlink()
    print(f"Zapisano {min(total,a.limit)} rekordów do {dest}")

def inspect(a):
    it=records(a.file,a.member,a.array,a.format)
    try: v=next(it)
    except StopIteration:raise ValueError("Brak rekordów")
    finally:it.close()
    if not isinstance(v,dict):raise ValueError("Pierwszy rekord nie jest obiektem")
    print(json.dumps({k:type(x).__name__ for k,x in v.items()},ensure_ascii=False,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    for name in ("inspect","import"):
        a=sub.add_parser(name);a.add_argument("file");a.add_argument("--member");a.add_argument("--array",default="item",help="np. item albo records.item");a.add_argument("--format",choices=("auto","json","ndjson"),default="auto")
    imp=sub.choices["import"];imp.add_argument("--db",required=True);imp.add_argument("--mapping");imp.add_argument("--retrieved",required=True);imp.add_argument("--replace",action="store_true");imp.add_argument("--allow-rejects",action="store_true")
    ex=sub.add_parser("export");ex.add_argument("--db",required=True);ex.add_argument("--output",required=True);ex.add_argument("--limit",type=int,default=2000);ex.add_argument("--topic");ex.add_argument("--court");ex.add_argument("--organ");ex.add_argument("--since")
    a=p.parse_args()
    try: {"inspect":inspect,"import":run_import,"export":run_export}[a.action](a)
    except (ValueError,RuntimeError,OSError,sqlite3.Error) as e: print(str(e),file=sys.stderr);return 1
    return 0
if __name__=="__main__":sys.exit(main())
