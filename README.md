# PaperTrail
**PaperTrail** is a research paper and citation management system built with Python and MySQL. It organizes papers, authors, journals, and keywords in a relational database and tracks citations between papers. Users can search and filter their library, explore references and cited-by lists, view citation graphs, and export BibTeX or APA citations. 
# Marginalia

**A reading library that keeps every citation connected.**

Marginalia is a research paper and citation manager. Papers are presented as interactive 3D hardcover books that you can drag, throw and open, then explore through authors, venues, keywords, references and cited-by links. A lightweight Python backend persists your library in SQLite using only the standard library, so there is nothing to install beyond Python itself.

![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![Database](https://img.shields.io/badge/database-SQLite-003B57)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Usage](#usage)
- [Data Model](#data-model)
- [API Reference](#api-reference)
- [Configuration](#configuration)
- [Known Limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Security and Privacy](#security-and-privacy)
- [License](#license)

---

## Features

**Library and discovery**
- Three views of the same library: **Orbit** (3D books circling a headline), **Grid**, and **Graph** (a citation network).
- Instant search across titles, authors and keywords, with a keyboard-navigable dropdown (press `/` to focus).
- Topic filter chips (for example NLP, Vision, Training, Generative).

**Paper details**
- Detail panel showing authors, venue, year, keywords, abstract, **references** and **cited-by** links between papers.
- Venue-themed book covers, with a distinct colour scheme for each venue (NeurIPS, ICLR, CVPR, NAACL, JMLR, ICML).
- Open a paper's PDF directly, using a stored PDF link or its arXiv identifier.

**Citation management**
- Per-paper citation export in **BibTeX**, **APA** and **IEEE** formats, with one-click copy.
- Export the whole library as BibTeX.

**Personal workflow**
- Reading status per paper (Unread, Reading, Read) and star ratings.
- A reading list ("shelf") for papers you plan to read.
- Add your own papers through a built-in form.

**Interaction and design**
- Drag to throw books, scroll to spin the orbit, click to open.
- Arrow-key navigation between papers and `Esc` to close.
- Automatic light and dark mode based on system preference.

**Backend**
- SQLite persistence with foreign keys and cascading deletes.
- Optional open-access PDF lookup through the Semantic Scholar API.
- Zero third-party Python dependencies.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Single-file HTML, CSS and vanilla JavaScript (3D CSS transforms, SVG for the citation graph) |
| Backend | Python standard library (`http.server`, `sqlite3`, `urllib`) |
| Database | SQLite 3 |
| External service | Semantic Scholar Graph API (optional, for PDF lookup) |
| Fonts | Inter and Inter Tight via Google Fonts |

---

## Project Structure

```
marginalia/
├── index.html             # Complete frontend (markup, styles, scripts, seed data)
├── main.py                # HTTP server: static files + JSON API + SQLite access
└── marginalia.sqlite3     # SQLite database (created automatically if missing)
```

---

## Getting Started

### Prerequisites

- Python 3.8 or newer
- A modern browser with CSS 3D transform support (Chrome, Edge, Firefox or Safari)

No `pip install` step is required.

### Run

```bash
# 1. Clone or download the project, then enter its folder
cd marginalia

# 2. Start the server (defaults to port 8001)
python main.py

# or choose a different port
python main.py 9000
```

Then open **http://127.0.0.1:8001** in your browser.

On first launch, `main.py` creates `marginalia.sqlite3` and its tables automatically if the file does not already exist.

---

## Usage

| Action | How |
|---|---|
| Switch view | Use the **Orbit / Grid / Graph** toggle at the bottom |
| Search | Click the search bar or press `/`, then use `↑` `↓` and `Enter` to select |
| Filter by topic | Click a topic chip under the headline |
| Open a paper | Click a book |
| Move between papers | `←` and `→` keys, or the on-screen arrows |
| Close a paper | `Esc` or the close button |
| Throw or spin books | Drag a book, or scroll in orbit view |
| Add a paper | **+ Add paper** (title and at least one author are required) |
| Export the library | **Export BibTeX** |
| Save for later | **Reading list** button in the header |

---

## Data Model

```mermaid
erDiagram
    papers ||--o{ authors : "has"
    papers ||--o{ keywords : "tagged with"
    papers ||--o{ citations : "cites (source)"
    papers ||--o{ citations : "cited by (target)"
    papers ||--o| reading_list : "queued in"

    papers {
        INTEGER id PK
        TEXT title
        TEXT venue
        INTEGER year
        TEXT topic
        TEXT abstract
        TEXT arxiv
        INTEGER rating
        INTEGER status
    }
    authors {
        INTEGER paper_id PK
        INTEGER position PK
        TEXT name
    }
    keywords {
        INTEGER paper_id PK
        INTEGER position PK
        TEXT keyword
    }
    citations {
        INTEGER source_id PK
        INTEGER target_id PK
    }
    reading_list {
        INTEGER paper_id PK
    }
```

Notes on the schema:

- `authors` and `keywords` store an explicit `position`, which preserves author order and keyword order.
- `citations` is a directed edge list: `source_id` cites `target_id`. The composite primary key prevents duplicate edges, and self-citations are filtered out on write.
- Deleting a paper cascades to its authors, keywords, outgoing citations and reading-list entry.
- `rating` is an integer (0 means unrated) and `status` is an integer code for the reading state.

---

## API Reference

All responses are JSON (`application/json; charset=utf-8`) with `Cache-Control: no-store`. Any other path is served as a static file from the project folder.

### `GET /api/state`

Returns the entire library.

```json
{
  "papers": [
    {
      "t": "Attention Is All You Need",
      "a": ["Ashish Vaswani", "Noam Shazeer", "Niki Parmar"],
      "v": "NeurIPS",
      "y": 2017,
      "c": "NLP",
      "k": ["transformers", "attention"],
      "ar": "1706.03762",
      "ab": "Replaces recurrence and convolution with self-attention alone...",
      "cites": [10, 5, 9, 6],
      "r": 0,
      "st": 0,
      "etal": 1
    }
  ],
  "shelf": [0, 3]
}
```

| Field | Meaning |
|---|---|
| `t` | Title |
| `a` | Ordered list of authors |
| `v` | Venue |
| `y` | Year |
| `c` | Topic category |
| `k` | Keywords |
| `ar` | arXiv identifier |
| `ab` | Abstract |
| `cites` | Array indices of the papers this paper cites |
| `r` | Rating |
| `st` | Reading status code |
| `shelf` | Array indices of papers on the reading list |

### `PUT /api/state`

Replaces the entire library with the posted state, inside a single transaction.

- Body: the same shape returned by `GET /api/state`.
- Limit: at most 5,000 papers.
- Citations referencing out-of-range indices, non-integers, or the paper itself are discarded.
- Success: `200 {"ok": true}`
- Failure: `400 {"error": "<message>"}`

> Paper IDs are reassigned from array position on every write. Citation and shelf entries refer to **positions in the `papers` array**, not stable database IDs.

### `GET /api/paper-pdf?title=<paper title>`

Looks up an open-access PDF on Semantic Scholar and returns it only when the title matches exactly (case, punctuation and whitespace are normalised).

```json
{ "pdf": "https://example.org/paper.pdf", "paper": "https://www.semanticscholar.org/paper/..." }
```

Returns `{"pdf": null, "paper": null}` when nothing matches, when the request times out (8 seconds), or when the upstream service is unavailable.

---

## Configuration

| Setting | Where | Default |
|---|---|---|
| Port | First command-line argument | `8001` |
| Bind address | `ThreadingHTTPServer(("127.0.0.1", port), ...)` in `main.py` | `127.0.0.1` (local only) |
| Database file | `DB` constant in `main.py` | `marginalia.sqlite3` beside `main.py` |
| Library size limit | `write_state` in `main.py` | 5,000 papers |
| PDF lookup timeout | `urlopen(..., timeout=8)` in `main.py` | 8 seconds |

---

## Known Limitations

- **The frontend is not yet connected to the API.** `index.html` currently loads a built-in library of twelve landmark machine learning papers from an in-memory array and does not call `/api/state`, so papers you add in the browser are lost on refresh. The backend endpoints are complete and ready to be wired in (see the Roadmap).
- `PUT /api/state` replaces the whole library on every save, which is simple but not suited to concurrent editing.
- The `citations.target_id` column has no foreign key constraint; referential integrity for targets relies on the validation in `write_state`.
- The built-in server (`http.server`) is intended for local, single-user use and is not hardened for production.
- Citation graph and 3D effects are rendered with DOM and SVG, so very large libraries (thousands of papers) may reduce performance.

---

## Roadmap

- [ ] Load the library from `GET /api/state` on startup and save changes with `PUT /api/state` (replacing the in-memory seed data).
- [ ] Wire the `/api/paper-pdf` lookup into the paper detail panel.
- [ ] Granular endpoints (`POST /api/papers`, `PATCH /api/papers/{id}`, `DELETE /api/papers/{id}`) with stable IDs.
- [ ] Import from DOI, arXiv ID or BibTeX files.
- [ ] Edit and delete papers from the interface.
- [ ] Download exports as `.bib` files and support more citation styles.
- [ ] Automated tests for the API and schema.

---

## Security and Privacy

- The server binds to `127.0.0.1` by default, so it is reachable only from your own machine. Do not expose it to a network without adding authentication, since the API has none.
- Your library is stored locally in `marginalia.sqlite3`.
- The only outbound network request made by the backend is the optional PDF lookup, which sends a paper title to the Semantic Scholar API.
- The frontend loads fonts from Google Fonts.
- All SQL uses parameterised queries.

---

## License

No license has been specified yet. Add a `LICENSE` file (for example MIT) before distributing or accepting contributions.
