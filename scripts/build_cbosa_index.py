#!/usr/bin/env python3
"""Build a read-only, compressed metadata index from the already joined CBOSA database.
Full archive only: validate counts against the published aggregate before staging.
No judgment texts, party/judge names, guessed document URLs or inferred finality.
"""
import argparse, gzip, hashlib, json, pathlib, sqlite3, unicodedata
from collections import Counter, defaultdict

FIELDS = ["id","caseId","signature","judgmentDate","court","kind","result","subject","organType","filingDate","symbols","keywords"]
def signature_key(value):
    # Case-insensitive and whitespace-tolerant, preserve all letters and symbols.
    return "".join(unicodedata.normalize("NFKC", value or "").upper().split())
def bucket(key):
    h = 2166136261
    for b in key.encode("utf-8"):
        h = ((h ^ b) * 16777619) & 0xffffffff
    return f"{h & 255:02x}"

def write_shard(root, name, rows):
    path = root / (name + ".json.gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()
    path.write_bytes(gzip.compress(raw,compresslevel=6,mtime=0))
    return {"path":name+".json.gz","rows":len(rows),"bytes":path.stat().st_size,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}

def build(db, root, aggregate, budget=800*1024*1024):
    root.mkdir(parents=True,exist_ok=False)
    assert aggregate["coverage"] == "full_archive"
    counters=aggregate["processing"]
    for k in ("invalid_json_lines","unrecognized","duplicate_case_ids","duplicate_ruling_ids","incomplete_ruling"):
        if counters.get(k,0): raise ValueError(f"{k}: {counters[k]}")
    if not aggregate["rulings"] == aggregate["joined_rulings"] == counters["ruling_records"]:
        raise ValueError("Incomplete ruling join")
    if aggregate["cases"] != counters["case_records"]: raise ValueError("Incomplete case count")
    q="""SELECT r.id,r.case_id,c.signature,r.date,r.court,r.kind,r.result,c.topic,c.organ,c.filing,c.symbols,r.topic
         FROM rulings r JOIN cases c ON c.id=r.case_id"""
    # Disk-backed partitioning, ordered by date/ID for deterministic pages.
    db.execute("PRAGMA temp_store=FILE")
    db.create_function("signature_bucket",1,lambda s: bucket(signature_key(s)) if signature_key(s) else "",deterministic=True)
    months={}
    missing=Counter()
    counts=Counter()

    row_count=0; month=None; rows=[]
    for row in db.execute(q+" ORDER BY r.date DESC,r.id"):
        row=list(row)
        m=row[3][:7] if row[3] else "unknown"
        if month is not None and m!=month:
            months[month]=write_shard(root,"month/"+month,rows); rows=[]
        month=m; rows.append(row); row_count+=1
        counts[row[4]]+=1
        for key,v in zip(FIELDS,row):
            if v is None or v=="": missing[key]+=1
    if month is not None: months[month]=write_shard(root,"month/"+month,rows)
    if row_count!=aggregate["rulings"]:raise ValueError("Month index count mismatch")
    if dict(counts)!=dict(aggregate["courts"]):raise ValueError("Court count mismatch")
    if {m:v["rows"] for m,v in months.items()}!=dict(aggregate["rulings_by_month"]):raise ValueError("Month aggregate mismatch")
    # Second partition indexed by exact signature; no global downloads for lookup.
    sigs={}; b=None; rows=[]; sig_count=0
    for row in db.execute("SELECT * FROM ("+q+") WHERE signature_bucket(signature)<>'' ORDER BY signature_bucket(signature),date DESC,id"):
        row=list(row); k=bucket(signature_key(row[2]))
        if b is not None and b!=k:
            sigs[b]=write_shard(root,"signature/"+b,rows);rows=[]
        b=k;rows.append(row);sig_count+=1
    if b is not None: sigs[b]=write_shard(root,"signature/"+b,rows)
    if sig_count != row_count-missing["signature"]:
        raise ValueError("Signature index count mismatch")
    # Independent stream re-read and validation: each ID exactly once, manifest row counts.
    all_entries=[*months.values(),*sigs.values()]
    byte_count=sum(s["bytes"] for s in all_entries)
    if byte_count>budget:raise ValueError(f"Static data budget exceeded: {byte_count}")
    db.execute("CREATE TEMP TABLE indexed (id TEXT PRIMARY KEY, signature TEXT)")
    for m,shard in months.items():
        path=root/shard["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest()!=shard["sha256"]:raise ValueError("Checksum")
        entries=json.loads(gzip.decompress(path.read_bytes()))
        if len(entries)!=shard["rows"]:raise ValueError("Shard count")
        for r in entries:
            if len(r)!=len(FIELDS) or r[3][:7]!=m:raise ValueError("Month partition mismatch")
        db.executemany("INSERT INTO indexed VALUES (?,?)", ((r[0],r[2]) for r in entries))
    if db.execute("SELECT count(*) FROM indexed").fetchone()[0]!=row_count:raise ValueError("Index unique IDs")
    # Exact data match for each signature; also ensure no duplicate IDs in signature index.
    db.execute("CREATE TEMP TABLE sig_indexed (id TEXT PRIMARY KEY)")
    for k,shard in sigs.items():
        path=root/shard["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest()!=shard["sha256"]:raise ValueError("Checksum")
        entries=json.loads(gzip.decompress(path.read_bytes()))
        if len(entries)!=shard["rows"]:raise ValueError("Signature shard count")
        for r in entries:
            if len(r)!=len(FIELDS) or bucket(signature_key(r[2]))!=k:raise ValueError("Signature partition mismatch")
        db.executemany("INSERT INTO sig_indexed VALUES (?)", ((r[0],) for r in entries))
    if db.execute("SELECT count(*) FROM indexed i JOIN sig_indexed s USING(id) WHERE i.signature<>''").fetchone()[0]!=sig_count:
        raise ValueError("Signature IDs not found in month index")
    manifest={"version":1,"coverage":"full_archive","source":"CBOSA / NSA, archiwum z 23.12.2026","retrieved":aggregate["counted_at"],"rulings":row_count,"cases":aggregate["cases"],"signatureIndexed":sig_count,"missing":dict(missing),"fields":FIELDS,"months":months,"signatures":sigs,"courts":dict(sorted(counts.items())),"bytes":byte_count}
    (root/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({k:manifest[k] for k in ["rulings","cases","signatureIndexed","missing","bytes"]},ensure_ascii=False))
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True);p.add_argument("--aggregate",required=True);p.add_argument("--reference",required=True);p.add_argument("--output",required=True)
    args=p.parse_args()
    aggregate=json.loads(pathlib.Path(args.aggregate).read_text()); reference=json.loads(pathlib.Path(args.reference).read_text())
    for k in reference:
        if k not in ("counted_at",) and reference[k]!=aggregate.get(k):
            raise SystemExit("Full snapshot mismatch with previously verified aggregate: "+k)
    with sqlite3.connect(args.db) as db:
        build(db,pathlib.Path(args.output),aggregate)
