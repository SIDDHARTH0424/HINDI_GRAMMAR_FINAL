# Hindi Grammarly

ऑफलाइन हिंदी grammar checker web app built with React, Tailwind CSS, FastAPI, IndicNLP tokenization, Stanza Hindi POS tagging, and rule-based spell checking.

## Features

- हिंदी UI labels and Hindi error messages
- FastAPI backend with `/health`, `/check`, and `/fix`
- IndicNLP-based normalization and tokenization
- Stanza Hindi POS tagging with graceful rules-only fallback
- Rule-based grammar checks for 7 Hindi error categories
- Dictionary-driven offline spelling suggestions
- React editor with inline highlights, tooltip fixes, score meter, and dark mode
- Pytest coverage for all 7 grammar rules

## Project Structure

```text
hindi-grammarly/
├── scripts/
│   └── download_datasets.py
├── backend/
│   ├── main.py
│   ├── checker/
│   │   ├── __init__.py
│   │   ├── tokenizer.py
│   │   ├── spell.py
│   │   ├── rules.py
│   │   └── suggestions.py
│   ├── data/
│   │   └── rules.json
│   ├── tests/
│   │   └── test_rules.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── vite.config.js
│   ├── package.json
│   └── src/
│       ├── components/
│       │   ├── Editor.jsx
│       │   ├── Sidebar.jsx
│       │   ├── Highlight.jsx
│       │   └── Tooltip.jsx
│       ├── hooks/
│       │   └── useGrammarCheck.js
│       ├── App.jsx
│       ├── index.css
│       └── main.jsx
└── README.md
```

## Setup (run once)

```bash
pip install -r backend/requirements.txt
python scripts/download_datasets.py   # ~250MB, takes 5-10 min
python scripts/build_hindi_dict.py    # builds morphologically expanded hindi_dict.json
```

### Environment Variables

1. Copy the example file in the backend directory:
   ```bash
   cp backend/.env.example backend/.env
   ```
2. Open `backend/.env` and add your **Gemini API Key**.

## Run

```bash
# Terminal 1
cd backend && uvicorn main:app --reload --port 8000
```

```bash
# Terminal 2
cd frontend && npm install && npm run dev
```

## Open

[http://localhost:5173](http://localhost:5173)

System requirements: Python 3.9+, Node 18+, 4GB RAM minimum

## Tests

```bash
cd backend && pytest
```

## Notes

- `scripts/download_datasets.py` downloads IndicNLP resources and the Stanza Hindi model.
- `scripts/build_hindi_dict.py` generates thousands of morphological word forms and builds `Dataset/hindi_dict.json`.
- The checked-in `Dataset/hindi_dict.json` provides core offline spelling correction capability. Running the build script replaces it with an expanded full dictionary.
- If Stanza cannot load, the backend automatically continues in rules-only mode.
