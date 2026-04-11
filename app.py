"""
PyMuPDF4LLM GUI — Interfaccia web locale per convertire PDF in Markdown.

Usa PyMuPDF4LLM come motore di conversione e Flask come web server locale.
L'utente carica un PDF tramite drag-and-drop o file picker, configura le opzioni
e scarica il risultato in formato Markdown.

Requisiti: pip install flask pymupdf4llm
Uso:       python app.py
"""

import os
import re
import sys
import tempfile
import webbrowser
import threading
import zipfile
from pathlib import Path

from flask import Flask, render_template, request, jsonify, send_file

try:
    import pymupdf4llm
    import pymupdf  # dipendenza di pymupdf4llm, usato per il clip manuale
except ImportError:
    print("\n[ERRORE] pymupdf4llm non è installato.")
    print("Installa con: pip install pymupdf4llm\n")
    sys.exit(1)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024  # 200 MB max upload

# Directory temporanea per i file caricati e i risultati
TEMP_DIR = Path(tempfile.mkdtemp(prefix="pymupdf4llm_gui_"))


@app.route("/")
def index():
    """Pagina principale con l'interfaccia di conversione."""
    return render_template("index.html")


@app.route("/convert", methods=["POST"])
def convert():
    """Endpoint di conversione PDF -> Markdown."""
    if "file" not in request.files:
        return jsonify({"error": "Nessun file caricato"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Nessun file selezionato"}), 400

    if not file.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Il file deve essere un PDF"}), 400

    # Salva il file temporaneamente
    pdf_path = TEMP_DIR / file.filename
    file.save(str(pdf_path))

    try:
        # Debug logging: attivo solo con PYMUPDF4LLM_GUI_DEBUG=1
        debug_log = os.environ.get("PYMUPDF4LLM_GUI_DEBUG", "0") == "1"
        if debug_log:
            print("\n[DEBUG] Form ricevuto da /convert:")
            for k, v in request.form.items():
                print(f"  {k!r} = {v!r}")

        # Leggi le opzioni dal form
        options = _parse_options(request.form)

        # I margini vengono applicati manualmente tramite set_cropbox
        # perché il parametro `margins` di pymupdf4llm non sempre taglia
        # effettivamente il contenuto della pagina (verificato empiricamente
        # con la versione installata). Estraendoli dalle options ed usando
        # il cropbox di PyMuPDF il taglio avviene a monte e pymupdf4llm vede
        # direttamente una pagina rimpicciolita.
        manual_margins = options.pop("margins", None)

        if debug_log:
            print("[DEBUG] Opzioni passate a to_markdown:")
            for k, v in options.items():
                print(f"  {k} = {v!r}")
            if manual_margins:
                print(f"  [margins applicati via cropbox = {manual_margins!r}]")
            print()

        # Gestione immagini: se l'utente vuole salvarle come file separati,
        # creiamo una sottodirectory per le immagini
        has_images = options.get("write_images", False)
        images_folder_name = f"{pdf_path.stem}_images"
        if has_images:
            image_dir = TEMP_DIR / images_folder_name
            image_dir.mkdir(exist_ok=True)
            options["image_path"] = str(image_dir)

        # Conversione
        if manual_margins:
            md_text = _convert_with_cropbox(pdf_path, manual_margins, options, debug_log)
        else:
            md_text = pymupdf4llm.to_markdown(str(pdf_path), **options)

        # Se page_chunks e' attivo, il risultato e' una lista di dict
        if isinstance(md_text, list):
            md_text = "\n\n---\n\n".join(
                chunk.get("text", str(chunk)) for chunk in md_text
            )

        # Se ci sono immagini, sostituisci i path assoluti con path relativi
        if has_images:
            md_text = _fix_image_paths(md_text, str(TEMP_DIR), images_folder_name)

        # Salva il markdown
        md_filename = pdf_path.stem + ".md"
        md_path = TEMP_DIR / md_filename
        md_path.write_text(md_text, encoding="utf-8")

        # Se ci sono immagini, crea uno ZIP con markdown + cartella immagini
        download_filename = md_filename
        if has_images:
            zip_filename = pdf_path.stem + ".zip"
            zip_path = TEMP_DIR / zip_filename
            _create_zip(zip_path, md_path, md_filename,
                        TEMP_DIR / images_folder_name, images_folder_name)
            download_filename = zip_filename

        return jsonify({
            "success": True,
            "markdown": md_text,
            "filename": download_filename,
            "has_images": has_images,
            "chars": len(md_text),
            "lines": md_text.count("\n") + 1,
        })

    except Exception as e:
        return jsonify({"error": f"Errore durante la conversione: {str(e)}"}), 500

    finally:
        # Pulizia del PDF caricato (markdown e zip restano per il download)
        if pdf_path.exists():
            pdf_path.unlink()


@app.route("/download/<filename>")
def download(filename):
    """Download del file markdown o ZIP generato."""
    # Sicurezza: impedisci path traversal
    if "/" in filename or "\\" in filename or ".." in filename:
        return jsonify({"error": "Nome file non valido"}), 400

    filepath = TEMP_DIR / filename
    if not filepath.exists():
        return jsonify({"error": "File non trovato"}), 404

    if filename.endswith(".zip"):
        mimetype = "application/zip"
    else:
        mimetype = "text/markdown"

    return send_file(
        str(filepath),
        as_attachment=True,
        download_name=filename,
        mimetype=mimetype,
    )


def _convert_with_cropbox(pdf_path, margins, options, debug_log=False):
    """Converte un PDF applicando i margini come cropbox PyMuPDF.

    margins è una tupla (left, top, right, bottom) in punti tipografici.
    Apre il documento, riduce il cropbox di ogni pagina, poi passa il
    documento già croppato a pymupdf4llm.to_markdown (senza il parametro
    margins, che non è sempre rispettato dalla libreria).
    """
    left, top, right, bottom = margins
    doc = pymupdf.open(str(pdf_path))
    try:
        for page in doc:
            r = page.rect
            new_rect = pymupdf.Rect(
                r.x0 + left,
                r.y0 + top,
                r.x1 - right,
                r.y1 - bottom,
            )
            # Il cropbox deve essere non-vuoto e contenuto nel mediabox.
            if new_rect.width > 0 and new_rect.height > 0:
                try:
                    page.set_cropbox(new_rect)
                except Exception as e:
                    if debug_log:
                        print(f"[DEBUG] set_cropbox fallito su pagina "
                              f"{page.number}: {e}")
            elif debug_log:
                print(f"[DEBUG] cropbox vuoto su pagina {page.number} "
                      f"(rect originale {r}, margini {margins}) — saltato")
        if debug_log:
            first_page = doc[0]
            print(f"[DEBUG] Pagina 0: mediabox={first_page.mediabox}, "
                  f"cropbox={first_page.cropbox}")
        return pymupdf4llm.to_markdown(doc, **options)
    finally:
        doc.close()


def _fix_image_paths(md_text, temp_dir_str, images_folder_name):
    """Sostituisce i path assoluti delle immagini con path relativi."""
    # Normalizza separatori per il matching (Windows usa backslash)
    temp_dir_normalized = temp_dir_str.replace("\\", "/")

    # Pattern per i riferimenti immagine markdown: ![alt](path)
    # Sostituisce il path assoluto con uno relativo alla cartella immagini
    def replace_path(match):
        full_path = match.group(1).replace("\\", "/")
        if temp_dir_normalized in full_path:
            # Estrai solo la parte relativa: images_folder/filename.ext
            relative = full_path.split(temp_dir_normalized + "/", 1)[-1]
            return f"![]({relative})"
        return match.group(0)

    md_text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", lambda m: _replace_img(m, temp_dir_normalized), md_text)
    return md_text


def _replace_img(match, temp_dir_normalized):
    """Callback per la sostituzione dei path immagine."""
    alt = match.group(1)
    path = match.group(2).replace("\\", "/")
    if temp_dir_normalized in path:
        relative = path.split(temp_dir_normalized + "/", 1)[-1]
        return f"![{alt}]({relative})"
    return match.group(0)


def _create_zip(zip_path, md_path, md_filename, images_dir, images_folder_name):
    """Crea uno ZIP contenente il markdown e la cartella immagini."""
    with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
        # Aggiungi il file markdown
        zf.write(str(md_path), md_filename)

        # Aggiungi tutte le immagini dalla cartella
        if images_dir.exists():
            for img_file in images_dir.iterdir():
                if img_file.is_file():
                    arcname = f"{images_folder_name}/{img_file.name}"
                    zf.write(str(img_file), arcname)


def _parse_options(form):
    """Estrae e valida le opzioni di conversione dal form."""
    options = {}

    # Selezione pagine
    pages_str = form.get("pages", "").strip()
    if pages_str:
        try:
            pages = _parse_page_ranges(pages_str)
            options["pages"] = pages
        except ValueError:
            pass  # Usa default (tutte le pagine)

    # Gestione immagini
    image_mode = form.get("image_mode", "none")
    if image_mode == "save":
        options["write_images"] = True
    else:
        options["write_images"] = False

    # Strategia tabelle
    table_strategy = form.get("table_strategy", "lines_strict")
    if table_strategy == "none":
        options["table_strategy"] = None
    else:
        options["table_strategy"] = table_strategy

    # OCR
    use_ocr = form.get("use_ocr") == "true"
    options["use_ocr"] = use_ocr

    # Opzioni avanzate
    if form.get("show_advanced") == "true":
        # Lingua OCR
        ocr_lang = form.get("ocr_language", "").strip()
        if ocr_lang and use_ocr:
            options["ocr_language"] = ocr_lang

        # Forza OCR
        if form.get("force_ocr") == "true":
            options["force_ocr"] = True

        # Margini da escludere.
        # L'utente li inserisce in ordine CSS (top, right, bottom, left),
        # ma pymupdf4llm richiede l'ordine PyMuPDF Rect (left, top, right, bottom).
        # Supporta anche 1 valore (tutti i lati uguali) o 2 valori (verticale, orizzontale),
        # seguendo la shorthand CSS.
        margins_str = form.get("margins", "").strip()
        if margins_str:
            try:
                values = [float(x.strip()) for x in margins_str.split(",") if x.strip()]
                if len(values) == 1:
                    v = values[0]
                    options["margins"] = (v, v, v, v)
                elif len(values) == 2:
                    vert, horiz = values
                    # CSS shorthand 2-valori: (vertical, horizontal)
                    # → Rect: (left=horiz, top=vert, right=horiz, bottom=vert)
                    options["margins"] = (horiz, vert, horiz, vert)
                elif len(values) == 4:
                    top, right, bottom, left = values
                    # Riordina da CSS a Rect
                    options["margins"] = (left, top, right, bottom)
            except ValueError:
                pass

        # DPI immagini
        dpi_str = form.get("dpi", "").strip()
        if dpi_str:
            try:
                dpi = int(dpi_str)
                if 72 <= dpi <= 600:
                    options["dpi"] = dpi
            except ValueError:
                pass

        # Chunking per pagina
        if form.get("page_chunks") == "true":
            options["page_chunks"] = True

    # Mostra progresso (server-side, utile per debug)
    options["show_progress"] = True

    return options


def _parse_page_ranges(pages_str):
    """Converte una stringa tipo '1-5, 8, 12' in una lista di indici (0-based)."""
    pages = []
    for part in pages_str.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-", 1)
            start = int(start.strip()) - 1  # Converti da 1-based a 0-based
            end = int(end.strip()) - 1
            pages.extend(range(start, end + 1))
        else:
            pages.append(int(part.strip()) - 1)
    return pages


def open_browser(port):
    """Apre il browser dopo un breve ritardo per dare tempo al server di avviarsi."""
    webbrowser.open(f"http://127.0.0.1:{port}")


if __name__ == "__main__":
    import logging
    log = logging.getLogger("werkzeug")
    log.setLevel(logging.ERROR)

    port = int(os.environ.get("PORT", 5000))

    print(f"\n{'='*50}")
    print(f"  PyMuPDF4LLM GUI")
    print(f"  http://127.0.0.1:{port}")
    print(f"{'='*50}")
    print(f"\nPremi Ctrl+C per chiudere il server.\n")

    # Apri il browser automaticamente
    threading.Timer(1.5, open_browser, args=[port]).start()

    # Debug mode: attivabile tramite variabile d'ambiente PYMUPDF4LLM_GUI_DEBUG=1
    # (usa start-debug.bat invece di start.bat per abilitarlo).
    debug_mode = os.environ.get("PYMUPDF4LLM_GUI_DEBUG", "0") == "1"
    if debug_mode:
        log.setLevel(logging.INFO)
        print("  Debug mode: ON (logging attivo)")
        try:
            print(f"  pymupdf4llm {getattr(pymupdf4llm, '__version__', '?')} / "
                  f"pymupdf {getattr(pymupdf, '__version__', '?')}")
        except Exception:
            pass
    app.run(host="127.0.0.1", port=port, debug=debug_mode, use_reloader=False)
