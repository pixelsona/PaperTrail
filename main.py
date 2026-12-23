"""Small SQLite-backed API and static server for Marginalia."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import sqlite3
import urllib.parse
import urllib.request
import sys

ROOT = Path(__file__).resolve().parent
DB = ROOT / "marginalia.sqlite3"

def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
      CREATE TABLE IF NOT EXISTS papers(id INTEGER PRIMARY KEY, title TEXT NOT NULL, venue TEXT NOT NULL, year INTEGER NOT NULL, topic TEXT NOT NULL, abstract TEXT NOT NULL, arxiv TEXT NOT NULL, rating INTEGER NOT NULL DEFAULT 0, status INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE IF NOT EXISTS authors(paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE, position INTEGER NOT NULL, name TEXT NOT NULL, PRIMARY KEY(paper_id,position));
      CREATE TABLE IF NOT EXISTS keywords(paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE, position INTEGER NOT NULL, keyword TEXT NOT NULL, PRIMARY KEY(paper_id,position));
      CREATE TABLE IF NOT EXISTS citations(source_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE, target_id INTEGER NOT NULL, PRIMARY KEY(source_id,target_id));
      CREATE TABLE IF NOT EXISTS reading_list(paper_id INTEGER PRIMARY KEY REFERENCES papers(id) ON DELETE CASCADE);
    """)
    return db

def read_state(db):
    papers=[]
    for row in db.execute("SELECT * FROM papers ORDER BY id"):
        i=row["id"]
        papers.append({"t":row["title"],"a":[x[0] for x in db.execute("SELECT name FROM authors WHERE paper_id=? ORDER BY position",(i,))],"v":row["venue"],"y":row["year"],"c":row["topic"],"k":[x[0] for x in db.execute("SELECT keyword FROM keywords WHERE paper_id=? ORDER BY position",(i,))],"ar":row["arxiv"],"ab":row["abstract"],"cites":[x[0] for x in db.execute("SELECT target_id FROM citations WHERE source_id=? ORDER BY target_id",(i,))],"r":row["rating"],"st":row["status"],"etal":1})
    return {"papers":papers,"shelf":[x[0] for x in db.execute("SELECT paper_id FROM reading_list ORDER BY paper_id")]}

def write_state(db, state):
    papers=state.get("papers",[])
    if not isinstance(papers,list) or len(papers)>5000: raise ValueError("papers must be a list of at most 5000 items")
    db.execute("BEGIN")
    db.execute("DELETE FROM reading_list"); db.execute("DELETE FROM citations"); db.execute("DELETE FROM authors"); db.execute("DELETE FROM keywords"); db.execute("DELETE FROM papers")
    for i,p in enumerate(papers):
        db.execute("INSERT INTO papers VALUES(?,?,?,?,?,?,?,?,?)",(i,p.get("t","Untitled"),p.get("v","Preprint"),int(p.get("y",2025)),p.get("c","Other"),p.get("ab",""),p.get("ar",""),int(p.get("r",0)),int(p.get("st",0))))
        db.executemany("INSERT INTO authors VALUES(?,?,?)",[(i,n,a) for n,a in enumerate(p.get("a",[]))])
        db.executemany("INSERT INTO keywords VALUES(?,?,?)",[(i,n,k) for n,k in enumerate(p.get("k",[]))])
    for i,p in enumerate(papers):
        db.executemany("INSERT INTO citations VALUES(?,?)",[(i,int(j)) for j in p.get("cites",[]) if isinstance(j,int) and 0<=j<len(papers) and j!=i])
    db.executemany("INSERT INTO reading_list VALUES(?)",[(int(i),) for i in state.get("shelf",[]) if isinstance(i,int) and 0<=i<len(papers)])
    db.commit()

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT),**kw)
    def send_json(self,status,value):
        body=json.dumps(value,ensure_ascii=False).encode(); self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path=="/api/state":
            with connect() as db: self.send_json(200,read_state(db))
        elif self.path.startswith("/api/paper-pdf?"):
            query=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            title=query.get("title",[""])[0]
            try:
                url="https://api.semanticscholar.org/graph/v1/paper/search?"+urllib.parse.urlencode({"query":title,"limit":5,"fields":"title,year,url,openAccessPdf"})
                req=urllib.request.Request(url,headers={"User-Agent":"Marginalia/1.0 (local research manager)"})
                with urllib.request.urlopen(req,timeout=8) as response: results=json.loads(response.read()).get("data",[])
                norm=lambda s:" ".join("".join(c.lower() if c.isalnum() else " " for c in s).split())
                match=next((p for p in results if norm(p.get("title",""))==norm(title)),None)
                pdf=(match or {}).get("openAccessPdf") or {}
                self.send_json(200,{"pdf":pdf.get("url") or None,"paper":(match or {}).get("url") or None})
            except Exception:
                self.send_json(200,{"pdf":None,"paper":None})
        else: super().do_GET()
    def do_PUT(self):
        if self.path!="/api/state": return self.send_json(404,{"error":"Not found"})
        try:
            state=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))))
            with connect() as db: write_state(db,state)
            self.send_json(200,{"ok":True})
        except (ValueError,TypeError,json.JSONDecodeError,sqlite3.Error) as e: self.send_json(400,{"error":str(e)})
    def log_message(self,fmt,*args): print("%s - %s"%(self.address_string(),fmt%args))

if __name__=="__main__":
    with connect() as db: pass
    port=int(sys.argv[1]) if len(sys.argv)>1 else 8001
    print(f"Marginalia running at http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1",port),Handler).serve_forever()
