#!/usr/bin/env python3
"""Stream the actual 2026 CBOSA export: outer tar.gz, nested JSONL.gz.
Only case and ruling metadata are retained; judicial texts and names of judges are not stored.
A partial prefix is explicitly labelled and is never represented as the full archive.
"""
import argparse, datetime as dt, gzip, json, pathlib, sqlite3, sys, tarfile
from collections import Counter

def txt(v):
    return v.strip() if isinstance(v,str) else ""

def iso(v):
    try:
        s=txt(v)
        return s if dt.date.fromisoformat(s).isoformat()==s else None
    except ValueError:
        return None

def db_init(db):
    db.executescript("""
    PRAGMA journal_mode=DELETE;
    PRAGMA synchronous=NORMAL;
    CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY,signature TEXT,court TEXT,filing TEXT,topic TEXT,organ TEXT,symbols TEXT,related TEXT);
    CREATE TABLE IF NOT EXISTS rulings(id TEXT PRIMARY KEY,case_id TEXT,date TEXT,court TEXT,kind TEXT,result TEXT,topic TEXT,ending TEXT,published TEXT);
    """)
def add_row(db, rec, counts):
    if not isinstance(rec,dict):
        counts["unrecognized"]+=1; return
    m=rec.get("metadata")
    if isinstance(m,dict) and txt(rec.get("id")):
        values=(txt(rec["id"]),txt(m.get("sprawa")),iso(m.get("data_orzeczenia")),txt(m.get("sad")),txt(m.get("rodzaj_orzeczenia")),txt(m.get("tresc_wyniku")),txt(m.get("hasla")),txt(m.get("konczace")),txt(m.get("opublikowane")))
        if not values[1] or not values[2] or not values[3]:
            counts["incomplete_ruling"]+=1
        cur=db.execute("INSERT OR IGNORE INTO rulings VALUES(?,?,?,?,?,?,?,?,?)",values)
        counts["ruling_records"]+=1
        if not cur.rowcount: counts["duplicate_ruling_ids"]+=1
    elif txt(rec.get("sprawa")) and "sygnatura" in rec:
        values=(txt(rec["sprawa"]),txt(rec.get("sygnatura")),txt(rec.get("sad")),iso(rec.get("data_wplywu")),txt(rec.get("przedmioty")),txt(rec.get("rodzaj_organu")),txt(rec.get("symbole")),txt(rec.get("sygn_powiazane")))
        if not values[1] or not values[2] or not values[3]: counts["incomplete_case"]+=1
        cur=db.execute("INSERT OR IGNORE INTO cases VALUES(?,?,?,?,?,?,?,?)",values)
        counts["case_records"]+=1
        if not cur.rowcount: counts["duplicate_case_ids"]+=1
    else:counts["unrecognized"]+=1

def parse(stream, db, partial=False):
    totals=Counter();complete=False
    try:
        with gzip.GzipFile(fileobj=stream) as outer:
            with tarfile.open(fileobj=outer,mode="r|") as archive:
                for member in archive:
                    if not member.isfile() or not member.name.lower().endswith((".jsonl.gz",".ndjson.gz")):
                        continue
                    sub=Counter()
                    # Roll back a truncated inner member, preserving complete earlier files only.
                    with db:
                        with archive.extractfile(member) as f, gzip.GzipFile(fileobj=f) as inner:
                            for raw in inner:
                                if not raw.strip(): continue
                                try: rec=json.loads(raw)
                                except (ValueError,UnicodeError):sub["invalid_json_lines"]+=1;continue
                                add_row(db,rec,sub)
                    totals.update(sub);totals["members"]+=1
            while outer.read(1024*1024): pass
            complete=True
    except (EOFError,tarfile.TarError,gzip.BadGzipFile):
        if not partial: raise
    if not totals["members"]:raise ValueError("No complete JSONL.gz members loaded")
    return totals,complete

def aggregates(db, counts, complete):
    def one(sql):return db.execute(sql).fetchone()[0]
    def groups(sql):return [[a,b] for a,b in db.execute(sql)]
    return dict(coverage="full_archive" if complete else "partial_prefix",source="CBOSA / NSA, pełna baza ogłoszona 2026-12-23",counted_at=dt.datetime.now(dt.timezone.utc).isoformat(),processing=dict(counts),
      cases=one("SELECT count(*) FROM cases"),rulings=one("SELECT count(*) FROM rulings"),
      joined_rulings=one("SELECT count(*) FROM rulings r JOIN cases c ON c.id=r.case_id"),
      case_filings_by_year=groups("SELECT substr(filing,1,4),count(*) FROM cases WHERE filing IS NOT NULL GROUP BY 1 ORDER BY 1 DESC"),
      rulings_by_year=groups("SELECT substr(date,1,4),count(*) FROM rulings WHERE date IS NOT NULL GROUP BY 1 ORDER BY 1 DESC"),
      rulings_by_month=groups("SELECT substr(date,1,7),count(*) FROM rulings WHERE date IS NOT NULL GROUP BY 1 ORDER BY 1 DESC"),
      courts=groups("SELECT court,count(*) FROM rulings WHERE court<>'' GROUP BY 1 ORDER BY 2 DESC,1"),
      types=groups("SELECT kind,count(*) FROM rulings WHERE kind<>'' GROUP BY 1 ORDER BY 2 DESC,1"),
      case_topics=groups("SELECT topic,count(*) FROM cases WHERE topic<>'' GROUP BY 1 ORDER BY 2 DESC,1 LIMIT 50"),
      case_organs=groups("SELECT organ,count(*) FROM cases WHERE organ<>'' GROUP BY 1 ORDER BY 2 DESC,1 LIMIT 50"),
      ruling_results=groups("SELECT result,count(*) FROM rulings WHERE result<>'' GROUP BY 1 ORDER BY 2 DESC,1 LIMIT 50"),
      limitations=["Sprawa i orzeczenie są odrębnymi jednostkami; sprawa może mieć kilka orzeczeń.",
                   "Dane według daty wpływu sprawy i daty wydania orzeczenia; nie oznaczają formalnego zakończenia sprawy.",
                   "Powiązanie sprawy i orzeczenia po polu sprawa; nieznane identyfikatory źródłowych URL orzeczeń nie są zgadywane."])
def main():
    p=argparse.ArgumentParser()
    p.add_argument("archive",help="tar.gz file, or - for stdin")
    p.add_argument("--db",required=True);p.add_argument("--output",required=True);p.add_argument("--partial",action="store_true")
    args=p.parse_args()
    path=pathlib.Path(args.db)
    if path.exists():raise SystemExit("Require a fresh destination database.")
    with sqlite3.connect(path) as db:
        db_init(db)
        if args.archive=="-":counts,complete=parse(sys.stdin.buffer,db,args.partial)
        else:
            with open(args.archive,"rb") as f:counts,complete=parse(f,db,args.partial)
        data=aggregates(db,counts,complete)
    pathlib.Path(args.output).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({k:data[k] for k in ("coverage","cases","rulings","joined_rulings","processing")},ensure_ascii=False))
if __name__=="__main__":main()
