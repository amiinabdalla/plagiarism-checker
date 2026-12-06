# Document Plagiarism Checker

A Flask web application that measures **text similarity** between documents and checks texts against the internet. It has two modes:

1. **Compare two documents.** Upload or paste two documents. The system computes their similarity using **TF-IDF and cosine similarity** and classifies the result as *High*, *Moderate* or *Low Similarity* using IF-THEN rules (70 / 40).
2. **Check against the internet** (additional feature). Upload or paste one text, and the system searches Wikipedia and DuckDuckGo, compares the pages it finds with your text, and shows matching sources with the matching parts highlighted.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Flask](https://img.shields.io/badge/Flask-web%20framework-1550e6)
![PostgreSQL](https://img.shields.io/badge/Database-Supabase%20PostgreSQL-blue)
![Tests](https://img.shields.io/badge/Tests-pytest-1550e6)
![Status](https://img.shields.io/badge/Status-Academic%20project-lightgrey)

**Live application:** [Document Plagiarism Checker](https://plagiarism-checker-ldzm.onrender.com/) (account required).

> **Important.** This tool measures similarity. It does not decide whether plagiarism occurred. Quoted and properly cited text can also match, so a human reviewer must make the final judgment.

---

## Table of Contents

1. [Features](#features)
2. [How It Works](#how-it-works)
3. [Tech Stack](#tech-stack)
4. [Project Structure](#project-structure)
5. [Getting Started](#getting-started)
6. [Usage](#usage)
7. [Running the Tests](#running-the-tests)
8. [Deployment (Render)](#deployment-render)
9. [Configuration](#configuration)
10. [Security and Privacy](#security-and-privacy)
11. [Limitations](#limitations)
12. [Future Improvements](#future-improvements)
13. [Troubleshooting](#troubleshooting)
14. [Change Log](#change-log)
15. [Authors](#authors)

---

## Features

- **Two modes** in one interface, switched with tabs.
- **TF-IDF + cosine similarity** for comparing two documents, with Jaccard similarity and 4-word overlap shown as supporting measures.
- **IF-THEN classification:** 70% or higher is *High Similarity*, 40% to 69.9% is *Moderate Similarity*, below 40% is *Low Similarity*.
- **Internet check** on Wikipedia (official API) and DuckDuckGo, with a table of matching sources and clickable links.
- **Highlighting.** The parts of the text that match are marked in blue, so a reviewer can find them quickly.
- **File upload:** `.pdf`, `.docx` and `.txt`, up to 10 MiB per file (20 MiB for two files, with a 21 MiB request limit). Scanned PDFs without text produce a clear message.
- **Optional corpus saving.** Save both documents in Compare mode or one text in Internet Check. Only extracted, cleaned text is stored, not the original binary files. Duplicate texts are skipped.
- **Authentication.** Registration, login, logout and password hashing; new accounts have the student role.
- **Student dashboard.** Personal scan history, saved-document count and downloadable TXT summaries.
- **Admin dashboard.** Account, document and scan counts; enable/disable student accounts and delete saved corpus documents.
- **Validation feedback.** Empty or unreadable documents are rejected instead of receiving a similarity score. Updated templates display errors in a red alert inside the relevant scan form.
- **Export:** PDF report (through the browser print dialog) and plain-text report.
- **Responsive blue and white interface** with small animations and a custom favicon.
- **Automated tests** (pytest): 21 collected test cases in the updated suite.
- **Performance:** PDFium text extraction, reused token and n-gram calculations, bounded highlighting previews and processing-time diagnostics.

## How It Works

The processing follows five stages: **input, processing, representation, similarity, interpretation.**

### Mode 1: Compare two documents

1. **Input.** Two texts (typed or extracted from files). Citation markers such as `[1]` are removed.
2. **Processing.** Each text is converted to lowercase, tokenized, stripped of stop words (English and Somali) and stemmed (Porter stemmer).
3. **Representation.** The two texts are converted to **TF-IDF** vectors.
4. **Similarity.** **Cosine similarity** between the vectors gives a score from 0% to 100%. Jaccard similarity and the share of shared 4-word sequences are also reported.
5. **Interpretation.** The score is classified:

| Score | Result |
|---|---|
| 70% and above | High Similarity |
| 40% to 69.9% | Moderate Similarity |
| Below 40% | Low Similarity |

The 4-word sequences that appear in both documents are highlighted in both texts. The HTML preview is limited to the first 100,000 characters per text; similarity uses the full extracted and cleaned text.

### Mode 2: Check against the internet

1. The text is split into overlapping groups of **4 consecutive words** (4-grams).
2. Up to **5 prose sentences** are selected (tables and info boxes are skipped) and searched on Wikipedia and DuckDuckGo.
3. Up to **10 result pages** are downloaded in parallel and their text is extracted.
4. The text's 4-grams are compared with every page, and with saved corpus documents, excluding exact copies of the submitted cleaned text. Duplicate prevention is based on text equality, not semantic equivalence.
5. The overall percentage is the share of the text's 4-grams found in at least one source. Each source also gets its own percentage.

| Share of text matched | Result |
|---|---|
| Below 15% | Low Similarity |
| 15% to 39.9% | Moderate Similarity |
| 40% and above | High Similarity |

> The percentages of the two modes are **different measures** and must not be compared directly. Cosine similarity compares the overall vocabulary of two documents and can score reworded text, while 4-gram matching finds only copied word sequences and may score substantially reworded text close to 0%.

## Tech Stack

| Area | Technology |
|---|---|
| Language | Python 3 |
| Web framework | Flask, Jinja2 |
| Frontend | HTML, CSS, JavaScript |
| Database | Supabase PostgreSQL (psycopg2) |
| Similarity and NLP | scikit-learn (TF-IDF, cosine, English stop words), NLTK (Porter stemmer) |
| File reading | pypdfium2 (PDF), python-docx (Word), UTF-8 text |
| Web access | requests, BeautifulSoup4, ddgs |
| Authentication | Flask sessions, Werkzeug scrypt password hashing |
| Testing | pytest |
| Production server | gunicorn |
| Hosting | Render |

## Project Structure

```text
plagiarism-checker/
├── app.py                   # Flask routes, PostgreSQL, scan processing
├── auth.py                  # Authentication, sessions, roles and dashboards
├── webcheck.py              # Internet and corpus matching
├── similarity.py            # TF-IDF, cosine, Jaccard, n-grams, classification
├── preprocess.py            # Tokenization, stop words and stemming
├── extract.py               # PDF, DOCX and TXT extraction
├── migration.sql            # PostgreSQL schema and migration
├── templates/
│   ├── index.html           # Scan interface, validation and reports
│   ├── layout.html          # Shared layout and favicon
│   ├── account.html         # Login and registration
│   ├── dashboard.html       # Student dashboard
│   └── admin.html           # Admin dashboard
├── tests/
│   └── test_similarity.py   # Automated tests
├── requirements.txt         # Runtime dependencies
├── requirements-dev.txt     # Testing dependency
├── test_results.txt         # Recorded pytest output
└── README.md
```

### Database structure

| Table | Purpose |
|---|---|
| `public.users` | Name, unique email, password hash, role, account status and login lockout fields |
| `public.documents` | Saved cleaned text, title, creation date and nullable owner ID |
| `public.scan_history` | Account-linked scan type, titles, similarity score, assessment, supporting metrics and timestamp |

One user can have many scans and saved documents. Existing documents without an owner are shown as Legacy. Corpus deduplication is global, so a duplicate submission does not create another owned document record.


## Getting Started

### Prerequisites

- **Python 3.12 or 3.13.** Very new versions (such as 3.15) may not be supported by every library yet.
- **pip** (included with Python).
- A Supabase PostgreSQL database and its server-side connection URI.
- Internet access for the hosted database and internet-check mode.

### Installation

1. **Get the project.**

   ```bash
   git clone https://github.com/<your-username>/plagiarism-checker.git
   cd plagiarism-checker
   ```

   If you downloaded a ZIP file, open the extracted folder that directly contains `app.py`.

2. **Create a virtual environment (recommended).**

   Windows:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

   macOS / Linux:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install the dependencies.**

   ```bash
   python -m pip install -r requirements.txt
   ```

   Install all runtime dependencies before starting the application.

4. **Prepare the database.** Back up existing data. In the Supabase SQL Editor for a development project, execute the full `migration.sql` file. Confirm that `users`, `documents` and `scan_history` exist in the public schema. Adding the SQL file to GitHub does not execute it.

5. **Configure environment variables.** Generate a secret locally:

   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Set `DATABASE_URL` to your PostgreSQL connection URI and `SECRET_KEY` to the generated value (at least 32 characters). For local HTTP testing only, set `LOCAL_HTTP=1`. In PowerShell use `$env:VARIABLE_NAME = "value"`; on Linux/macOS use `export VARIABLE_NAME="value"`. Never commit secrets.

6. **Run the app.**

   ```bash
   python app.py
   ```

7. **Open** <http://127.0.0.1:5000> in your browser.

No extra downloads are required: stop words come from scikit-learn, and the Porter stemmer needs no data files.

## Usage

### Register and sign in

Register with your full name, email and matching password (10–128 characters). Sign in to access the student dashboard and start a scan. Registration creates a student account; it does not allow self-selection of the admin role.


### Compare two documents

1. Open the **Compare two documents** tab.
2. Type, paste or upload Document A and Document B (at least 5 words each).
3. Optionally tick **Save both documents to the database** if you have permission to share both texts.
4. Click **Compare documents**.
5. Read the similarity percentage and the High / Moderate / Low result. Matching 4-word sequences are highlighted in both texts.

### Check against the internet

1. Open the **Check against the internet** tab.
2. Type, paste or upload your text (at least 8 words).
3. Optionally tick **Save this text to the database**. The text is stored only if the box is ticked.
4. Click **Check against the internet** and allow processing to finish. Processing time depends on document content, hosting resources and external services.
5. Read the result, the table of matching sources, and the highlighted text.

### Export

After a result appears, use **Download PDF report** (choose *Save as PDF* in the print window) or **Download text report (.txt)**.

### Student and admin dashboards

Students can view their latest 100 personal scans and download TXT summary reports. Successful scan metadata is recorded independently of optional corpus saving. History summaries do not contain full text or highlights. Immediate PDF and TXT reports contain the displayed preview.

Admins see aggregate counts, the latest 100 accounts and the latest 100 saved documents. They can enable or disable student accounts and delete individual corpus records. Document bodies are not displayed on the admin dashboard. Deleting a corpus record removes it from future corpus comparisons, not from previously recorded scan summaries.

### Create the first administrator

Register the intended administrator through the website, then use the Supabase SQL Editor with authorized database access:

```sql
UPDATE public.users
SET role = 'admin'
WHERE email = 'your-admin-email@example.com';
```

Replace the example with the registered email. Sign out and sign in again. Keep administration restricted to trusted accounts. The previous `ADMIN_KEY` bulk-clear workflow has been replaced by account-based administration.

## Running the Tests

From the repository root:

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

The expanded suite covers identical and different texts, partial matches, empty inputs, the optimized `compare_scores()` function, classification boundaries, Jaccard and n-gram metrics, citation removal, preprocessing, HTML escaping and mocked internet/corpus matching.

The supplied `test_results.txt` records **21 passed in 0.98 seconds** from a local test run. Repeat the tests against the final repository revision before submission. Mocked tests do not establish live database or search availability, and a 100% test pass rate does not mean 100% detection accuracy.

### Performance observations

Earlier manual Compare-mode tests on Render Free, before the authentication update:

| Document A | Document B | Combined size | Observed time |
|---|---|---|---|
| 1 MB | 1 MB | 2 MB | 7 s |
| 3 MB | 3 MB | 6 MB | 14 s |
| 5 MB | 5 MB | 10 MB | 25 s |
| 10 MB | 10 MB | 20 MB | 48 s |

These are reported observations, not guaranteed service times. Page count, extracted text length, upload speed, database operations and hosting resources affect performance. Re-test the final authenticated version.

### Final evaluation

Login and both dashboards have been opened successfully during manual testing. An empty PDF was rejected with a readable-text error. Remaining verification includes the updated alert design, empty DOCX/TXT, self-copy exclusion, opt-in saving, scan history, admin actions, cross-account permissions, final performance and a labelled-document accuracy evaluation.

## Deployment (Render)

1. Push the project to GitHub. Do not upload `venv/`, `__pycache__/`, `.env`, credentials or private documents.
2. On [render.com](https://render.com), create a **New Web Service** from the repository and use:

| Setting | Value |
|---|---|
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 1 --timeout 180` |
| Instance Type | Free |
| Environment variable | `PYTHON_VERSION` = `3.12.7` |
| Environment variable | `DATABASE_URL` = Supabase PostgreSQL URI |
| Environment variable | `SECRET_KEY` = random secret, at least 32 characters |
| Environment variables (recommended) | `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1` |

3. Execute `migration.sql` in the target Supabase database before deploying the authenticated version. Keep `LOCAL_HTTP` unset on Render.
4. Deploy the selected GitHub branch. Automatic deployment depends on the service configuration.

The recommended 180-second Gunicorn timeout allows longer requests than the original 30-second default and the supervisor's 120-second recommendation. Verify the actual configured command in Render. Database migration is required; it is not performed by uploading the SQL file.

The free web service can sleep after inactivity, causing a cold-start delay. Supabase stores data outside the Render filesystem; Render restarts do not normally erase it. Backups and database availability remain important.

## Configuration

Settings at the top of `webcheck.py` and `app.py`:

| Setting | File | Default | Meaning |
|---|---|---|---|
| `N` | `webcheck.py`, `app.py` | `4` | Words per shingle (n-gram size) |
| `MAX_QUERIES` | `webcheck.py` | `5` | Sentences searched online |
| `MAX_PAGES` | `webcheck.py` | `10` | Maximum pages downloaded per check |
| `MAX_FILE_SIZE` | `app.py` | 10 MiB | Maximum size per uploaded file |
| `MAX_CONTENT_LENGTH` | `app.py` | 21 MiB | Maximum complete HTTP request size |
| `DATABASE_URL` | environment | Required | PostgreSQL connection URI |
| `SECRET_KEY` | environment | Required | Flask session signing secret (32+ characters) |
| `LOCAL_HTTP` | environment | Unset | Set to `1` only for local HTTP testing |

The 70 / 40 rules are in `classify()` in `similarity.py`. The web-check thresholds (15% and 40%) are in `verdict()` in `webcheck.py`.

## Security and Privacy

- **SQL injection:** database queries that accept user values use psycopg2 parameters (`%s`).
- **XSS:** user text is escaped before highlighting is added.
- **Uploads:** only `.pdf`, `.docx` and `.txt` are processed, with a 10 MB limit and safe handling of unreadable files.
- **Privacy:** texts are **not** stored unless the user ticks the save box, and the interface warns not to save confidential documents.
- **Authentication:** scrypt password hashes, signed session cookies, HttpOnly, SameSite=Lax and Secure cookies on HTTPS; login attempt lockout is implemented.
- **Access control:** authenticated scan routes, student-only personal history queries, admin-only management routes, and CSRF tokens for POST requests.
- **Database access:** migration enables row-level security and revokes direct table privileges from `anon` and `authenticated`; Flask uses a server-side connection. Server-side ownership and role checks remain essential.
- **Scan metadata:** account details and successful scan titles, scores and dates are stored even when corpus saving is unchecked. Saved cleaned text is available for future corpus matching; source titles and dates can be shown in matching results.
- **External search:** selected text excerpts may be sent to external search providers even without corpus-saving consent. Do not submit confidential or unauthorized material.
- **Administration:** authorized admins may disable student accounts and delete individual saved documents. No public bulk-clear control is intended.
- These controls are implemented in the supplied code; full security and integration verification remains necessary.
- External links open with `rel="noopener"`.

## Limitations

- The internet check finds **copied wording** only. It does not recognize paraphrasing or translation.
- Only **5 sentences** of a text are searched online, so in a long document (for example 10 pages) most of the text is never searched.
- Results depend on search-engine results, which may be blocked or rate-limited.
- Only **public web pages** are read. Paywalled, login-protected and image-only (scanned) content is not checked.
- The Porter stemmer works for English only, so Somali words are not stemmed correctly (stop words for Somali are included).
- Supabase and Render service limits and availability affect capacity; large saved corpora increase scan cost.
- Highlighting and exported text previews are limited to the first 100,000 characters per document; history reports contain metadata only.
- Email verification and password reset are not implemented in this version.
- TF-IDF measures lexical similarity, not reliable semantic understanding. The two modes use different thresholds. A failed or incomplete online search is not evidence of originality.
- The similarity percentage is an indicator, not proof of plagiarism.

## Future Improvements

- Semantic similarity with language models (for example BERT embeddings) to detect paraphrasing
- Searching more sentences, or the whole text, for long documents
- A Somali stemmer and wider Somali language support
- Email verification, password reset and user-controlled data retention/deletion
- Rate limiting for public deployments
- Server-generated PDF reports

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognized | Reinstall Python, tick **Add python.exe to PATH**, then reopen the terminal |
| `No module named flask` | Activate the virtual environment and run `python -m pip install -r requirements.txt` |
| `TemplateNotFound: index.html` | The file must be at `templates/index.html` |
| Old design or icon shown | Hard refresh with Ctrl + F5, or open a private window |
| "No results were found on the internet" | Check your connection and try again. Search engines can occasionally block requests |
| "No text could be read from this file" | The PDF is probably a scan (an image). Use a text-based PDF or paste the text |
| "The file is too large" | The limit is 10 MB |
| `SECRET_KEY` error | Set a random secret of at least 32 characters in Render Environment |
| Database connection or operation failed | Verify the connection URI, database availability and execution of `migration.sql`; inspect server logs without exposing secrets |
| Unable to register with this email | Check whether the email is already registered and try signing in |
| Port scan timeout | Check startup errors, required environment variables and binding to `0.0.0.0:$PORT` |
| Student cannot access admin page | Expected access restriction; use an authorized admin account |
| Render deploy fails | Open the deploy **Logs** and check `PYTHON_VERSION`, `requirements.txt` and the Start Command |

## Change Log

### Current revision (authentication, performance and testing updates)

- Migrated from SQLite to Supabase PostgreSQL and added schema migration.
- Added registration, login, logout, password hashing, student/admin roles and dashboards.
- Added account-linked scan history and optional saving in both modes, with duplicate prevention.
- Switched PDF extraction to PDFium and optimized comparison and highlighting.
- Expanded automated tests from 8 to 21 collected cases.
- Restored favicon on shared templates and updated scan error alert styling (final live verification pending).

### Version 1.1 (supervisor review fixes)

- **New:** *Compare two documents* mode using TF-IDF and cosine similarity, with the 70 / 40 IF-THEN rules (`classify()`). The internet check is now an additional feature.
- **Changed:** results are reported as *High / Moderate / Low Similarity* instead of "Plagiarized", with a notice that the tool measures similarity only.
- **Fixed (Bug 1):** a text is no longer compared with its own saved copy, and duplicates are not stored twice.
- **Fixed (Bug 2):** removed the NLTK stop-word download; stop words now come from scikit-learn, removing the runtime stop-word download dependency.
- **Fixed (Bug 5):** documented `gunicorn app:app --timeout 120`, and the database table is created at startup.
- **Added (Bug 6):** 10 MB upload limit with a clear error message.
- **Fixed (Bug 7):** scanned PDFs now show a clear message instead of "too short".
- **Privacy:** saving to the database is optional (checkbox), with a visible notice.
- **Security:** database clearing is protected by an admin key on servers.
- **Tests:** added 8 pytest unit tests and `requirements-dev.txt`.
- **Dependencies:** minimum versions added to `requirements.txt`.
- **Performance:** `overlap_score()` no longer rebuilds a set on every iteration.

### Version 1.0

- Internet check with Wikipedia and DuckDuckGo, 4-gram matching, highlighting, SQLite storage, PDF and text export, Render deployment.

## Authors

| Name | Role |
|---|---|
| *(Amiin Abdalla)* | Project lead, deployment (GitHub, Render), testing |
| *(Mohamed yusuf gas)* | 	Documentation (Proposal, Chapters) and testing |
| *(Cusmaan Ayaanle)* | Backend (Flask, algorithm)|
| *(Mohamoud mohamed shabelle)* | Interface and design (HTML, CSS) |

Developed as a university project: *Document Plagiarism Checker using Text Similarity Matching*.

**Authorship and AI assistance.** The team roles above are retained from the original README. AI assistance, including OpenAI ChatGPT, was used for code development, debugging, testing support and documentation updates. The team must confirm the complete list of tools used, individual contributions and the accuracy of this disclosure before submission, in accordance with university rules. Each member should review and be able to explain the submitted work.

> This project was built for academic purposes. Add a license file (for example MIT) before reusing or redistributing it.
