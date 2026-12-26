"""Build the local searchable arXiv catalog from archive.zip's JSONL snapshot."""
import json
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "marginalia.sqlite3"

def topic_for(categories,title,abstract):
    cats=set(categories.split())
    text=(title+" "+abstract).casefold()
    if cats.intersection({"cs.CL","cs.SD","cs.CY"}): return "NLP"
    if re.search(r"\b(language model|machine translation|text generation|speech recognition|natural language|question answering)\b",text): return "NLP"
    if re.search(r"\b(generative|diffusion|gan|image synthesis|synthesiz)\b",text): return "Generative"
    if "cs.CV" in cats or re.search(r"\b(computer vision|image recognition|object detection|image classification)\b",text): return "Vision"
    if cats.intersection({"cs.LG","stat.ML","cs.AI","cs.NE","math.OC"}): return "Training"
    return "Other"

def year_for(paper):
    ident=paper.get("id","")
    m=re.match(r"^(\d{2})\d{2}\.\d+",ident)
    if m:
        yy=int(m.group(1)); return (2000 if yy<90 else 1900)+yy
    versions=paper.get("versions") or []
    if versions:
        m=re.search(r"\b(19|20)\d{2}\b",versions[0].get("created", ""))
        if m: return int(m.group(0))
    m=re.match(r"(19|20)\d{2}",paper.get("update_date", ""))
    return int(m.group(0)) if m else 0

def main():
    if len(sys.argv)<2:
        raise SystemExit('Usage: python import_arxiv.py "C:\\path\\archive.zip"')
    archive=Path(sys.argv[1])
    if not archive.is_file(): raise SystemExit(f"Archive not found: {archive}")
    db=sqlite3.connect(DB)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.execute("PRAGMA cache_size=-100000")
    db.executescript("""
      CREATE TABLE IF NOT EXISTS arxiv_catalog(rowid INTEGER PRIMARY KEY, arxiv_id TEXT UNIQUE NOT NULL, title TEXT NOT NULL, authors TEXT NOT NULL, abstract TEXT NOT NULL, categories TEXT NOT NULL, year INTEGER NOT NULL, topic TEXT NOT NULL);
    """)
    db.execute("DROP TABLE IF EXISTS arxiv_search")
    db.execute("CREATE VIRTUAL TABLE arxiv_search USING fts5(arxiv_id, title, authors, categories, content='arxiv_catalog', content_rowid='rowid', tokenize='unicode61 remove_diacritics 2')")
    db.execute("DELETE FROM arxiv_catalog")
    db.commit()
    batch=[]; total=0
    with zipfile.ZipFile(archive) as z:
        names=[n for n in z.namelist() if n.lower().endswith('.json')]
        if not names: raise SystemExit("No JSONL metadata file found in the ZIP")
        with z.open(names[0]) as stream:
            for line in stream:
                try: p=json.loads(line)
                except (json.JSONDecodeError,UnicodeDecodeError): continue
                ar=p.get("id","").strip(); title=" ".join(p.get("title","").split())
                if not ar or not title: continue
                authors=" ".join(p.get("authors","").split())
                abstract=" ".join(p.get("abstract","").split())
                cats=" ".join(p.get("categories","").split())
                batch.append((ar,title,authors,abstract,cats,year_for(p),topic_for(cats,title,abstract)))
                if len(batch)>=2000:
                    db.executemany("INSERT OR REPLACE INTO arxiv_catalog(arxiv_id,title,authors,abstract,categories,year,topic) VALUES(?,?,?,?,?,?,?)",batch)
                    total+=len(batch); batch.clear()
                    if total%100000==0:
                        db.commit(); print(f"Imported {total:,} papers",flush=True)
            if batch:
                db.executemany("INSERT OR REPLACE INTO arxiv_catalog(arxiv_id,title,authors,abstract,categories,year,topic) VALUES(?,?,?,?,?,?,?)",batch)
                total+=len(batch)
    db.commit()
    print("Building full-text search index...",flush=True)
    db.execute("INSERT INTO arxiv_search(arxiv_search) VALUES('rebuild')")
    db.commit()
    print(f"Ready: {total:,} papers indexed",flush=True)
    print("Domain counts:",dict(db.execute("SELECT topic,count(*) FROM arxiv_catalog GROUP BY topic")))
    db.close()

if __name__=="__main__": main()
