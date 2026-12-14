# ResumeIQ

ResumeIQ is an AI-powered resume screener. It compares an uploaded resume
against a pasted job description and produces a match score breakdown —
overall match, skills match, experience match, and keyword match — along
with a list of missing skills/keywords the candidate should address.

## Design

ResumeIQ is a recruiter's desk seen from above: a dark slate desk with a
single bright resume sheet on it, marked up in red pen and yellow
highlighter, with a manila folder for the scores and sticky notes for the
gaps. Only the resume and the cover letter are white paper, so the eye goes
straight to them, and every red or green signal also carries an arrow and a
word (Strong, Fair, Low) or a different mark shape, so it reads without
color.

| Upload | Results |
| --- | --- |
| ![Upload page: a manila folder with a clipped job posting](docs/screenshots/home.png) | ![Results page, strong match](docs/screenshots/results.png) |

| Gaps on sticky notes | Cover letter |
| --- | --- |
| ![Results page with missing skills on sticky notes](docs/screenshots/results-gaps.png) | ![Cover letter typed on white paper](docs/screenshots/cover-letter.png) |

| History | Not found |
| --- | --- |
| ![History as manila folder tabs](docs/screenshots/history.png) | ![404: an empty desk with one sticky note](docs/screenshots/404.png) |

| Phone (375px): upload | Phone: results | Phone: history |
| --- | --- | --- |
| ![Upload on a phone](docs/screenshots/home-mobile.png) | ![Results on a phone](docs/screenshots/results-mobile.png) | ![History on a phone](docs/screenshots/history-mobile.png) |

## How it works

1. **Parsing** (`src/parser.py`) — extracts plain text from an uploaded
   resume. Supports PDF (via [PyMuPDF](https://pymupdf.readthedocs.io/))
   and plain `.txt` files.
2. **Extraction** (`src/extractor.py`) — uses spaCy's `en_core_web_sm`
   model to pull skills, years of experience, education level, and
   general keywords out of both the resume and the job description.
3. **Scoring** (`src/scorer.py`) — compares the extracted features and
   produces:
   - Overall match score (0–100)
   - Skills match score
   - Experience match score
   - Keyword match score
   - A list of missing skills/keywords
4. **Web interface** (`app/app.py`) — a Flask app where users paste a job
   description, upload a resume, and view the results.

## Project structure

```
ResumeIQ/
├── app/
│   ├── app.py              # Flask routes (/  and  /analyze)
│   ├── static/              # CSS/JS assets
│   └── templates/
│       ├── index.html       # Upload form
│       └── results.html     # Score breakdown + gaps
├── data/                    # Sample resumes and job descriptions
├── models/                  # Saved models (if any are added later)
├── src/
│   ├── extractor.py         # spaCy-based feature extraction
│   ├── parser.py             # PDF/txt resume parsing
│   └── scorer.py             # Match scoring logic
├── requirements.txt
└── README.md
```

## Installation

1. Create and activate a virtual environment:

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Download the spaCy language model:

   ```bash
   python -m spacy download en_core_web_sm
   ```

## Running the app

From the project root:

```bash
python app/app.py
```

Then open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

1. Paste a job description into the text area.
2. Upload a resume (`.pdf` or `.txt`).
3. Click **Analyze Match** to view the score breakdown and missing
   skills/keywords.

## Notes

- The skills vocabulary used for matching lives in
  `src/extractor.py` (`SKILLS_VOCAB`) — extend it to cover more
  domains/roles as needed.
- Scoring weights (skills, keywords, experience, education) can be tuned
  in `src/scorer.py`.
