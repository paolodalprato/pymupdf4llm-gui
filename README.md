# PyMuPDF4LLM GUI

A simple, local web interface for [PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm), a specialized extension of PyMuPDF designed specifically for extracting content from PDFs in a format optimized for Large Language Models (LLMs).
![](assets/pymupdf4llm-gui.png)

Drag and drop your PDF, configure conversion options, and download clean Markdown — no command line required, no data leaves your machine.

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

## Features

- **Drag & drop** or file picker for PDF upload
- **Configurable conversion** — page selection, image handling, table detection strategy, OCR
- **Advanced options** — OCR language, forced OCR, margin exclusion, DPI, page chunking
- **Preview** the Markdown output in the browser with syntax highlighting
- **Copy to clipboard** or **download** the `.md` file (ZIP when images are extracted)
- **Bilingual interface** — English (default) and Italian, switchable at any time
- **Fully local** — all processing happens on your machine, nothing is sent anywhere

## Requirements

- Python 3.10 or later
- [PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm) — the PDF-to-Markdown engine
- [Flask](https://flask.palletsprojects.com/) — lightweight web framework for the local server

For OCR support, you also need [Tesseract](https://github.com/tesseract-ocr/tesseract) installed on your system.
## Installation

```bash
git clone https://github.com/paolodalprato/pymupdf4llm-gui.git
cd pymupdf4llm-gui
pip install -r requirements.txt
```

## Usage

**Windows:** double-click `start.bat`

**macOS / Linux:** run `./start.sh` (you may need `chmod +x start.sh` first)

**Or from terminal:**

```bash
python app.py
```

The app starts a local web server and opens your browser automatically at `http://127.0.0.1:5000`.

To use a different port:

```bash
PORT=8080 python app.py
```

### Language

The interface defaults to English. Click the **EN / IT** toggle below the convert button to switch to Italian. Your preference is remembered by the browser.
### Conversion options

**Essential options** (always visible):

| Option | Description | Default |
|---|---|---|
| Pages | Which pages to convert (e.g. `1-5, 8, 12`) | All pages |
| Images | Ignore / Extract as separate files (downloaded as ZIP) | Ignore |
| Table strategy | `strict` (clear borders only), `lines`, `text` (alignment-based), or disabled | Strict |
| OCR | Enable optical character recognition for scanned PDFs | Off |

**Advanced options** (expandable section):

| Option | Description | Default |
|---|---|---|
| OCR language | Tesseract language code (e.g. `ita`, `eng`, `deu`) | eng |
| Force OCR | Apply OCR even on PDFs with native text | Off |
| Margins | Exclude headers/footers — top, right, bottom, left in points | None |
| DPI | Resolution for extracted images (72–600) | 150 |
| Page chunking | Produce a separate Markdown block for each page | Off |

## How it works

1. You upload a PDF through the browser
2. The local Flask server passes it to `pymupdf4llm.to_markdown()` with your chosen options
3. The Markdown is returned for preview, copy, or download

The PDF is deleted after conversion. When image extraction is enabled, the download is a ZIP archive containing the Markdown file and an images folder with relative paths.

## License

MIT — see [LICENSE](LICENSE).

## Author

Built by [Paolo Dalprato](https://www.ai-know.pro/) — vibe-coded with [Claude](https://claude.ai).
