# PaperTrail

**A research paper and citation manager with an interactive reading library.**

PaperTrail combines a single-file frontend with a Python and SQLite backend. Explore curated papers as 3D books, manage a reading list, export citations, and search a local arXiv metadata catalog for additional papers.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![Database](https://img.shields.io/badge/Database-SQLite-003B57)
![Dependencies](https://img.shields.io/badge/Python_dependencies-Standard_library-brightgreen)

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Usage](#usage)
- [Importing the arXiv Catalog](#importing-the-arxiv-catalog)
- [Data Model](#data-model)
- [API Reference](#api-reference)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [Known Limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Security and Privacy](#security-and-privacy)
- [License](#license)

---

## Features

### Library and discovery

- Explore curated papers in **Orbit**, **Grid**, and **Graph** views.
- Search titles, authors, keywords, and arXiv IDs through the frontend and catalog search.
- Filter by topic, including NLP, Vision, Generative, Training, and Other.
- Display domain counts from the imported catalog while keeping the landing page focused on curated papers.

### Paper details

- View authors, venue, year, abstract, keywords, references, and cited-by links when available.
- Open PDFs using a stored PDF URL or an arXiv identifier.
- Navigate between connected papers in the local library.

### Citation management

- Copy citations in BibTeX, APA, or IEEE format.
- Export the current library as BibTeX.

### Personal workflow

- Add papers through the built-in form.
- Track unread, reading, and read status.
- Rate papers and maintain a reading list.
- Save library changes to SQLite through the backend.

### Interactive design

- Drag and throw books in Orbit view, or scroll to spin the orbit.
- Use keyboard shortcuts to search, navigate papers, and close panels.

### Backend

- Python HTTP server and SQLite storage using the standard library.
- Full-text arXiv catalog search powered by SQLite FTS5.
- Optional open-access PDF lookup through Semantic Scholar.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript, SVG |
| Backend | Python `http.server`, `sqlite3`, `urllib` |
| Database | SQLite with FTS5 |
| Catalog source | arXiv metadata JSONL snapshot in a ZIP archive |
| Optional external service | Semantic Scholar Graph API |

---

## Project Structure

```text
PaperTrail/
├── index.html             # Complete frontend
├── server.py              # Local HTTP server and JSON API
├── import_arxiv.py        # ZIP metadata importer and FTS index builder
├── README.md              # Project documentation
├── .env                   # Local settings (ignored by Git)
├── .env.example           # Shareable settings template
├── .gitignore             # Git exclusions
└── marginalia.sqlite3     # Generated local database
```

SQLite may also create `-wal` and `-shm` files alongside the database.

---

## Getting Started

### Prerequisites

- Python 3.8 or newer with SQLite FTS5 support.
- A modern browser.
- The arXiv ZIP snapshot if you need to build the catalog.

No third-party Python packages are required.

### Run locally

Open the project folder in your IDE and start a terminal there.

```powershell
python server.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765).

Keep the terminal running while using the website. Press `Ctrl+C` to stop the server.

If the catalog has not been imported, follow the import instructions below first.

---

## Set Up From GitHub on Windows

### 1. Install prerequisites

Install Python 3.8 or newer with SQLite FTS5 support and Git. Open PowerShell and check the installations.

```powershell
python --version
git --version
```

If Python is available through the Windows launcher, use `py` instead of `python` in the commands below.

### 2. Clone the repository

Copy the HTTPS URL from the GitHub repository's **Code** button, then run these commands. Paste the URL when prompted.

```powershell
cd "$HOME\Documents"
$repoUrl = Read-Host "Paste the GitHub repository HTTPS URL"
git clone $repoUrl PaperTrail
cd PaperTrail
Get-ChildItem
```

Run the remaining commands from the folder containing `index.html`, `server.py`, and `import_arxiv.py`.

### 3. Download the dataset

Download the metadata ZIP from the [Cornell University arXiv dataset on Kaggle](https://www.kaggle.com/datasets/Cornell-University/arxiv). Kaggle may require sign-in. Keep the ZIP compressed. The importer expects a JSONL metadata file inside it, such as `arxiv-metadata-oai-snapshot.json`.

Save the ZIP in Downloads as `archive.zip`, or substitute its actual path in the next command. Allow several gigabytes of free disk space for the database and index.

### 4. Create the local database

```powershell
python import_arxiv.py "$HOME\Downloads\archive.zip"
```

Wait for the `Ready` message. The importer creates `marginalia.sqlite3` beside the scripts. The server uses that file by default. No separate database server is required.

Run the importer once. If the database is already populated, skip this step. Running it again replaces the arXiv catalog.

### 5. Start the website

```powershell
python server.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in your browser. Keep PowerShell running while using the site. Search for a paper, select a result, and use the PDF action to open it.

Press `Ctrl+C` to stop the server. On future visits, run `python server.py` from the project folder. You do not need to import the dataset again.

---



## Usage

| Action | How |
|---|---|
| Switch views | Select Orbit, Grid, or Graph |
| Search | Type in the search bar or press `/` |
| Select a search result | Use arrow keys and Enter, or click the result |
| Filter papers | Select a topic chip |
| Open details | Click a book or search result |
| Open a PDF | Use the PDF action when a link is available |
| Navigate | Use left and right arrows in the detail view |
| Close a panel | Press `Esc` or use the close button |
| Save for later | Add a paper to the reading list |
| Export | Select Export BibTeX |

---

## Importing the arXiv Catalog

Run the importer from the project directory, replacing the ZIP path if necessary.

```powershell
python import_arxiv.py "C:\Users\Sona\Downloads\archive.zip"
```

The importer reads JSONL metadata directly from the ZIP, creates `marginalia.sqlite3`, and builds the full-text search index. It stores metadata and arXiv IDs, not PDF files. PDF access requires an internet connection.

Large snapshots need substantial disk space and may take a long time. Wait for the `Ready` message before starting the server.

**Warning:** Running the importer again replaces the existing arXiv catalog. Back up the database first if needed. If the database is already populated, skip the import.

---

## Data Model

| Table | Purpose |
|---|---|
| `papers` | Saved library papers and reading metadata |
| `authors` | Ordered authors for library papers |
| `keywords` | Ordered keywords for library papers |
| `citations` | Directed links between library papers |
| `reading_list` | Papers saved for later |
| `arxiv_catalog` | Imported arXiv metadata |
| `arxiv_search` | FTS5 search index for IDs, titles, authors, and categories |

Library authors and keywords reference their paper. Citation source and target IDs refer to positions in the saved library state. Catalog records remain separate from the curated library.

---

## API Reference

| Method and route | Description |
|---|---|
| `GET /api/state` | Return the saved library and reading list |
| `PUT /api/state` | Replace the saved library state, up to 5,000 papers |
| `GET /api/catalog/counts` | Return catalog totals by topic |
| `GET /api/catalog/search?q=attention` | Search the catalog, returning up to eight matches |
| `GET /api/catalog/search?q=attention&topic=NLP` | Search within a topic |
| `GET /api/paper-pdf?title=...` | Look up an exact normalized title on Semantic Scholar |

The API returns JSON. PDF lookup returns null links when no match is found or the service is unavailable.

---

## Configuration

Copy `.env.example` to `.env` if you need to change the defaults.

| Variable | Default | Purpose |
|---|---|---|
| `APP_HOST` | `127.0.0.1` | Server bind address |
| `APP_PORT` | `8765` | HTTP port |
| `DATABASE_PATH` | `marginalia.sqlite3` | Database path, relative to the project folder unless absolute |

The importer currently writes to `marginalia.sqlite3` in the project folder. Keep the default database path when using the importer.

To override the port for one run:

```powershell
python server.py 9000
```

---

## Troubleshooting

- **Site cannot be reached:** Start `python server.py` in the project folder and use the address printed in the terminal.
- **Cannot open import_arxiv.py:** Change the terminal directory to the folder containing the script.
- **No catalog results:** Confirm the import completed and the server is using the same database.
- **Port already in use:** Start with `python server.py 9000` and open the corresponding address.
- **PDF unavailable:** Check the internet connection. Some papers have no available open-access PDF.

---

## Known Limitations

- The local server is intended for single-user development.
- Saving replaces the entire library state, so simultaneous edits can overwrite one another.
- The catalog contains metadata, not full-text PDFs or complete citation graphs.
- Topic assignment uses category and keyword rules.
- Citation targets are validated by the application when saving.

---

## Roadmap

- [ ] Add stable paper IDs and individual paper update endpoints.
- [ ] Import papers from BibTeX and DOI records.
- [ ] Add automated tests for search and library persistence.
- [ ] Improve citation metadata for catalog papers.
- [ ] Add production authentication and deployment configuration.

---

## Security and Privacy

- The server binds to the local machine by default. Avoid exposing it publicly without authentication and production hardening.
- Library data is stored in the local SQLite database.
- Optional PDF lookup sends the paper title to Semantic Scholar. Opening external PDFs contacts the PDF host.
- Keep `.env` and database files out of version control.

---

## License

MIT License

Copyright (c) 2026 PaperTrail contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
