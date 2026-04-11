@echo off
title PyMuPDF4LLM GUI [DEBUG]
echo.
echo  Avvio PyMuPDF4LLM GUI in modalita DEBUG...
echo  (Flask debug attivo + logging del form di conversione)
echo.

cd /d "%~dp0"

set PYMUPDF4LLM_GUI_DEBUG=1
python app.py
if %errorlevel% neq 0 (
    echo.
    echo  [ERRORE] Python non trovato o errore di avvio.
    echo  Verifica che Python sia installato e nel PATH.
    echo.
    pause
)
