"""Small SQLite-backed API and static server for Paper Trail."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import sqlite3
import urllib.parse
import urllib.request
import sys
import re
import os

ROOT = Path(__file__).resolve().parent


def load_env_file():
    env_path = ROOT / ".env"

    if not env_path.is_file():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()

        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]

        if key:
            os.environ.setdefault(key, value)


load_env_file()

db_path = Path(os.environ.get("DATABASE_PATH", "marginalia.sqlite3"))
DB = db_path if db_path.is_absolute() else ROOT / db_path


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")

    db.executescript("""
        CREATE TABLE IF NOT EXISTS papers(
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            venue TEXT NOT NULL,
            year INTEGER NOT NULL,
            topic TEXT NOT NULL,
            abstract TEXT NOT NULL,
            arxiv TEXT NOT NULL,
            rating INTEGER NOT NULL DEFAULT 0,
            status INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS authors(
            paper_id INTEGER NOT NULL
                REFERENCES papers(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            name TEXT NOT NULL,
            PRIMARY KEY(paper_id, position)
        );

        CREATE TABLE IF NOT EXISTS keywords(
            paper_id INTEGER NOT NULL
                REFERENCES papers(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            keyword TEXT NOT NULL,
            PRIMARY KEY(paper_id, position)
        );

        CREATE TABLE IF NOT EXISTS citations(
            source_id INTEGER NOT NULL
                REFERENCES papers(id) ON DELETE CASCADE,
            target_id INTEGER NOT NULL,
            PRIMARY KEY(source_id, target_id)
        );

        CREATE TABLE IF NOT EXISTS reading_list(
            paper_id INTEGER PRIMARY KEY
                REFERENCES papers(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS arxiv_catalog(
            rowid INTEGER PRIMARY KEY,
            arxiv_id TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            authors TEXT NOT NULL,
            abstract TEXT NOT NULL,
            categories TEXT NOT NULL,
            year INTEGER NOT NULL,
            topic TEXT NOT NULL
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS arxiv_search USING fts5(
            arxiv_id,
            title,
            authors,
            categories,
            content='arxiv_catalog',
            content_rowid='rowid',
            tokenize='unicode61 remove_diacritics 2'
        );
    """)

    return db


def read_state(db):
    papers = []

    for row in db.execute("SELECT * FROM papers ORDER BY id"):
        i = row["id"]

        papers.append({
            "t": row["title"],
            "a": [
                x[0] for x in db.execute(
                    "SELECT name FROM authors WHERE paper_id=? ORDER BY position",
                    (i,)
                )
            ],
            "v": row["venue"],
            "y": row["year"],
            "c": row["topic"],
            "k": [
                x[0] for x in db.execute(
                    "SELECT keyword FROM keywords WHERE paper_id=? ORDER BY position",
                    (i,)
                )
            ],
            "ar": row["arxiv"],
            "ab": row["abstract"],
            "cites": [
                x[0] for x in db.execute(
                    "SELECT target_id FROM citations WHERE source_id=? ORDER BY target_id",
                    (i,)
                )
            ],
            "r": row["rating"],
            "st": row["status"],
            "etal": 1
        })

    return {
        "papers": papers,
        "shelf": [
            x[0] for x in db.execute(
                "SELECT paper_id FROM reading_list ORDER BY paper_id"
            )
        ]
    }


def write_state(db, state):
    papers = state.get("papers", [])

    if not isinstance(papers, list) or len(papers) > 5000:
        raise ValueError("papers must be a list of at most 5000 items")

    db.execute("BEGIN")
    db.execute("DELETE FROM reading_list")
    db.execute("DELETE FROM citations")
    db.execute("DELETE FROM authors")
    db.execute("DELETE FROM keywords")
    db.execute("DELETE FROM papers")

    for i, p in enumerate(papers):
        db.execute(
            "INSERT INTO papers VALUES(?,?,?,?,?,?,?,?,?)",
            (
                i,
                p.get("t", "Untitled"),
                p.get("v", "Preprint"),
                int(p.get("y", 2025)),
                p.get("c", "Other"),
                p.get("ab", ""),
                p.get("ar", ""),
                int(p.get("r", 0)),
                int(p.get("st", 0))
            )
        )

        db.executemany(
            "INSERT INTO authors VALUES(?,?,?)",
            [(i, n, a) for n, a in enumerate(p.get("a", []))]
        )

        db.executemany(
            "INSERT INTO keywords VALUES(?,?,?)",
            [(i, n, k) for n, k in enumerate(p.get("k", []))]
        )

    for i, p in enumerate(papers):
        db.executemany(
            "INSERT INTO citations VALUES(?,?)",
            [
                (i, int(j))
                for j in p.get("cites", [])
                if isinstance(j, int) and 0 <= j < len(papers) and j != i
            ]
        )

    db.executemany(
        "INSERT INTO reading_list VALUES(?)",
        [
            (int(i),)
            for i in state.get("shelf", [])
            if isinstance(i, int) and 0 <= i < len(papers)
        ]
    )

    db.commit()


class Handler(SimpleHTTPRequestHandler):

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def send_json(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode()

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

        self.wfile.write(body)

    def do_GET(self):

        if self.path == "/api/state":
            with connect() as db:
                self.send_json(200, read_state(db))

        elif self.path.startswith("/api/paper-pdf?"):
            query = urllib.parse.parse_qs(
                urllib.parse.urlsplit(self.path).query
            )

            title = query.get("title", [""])[0]

            try:
                url = (
                    "https://api.semanticscholar.org/graph/v1/paper/search?"
                    + urllib.parse.urlencode({
                        "query": title,
                        "limit": 5,
                        "fields": "title,year,url,openAccessPdf"
                    })
                )

                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "Paper Trail/1.0 (local research manager)"
                    }
                )

                with urllib.request.urlopen(req, timeout=8) as response:
                    results = json.loads(response.read()).get("data", [])

                def norm(s):
                    return " ".join(
                        "".join(
                            c.lower() if c.isalnum() else " "
                            for c in s
                        ).split()
                    )

                match = next(
                    (
                        p for p in results
                        if norm(p.get("title", "")) == norm(title)
                    ),
                    None
                )

                pdf = (match or {}).get("openAccessPdf") or {}

                self.send_json(200, {
                    "pdf": pdf.get("url") or None,
                    "paper": (match or {}).get("url") or None
                })

            except Exception:
                self.send_json(200, {
                    "pdf": None,
                    "paper": None
                })

        elif self.path == "/api/catalog/counts":
            with connect() as db:
                total = db.execute(
                    "SELECT count(*) FROM arxiv_catalog"
                ).fetchone()[0]

                counts = {
                    row[0]: row[1]
                    for row in db.execute(
                        "SELECT topic,count(*) FROM arxiv_catalog "
                        "GROUP BY topic ORDER BY topic"
                    )
                }

                self.send_json(200, {
                    "total": total,
                    "counts": counts
                })

        elif self.path.startswith("/api/catalog/search?"):
            query = urllib.parse.parse_qs(
                urllib.parse.urlsplit(self.path).query
            )

            raw = query.get("q", [""])[0].strip()
            topic = query.get("topic", [""])[0]

            words = re.findall(
                r"[\w.-]+", raw, flags=re.UNICODE
            )[:12]

            if not words:
                return self.send_json(200, {"results": []})

            match = " AND ".join(
                '"' + word.replace('"', '""') + '"*'
                for word in words
            )

            try:
                with connect() as db:
                    sql = """
                        SELECT
                            c.arxiv_id,
                            c.title,
                            c.authors,
                            c.abstract,
                            c.categories,
                            c.year,
                            c.topic
                        FROM arxiv_search s
                        JOIN arxiv_catalog c ON c.rowid=s.rowid
                        WHERE arxiv_search MATCH ?
                    """

                    params = [match]

                    if topic:
                        sql += " AND c.topic=?"
                        params.append(topic)

                    sql += """
                        ORDER BY
                            (lower(c.title)=lower(?)) DESC,
                            bm25(arxiv_search,8.0,10.0,5.0,3.0)
                        LIMIT 8
                    """

                    params.append(raw)

                    results = [
                        dict(row)
                        for row in db.execute(sql, params)
                    ]

                def clean(value):
                    return " ".join(
                        re.findall(
                            r"\w+", value.casefold(), flags=re.UNICODE
                        )
                    )

                results.sort(
                    key=lambda row: clean(row["title"]) != clean(raw)
                )

                for row in results:
                    row["ar"] = row.pop("arxiv_id")
                    row["t"] = row.pop("title")
                    row["ab"] = row.pop("abstract")
                    row["y"] = row.pop("year")

                    row["a"] = [
                        name.strip()
                        for name in row.pop("authors").split(",")
                        if name.strip()
                    ][:30]

                    row["c"] = row.pop("topic")
                    row["k"] = row["categories"].split()

                    row["v"] = (
                        row["categories"].split()[0]
                        if row["categories"]
                        else "arXiv"
                    )

                    row["cites"] = []
                    row["r"] = 0
                    row["st"] = 0
                    row["etal"] = 1

                self.send_json(200, {"results": results})

            except sqlite3.Error as e:
                self.send_json(500, {
                    "error": "Catalog search failed: " + str(e),
                    "results": []
                })

        else:
            super().do_GET()

    def do_PUT(self):
        if self.path != "/api/state":
            return self.send_json(404, {"error": "Not found"})

        try:
            state = json.loads(
                self.rfile.read(
                    int(self.headers.get("Content-Length", 0))
                )
            )

            with connect() as db:
                write_state(db, state)

            self.send_json(200, {"ok": True})

        except (ValueError, TypeError, json.JSONDecodeError, sqlite3.Error) as e:
            self.send_json(400, {"error": str(e)})

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    with connect() as db:
        pass

    host = os.environ.get("APP_HOST", "127.0.0.1")

    port = (
        int(sys.argv[1])
        if len(sys.argv) > 1
        else int(os.environ.get("APP_PORT", "8765"))
    )

    print(f"Paper Trail running at http://{host}:{port}")

    ThreadingHTTPServer((host, port), Handler).serve_forever()
